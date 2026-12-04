from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ExternalAction, Job, JobStatus
from app.domain.jobs import complete_job, fail_job
from app.finance.service import OutcomeType, canonical_sha256, record_outcome
from app.sources.github import GitHubIssuesClient, GitHubRateLimitError, GitHubSourceError

QUEUE_NAME = "outcome-polling"
JOB_TYPE = "github.poll_pull_request"


@dataclass(frozen=True)
class OutcomePollResult:
    action_id: str
    outcome_type: str | None
    observation_id: str | None


def _utc_now() -> datetime:
    return datetime.now(UTC)


def schedule_outcome_polls(
    session: Session,
    *,
    scheduled_for: datetime | None = None,
    interval_minutes: int = 60,
) -> list[Job]:
    """Idempotently enqueue official-API GET checks for submitted GitHub PRs."""
    available_at = scheduled_for or _utc_now()
    bucket = int(available_at.timestamp()) // (interval_minutes * 60)
    actions = session.scalars(
        select(ExternalAction).where(
            ExternalAction.action_type == "GITHUB_PULL_REQUEST",
            ExternalAction.status == "EXECUTED",
            ExternalAction.opportunity_id.is_not(None),
        )
    ).all()
    jobs: list[Job] = []
    for action in actions:
        metadata = action.response_metadata or {}
        repository = metadata.get("repository")
        pull_number = metadata.get("pull_number")
        if not isinstance(repository, str) or not isinstance(pull_number, int):
            continue
        key = f"github-outcome:{action.id}:{bucket}"
        existing = session.scalar(
            select(Job).where(Job.queue_name == QUEUE_NAME, Job.idempotency_key == key)
        )
        if existing is not None:
            jobs.append(existing)
            continue
        job = Job(
            queue_name=QUEUE_NAME,
            job_type=JOB_TYPE,
            payload={
                "external_action_id": str(action.id),
                "repository": repository,
                "pull_number": pull_number,
                "read_only": True,
            },
            status=JobStatus.PENDING.value,
            idempotency_key=key,
            max_attempts=5,
            available_at=available_at,
        )
        session.add(job)
        session.flush()
        jobs.append(job)
    return jobs


def _poll_outcome(payload: dict[str, Any]) -> OutcomeType | None:
    if payload.get("merged") is True or payload.get("merged_at"):
        return OutcomeType.MERGE
    if payload.get("state") == "closed":
        return OutcomeType.REJECTION
    return None


def execute_outcome_poll_job(
    session: Session,
    client: GitHubIssuesClient,
    *,
    job: Job,
    worker_id: str,
) -> OutcomePollResult:
    if job.job_type != JOB_TYPE or job.payload.get("read_only") is not True:
        raise ValueError("job is not a read-only GitHub outcome poll")
    action = session.get(ExternalAction, UUID(str(job.payload.get("external_action_id"))))
    if action is None or action.opportunity_id is None:
        raise ValueError("poll job references no actionable external action")
    repository = str(job.payload["repository"])
    pull_number = int(job.payload["pull_number"])
    try:
        page = client.get_pull_request(repository, pull_number)
        outcome_type = _poll_outcome(page.payload)
        observation_id: str | None = None
        if outcome_type is not None:
            facts = {
                "repository": repository,
                "pull_number": pull_number,
                "state": page.payload.get("state"),
                "merged": page.payload.get("merged"),
                "draft": page.payload.get("draft"),
            }
            occurred = (
                page.payload.get("merged_at")
                or page.payload.get("closed_at")
                or page.payload.get("updated_at")
            )
            occurred_at = (
                datetime.fromisoformat(str(occurred).replace("Z", "+00:00"))
                if occurred
                else _utc_now()
            )
            observation, _replayed = record_outcome(
                session,
                opportunity_id=action.opportunity_id,
                outcome_type=outcome_type,
                occurred_at=occurred_at,
                source="POLL",
                provider="github",
                provider_event_id=None,
                idempotency_key=(
                    f"github-poll:{action.id}:{outcome_type.value}:"
                    f"{page.payload.get('updated_at', 'unknown')}"
                ),
                external_reference=page.payload.get("html_url"),
                evidence_sha256=canonical_sha256(facts),
                facts=facts,
                actor_type="PROVIDER",
                actor_id="github-poll",
            )
            observation_id = str(observation.id)
    except GitHubRateLimitError as exc:
        fail_job(
            session,
            job_id=job.id,
            worker_id=worker_id,
            error=str(exc),
            retry_delay_seconds=max(1, int(exc.retry_after_seconds)),
        )
        raise
    except GitHubSourceError as exc:
        fail_job(
            session,
            job_id=job.id,
            worker_id=worker_id,
            error=str(exc),
            retry_delay_seconds=min(3600, 30 * (2 ** max(0, job.attempts - 1))),
        )
        raise
    complete_job(session, job_id=job.id, worker_id=worker_id)
    schedule_outcome_polls(session, scheduled_for=_utc_now() + timedelta(hours=1))
    return OutcomePollResult(
        str(action.id), outcome_type.value if outcome_type else None, observation_id
    )
