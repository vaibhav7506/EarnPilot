from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    EligibilityDecision,
    Opportunity,
    OpportunitySourceSnapshot,
    OpportunityState,
)
from app.domain.state_machine import transition_opportunity
from app.scoring.models import EligibilityEvidence, EligibilityPolicy


@dataclass(frozen=True)
class Fact:
    code: str
    status: str
    path: str
    value: Any
    explanation: str


def _dt(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    except ValueError:
        return None


def _decimal(value: Any) -> Decimal | None:
    try:
        return Decimal(str(value)) if value is not None else None
    except (InvalidOperation, ValueError):
        return None


def _fact(code: str, path: str, value: Any, reject: bool | None, explanation: str) -> Fact:
    return Fact(
        code,
        "PROVEN_REJECT" if reject is True else "PASS" if reject is False else "UNKNOWN",
        path,
        value,
        explanation,
    )


def evaluate_facts(data: dict[str, Any], policy: EligibilityPolicy, *, now: datetime) -> list[Fact]:
    facts: list[Fact] = []
    state = data.get("provider_state")
    facts.append(
        _fact(
            "CLOSED",
            "normalized.provider_state",
            state,
            state == "closed" if state is not None else None,
            "Provider explicitly reports the opportunity closed.",
        )
    )
    deadline = _dt(data.get("deadline"))
    facts.append(
        _fact(
            "EXPIRED",
            "normalized.deadline",
            data.get("deadline"),
            deadline < now if deadline else None,
            "The explicit deadline has passed.",
        )
    )
    assignees = data.get("assignees")
    facts.append(
        _fact(
            "ALREADY_ASSIGNED",
            "normalized.assignees",
            assignees,
            bool(assignees) if isinstance(assignees, list) else None,
            "One or more assignees are explicitly present.",
        )
    )
    claimed = data.get("claimed")
    facts.append(
        _fact(
            "ALREADY_CLAIMED",
            "normalized.claimed",
            claimed,
            claimed is True if isinstance(claimed, bool) else None,
            "The source explicitly marks the opportunity claimed.",
        )
    )
    accepted = data.get("accepted_competing_submission")
    facts.append(
        _fact(
            "ACCEPTED_COMPETING_SUBMISSION",
            "normalized.accepted_competing_submission",
            accepted,
            accepted is True if isinstance(accepted, bool) else None,
            "An accepted competing submission is explicitly recorded.",
        )
    )

    raw_payout = data.get("payout")
    payout: dict[str, Any] = raw_payout if isinstance(raw_payout, dict) else {}
    available = payout.get("available")
    facts.append(
        _fact(
            "PAYOUT_UNAVAILABLE",
            "normalized.payout.available",
            available,
            available is False if isinstance(available, bool) else None,
            "Payout is explicitly unavailable.",
        )
    )
    amount = _decimal(payout.get("amount"))
    currency = payout.get("currency")
    verified = payout.get("verified")
    comparable_currency = (
        currency.casefold() == policy.payout_currency.casefold()
        if isinstance(currency, str) and currency.strip()
        else None
    )
    below = (
        amount < policy.minimum_verified_payout
        if amount is not None and comparable_currency is True
        else None
    )
    reject_payout = (
        True if below is True and isinstance(verified, bool) else False if below is False else None
    )
    facts.append(
        _fact(
            "PAYOUT_BELOW_THRESHOLD" if verified is True else "PAYOUT_UNVERIFIED_BELOW_THRESHOLD",
            "normalized.payout",
            payout or None,
            reject_payout,
            "Known same-currency payout is below the configured threshold.",
        )
    )

    platform = data.get("platform") or data.get("provider")
    allowed_platforms = {str(x).casefold() for x in policy.available_platforms}
    platform_reject = (
        platform.casefold() not in allowed_platforms
        if isinstance(platform, str) and allowed_platforms
        else None
    )
    facts.append(
        _fact(
            "PLATFORM_UNAVAILABLE",
            "normalized.platform",
            platform,
            platform_reject,
            "Platform is not available to the administrator.",
        )
    )
    method = payout.get("method")
    allowed_methods = {str(x).casefold() for x in policy.available_payout_methods}
    method_reject = (
        method.casefold() not in allowed_methods
        if isinstance(method, str) and allowed_methods
        else None
    )
    facts.append(
        _fact(
            "PAYOUT_METHOD_UNAVAILABLE",
            "normalized.payout.method",
            method,
            method_reject,
            "Payout method is not available to the administrator.",
        )
    )

    stack = data.get("required_stack")
    excluded = {str(x).casefold() for x in policy.excluded_stacks}
    stack_reject = (
        bool({str(x).casefold() for x in stack} & excluded) if isinstance(stack, list) else None
    )
    facts.append(
        _fact(
            "REQUIRED_STACK_EXCLUDED",
            "normalized.required_stack",
            stack,
            stack_reject,
            "Required stack intersects the configured exclusion list.",
        )
    )
    active = _dt(data.get("maintainer_last_active_at"))
    inactive = (now - active).days > policy.maximum_maintainer_inactivity_days if active else None
    facts.append(
        _fact(
            "MAINTAINER_INACTIVE",
            "normalized.maintainer_last_active_at",
            data.get("maintainer_last_active_at"),
            inactive,
            "Maintainer inactivity exceeds the configured limit.",
        )
    )
    requirements = data.get("contribution_requirements")
    capabilities = {str(x).casefold() for x in policy.contribution_capabilities}
    unmet = (
        sorted({str(x).casefold() for x in requirements} - capabilities)
        if isinstance(requirements, list)
        else None
    )
    facts.append(
        _fact(
            "CONTRIBUTION_REQUIREMENTS_UNMET",
            "normalized.contribution_requirements",
            requirements,
            bool(unmet) if unmet is not None else None,
            "Explicit contribution requirements exceed configured capabilities.",
        )
    )
    return facts


def evaluate_eligibility(
    session: Session,
    opportunity: Opportunity,
    policy: EligibilityPolicy,
    *,
    now: datetime | None = None,
) -> EligibilityDecision:
    now = now or datetime.now(UTC)
    snapshot = session.scalar(
        select(OpportunitySourceSnapshot)
        .where(OpportunitySourceSnapshot.opportunity_id == opportunity.id)
        .order_by(OpportunitySourceSnapshot.captured_at.desc(), OpportunitySourceSnapshot.id.desc())
        .limit(1)
    )
    if snapshot is None:
        raise ValueError("eligibility requires an immutable source snapshot")
    facts = evaluate_facts(opportunity.normalized_data, policy, now=now)
    rejected = [fact for fact in facts if fact.status == "PROVEN_REJECT"]
    policy_payload = {
        "key": policy.key,
        "version": policy.version,
        "minimum_verified_payout": str(policy.minimum_verified_payout),
        "payout_currency": policy.payout_currency,
        "available_platforms": policy.available_platforms,
        "available_payout_methods": policy.available_payout_methods,
        "excluded_stacks": policy.excluded_stacks,
        "maximum_maintainer_inactivity_days": policy.maximum_maintainer_inactivity_days,
        "contribution_capabilities": policy.contribution_capabilities,
    }
    policy_hash = hashlib.sha256(json.dumps(policy_payload, sort_keys=True).encode()).hexdigest()
    decision = EligibilityDecision(
        opportunity_id=opportunity.id,
        eligible=not rejected,
        reason_code=rejected[0].code if rejected else "ELIGIBLE",
        explanation="; ".join(f.explanation for f in rejected)
        if rejected
        else "No deterministic exclusion was proven; unknown facts remain unknown.",
        evidence={
            "source_snapshot_id": str(snapshot.id),
            "source_snapshot_hash": snapshot.content_hash,
            "policy_hash": policy_hash,
            "reason_codes": [f.code for f in rejected],
            "unknown_codes": [f.code for f in facts if f.status == "UNKNOWN"],
        },
    )
    session.add(decision)
    session.flush()
    session.add_all(
        [
            EligibilityEvidence(
                eligibility_decision_id=decision.id,
                reason_code=f.code,
                fact_status=f.status,
                source_snapshot_id=snapshot.id,
                evidence_path=f.path,
                evidence_value=f.value,
                explanation=f.explanation,
            )
            for f in facts
        ]
    )
    target = OpportunityState.ELIGIBLE if decision.eligible else OpportunityState.INELIGIBLE
    if opportunity.state != target.value and OpportunityState(opportunity.state) in {
        OpportunityState.NORMALIZED,
        OpportunityState.INELIGIBLE,
    }:
        transition_opportunity(
            session,
            opportunity_id=opportunity.id,
            target=target,
            expected_version=opportunity.version,
            idempotency_key=f"eligibility:{snapshot.content_hash}:{policy_hash}",
            actor_type="system",
            actor_id="phase7-eligibility",
            request_id="phase7",
            trace_id="phase7",
            reason=decision.reason_code,
        )
    return decision
