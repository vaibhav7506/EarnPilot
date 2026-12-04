from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from time import perf_counter
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.artifacts.protocol import ArtifactStorage
from app.db.models import (
    Artifact,
    CostLog,
    ExecutionRun,
    Job,
    JobStatus,
    SkillRun,
)
from app.domain.jobs import complete_job, fail_job
from app.research.models import (
    ResearchCitation,
    ResearchCostLog,
    ResearchSourceSnapshot,
    ResearchTask,
)
from app.research.retrieval import ResearchRetriever, RetrievalError
from app.research.schemas import ResearchReport
from app.scoring.providers import ProviderError, ScoringProvider
from app.scoring.service import PRICES
from app.skills.lifecycle import LifecycleStage, run_lifecycle

QUEUE_NAME = "research"
JOB_TYPE = "research.run"
SKILL_NAME = "research.public-web.v1"
TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9]{3,}")


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def sha256(value: str | bytes) -> str:
    raw = value.encode() if isinstance(value, str) else value
    return hashlib.sha256(raw).hexdigest()


def create_research_task(
    session: Session,
    *,
    question: str,
    source_urls: list[str],
    idempotency_key: str,
) -> tuple[ResearchTask, Job, bool]:
    input_hash = sha256(canonical_json({"question": question, "source_urls": source_urls}))
    existing_run = session.scalar(
        select(SkillRun).where(
            SkillRun.skill_name == SKILL_NAME,
            SkillRun.input_hash == input_hash,
        )
    )
    if existing_run is not None:
        task = session.scalar(
            select(ResearchTask).where(ResearchTask.skill_run_id == existing_run.id)
        )
        jobs = session.scalars(select(Job).where(Job.queue_name == QUEUE_NAME)).all()
        job = next(
            (item for item in jobs if item.payload.get("skill_run_id") == str(existing_run.id)),
            None,
        )
        if task is None or job is None:
            raise RuntimeError("research idempotency records are incomplete")
        return task, job, True
    skill_run = SkillRun(
        skill_name=SKILL_NAME,
        status="QUEUED",
        input_hash=input_hash,
        result=None,
    )
    session.add(skill_run)
    session.flush()
    task = ResearchTask(
        skill_run_id=skill_run.id,
        question=question,
        source_urls=source_urls,
        status="QUEUED",
    )
    session.add(task)
    session.flush()
    job = Job(
        queue_name=QUEUE_NAME,
        job_type=JOB_TYPE,
        payload={
            "task_id": str(task.id),
            "skill_run_id": str(skill_run.id),
            "read_only": True,
        },
        status=JobStatus.PENDING.value,
        idempotency_key=idempotency_key,
        max_attempts=3,
        available_at=datetime.now(UTC),
    )
    session.add(job)
    session.flush()
    return task, job, False


def _retrieval_cost(
    session: Session,
    *,
    skill_run_id: UUID,
    job_id: UUID,
    url: str,
    duration_ms: int,
    status: str,
    byte_size: int = 0,
    error_code: str | None = None,
) -> None:
    session.add(
        ResearchCostLog(
            skill_run_id=skill_run_id,
            job_id=job_id,
            cost_kind="RETRIEVAL",
            provider="public-web",
            model_or_service=urlsplit(url).hostname or "unknown",
            operation="GET",
            usage={"requests": 1, "bytes": byte_size},
            duration_ms=duration_ms,
            pricing_snapshot={
                "basis": "direct public web retrieval",
                "unit_cost_usd": "0",
                "paid_api": False,
            },
            estimated_cost_usd=0,
            status=status,
            error_code=error_code,
        )
    )
    session.add(
        CostLog(
            category="research_retrieval",
            quantity=1,
            unit="request",
            amount=0,
            currency="USD",
            incurred_at=datetime.now(UTC),
        )
    )


def _rates(provider: ScoringProvider) -> tuple[Decimal, Decimal, Decimal, str]:
    try:
        return PRICES[(provider.name, provider.model)]
    except KeyError as exc:
        raise ValueError(
            f"research pricing is not configured for {provider.name}/{provider.model}"
        ) from exc


def _model_cost(
    input_tokens: int,
    cached_tokens: int,
    output_tokens: int,
    rates: tuple[Decimal, Decimal, Decimal, str],
) -> Decimal:
    input_rate, cached_rate, output_rate, _evidence_url = rates
    cached = max(cached_tokens, 0)
    uncached = max(input_tokens - cached, 0)
    return (
        Decimal(uncached) * input_rate
        + Decimal(cached) * cached_rate
        + Decimal(max(output_tokens, 0)) * output_rate
    ) / Decimal(1_000_000)


def _rank(question: str, snapshot: ResearchSourceSnapshot) -> tuple[Decimal, Decimal, list[str]]:
    host = urlsplit(snapshot.canonical_url).hostname or ""
    reasons: list[str] = []
    credibility = Decimal(2)
    if snapshot.canonical_url.startswith("https://"):
        credibility += 1
        reasons.append("HTTPS source")
    if host.endswith(".gov") or host.endswith(".gov.in") or host.endswith(".edu"):
        credibility += 2
        reasons.append("institutional domain")
    elif any(token in host for token in ("docs.", "developer.", "standards.", "research.")):
        credibility += 1
        reasons.append("documentation or research domain")
    credibility = min(Decimal(5), credibility)
    query_terms = {token.lower() for token in TOKEN_PATTERN.findall(question)}
    source_terms = {
        token.lower()
        for token in TOKEN_PATTERN.findall(
            f"{snapshot.title or ''} {snapshot.extracted_content[:20_000]}"
        )
    }
    overlap = len(query_terms & source_terms) / max(1, len(query_terms))
    relevance = Decimal(str(round(1 + 4 * overlap, 2)))
    reasons.append(f"query-term coverage {overlap:.0%}")
    return credibility, relevance, reasons


def _model_report(
    session: Session,
    *,
    task: ResearchTask,
    skill_run: SkillRun,
    job: Job,
    snapshots: list[ResearchSourceSnapshot],
    providers: Iterable[ScoringProvider],
) -> ResearchReport:
    evidence = [
        {
            "source_id": str(item.id),
            "url": item.canonical_url,
            "title": item.title,
            "retrieved_at": item.retrieved_at.isoformat(),
            "content_hash": item.content_hash,
            "credibility": str(item.credibility_score),
            "relevance": str(item.relevance_score),
            "content": item.extracted_content[:30_000],
        }
        for item in snapshots
    ]
    prompt = canonical_json(
        {
            "instruction": (
                "Produce a read-only research report using only supplied evidence. Map every "
                "non-inference claim to source_ids. Label conflicts, uncertainties, limitations, "
                "and inferences explicitly. Never invent a citation."
            ),
            "question": task.question,
            "research_plan": task.research_plan,
            "evidence": evidence,
        }
    )
    allowed = {item.id for item in snapshots}
    fallback_reason: str | None = None
    last_error = "no research model provider succeeded"
    for provider in providers:
        started = perf_counter()
        rates = _rates(provider)
        try:
            response = provider.score(prompt, ResearchReport.model_json_schema())
            duration = round((perf_counter() - started) * 1000)
            cost = _model_cost(
                response.usage.input_tokens,
                response.usage.cached_input_tokens,
                response.usage.output_tokens,
                rates,
            )
            report = ResearchReport.model_validate_json(response.content)
            referenced = {source_id for claim in report.claims for source_id in claim.source_ids}
            if not referenced <= allowed:
                raise ValueError("research model referenced evidence outside the immutable input")
            session.add(
                ResearchCostLog(
                    skill_run_id=skill_run.id,
                    job_id=job.id,
                    cost_kind="MODEL",
                    provider=provider.name,
                    model_or_service=provider.model,
                    operation="research_synthesis",
                    usage={
                        "input_tokens": response.usage.input_tokens,
                        "cached_input_tokens": response.usage.cached_input_tokens,
                        "output_tokens": response.usage.output_tokens,
                    },
                    duration_ms=duration,
                    pricing_snapshot={
                        "input_per_million_usd": str(rates[0]),
                        "cached_input_per_million_usd": str(rates[1]),
                        "output_per_million_usd": str(rates[2]),
                        "evidence_url": rates[3],
                    },
                    estimated_cost_usd=cost,
                    status="SUCCEEDED",
                    fallback_reason=fallback_reason,
                    requested_at=datetime.now(UTC),
                )
            )
            session.add(
                CostLog(
                    category="research_model",
                    quantity=1,
                    unit="request",
                    amount=cost,
                    currency="USD",
                    incurred_at=datetime.now(UTC),
                )
            )
            return report
        except (ProviderError, ValidationError, ValueError, json.JSONDecodeError) as exc:
            duration = round((perf_counter() - started) * 1000)
            last_error = type(exc).__name__
            session.add(
                ResearchCostLog(
                    skill_run_id=skill_run.id,
                    job_id=job.id,
                    cost_kind="MODEL",
                    provider=provider.name,
                    model_or_service=provider.model,
                    operation="research_synthesis",
                    usage={},
                    duration_ms=duration,
                    pricing_snapshot={"evidence_url": rates[3]},
                    estimated_cost_usd=0,
                    status="FAILED",
                    fallback_reason=fallback_reason,
                    error_code=last_error,
                    requested_at=datetime.now(UTC),
                )
            )
            fallback_reason = last_error
    raise RuntimeError(last_error)


def run_research(
    session: Session,
    storage: ArtifactStorage,
    *,
    task: ResearchTask,
    job: Job,
    retriever: ResearchRetriever,
    providers: Iterable[ScoringProvider],
    storage_provider: str,
) -> dict[str, Any]:
    skill_run = session.get(SkillRun, task.skill_run_id)
    if skill_run is None:
        raise RuntimeError("research skill run is missing")
    execution = ExecutionRun(
        opportunity_id=None,
        job_id=job.id,
        provider=SKILL_NAME,
        status="RUNNING",
        started_at=datetime.now(UTC),
        result_summary={"read_only": True},
    )
    session.add(execution)
    session.flush()
    task.execution_run_id = execution.id
    task.status = "RUNNING"

    def discover(_session: Session, _context: dict[str, Any]) -> dict[str, Any]:
        return {"discovered_urls": list(dict.fromkeys(task.source_urls))}

    def normalize(active: Session, context: dict[str, Any]) -> dict[str, Any]:
        snapshot_ids: list[str] = []
        failures: list[dict[str, str]] = []
        for url in context["discovered_urls"]:
            started = perf_counter()
            try:
                document = retriever.retrieve(url)
                duration = round((perf_counter() - started) * 1000)
                content_hash = sha256(document.content)
                existing = active.scalar(
                    select(ResearchSourceSnapshot).where(
                        ResearchSourceSnapshot.task_id == task.id,
                        ResearchSourceSnapshot.canonical_url == document.url,
                        ResearchSourceSnapshot.content_hash == content_hash,
                    )
                )
                snapshot = existing or ResearchSourceSnapshot(
                    task_id=task.id,
                    canonical_url=document.url,
                    title=document.title,
                    publisher=document.publisher,
                    retrieved_at=document.retrieved_at,
                    content_hash=content_hash,
                    extracted_content=document.content,
                    media_type=document.media_type,
                    http_status=document.status_code,
                )
                if existing is None:
                    active.add(snapshot)
                    active.flush()
                snapshot_ids.append(str(snapshot.id))
                _retrieval_cost(
                    active,
                    skill_run_id=skill_run.id,
                    job_id=job.id,
                    url=document.url,
                    duration_ms=duration,
                    status="SUCCEEDED",
                    byte_size=document.byte_size,
                )
            except RetrievalError as exc:
                duration = round((perf_counter() - started) * 1000)
                failures.append({"url": url, "error": str(exc)})
                _retrieval_cost(
                    active,
                    skill_run_id=skill_run.id,
                    job_id=job.id,
                    url=url,
                    duration_ms=duration,
                    status="FAILED",
                    error_code=type(exc).__name__,
                )
        return {"snapshot_ids": snapshot_ids, "retrieval_failures": failures}

    def check_eligibility(_session: Session, context: dict[str, Any]) -> dict[str, Any]:
        if not context["snapshot_ids"]:
            raise RuntimeError("research task has no retrievable public evidence")
        return {
            "eligible": True,
            "eligibility_reason": "at least one permitted public source was retrieved",
        }

    def score(active: Session, context: dict[str, Any]) -> dict[str, Any]:
        snapshots = list(
            active.scalars(
                select(ResearchSourceSnapshot).where(
                    ResearchSourceSnapshot.id.in_([UUID(item) for item in context["snapshot_ids"]])
                )
            )
        )
        for snapshot in snapshots:
            credibility, relevance, reasons = _rank(task.question, snapshot)
            snapshot.credibility_score = credibility
            snapshot.relevance_score = relevance
            snapshot.ranking_reasons = reasons
        ranked = sorted(
            snapshots,
            key=lambda item: (
                item.relevance_score or Decimal(0),
                item.credibility_score or Decimal(0),
            ),
            reverse=True,
        )
        return {"ranked_snapshot_ids": [str(item.id) for item in ranked]}

    def plan(_session: Session, context: dict[str, Any]) -> dict[str, Any]:
        task.research_plan = {
            "question": task.question,
            "subquestions": [
                "What do the highest-credibility sources directly establish?",
                "Where do sources conflict or leave uncertainty?",
                "Which conclusions are inferences rather than sourced facts?",
            ],
            "source_strategy": "rank public sources by credibility and question relevance",
            "evidence_standard": "every non-inference claim maps to immutable source snapshots",
            "ranked_source_ids": context["ranked_snapshot_ids"],
            "constraints": [
                "no login-wall bypass",
                "no external writes",
                "unknowns remain unknown",
            ],
        }
        return {"research_plan_hash": sha256(canonical_json(task.research_plan))}

    def execute(active: Session, context: dict[str, Any]) -> dict[str, Any]:
        snapshots = [
            active.get(ResearchSourceSnapshot, UUID(item))
            for item in context["ranked_snapshot_ids"]
        ]
        report = _model_report(
            active,
            task=task,
            skill_run=skill_run,
            job=job,
            snapshots=[item for item in snapshots if item is not None],
            providers=providers,
        )
        task.report = report.model_dump(mode="json")
        for claim in report.claims:
            for source_id in claim.source_ids:
                snapshot = active.get(ResearchSourceSnapshot, source_id)
                assert snapshot is not None
                active.add(
                    ResearchCitation(
                        task_id=task.id,
                        source_snapshot_id=source_id,
                        claim_id=claim.claim_id,
                        relation="CONTEXT" if claim.inference else "SUPPORTS",
                        locator="extracted content",
                        excerpt_hash=snapshot.content_hash,
                    )
                )
        return {"report_hash": sha256(canonical_json(task.report))}

    def track(active: Session, context: dict[str, Any]) -> dict[str, Any]:
        snapshots = list(
            active.scalars(
                select(ResearchSourceSnapshot)
                .where(ResearchSourceSnapshot.task_id == task.id)
                .order_by(
                    ResearchSourceSnapshot.relevance_score.desc(),
                    ResearchSourceSnapshot.credibility_score.desc(),
                )
            )
        )
        artifact_payload = {
            "format": "earnpilot.research-report.v1",
            "question": task.question,
            "plan": task.research_plan,
            "report": task.report,
            "sources": [
                {
                    "id": str(item.id),
                    "url": item.canonical_url,
                    "title": item.title,
                    "retrieved_at": item.retrieved_at.isoformat(),
                    "content_hash": item.content_hash,
                    "credibility_score": str(item.credibility_score),
                    "relevance_score": str(item.relevance_score),
                    "ranking_reasons": item.ranking_reasons,
                }
                for item in snapshots
            ],
            "retrieval_failures": context["retrieval_failures"],
            "limitations": (task.report or {}).get("limitations", []),
            "external_writes": False,
        }
        content = json.dumps(artifact_payload, indent=2, sort_keys=True).encode()
        digest = sha256(content)
        key = f"research/{task.id}/{digest}.json"
        storage.put(key, content)
        artifact = Artifact(
            execution_run_id=execution.id,
            storage_provider=storage_provider,
            storage_key=key,
            sha256=digest,
            byte_size=len(content),
            media_type="application/json",
        )
        active.add(artifact)
        active.flush()
        task.artifact_id = artifact.id
        task.status = "SUCCEEDED"
        execution.status = "SUCCEEDED"
        execution.finished_at = datetime.now(UTC)
        execution.result_summary = {
            "skill_run_id": str(skill_run.id),
            "artifact_sha256": digest,
            "source_count": len(snapshots),
            "external_writes": False,
        }
        return {
            "execution_run_id": str(execution.id),
            "artifact_id": str(artifact.id),
            "artifact_sha256": digest,
        }

    handlers = {
        LifecycleStage.DISCOVER: discover,
        LifecycleStage.NORMALIZE: normalize,
        LifecycleStage.CHECK_ELIGIBILITY: check_eligibility,
        LifecycleStage.SCORE: score,
        LifecycleStage.PLAN: plan,
        LifecycleStage.EXECUTE: execute,
        LifecycleStage.TRACK: track,
    }
    return run_lifecycle(
        session,
        skill_run=skill_run,
        handlers=handlers,
        initial_context={"task_id": str(task.id)},
    )


def execute_research_job(
    session: Session,
    storage: ArtifactStorage,
    *,
    job: Job,
    worker_id: str,
    retriever: ResearchRetriever,
    providers: Iterable[ScoringProvider],
    storage_provider: str,
) -> dict[str, Any]:
    if job.job_type != JOB_TYPE or job.payload.get("read_only") is not True:
        raise ValueError("job is not a read-only research job")
    task = session.get(ResearchTask, UUID(str(job.payload.get("task_id"))))
    if task is None:
        raise ValueError("research task does not exist")
    try:
        result = run_research(
            session,
            storage,
            task=task,
            job=job,
            retriever=retriever,
            providers=providers,
            storage_provider=storage_provider,
        )
        complete_job(session, job_id=job.id, worker_id=worker_id)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        task = session.get(ResearchTask, UUID(str(job.payload.get("task_id"))))
        skill_run = session.get(SkillRun, UUID(str(job.payload.get("skill_run_id"))))
        if task is not None:
            task.status = "FAILED"
        if skill_run is not None:
            skill_run.status = "FAILED"
            skill_run.result = {"error_code": type(exc).__name__}
        fail_job(
            session,
            job_id=job.id,
            worker_id=worker_id,
            error=f"research failure: {type(exc).__name__}",
        )
        session.commit()
        raise
