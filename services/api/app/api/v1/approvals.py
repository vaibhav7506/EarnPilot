from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.artifacts.factory import create_artifact_storage
from app.core.admin_auth import AdminIdentity, require_admin
from app.core.config import NotificationProvider, Settings, get_settings
from app.core.logging import current_request_id, current_trace_id
from app.db.models import (
    ApprovalDecisionEvent,
    ApprovalEnvelope,
    ApprovalRequest,
    NotificationDelivery,
    Opportunity,
)
from app.db.session import get_session
from app.submissions.approval import create_approval, decide_approval
from app.submissions.notifications import CloudflareEmailNotifier, DisabledApprovalNotifier

router = APIRouter(prefix="/approvals", tags=["approvals"], dependencies=[Depends(require_admin)])


class ApprovalCreate(BaseModel):
    artifact_id: UUID
    target: dict[str, Any]
    diff_summary: dict[str, Any]
    permissions: list[str] = Field(min_length=1, max_length=20)
    risk: dict[str, Any]
    cost: dict[str, Any]
    expires_at: datetime

    @field_validator("target")
    @classmethod
    def validate_target(cls, value: dict[str, Any]) -> dict[str, Any]:
        allowed = {"mode", "repository", "base_branch", "base_sha", "branch", "title", "body"}
        if set(value) - allowed:
            raise ValueError("target contains unsupported fields")
        if value.get("mode") not in {"DIRECT", "FORK", "MANUAL"}:
            raise ValueError("target mode must be DIRECT, FORK or MANUAL")
        return value


class ApprovalDecision(BaseModel):
    approve: bool
    reason: str | None = Field(default=None, max_length=2000)


class DecisionEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    sequence: int
    event_type: str
    from_status: str | None
    to_status: str
    actor_type: str
    actor_id: str
    reason: str | None
    metadata_json: dict[str, Any]
    occurred_at: datetime


class ApprovalResponse(BaseModel):
    id: UUID
    opportunity_id: UUID
    action_type: str
    artifact_id: UUID
    artifact_sha256: str
    status: str
    target: dict[str, Any]
    diff_summary: dict[str, Any]
    permissions: list[str]
    risk: dict[str, Any]
    cost: dict[str, Any]
    expires_at: datetime
    decided_at: datetime | None
    decision_reason: str | None
    history: list[DecisionEventResponse]
    replayed: bool = False


def _response(
    session: Session, approval: ApprovalRequest, envelope: ApprovalEnvelope, replayed: bool = False
) -> ApprovalResponse:
    history = session.scalars(
        select(ApprovalDecisionEvent)
        .where(ApprovalDecisionEvent.approval_request_id == approval.id)
        .order_by(ApprovalDecisionEvent.sequence)
    ).all()
    return ApprovalResponse(
        id=approval.id,
        opportunity_id=approval.opportunity_id,
        action_type=approval.action_type,
        artifact_id=envelope.artifact_id,
        artifact_sha256=envelope.artifact_sha256,
        status=approval.status,
        target=envelope.target,
        diff_summary=envelope.diff_summary,
        permissions=envelope.permissions,
        risk=envelope.risk,
        cost=envelope.cost,
        expires_at=envelope.expires_at,
        decided_at=approval.decided_at,
        decision_reason=approval.decision_reason,
        history=[DecisionEventResponse.model_validate(item) for item in history],
        replayed=replayed,
    )


@router.post("/opportunities/{opportunity_id}", response_model=ApprovalResponse)
def request_approval(
    opportunity_id: UUID,
    payload: ApprovalCreate,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    identity: Annotated[AdminIdentity, Depends(require_admin)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=255)],
) -> ApprovalResponse:
    opportunity = session.get(Opportunity, opportunity_id)
    if opportunity is None:
        from app.core.errors import NotFoundError

        raise NotFoundError("opportunity")
    approval, envelope, replayed = create_approval(
        session,
        create_artifact_storage(settings),
        opportunity=opportunity,
        artifact_id=payload.artifact_id,
        target=payload.target,
        diff_summary=payload.diff_summary,
        permissions=payload.permissions,
        risk=payload.risk,
        cost=payload.cost,
        expires_at=payload.expires_at,
        actor_id=str(identity.github_user_id),
        idempotency_key=idempotency_key,
        request_id=current_request_id(),
        trace_id=current_trace_id(),
    )
    if not replayed:
        notifier = _notifier(settings)
        result = notifier.send_review_notice(
            target_label=str(payload.target.get("repository", "manual submission")),
            review_url=f"{settings.app_base_url.rstrip('/')}/approval/{approval.id}",
            expires_at=envelope.expires_at.isoformat(),
            risk_level=str(payload.risk.get("level", "unknown")),
        )
        session.add(
            NotificationDelivery(
                approval_request_id=approval.id,
                channel="EMAIL",
                recipient_reference="configured-admin",
                status=result.status,
                provider_reference=result.provider_reference,
                safe_metadata=result.safe_metadata,
            )
        )
    session.commit()
    return _response(session, approval, envelope, replayed)


@router.get("/{approval_id}", response_model=ApprovalResponse)
def get_approval(
    approval_id: UUID, session: Annotated[Session, Depends(get_session)]
) -> ApprovalResponse:
    approval = session.get(ApprovalRequest, approval_id)
    if approval is None:
        from app.core.errors import NotFoundError

        raise NotFoundError("approval")
    envelope = session.scalar(
        select(ApprovalEnvelope).where(ApprovalEnvelope.approval_request_id == approval.id)
    )
    assert envelope is not None
    return _response(session, approval, envelope)


@router.post("/{approval_id}/decision", response_model=ApprovalResponse)
def final_decision(
    approval_id: UUID,
    payload: ApprovalDecision,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    identity: Annotated[AdminIdentity, Depends(require_admin)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=255)],
) -> ApprovalResponse:
    approval, envelope, replayed = decide_approval(
        session,
        create_artifact_storage(settings),
        approval_id=approval_id,
        approve=payload.approve,
        actor_id=str(identity.github_user_id),
        reason=payload.reason,
        idempotency_key=idempotency_key,
        request_id=current_request_id(),
        trace_id=current_trace_id(),
    )
    session.commit()
    return _response(session, approval, envelope, replayed)


def _notifier(settings: Settings) -> DisabledApprovalNotifier | CloudflareEmailNotifier:
    if settings.notification_provider is NotificationProvider.DISABLED:
        return DisabledApprovalNotifier()
    values = (
        settings.cloudflare_email_account_id,
        settings.cloudflare_email_api_token,
        settings.approval_email_from,
        settings.approval_email_to,
    )
    if any(value is None for value in values):
        return DisabledApprovalNotifier()
    assert settings.cloudflare_email_api_token is not None
    assert settings.cloudflare_email_account_id is not None
    assert settings.approval_email_from is not None
    assert settings.approval_email_to is not None
    return CloudflareEmailNotifier(
        account_id=settings.cloudflare_email_account_id,
        api_token=settings.cloudflare_email_api_token.get_secret_value(),
        sender=settings.approval_email_from,
        recipient=settings.approval_email_to,
    )
