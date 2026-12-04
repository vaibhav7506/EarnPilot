from __future__ import annotations

import hashlib
import hmac
import json
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.admin_auth import AdminIdentity, require_admin
from app.core.config import Settings, get_settings
from app.core.errors import ConflictError, DomainError, NotFoundError
from app.db.models import (
    ComplianceRecord,
    ComplianceReminder,
    ExternalAction,
    FinancialRecord,
    Outcome,
    OutcomeObservation,
    SupportingDocument,
)
from app.db.session import get_session
from app.finance.service import (
    OutcomeType,
    PaymentStatus,
    ReviewStatus,
    accountant_csv,
    add_financial_record,
    canonical_sha256,
    ensure_finance_policy,
    monthly_analytics,
    record_outcome,
    update_reminder,
)

router = APIRouter(prefix="/finance", tags=["finance"], dependencies=[Depends(require_admin)])
webhook_router = APIRouter(prefix="/webhooks", tags=["webhooks"])


class OutcomeCreate(BaseModel):
    outcome_type: OutcomeType
    occurred_at: datetime
    external_reference: str | None = Field(default=None, max_length=2000)
    evidence_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    facts: dict[str, Any] = Field(default_factory=dict)


class OutcomeResponse(BaseModel):
    id: UUID
    outcome_id: UUID
    opportunity_id: UUID
    outcome_type: str
    source: str
    provider: str | None
    provider_event_id: str | None
    external_reference: str | None
    evidence_sha256: str | None
    payload_sha256: str
    facts: dict[str, Any]
    occurred_at: datetime
    observed_at: datetime
    replayed: bool = False


def _outcome_response(
    session: Session, observation: OutcomeObservation, replayed: bool = False
) -> OutcomeResponse:
    outcome = session.get(Outcome, observation.outcome_id)
    assert outcome is not None
    return OutcomeResponse(
        id=observation.id,
        outcome_id=outcome.id,
        opportunity_id=observation.opportunity_id,
        outcome_type=outcome.outcome_type,
        source=observation.source,
        provider=observation.provider,
        provider_event_id=observation.provider_event_id,
        external_reference=observation.external_reference,
        evidence_sha256=observation.evidence_sha256,
        payload_sha256=observation.payload_sha256,
        facts=observation.facts,
        occurred_at=observation.occurred_at,
        observed_at=observation.observed_at,
        replayed=replayed,
    )


class DocumentCreate(BaseModel):
    artifact_id: UUID | None = None
    document_type: str = Field(min_length=1, max_length=120)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_reference: str | None = Field(default=None, max_length=2000)
    media_type: str | None = Field(default=None, max_length=255)
    byte_size: int | None = Field(default=None, ge=0)


class FinancialCreate(BaseModel):
    opportunity_id: UUID | None = None
    invoice_reference: str | None = Field(default=None, max_length=255)
    invoice_date: datetime | None = None
    payer_name: str = Field(min_length=1, max_length=500)
    platform_name: str | None = Field(default=None, max_length=255)
    payer_country: str | None = Field(default=None, min_length=2, max_length=2)
    contract_reference: str | None = Field(default=None, max_length=2000)
    gross_amount: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    original_currency: str = Field(pattern=r"^[A-Za-z]{3}$")
    platform_fee_amount: Decimal = Field(default=Decimal(0), ge=0)
    platform_fee_currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    processing_fee_amount: Decimal = Field(default=Decimal(0), ge=0)
    processing_fee_currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    bank_fee_amount: Decimal = Field(default=Decimal(0), ge=0)
    bank_fee_currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    direct_fees_inr: Decimal | None = Field(default=None, ge=0)
    exchange_rate_to_inr: Decimal | None = Field(default=None, gt=0)
    exchange_rate_source: str | None = Field(default=None, max_length=500)
    exchange_rate_date: datetime | None = None
    inr_expected: Decimal | None = Field(default=None, ge=0)
    inr_credited: Decimal | None = Field(default=None, ge=0)
    credit_date: datetime | None = None
    payment_status: PaymentStatus
    tax_provision_estimate_inr: Decimal | None = Field(default=None, ge=0)
    remittance_advice_reference: str | None = Field(default=None, max_length=2000)
    bank_purpose_code: str | None = Field(default=None, max_length=80)
    accountant_notes: str | None = Field(default=None, max_length=8000)
    accountant_reviewed_at: datetime | None = None
    documents: list[DocumentCreate] = Field(default_factory=list, max_length=50)

    @field_validator(
        "original_currency",
        "platform_fee_currency",
        "processing_fee_currency",
        "bank_fee_currency",
    )
    @classmethod
    def uppercase_currency(cls, value: str | None) -> str | None:
        return value.upper() if value else None

    @field_validator("payer_country")
    @classmethod
    def uppercase_country(cls, value: str | None) -> str | None:
        return value.upper() if value else None


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_type: str
    sha256: str
    source_reference: str | None
    media_type: str | None
    byte_size: int | None
    created_at: datetime


class FinancialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    opportunity_id: UUID | None
    invoice_reference: str | None
    invoice_date: datetime | None
    payer_name: str
    platform_name: str | None
    payer_country: str | None
    contract_reference: str | None
    gross_amount: Decimal
    original_currency: str
    platform_fee_amount: Decimal
    platform_fee_currency: str | None
    processing_fee_amount: Decimal
    processing_fee_currency: str | None
    bank_fee_amount: Decimal
    bank_fee_currency: str | None
    direct_fees_inr: Decimal | None
    exchange_rate_to_inr: Decimal | None
    exchange_rate_source: str | None
    exchange_rate_date: datetime | None
    inr_expected: Decimal | None
    inr_credited: Decimal | None
    credit_date: datetime | None
    payment_status: str
    tax_provision_estimate_inr: Decimal | None
    remittance_advice_reference: str | None
    bank_purpose_code: str | None
    accountant_notes: str | None
    accountant_reviewed_at: datetime | None
    version: int
    documents: list[DocumentResponse] = Field(default_factory=list)
    replayed: bool = False


def _financial_response(
    session: Session, record: FinancialRecord, replayed: bool = False
) -> FinancialResponse:
    documents = session.scalars(
        select(SupportingDocument)
        .where(SupportingDocument.financial_record_id == record.id)
        .order_by(SupportingDocument.created_at, SupportingDocument.id)
    ).all()
    return FinancialResponse(
        **{
            key: getattr(record, key)
            for key in FinancialResponse.model_fields
            if key not in {"documents", "replayed"}
        },
        documents=[DocumentResponse.model_validate(item) for item in documents],
        replayed=replayed,
    )


class FinancePolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    tax_provision_percent: Decimal | None
    monthly_allocated_infra_inr: Decimal
    reminder_configuration: dict[str, Any]
    advice_status: str
    advice_reference: str | None
    version: int
    updated_at: datetime
    disclaimer: str = (
        "Configurable budgeting/reminder inputs only; confirm with a qualified Indian CA."
    )


class FinancePolicyUpdate(BaseModel):
    expected_version: int = Field(ge=1)
    tax_provision_percent: Decimal | None = Field(default=None, ge=0, le=100)
    monthly_allocated_infra_inr: Decimal = Field(ge=0)
    reminder_configuration: dict[str, int]
    advice_status: ReviewStatus
    advice_reference: str | None = Field(default=None, max_length=2000)


class ReminderUpdate(BaseModel):
    expected_version: int = Field(ge=1)
    review_status: ReviewStatus
    advice_reference: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=8000)


class ReminderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    opportunity_id: UUID | None
    financial_record_id: UUID | None
    category: str
    due_at: datetime | None
    review_status: str
    advice_reference: str | None
    notes: str | None
    configuration_snapshot: dict[str, Any]
    version: int


class MonthlyAnalyticsResponse(BaseModel):
    month: str
    confirmed_revenue_inr: Decimal
    pending_revenue_inr: Decimal
    pending_revenue_unknown_count: int
    direct_costs_inr: Decimal
    allocated_infra_inr: Decimal
    tax_provision_estimate_inr: Decimal
    tax_provision_basis: str
    net_profit_estimate_inr: Decimal
    human_hours: Decimal
    effective_hourly_rate_inr: Decimal | None
    submitted_opportunities: int
    paid_opportunities: int
    submission_to_paid_rate: Decimal | None
    cost_per_paid_opportunity_inr: Decimal | None
    unconverted_cost_count: int
    legal_determination: bool


@router.post(
    "/opportunities/{opportunity_id}/outcomes",
    operation_id="record_finance_outcome",
    response_model=OutcomeResponse,
)
def create_outcome(
    opportunity_id: UUID,
    payload: OutcomeCreate,
    session: Annotated[Session, Depends(get_session)],
    identity: Annotated[AdminIdentity, Depends(require_admin)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=255)],
) -> OutcomeResponse:
    observation, replayed = record_outcome(
        session,
        opportunity_id=opportunity_id,
        outcome_type=payload.outcome_type,
        occurred_at=payload.occurred_at,
        source="MANUAL",
        provider=None,
        provider_event_id=None,
        idempotency_key=idempotency_key,
        external_reference=payload.external_reference,
        evidence_sha256=payload.evidence_sha256,
        facts=payload.facts,
        actor_type="ADMIN",
        actor_id=str(identity.github_user_id),
    )
    session.commit()
    return _outcome_response(session, observation, replayed)


@router.get(
    "/opportunities/{opportunity_id}/outcomes",
    operation_id="list_finance_outcomes",
    response_model=list[OutcomeResponse],
)
def list_outcomes(
    opportunity_id: UUID, session: Annotated[Session, Depends(get_session)]
) -> list[OutcomeResponse]:
    items = session.scalars(
        select(OutcomeObservation)
        .where(OutcomeObservation.opportunity_id == opportunity_id)
        .order_by(OutcomeObservation.occurred_at, OutcomeObservation.id)
    ).all()
    return [_outcome_response(session, item) for item in items]


@router.post("/records", operation_id="create_financial_record", response_model=FinancialResponse)
def create_financial_record(
    payload: FinancialCreate,
    session: Annotated[Session, Depends(get_session)],
    identity: Annotated[AdminIdentity, Depends(require_admin)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=255)],
) -> FinancialResponse:
    data = payload.model_dump(exclude={"documents"})
    data["payment_status"] = payload.payment_status.value
    record, replayed = add_financial_record(
        session,
        values=data,
        documents=[item.model_dump() for item in payload.documents],
        idempotency_key=idempotency_key,
        actor_type="ADMIN",
        actor_id=str(identity.github_user_id),
    )
    session.commit()
    return _financial_response(session, record, replayed)


@router.get(
    "/records",
    operation_id="list_financial_records",
    response_model=list[FinancialResponse],
)
def list_financial_records(
    session: Annotated[Session, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[FinancialResponse]:
    records = session.scalars(
        select(FinancialRecord)
        .order_by(FinancialRecord.credit_date.desc(), FinancialRecord.created_at.desc())
        .limit(limit)
    ).all()
    return [_financial_response(session, record) for record in records]


@router.get(
    "/analytics/{month}",
    operation_id="get_monthly_finance_analytics",
    response_model=MonthlyAnalyticsResponse,
)
def analytics(
    month: str, session: Annotated[Session, Depends(get_session)]
) -> MonthlyAnalyticsResponse:
    try:
        return MonthlyAnalyticsResponse.model_validate(monthly_analytics(session, month))
    except ValueError as exc:
        raise DomainError("invalid_month", str(exc), 422) from exc


@router.get("/policy", operation_id="get_finance_policy", response_model=FinancePolicyResponse)
def get_policy(session: Annotated[Session, Depends(get_session)]) -> FinancePolicyResponse:
    policy = ensure_finance_policy(session)
    session.commit()
    return FinancePolicyResponse.model_validate(policy)


@router.put("/policy", operation_id="update_finance_policy", response_model=FinancePolicyResponse)
def put_policy(
    payload: FinancePolicyUpdate,
    session: Annotated[Session, Depends(get_session)],
    identity: Annotated[AdminIdentity, Depends(require_admin)],
) -> FinancePolicyResponse:
    policy = ensure_finance_policy(session)
    if policy.version != payload.expected_version:
        raise ConflictError(
            "version_conflict",
            "finance policy was changed by another request",
            expected_version=payload.expected_version,
            current_version=policy.version,
        )
    if payload.advice_status in {ReviewStatus.CA_CONFIRMED, ReviewStatus.NOT_APPLICABLE} and not (
        payload.advice_reference and payload.advice_reference.strip()
    ):
        raise ConflictError("recorded_advice_required", "this status requires an advice reference")
    policy.tax_provision_percent = payload.tax_provision_percent
    policy.monthly_allocated_infra_inr = payload.monthly_allocated_infra_inr
    policy.reminder_configuration = payload.reminder_configuration
    policy.advice_status = payload.advice_status.value
    policy.advice_reference = payload.advice_reference
    policy.version += 1
    session.add(
        ComplianceRecord(
            policy_key="phase11.finance_policy",
            decision=payload.advice_status.value,
            rationale="Administrator changed configurable finance/reminder policy.",
            evidence={
                "actor_id": str(identity.github_user_id),
                "policy_version": policy.version,
                "advice_reference": payload.advice_reference,
                "legal_determination": False,
            },
        )
    )
    session.commit()
    return FinancePolicyResponse.model_validate(policy)


@router.get(
    "/reminders",
    operation_id="list_compliance_reminders",
    response_model=list[ReminderResponse],
)
def reminders(session: Annotated[Session, Depends(get_session)]) -> list[ComplianceReminder]:
    return list(
        session.scalars(
            select(ComplianceReminder).order_by(
                ComplianceReminder.due_at, ComplianceReminder.created_at
            )
        )
    )


@router.put(
    "/reminders/{reminder_id}",
    operation_id="update_compliance_reminder",
    response_model=ReminderResponse,
)
def put_reminder(
    reminder_id: UUID,
    payload: ReminderUpdate,
    session: Annotated[Session, Depends(get_session)],
    identity: Annotated[AdminIdentity, Depends(require_admin)],
) -> ComplianceReminder:
    reminder = session.get(ComplianceReminder, reminder_id)
    if reminder is None:
        raise NotFoundError("compliance reminder")
    update_reminder(
        reminder,
        review_status=payload.review_status,
        advice_reference=payload.advice_reference,
        notes=payload.notes,
        expected_version=payload.expected_version,
    )
    session.add(
        ComplianceRecord(
            opportunity_id=reminder.opportunity_id,
            policy_key=f"phase11.reminder.{reminder.category}",
            decision=payload.review_status.value,
            rationale=payload.notes or "Compliance reminder status updated.",
            evidence={
                "actor_id": str(identity.github_user_id),
                "reminder_id": str(reminder.id),
                "advice_reference": payload.advice_reference,
                "legal_determination": False,
            },
        )
    )
    session.commit()
    return reminder


@router.get("/accountant-export/{month}.csv", operation_id="export_accountant_csv")
def export_csv(month: str, session: Annotated[Session, Depends(get_session)]) -> Response:
    try:
        content = accountant_csv(session, month)
    except ValueError as exc:
        raise DomainError("invalid_month", str(exc), 422) from exc
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="earnpilot-{month}.csv"'},
    )


class WebhookResponse(BaseModel):
    accepted: bool
    ignored: bool
    outcome_type: str | None = None


def _github_outcome(event: str, payload: dict[str, Any]) -> OutcomeType | None:
    action = payload.get("action")
    if event == "pull_request":
        pull = payload.get("pull_request") or {}
        if action in {"opened", "reopened"}:
            return OutcomeType.SUBMISSION
        if action == "synchronize":
            return OutcomeType.REVISION
        if action == "closed":
            return OutcomeType.MERGE if pull.get("merged") is True else OutcomeType.REJECTION
        if action in {"ready_for_review", "review_requested"}:
            return OutcomeType.RESPONSE
    if event == "pull_request_review" and action == "submitted":
        return OutcomeType.RESPONSE
    return None


@webhook_router.post(
    "/github",
    operation_id="receive_github_outcome_webhook",
    response_model=WebhookResponse,
)
async def github_webhook(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    x_github_event: Annotated[str, Header(alias="X-GitHub-Event")],
    x_github_delivery: Annotated[
        str, Header(alias="X-GitHub-Delivery", min_length=1, max_length=255)
    ],
    x_hub_signature_256: Annotated[str, Header(alias="X-Hub-Signature-256")],
) -> WebhookResponse:
    if settings.github_webhook_secret is None:
        raise DomainError("github_webhook_not_configured", "GitHub webhook is not configured", 503)
    body = await request.body()
    if len(body) > 2_000_000:
        raise DomainError("github_webhook_too_large", "webhook payload exceeds 2 MB", 413)
    expected = (
        "sha256="
        + hmac.new(
            settings.github_webhook_secret.get_secret_value().encode(), body, hashlib.sha256
        ).hexdigest()
    )
    if not hmac.compare_digest(expected, x_hub_signature_256):
        raise DomainError("invalid_github_webhook_signature", "webhook signature is invalid", 401)
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise DomainError(
            "invalid_github_webhook_payload", "webhook payload is invalid", 422
        ) from exc
    outcome_type = _github_outcome(x_github_event, payload)
    if outcome_type is None:
        return WebhookResponse(accepted=True, ignored=True)
    repository = str((payload.get("repository") or {}).get("full_name", ""))
    pull = payload.get("pull_request") or {}
    pull_number = pull.get("number") or payload.get("number")
    actions = session.scalars(
        select(ExternalAction).where(ExternalAction.action_type == "GITHUB_PULL_REQUEST")
    ).all()
    action = next(
        (
            item
            for item in actions
            if item.response_metadata
            and item.response_metadata.get("repository") == repository
            and item.response_metadata.get("pull_number") == pull_number
        ),
        None,
    )
    if action is None or action.opportunity_id is None:
        return WebhookResponse(accepted=True, ignored=True)
    facts = {
        "event": x_github_event,
        "action": payload.get("action"),
        "repository": repository,
        "pull_number": pull_number,
        "state": pull.get("state"),
        "merged": pull.get("merged"),
        "review_state": (payload.get("review") or {}).get("state"),
    }
    occurred = pull.get("merged_at") or pull.get("closed_at") or pull.get("updated_at")
    occurred_at = (
        datetime.fromisoformat(str(occurred).replace("Z", "+00:00"))
        if occurred
        else datetime.now(UTC)
    )
    observation, replayed = record_outcome(
        session,
        opportunity_id=action.opportunity_id,
        outcome_type=outcome_type,
        occurred_at=occurred_at,
        source="WEBHOOK",
        provider="github",
        provider_event_id=x_github_delivery,
        idempotency_key=f"github-webhook:{x_github_delivery}",
        external_reference=pull.get("html_url"),
        evidence_sha256=canonical_sha256(facts),
        facts=facts,
        actor_type="PROVIDER",
        actor_id="github-webhook",
    )
    session.commit()
    return WebhookResponse(
        accepted=True,
        ignored=replayed,
        outcome_type=_outcome_response(session, observation).outcome_type,
    )
