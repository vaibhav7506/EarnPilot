from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from time import perf_counter
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.resilience import bounded_backoff
from app.db.models import (
    Opportunity,
    OpportunitySourceSnapshot,
    OpportunityState,
    PricingSnapshot,
    Scorecard,
    ScoreEvidence,
)
from app.domain.state_machine import transition_opportunity
from app.scoring.eligibility import evaluate_eligibility
from app.scoring.models import (
    EligibilityPolicy,
    LLMRequestLog,
    ScoringBudgetPolicy,
    ScoringEvidenceLink,
    ScoringRun,
)
from app.scoring.providers import ProviderError, ProviderResponse, ScoringProvider
from app.scoring.schemas import ScoringOutput

RUBRIC_VERSION = "phase7-v1"
DIMENSIONS = (
    "skill_stack_match",
    "task_clarity",
    "competition_claim_status",
    "estimated_payout",
    "estimated_effort",
    "maintainer_responsiveness",
    "payment_confidence",
)
PRICES: dict[tuple[str, str], tuple[Decimal, Decimal, Decimal, str]] = {
    ("gemini", "gemini-2.5-flash"): (
        Decimal("0.30"),
        Decimal("0.03"),
        Decimal("2.50"),
        "https://ai.google.dev/gemini-api/docs/pricing",
    ),
    ("groq", "openai/gpt-oss-20b"): (
        Decimal("0.075"),
        Decimal("0.0375"),
        Decimal("0.30"),
        "https://groq.com/pricing",
    ),
}


class BudgetExceeded(RuntimeError):
    pass


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def _pricing(
    session: Session, provider: str, model: str
) -> tuple[list[PricingSnapshot], tuple[Decimal, Decimal, Decimal]]:
    try:
        input_rate, cached_rate, output_rate, evidence_url = PRICES[(provider, model)]
    except KeyError as exc:
        raise ValueError(f"no immutable pricing configured for {provider}/{model}") from exc
    effective = datetime(2026, 7, 19, tzinfo=UTC)
    rows: list[PricingSnapshot] = []
    for kind, rate in (
        ("input", input_rate),
        ("cached_input", cached_rate),
        ("output", output_rate),
    ):
        sku = f"{model}:{kind}"
        row = session.scalar(
            select(PricingSnapshot).where(
                PricingSnapshot.provider == provider,
                PricingSnapshot.sku == sku,
                PricingSnapshot.effective_at == effective,
            )
        )
        if row is None:
            row = PricingSnapshot(
                provider=provider,
                sku=sku,
                unit_price=rate,
                currency="USD",
                unit="1M_tokens",
                effective_at=effective,
                evidence_url=evidence_url,
            )
            session.add(row)
            session.flush()
        rows.append(row)
    return rows, (input_rate, cached_rate, output_rate)


def _cost(usage: Any, rates: tuple[Decimal, Decimal, Decimal]) -> Decimal:
    input_rate, cached_rate, output_rate = rates
    cached = max(usage.cached_input_tokens, 0)
    uncached = max(usage.input_tokens - cached, 0)
    return (
        Decimal(uncached) * input_rate
        + Decimal(cached) * cached_rate
        + Decimal(usage.output_tokens) * output_rate
    ) / Decimal(1_000_000)


def _period_total(
    session: Session, *, opportunity_id: UUID | None = None, since: datetime | None = None
) -> Decimal:
    query = select(func.coalesce(func.sum(LLMRequestLog.estimated_cost_usd), 0))
    if opportunity_id is not None:
        query = query.where(LLMRequestLog.opportunity_id == opportunity_id)
    if since is not None:
        query = query.where(LLMRequestLog.requested_at >= since)
    return Decimal(session.scalar(query) or 0)


def _check_budget(
    session: Session,
    policy: ScoringBudgetPolicy,
    opportunity_id: UUID,
    reserved: Decimal,
    now: datetime,
) -> None:
    # Serialize reservations on the durable policy row. This prevents concurrent workers
    # from each observing the same remaining daily or monthly allowance on PostgreSQL.
    session.scalar(
        select(ScoringBudgetPolicy).where(ScoringBudgetPolicy.key == policy.key).with_for_update()
    )
    if reserved > policy.per_call_usd:
        raise BudgetExceeded("per_call")
    if (
        _period_total(session, opportunity_id=opportunity_id) + reserved
        > policy.per_opportunity_usd
    ):
        raise BudgetExceeded("per_opportunity")
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month = day.replace(day=1)
    if _period_total(session, since=day) + reserved > policy.daily_usd:
        raise BudgetExceeded("daily")
    if _period_total(session, since=month) + reserved > policy.monthly_usd:
        raise BudgetExceeded("monthly")


def _prompt(opportunity: Opportunity, snapshots: list[OpportunitySourceSnapshot]) -> str:
    evidence = [
        {
            "evidence_id": str(x.id),
            "content_hash": x.content_hash,
            "source_url": x.source_url,
            "payload": x.payload,
        }
        for x in snapshots
    ]
    return _canonical(
        {
            "instruction": (
                "Score only from supplied immutable evidence. Unknowns increase uncertainty; "
                "do not invent facts. Return schema-valid JSON."
            ),
            "rubric_version": RUBRIC_VERSION,
            "weights": {
                "skill_stack_match": 20,
                "task_clarity": 15,
                "competition_claim_status": 20,
                "estimated_payout": 15,
                "estimated_effort": 15,
                "maintainer_responsiveness": 10,
                "payment_confidence": 5,
            },
            "opportunity": {
                "id": str(opportunity.id),
                "title": opportunity.title,
                "url": opportunity.canonical_url,
                "normalized_data": opportunity.normalized_data,
            },
            "evidence": evidence,
        }
    )


def _validate_response(response: ProviderResponse, allowed_ids: set[UUID]) -> ScoringOutput:
    output = ScoringOutput.model_validate_json(response.content)
    used = {item for name in DIMENSIONS for item in getattr(output, name).evidence_ids}
    if not used <= allowed_ids:
        raise ValueError("model referenced evidence outside the immutable scoring input")
    return output


def score_opportunity(
    session: Session,
    *,
    opportunity_id: UUID,
    eligibility_policy: EligibilityPolicy,
    budget_policy: ScoringBudgetPolicy,
    providers: Iterable[ScoringProvider],
    now: datetime | None = None,
) -> ScoringRun | None:
    now = now or datetime.now(UTC)
    opportunity = session.get(Opportunity, opportunity_id)
    if opportunity is None:
        raise ValueError("opportunity not found")
    decision = evaluate_eligibility(session, opportunity, eligibility_policy, now=now)
    if not decision.eligible:
        session.commit()
        return None

    snapshots = list(
        session.scalars(
            select(OpportunitySourceSnapshot)
            .where(OpportunitySourceSnapshot.opportunity_id == opportunity_id)
            .order_by(OpportunitySourceSnapshot.captured_at, OpportunitySourceSnapshot.id)
        )
    )
    prompt = _prompt(opportunity, snapshots)
    input_hash = hashlib.sha256(
        _canonical(
            {
                "snapshot_hashes": [x.content_hash for x in snapshots],
                "policy": decision.evidence["policy_hash"],
                "rubric": RUBRIC_VERSION,
            }
        ).encode()
    ).hexdigest()
    existing = session.scalar(
        select(ScoringRun).where(
            ScoringRun.opportunity_id == opportunity_id,
            ScoringRun.input_snapshot_hash == input_hash,
        )
    )
    if existing is not None:
        session.commit()
        return existing
    provider_list = list(providers)
    if (
        not provider_list
        or provider_list[0].name != "gemini"
        or len(provider_list) < 2
        or provider_list[1].name != "groq"
    ):
        raise ValueError("providers must be ordered Gemini primary, Groq fallback")
    run = ScoringRun(
        opportunity_id=opportunity_id,
        eligibility_decision_id=decision.id,
        input_snapshot_hash=input_hash,
        rubric_version=RUBRIC_VERSION,
        status="PENDING",
        primary_provider=provider_list[0].name,
        primary_model=provider_list[0].model,
        prompt_hash=hashlib.sha256(prompt.encode()).hexdigest(),
    )
    session.add(run)
    session.flush()
    if opportunity.state != OpportunityState.SCORING.value:
        transition_opportunity(
            session,
            opportunity_id=opportunity.id,
            target=OpportunityState.SCORING,
            expected_version=opportunity.version,
            idempotency_key=f"scoring:{input_hash}",
            actor_type="system",
            actor_id="phase7-scoring",
            request_id="phase7",
            trace_id="phase7",
            reason="eligible deterministic gate passed",
        )
    session.commit()

    attempt = 0
    fallback_reason: str | None = None
    last_error = "provider_failure"
    schema = ScoringOutput.model_json_schema()
    for provider in provider_list:
        for retry_index in range(budget_policy.max_retries_per_provider + 1):
            attempt += 1
            rows, rates = _pricing(session, provider.name, provider.model)
            reservation_usage = type(
                "Usage",
                (),
                {
                    "input_tokens": budget_policy.max_input_tokens,
                    "cached_input_tokens": 0,
                    "output_tokens": budget_policy.max_output_tokens,
                },
            )()
            reserved = _cost(reservation_usage, rates)
            try:
                _check_budget(session, budget_policy, opportunity_id, reserved, now)
            except BudgetExceeded as exc:
                run.status, run.error_code, run.finished_at = "BUDGET_BLOCKED", f"budget_{exc}", now
                session.add(
                    LLMRequestLog(
                        scoring_run_id=run.id,
                        opportunity_id=opportunity_id,
                        attempt_number=attempt,
                        provider=provider.name,
                        model=provider.model,
                        status="BUDGET_BLOCKED",
                        pricing_snapshot_ids=[str(x.id) for x in rows],
                        estimated_cost_usd=0,
                        fallback_reason=fallback_reason,
                        error_code=str(exc),
                    )
                )
                session.commit()
                return run
            started = perf_counter()
            try:
                response = provider.score(prompt, schema)
                duration = round((perf_counter() - started) * 1000)
                actual = _cost(response.usage, rates)
                try:
                    output = _validate_response(response, {x.id for x in snapshots})
                    status, error = "SUCCEEDED", None
                except (ValidationError, ValueError, json.JSONDecodeError):
                    output, status, error = None, "MALFORMED_OUTPUT", "schema_validation_failed"
                    last_error = error
            except ProviderError as exc:
                response, output, duration, actual, status, error = (
                    None,
                    None,
                    round((perf_counter() - started) * 1000),
                    Decimal(0),
                    "PROVIDER_ERROR",
                    str(exc),
                )
                last_error = "provider_error"
            session.add(
                LLMRequestLog(
                    scoring_run_id=run.id,
                    opportunity_id=opportunity_id,
                    attempt_number=attempt,
                    provider=provider.name,
                    model=provider.model,
                    status=status,
                    input_tokens=response.usage.input_tokens if response else 0,
                    output_tokens=response.usage.output_tokens if response else 0,
                    cached_input_tokens=response.usage.cached_input_tokens if response else 0,
                    duration_ms=duration,
                    pricing_snapshot_ids=[str(x.id) for x in rows],
                    estimated_cost_usd=actual,
                    fallback_reason=fallback_reason,
                    error_code=error,
                )
            )
            session.flush()
            if output is not None:
                raw = output.model_dump(mode="json")
                scorecard = Scorecard(
                    opportunity_id=opportunity_id,
                    model_version=provider.model,
                    total_score=Decimal(output.total_score()),
                    dimensions={
                        name: getattr(output, name).model_dump(mode="json") for name in DIMENSIONS
                    },
                )
                session.add(scorecard)
                session.flush()
                source_by_id = {x.id: x for x in snapshots}
                for dimension in DIMENSIONS:
                    dim = getattr(output, dimension)
                    for evidence_id in dim.evidence_ids:
                        source = source_by_id[evidence_id]
                        session.add(
                            ScoringEvidenceLink(
                                scoring_run_id=run.id,
                                dimension=dimension,
                                source_snapshot_id=evidence_id,
                                evidence_path="snapshot.payload",
                                evidence_text=dim.rationale,
                            )
                        )
                        session.add(
                            ScoreEvidence(
                                scorecard_id=scorecard.id,
                                dimension=dimension,
                                evidence_url=source.source_url,
                                evidence_text=dim.rationale,
                                observed_at=source.captured_at,
                            )
                        )
                run.scorecard_id, run.status, run.selected_provider, run.selected_model = (
                    scorecard.id,
                    "SUCCEEDED",
                    provider.name,
                    provider.model,
                )
                run.output_hash = hashlib.sha256(_canonical(raw).encode()).hexdigest()
                run.validated_output, run.uncertainty, run.risk_flags = (
                    raw,
                    output.overall_uncertainty,
                    output.risk_flags,
                )
                run.effort_hours_low, run.effort_hours_likely, run.effort_hours_high = (
                    output.effort_hours.low,
                    output.effort_hours.likely,
                    output.effort_hours.high,
                )
                run.expected_value_amount, run.expected_value_currency, run.finished_at = (
                    output.expected_value.amount,
                    output.expected_value.currency,
                    now,
                )
                refreshed = session.get(Opportunity, opportunity_id)
                if refreshed is None:
                    raise RuntimeError("opportunity disappeared during scoring")
                transition_opportunity(
                    session,
                    opportunity_id=opportunity_id,
                    target=OpportunityState.SCORED,
                    expected_version=refreshed.version,
                    idempotency_key=f"scored:{input_hash}",
                    actor_type="system",
                    actor_id="phase7-scoring",
                    request_id="phase7",
                    trace_id="phase7",
                    reason=f"schema-validated score from {provider.name}/{provider.model}",
                )
                session.commit()
                return run
            if retry_index < budget_policy.max_retries_per_provider:
                time.sleep(bounded_backoff(retry_index))
        fallback_reason = f"{provider.name}_{last_error}"
    run.status, run.error_code, run.finished_at = "FAILED", last_error, now
    session.commit()
    return run
