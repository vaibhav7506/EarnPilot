from __future__ import annotations

import base64
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.api.v1.schemas import (
    AuditEventResponse,
    AuditHistoryResponse,
    ErrorResponse,
    OpportunityPage,
    OpportunityResponse,
    TransitionRequest,
    TransitionResponse,
)
from app.core.errors import DomainError, NotFoundError
from app.core.logging import current_request_id, current_trace_id
from app.db.models import AuditEvent, Opportunity
from app.db.session import get_session
from app.domain.state_machine import transition_opportunity

router = APIRouter(prefix="/opportunities", tags=["opportunities"])
ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


def _encode_cursor(created_at: datetime, opportunity_id: UUID) -> str:
    value = f"{created_at.isoformat()}|{opportunity_id}".encode()
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def _decode_cursor(value: str) -> tuple[datetime, UUID]:
    try:
        padded = value + "=" * (-len(value) % 4)
        decoded = base64.urlsafe_b64decode(padded).decode()
        timestamp, identifier = decoded.rsplit("|", 1)
        return datetime.fromisoformat(timestamp), UUID(identifier)
    except (ValueError, UnicodeDecodeError) as exc:
        raise DomainError("invalid_cursor", "cursor is not valid", 422) from exc


@router.get(
    "",
    operation_id="list_opportunities",
    response_model=OpportunityPage,
    responses={422: {"model": ErrorResponse}},
)
def list_opportunities(
    session: Annotated[Session, Depends(get_session)],
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> OpportunityPage:
    statement = select(Opportunity).order_by(Opportunity.created_at.desc(), Opportunity.id.desc())
    if cursor:
        created_at, opportunity_id = _decode_cursor(cursor)
        statement = statement.where(
            or_(
                Opportunity.created_at < created_at,
                and_(Opportunity.created_at == created_at, Opportunity.id < opportunity_id),
            )
        )
    rows = list(session.scalars(statement.limit(limit + 1)))
    has_more = len(rows) > limit
    items = rows[:limit]
    next_cursor = _encode_cursor(items[-1].created_at, items[-1].id) if has_more else None
    return OpportunityPage(items=items, next_cursor=next_cursor)


@router.get(
    "/{opportunity_id}",
    operation_id="get_opportunity",
    response_model=OpportunityResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def get_opportunity(
    opportunity_id: UUID, session: Annotated[Session, Depends(get_session)]
) -> Opportunity:
    opportunity = session.get(Opportunity, opportunity_id)
    if opportunity is None:
        raise NotFoundError("opportunity")
    return opportunity


@router.post(
    "/{opportunity_id}/transitions",
    operation_id="transition_opportunity",
    response_model=TransitionResponse,
    responses=ERROR_RESPONSES,
)
def transition(
    opportunity_id: UUID,
    body: TransitionRequest,
    session: Annotated[Session, Depends(get_session)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=255)],
    actor_id: Annotated[str, Header(alias="X-Actor-Id", min_length=1, max_length=255)],
    actor_type: Annotated[str, Header(alias="X-Actor-Type", max_length=40)] = "human",
) -> TransitionResponse:
    with session.begin():
        result = transition_opportunity(
            session,
            opportunity_id=opportunity_id,
            target=body.target_state,
            expected_version=body.expected_version,
            idempotency_key=idempotency_key,
            actor_type=actor_type,
            actor_id=actor_id,
            request_id=current_request_id(),
            trace_id=current_trace_id(),
            reason=body.reason,
        )
    return TransitionResponse(
        opportunity=result.opportunity,
        audit_event_id=result.audit_event.id,
        replayed=result.replayed,
    )


@router.get(
    "/{opportunity_id}/audit-events",
    operation_id="list_opportunity_audit_events",
    response_model=AuditHistoryResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def audit_history(
    opportunity_id: UUID, session: Annotated[Session, Depends(get_session)]
) -> AuditHistoryResponse:
    if session.get(Opportunity, opportunity_id) is None:
        raise NotFoundError("opportunity")
    events = session.scalars(
        select(AuditEvent)
        .where(AuditEvent.opportunity_id == opportunity_id)
        .order_by(AuditEvent.sequence)
    ).all()
    return AuditHistoryResponse(items=[AuditEventResponse.model_validate(item) for item in events])
