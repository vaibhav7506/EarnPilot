from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, InvalidTransitionError, NotFoundError
from app.db.models import AuditEvent, Opportunity, OpportunityState

ALLOWED_TRANSITIONS: dict[OpportunityState, frozenset[OpportunityState]] = {
    OpportunityState.DISCOVERED: frozenset({OpportunityState.NORMALIZED, OpportunityState.STALE}),
    OpportunityState.NORMALIZED: frozenset(
        {OpportunityState.INELIGIBLE, OpportunityState.ELIGIBLE, OpportunityState.STALE}
    ),
    OpportunityState.INELIGIBLE: frozenset({OpportunityState.ELIGIBLE, OpportunityState.STALE}),
    OpportunityState.ELIGIBLE: frozenset(
        {OpportunityState.SCORING, OpportunityState.INELIGIBLE, OpportunityState.STALE}
    ),
    OpportunityState.SCORING: frozenset(
        {OpportunityState.SCORED, OpportunityState.INELIGIBLE, OpportunityState.STALE}
    ),
    OpportunityState.SCORED: frozenset(
        {OpportunityState.SHORTLISTED, OpportunityState.INELIGIBLE, OpportunityState.STALE}
    ),
    OpportunityState.SHORTLISTED: frozenset(
        {OpportunityState.SELECTED, OpportunityState.ABANDONED, OpportunityState.STALE}
    ),
    OpportunityState.SELECTED: frozenset(
        {OpportunityState.PLANNING, OpportunityState.ABANDONED, OpportunityState.STALE}
    ),
    OpportunityState.PLANNING: frozenset(
        {OpportunityState.PLAN_READY, OpportunityState.ABANDONED, OpportunityState.STALE}
    ),
    OpportunityState.PLAN_READY: frozenset(
        {OpportunityState.EXECUTING, OpportunityState.ABANDONED, OpportunityState.STALE}
    ),
    OpportunityState.EXECUTING: frozenset(
        {OpportunityState.EXECUTION_FAILED, OpportunityState.REVIEW_READY}
    ),
    OpportunityState.EXECUTION_FAILED: frozenset(
        {OpportunityState.EXECUTING, OpportunityState.ABANDONED}
    ),
    OpportunityState.REVIEW_READY: frozenset(
        {OpportunityState.APPROVAL_PENDING, OpportunityState.EXECUTING, OpportunityState.ABANDONED}
    ),
    OpportunityState.APPROVAL_PENDING: frozenset(
        {OpportunityState.APPROVED, OpportunityState.REJECTED}
    ),
    OpportunityState.APPROVED: frozenset(
        {OpportunityState.SUBMITTING, OpportunityState.ABANDONED, OpportunityState.STALE}
    ),
    OpportunityState.REJECTED: frozenset({OpportunityState.PLANNING, OpportunityState.ABANDONED}),
    OpportunityState.SUBMITTING: frozenset(
        {OpportunityState.SUBMITTED, OpportunityState.REVIEW_READY}
    ),
    OpportunityState.SUBMITTED: frozenset(
        {
            OpportunityState.UNDER_REVIEW,
            OpportunityState.ACCEPTED,
            OpportunityState.CLOSED_UNPAID,
            OpportunityState.ABANDONED,
        }
    ),
    OpportunityState.UNDER_REVIEW: frozenset(
        {
            OpportunityState.ACCEPTED,
            OpportunityState.CLOSED_UNPAID,
            OpportunityState.ABANDONED,
            OpportunityState.STALE,
        }
    ),
    OpportunityState.ACCEPTED: frozenset(
        {OpportunityState.MERGED, OpportunityState.PAID, OpportunityState.CLOSED_UNPAID}
    ),
    OpportunityState.MERGED: frozenset({OpportunityState.PAID, OpportunityState.CLOSED_UNPAID}),
    OpportunityState.PAID: frozenset(),
    OpportunityState.CLOSED_UNPAID: frozenset(),
    OpportunityState.ABANDONED: frozenset(),
    OpportunityState.STALE: frozenset({OpportunityState.NORMALIZED, OpportunityState.ABANDONED}),
}


@dataclass(frozen=True)
class TransitionResult:
    opportunity: Opportunity
    audit_event: AuditEvent
    replayed: bool


def transition_opportunity(
    session: Session,
    *,
    opportunity_id: UUID,
    target: OpportunityState,
    expected_version: int,
    idempotency_key: str,
    actor_type: str,
    actor_id: str,
    request_id: str,
    trace_id: str,
    reason: str | None = None,
) -> TransitionResult:
    scope = f"opportunity:{opportunity_id}:transition"
    existing = session.scalar(
        select(AuditEvent).where(
            AuditEvent.scope == scope, AuditEvent.idempotency_key == idempotency_key
        )
    )
    if existing is not None:
        if existing.to_state != target.value:
            raise ConflictError(
                "idempotency_key_reused",
                "idempotency key was already used for a different transition",
            )
        opportunity = session.get(Opportunity, opportunity_id)
        if opportunity is None:
            raise NotFoundError("opportunity")
        return TransitionResult(opportunity, existing, True)

    opportunity = session.scalar(
        select(Opportunity).where(Opportunity.id == opportunity_id).with_for_update()
    )
    if opportunity is None:
        raise NotFoundError("opportunity")
    if opportunity.version != expected_version:
        raise ConflictError(
            "version_conflict",
            "opportunity was changed by another request",
            expected_version=expected_version,
            current_version=opportunity.version,
        )

    current = OpportunityState(opportunity.state)
    if target not in ALLOWED_TRANSITIONS[current]:
        raise InvalidTransitionError(current.value, target.value)

    sequence = session.scalar(
        select(func.coalesce(func.max(AuditEvent.sequence), 0)).where(
            AuditEvent.opportunity_id == opportunity_id
        )
    )
    opportunity.state = target.value
    opportunity.version += 1
    audit_event = AuditEvent(
        opportunity_id=opportunity_id,
        sequence=int(sequence or 0) + 1,
        scope=scope,
        event_type="opportunity.state_transitioned",
        actor_type=actor_type,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        from_state=current.value,
        to_state=target.value,
        payload={"reason": reason} if reason else {},
        request_id=request_id,
        trace_id=trace_id,
    )
    session.add(audit_event)
    session.flush()
    return TransitionResult(opportunity, audit_event, False)


def validate_transition_graph() -> None:
    states = set(OpportunityState)
    if set(ALLOWED_TRANSITIONS) != states:
        raise RuntimeError("transition graph must define every opportunity state")
    unknown_targets = {
        target for targets in ALLOWED_TRANSITIONS.values() for target in targets
    } - states
    if unknown_targets:
        raise RuntimeError(f"transition graph has unknown targets: {unknown_targets}")


validate_transition_graph()
