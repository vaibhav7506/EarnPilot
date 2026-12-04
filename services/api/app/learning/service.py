from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    CostLog,
    FinancialRecord,
    HumanTimeLog,
    Opportunity,
    Outcome,
    Scorecard,
    SystemSetting,
)
from app.finance.service import OutcomeType, PaymentStatus, month_bounds
from app.scoring.models import LLMRequestLog, ScoringRun

DIMENSION_WEIGHTS = {
    "skill_stack_match": 20,
    "task_clarity": 15,
    "competition_claim_status": 20,
    "estimated_payout": 15,
    "estimated_effort": 15,
    "maintainer_responsiveness": 10,
    "payment_confidence": 5,
}
DECISIONS = {
    "CONTINUE",
    "CONTINUE WITH NARROWER SCOPE",
    "ADJUST SCORING",
    "CHANGE PRIMARY SOURCE",
    "FOCUS ON A DIFFERENT TECHNOLOGY",
    "PAUSE AND COLLECT MORE DATA",
    "PIVOT TO OPEN-SOURCE REPUTATION COPILOT",
    "STOP",
}
DEFAULT_RULES: dict[str, int | float | None] = {
    "minimum_sample_for_decision": 5,
    "minimum_sample_for_proposal": 10,
    "minimum_sample_for_stop": 20,
    "minimum_realistic_supply": 3,
    "maximum_claim_rate": 0.6,
    "minimum_acceptance_rate": 0.1,
    "minimum_effective_hourly_rate_inr": 500,
    "maximum_model_cost_share": 0.15,
    "maximum_effort_mape": 0.5,
    "usd_to_inr_planning_rate": None,
}


@dataclass(frozen=True)
class LearningObservation:
    opportunity_id: UUID
    platform: str
    organization: str
    repository: str
    technologies: tuple[str, ...]
    task_type: str
    score: float
    score_band: str
    competition_level: str
    dimension_scores: dict[str, float]
    predicted_hours: float | None
    actual_hours: float | None
    predicted_payout: float | None
    actual_payout_matching_currency: float | None
    payout_currency: str | None
    outcome_known: bool
    accepted: bool
    paid: bool
    payout_inr: float | None


def _number(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _strings(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        return tuple(item.strip() for item in value.split(",") if item.strip())
    if isinstance(value, list):
        return tuple(str(item).strip() for item in value if str(item).strip())
    return ()


def _score_band(score: float) -> str:
    if score >= 80:
        return "80-100"
    if score >= 60:
        return "60-79"
    if score >= 40:
        return "40-59"
    return "0-39"


def _competition(data: dict[str, Any], dimensions: dict[str, float]) -> str:
    explicit = str(data.get("competition_level") or "").lower()
    if explicit in {"low", "medium", "high", "unknown"}:
        return explicit
    favorable = dimensions.get("competition_claim_status")
    if favorable is None:
        return "unknown"
    return "low" if favorable >= 15 else "medium" if favorable >= 8 else "high"


def load_observations(session: Session, end: datetime) -> list[LearningObservation]:
    opportunities = session.scalars(
        select(Opportunity).where(Opportunity.created_at < end).order_by(Opportunity.id)
    ).all()
    observations: list[LearningObservation] = []
    accepted_types = {
        OutcomeType.ACCEPTANCE.value,
        OutcomeType.MERGE.value,
        OutcomeType.PAYMENT.value,
    }
    terminal_types = accepted_types | {
        OutcomeType.REJECTION.value,
        OutcomeType.UNPAID_CLOSURE.value,
        OutcomeType.ABANDONMENT.value,
    }
    for opportunity in opportunities:
        run = session.scalar(
            select(ScoringRun)
            .where(
                ScoringRun.opportunity_id == opportunity.id,
                ScoringRun.status == "SUCCEEDED",
                ScoringRun.finished_at < end,
            )
            .order_by(ScoringRun.finished_at.desc(), ScoringRun.id.desc())
            .limit(1)
        )
        if run is None or run.scorecard_id is None:
            continue
        scorecard = session.get(Scorecard, run.scorecard_id)
        if scorecard is None:
            continue
        outcome_types = set(
            session.scalars(
                select(Outcome.outcome_type).where(
                    Outcome.opportunity_id == opportunity.id, Outcome.occurred_at < end
                )
            ).all()
        )
        actual_minutes = int(
            session.scalar(
                select(func.coalesce(func.sum(HumanTimeLog.minutes), 0)).where(
                    HumanTimeLog.opportunity_id == opportunity.id,
                    HumanTimeLog.occurred_at < end,
                )
            )
            or 0
        )
        financials = session.scalars(
            select(FinancialRecord).where(
                FinancialRecord.opportunity_id == opportunity.id,
                func.coalesce(FinancialRecord.credit_date, FinancialRecord.invoice_date) < end,
            )
        ).all()
        paid_records = [
            item
            for item in financials
            if item.payment_status in {PaymentStatus.PAID.value, PaymentStatus.PARTIALLY_PAID.value}
        ]
        payout_values = [
            item.inr_credited for item in paid_records if item.inr_credited is not None
        ]
        predicted_currency = run.expected_value_currency
        matching_payouts = [
            float(item.gross_amount)
            for item in financials
            if predicted_currency is not None and item.original_currency == predicted_currency
        ]
        data = opportunity.normalized_data or {}
        raw_dimensions = scorecard.dimensions or {}
        dimensions = {
            name: float(item.get("score", 0))
            for name, item in raw_dimensions.items()
            if name in DIMENSION_WEIGHTS and isinstance(item, dict)
        }
        technologies = (
            _strings(data.get("technology_stack"))
            or _strings(data.get("technologies"))
            or _strings(data.get("required_skills"))
            or ("unknown",)
        )
        score = float(scorecard.total_score)
        observations.append(
            LearningObservation(
                opportunity_id=opportunity.id,
                platform=str(data.get("provider") or data.get("platform") or "unknown"),
                organization=opportunity.organization or "unknown",
                repository=opportunity.repository or "unknown",
                technologies=technologies,
                task_type=str(data.get("task_type") or "unknown"),
                score=score,
                score_band=_score_band(score),
                competition_level=_competition(data, dimensions),
                dimension_scores=dimensions,
                predicted_hours=_number(run.effort_hours_likely),
                actual_hours=actual_minutes / 60 if actual_minutes else None,
                predicted_payout=_number(run.expected_value_amount),
                actual_payout_matching_currency=(
                    sum(matching_payouts) if matching_payouts else None
                ),
                payout_currency=predicted_currency,
                outcome_known=bool(outcome_types & terminal_types),
                accepted=bool(outcome_types & accepted_types),
                paid=bool(paid_records),
                payout_inr=float(sum(payout_values)) if payout_values else None,
            )
        )
    return observations


def _cohort_rows(observations: list[LearningObservation]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[LearningObservation]] = defaultdict(list)
    for item in observations:
        values = {
            "platform": (item.platform,),
            "organization": (item.organization,),
            "repository": (item.repository,),
            "technology": item.technologies,
            "task_type": (item.task_type,),
            "score_band": (item.score_band,),
            "competition_level": (item.competition_level,),
        }
        for dimension, members in values.items():
            for value in members:
                groups[(dimension, value)].append(item)
    result: list[dict[str, Any]] = []
    for (dimension, value), items in sorted(groups.items()):
        known_outcomes = [item for item in items if item.outcome_known]
        effort_errors = [
            abs(item.actual_hours - item.predicted_hours) / item.actual_hours
            for item in items
            if item.actual_hours and item.predicted_hours is not None
        ]
        payout_errors = [
            abs(item.actual_payout_matching_currency - item.predicted_payout)
            / item.actual_payout_matching_currency
            for item in items
            if item.actual_payout_matching_currency and item.predicted_payout is not None
        ]
        hourly_errors = [
            abs(
                (item.actual_payout_matching_currency / item.actual_hours)
                - (item.predicted_payout / item.predicted_hours)
            )
            / (item.actual_payout_matching_currency / item.actual_hours)
            for item in items
            if item.actual_payout_matching_currency
            and item.actual_hours
            and item.predicted_payout is not None
            and item.predicted_hours
        ]
        payouts = [item.payout_inr for item in items if item.payout_inr is not None]
        hours = sum(item.actual_hours or 0 for item in items)
        result.append(
            {
                "dimension": dimension,
                "value": value,
                "sample_size": len(items),
                "accepted": sum(item.accepted for item in items),
                "paid": sum(item.paid for item in items),
                "acceptance_rate": (
                    sum(item.accepted for item in known_outcomes) / len(known_outcomes)
                    if known_outcomes
                    else None
                ),
                "mean_absolute_percentage_effort_error": (
                    sum(effort_errors) / len(effort_errors) if effort_errors else None
                ),
                "mean_absolute_percentage_payout_error": (
                    sum(payout_errors) / len(payout_errors) if payout_errors else None
                ),
                "mean_absolute_percentage_hourly_rate_error": (
                    sum(hourly_errors) / len(hourly_errors) if hourly_errors else None
                ),
                "confirmed_payout_inr": sum(payouts) if payouts else None,
                "effective_hourly_rate_inr": sum(payouts) / hours if payouts and hours else None,
            }
        )
    return result


def _weight_proposal(
    observations: list[LearningObservation], minimum_sample: int
) -> dict[str, Any] | None:
    completed = [item for item in observations if item.outcome_known]
    accepted = [item for item in completed if item.accepted]
    rejected = [item for item in completed if not item.accepted]
    if len(completed) < minimum_sample or not accepted or not rejected:
        return None
    separation: dict[str, float] = {}
    for name, maximum in DIMENSION_WEIGHTS.items():
        accepted_values = [x.dimension_scores.get(name, 0) / maximum for x in accepted]
        rejected_values = [x.dimension_scores.get(name, 0) / maximum for x in rejected]
        separation[name] = sum(accepted_values) / len(accepted_values) - sum(rejected_values) / len(
            rejected_values
        )
    strongest = max(separation, key=separation.get)  # type: ignore[arg-type]
    weakest = min(separation, key=separation.get)  # type: ignore[arg-type]
    proposed = dict(DIMENSION_WEIGHTS)
    if strongest != weakest:
        proposed[strongest] += 1
        proposed[weakest] -= 1

    def simulated(weights: dict[str, int], item: LearningObservation) -> float:
        return sum(
            (item.dimension_scores.get(name, 0) / DIMENSION_WEIGHTS[name]) * weight
            for name, weight in weights.items()
        )

    baseline_ranked = sorted(completed, key=lambda item: item.score, reverse=True)
    proposed_ranked = sorted(completed, key=lambda item: simulated(proposed, item), reverse=True)
    top_count = max(1, math.ceil(len(completed) / 4))
    baseline_rate = sum(item.accepted for item in baseline_ranked[:top_count]) / top_count
    proposed_rate = sum(item.accepted for item in proposed_ranked[:top_count]) / top_count
    uncertainty = min(1.0, 2 / math.sqrt(len(completed)))
    proposal_body = {
        "sample_size": len(completed),
        "current_weights": DIMENSION_WEIGHTS,
        "proposed_weights": proposed,
        "bounded_adjustments": {
            name: proposed[name] - current
            for name, current in DIMENSION_WEIGHTS.items()
            if proposed[name] != current
        },
        "historical_simulation": {
            "method": "top-quartile acceptance on the same immutable historical scores",
            "baseline_top_quartile_acceptance": baseline_rate,
            "proposed_top_quartile_acceptance": proposed_rate,
            "not_a_holdout_test": True,
        },
        "uncertainty": uncertainty,
        "overfitting_risk": (
            "high" if len(completed) < 30 else "medium" if len(completed) < 100 else "low"
        ),
        "approval_required": True,
        "auto_apply": False,
        "rollback_path": (
            "Restore rubric phase7-v1 weights; historical scoring runs remain unchanged and "
            "continue to reference their immutable rubric/input/output hashes."
        ),
    }
    proposal_body["proposal_hash"] = hashlib.sha256(
        json.dumps(proposal_body, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return proposal_body


def _rules(session: Session) -> tuple[dict[str, int | float | None], int]:
    setting = session.get(SystemSetting, "phase15.monthly_decision_rules")
    if setting is None:
        return dict(DEFAULT_RULES), 0
    values = dict(DEFAULT_RULES)
    values.update({key: value for key, value in setting.value.items() if key in values})
    return values, setting.version


def monthly_learning_report(session: Session, month: str) -> dict[str, Any]:
    start, end = month_bounds(month)
    observations = load_observations(session, end)
    month_items = [
        item
        for item in observations
        if session.scalar(
            select(func.count())
            .select_from(Outcome)
            .where(
                Outcome.opportunity_id == item.opportunity_id,
                Outcome.occurred_at >= start,
                Outcome.occurred_at < end,
            )
        )
    ]
    rules, rules_version = _rules(session)
    realistic_supply = int(
        session.scalar(
            select(func.count())
            .select_from(Opportunity)
            .where(
                Opportunity.created_at >= start,
                Opportunity.created_at < end,
                Opportunity.state.in_(["ELIGIBLE", "SCORED", "SHORTLISTED", "SELECTED"]),
            )
        )
        or 0
    )
    assigned = sum(
        bool(
            item
            and (
                item.normalized_data.get("assigned")
                or item.normalized_data.get("already_claimed")
                or item.normalized_data.get("assignees")
            )
        )
        for item in session.scalars(
            select(Opportunity).where(Opportunity.created_at >= start, Opportunity.created_at < end)
        )
    )
    discovered = int(
        session.scalar(
            select(func.count())
            .select_from(Opportunity)
            .where(Opportunity.created_at >= start, Opportunity.created_at < end)
        )
        or 0
    )
    completed = [item for item in observations if item.outcome_known]
    accepted = sum(item.accepted for item in completed)
    paid = [item for item in completed if item.paid]
    effort_errors = [
        abs(item.actual_hours - item.predicted_hours) / item.actual_hours
        for item in completed
        if item.actual_hours and item.predicted_hours is not None
    ]
    paid_payout = sum(item.payout_inr or 0 for item in paid)
    paid_hours = sum(item.actual_hours or 0 for item in paid)
    llm_usd = float(
        session.scalar(
            select(func.coalesce(func.sum(LLMRequestLog.estimated_cost_usd), 0)).where(
                LLMRequestLog.requested_at >= start, LLMRequestLog.requested_at < end
            )
        )
        or 0
    )
    recorded_inr_costs = float(
        session.scalar(
            select(func.coalesce(func.sum(CostLog.amount), 0)).where(
                CostLog.incurred_at >= start,
                CostLog.incurred_at < end,
                CostLog.currency == "INR",
            )
        )
        or 0
    )
    planning_rate = _number(rules["usd_to_inr_planning_rate"])
    model_cost_inr = llm_usd * planning_rate if planning_rate is not None else None
    model_cost_share = (
        model_cost_inr / (model_cost_inr + recorded_inr_costs)
        if model_cost_inr is not None and model_cost_inr + recorded_inr_costs > 0
        else None
    )
    metrics: dict[str, Any] = {
        "historical_sample_size": len(observations),
        "completed_sample_size": len(completed),
        "monthly_outcome_sample_size": len(month_items),
        "realistic_opportunity_supply": realistic_supply,
        "claim_rate": assigned / discovered if discovered else None,
        "acceptance_rate": accepted / len(completed) if completed else None,
        "paid_count": len(paid),
        "confirmed_payout_inr": paid_payout if paid else None,
        "effective_hourly_rate_inr": paid_payout / paid_hours if paid_hours else None,
        "mean_absolute_percentage_effort_error": (
            sum(effort_errors) / len(effort_errors) if effort_errors else None
        ),
        "model_cost_usd": llm_usd,
        "model_cost_share": model_cost_share,
        "model_cost_share_basis": (
            "configured planning FX rate; not an accounting exchange rate"
            if planning_rate is not None
            else "unknown until a planning USD/INR rate is configured"
        ),
    }
    recommendation = "CONTINUE"
    reasons: list[str] = []
    if len(completed) < int(rules["minimum_sample_for_decision"] or 0):
        recommendation = "PAUSE AND COLLECT MORE DATA"
        reasons.append("Completed outcome sample is below the configured decision minimum.")
    elif (
        len(completed) >= int(rules["minimum_sample_for_stop"] or 0) and accepted == 0 and not paid
    ):
        recommendation = "STOP"
        reasons.append("The configured stop sample was reached without acceptance or payment.")
    elif realistic_supply < int(rules["minimum_realistic_supply"] or 0):
        recommendation = "CHANGE PRIMARY SOURCE"
        reasons.append("Realistically attemptable monthly supply is below the configured minimum.")
    elif metrics["claim_rate"] is not None and metrics["claim_rate"] > float(
        rules["maximum_claim_rate"] or 1
    ):
        recommendation = "CONTINUE WITH NARROWER SCOPE"
        reasons.append("Observed claim rate exceeds the configured maximum.")
    elif metrics["acceptance_rate"] is not None and metrics["acceptance_rate"] < float(
        rules["minimum_acceptance_rate"] or 0
    ):
        recommendation = "ADJUST SCORING"
        reasons.append("Acceptance rate is below the configured minimum.")
    elif metrics["effective_hourly_rate_inr"] is not None and metrics[
        "effective_hourly_rate_inr"
    ] < float(rules["minimum_effective_hourly_rate_inr"] or 0):
        recommendation = "FOCUS ON A DIFFERENT TECHNOLOGY"
        reasons.append("Confirmed effective hourly rate is below the configured minimum.")
    elif metrics["model_cost_share"] is not None and metrics["model_cost_share"] > float(
        rules["maximum_model_cost_share"] or 1
    ):
        recommendation = "CONTINUE WITH NARROWER SCOPE"
        reasons.append("Model-cost share exceeds the configured maximum.")
    elif metrics["mean_absolute_percentage_effort_error"] is not None and metrics[
        "mean_absolute_percentage_effort_error"
    ] > float(rules["maximum_effort_mape"] or 1):
        recommendation = "ADJUST SCORING"
        reasons.append("Effort prediction error exceeds the configured maximum.")
    else:
        reasons.append("No configured stop, pivot, or narrowing threshold was crossed.")
    assert recommendation in DECISIONS
    report = {
        "month": month,
        "generated_at": datetime.now(UTC).isoformat(),
        "period_end": end.isoformat(),
        "recommendation": recommendation,
        "reasons": reasons,
        "metrics": metrics,
        "cohorts": _cohort_rows(observations),
        "weight_proposal": _weight_proposal(
            observations, int(rules["minimum_sample_for_proposal"] or 0)
        ),
        "rules": rules,
        "rules_version": rules_version,
        "historical_scores_mutated": False,
        "automatic_weight_application": False,
    }
    report["input_hash"] = hashlib.sha256(
        json.dumps(
            {
                "observations": [asdict(item) for item in observations],
                "rules": rules,
                "rules_version": rules_version,
            },
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        ).encode()
    ).hexdigest()
    return report
