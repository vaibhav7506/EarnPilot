from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    event,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class OpportunityState(StrEnum):
    DISCOVERED = "DISCOVERED"
    NORMALIZED = "NORMALIZED"
    INELIGIBLE = "INELIGIBLE"
    ELIGIBLE = "ELIGIBLE"
    SCORING = "SCORING"
    SCORED = "SCORED"
    SHORTLISTED = "SHORTLISTED"
    SELECTED = "SELECTED"
    PLANNING = "PLANNING"
    PLAN_READY = "PLAN_READY"
    EXECUTING = "EXECUTING"
    EXECUTION_FAILED = "EXECUTION_FAILED"
    REVIEW_READY = "REVIEW_READY"
    APPROVAL_PENDING = "APPROVAL_PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUBMITTING = "SUBMITTING"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    ACCEPTED = "ACCEPTED"
    MERGED = "MERGED"
    PAID = "PAID"
    CLOSED_UNPAID = "CLOSED_UNPAID"
    ABANDONED = "ABANDONED"
    STALE = "STALE"


class JobStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    RETRY = "RETRY"
    DEAD_LETTER = "DEAD_LETTER"
    CANCELLED = "CANCELLED"


class UUIDPrimaryKeyMixin:
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class SourceAdapter(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "source_adapters"

    name: Mapped[str] = mapped_column(String(120), unique=True)
    adapter_type: Mapped[str] = mapped_column(String(80))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    public_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    credential_reference_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("credential_references.id", ondelete="SET NULL")
    )


class Opportunity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "opportunities"
    __table_args__ = (
        UniqueConstraint("source_adapter_id", "external_id", name="uq_opportunity_source_external"),
        Index("ix_opportunities_state_created", "state", "created_at"),
    )

    source_adapter_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("source_adapters.id", ondelete="RESTRICT")
    )
    external_id: Mapped[str] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(500))
    canonical_url: Mapped[str] = mapped_column(Text)
    organization: Mapped[str | None] = mapped_column(String(255))
    repository: Mapped[str | None] = mapped_column(String(255))
    state: Mapped[str] = mapped_column(String(40), default=OpportunityState.DISCOVERED.value)
    version: Mapped[int] = mapped_column(Integer, default=1)
    normalized_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    audit_events: Mapped[list[AuditEvent]] = relationship(back_populates="opportunity")


class OpportunitySourceSnapshot(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "opportunity_source_snapshots"
    __table_args__ = (
        UniqueConstraint("opportunity_id", "content_hash", name="uq_snapshot_content"),
    )

    opportunity_id: Mapped[UUID] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    source_url: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class EligibilityDecision(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "eligibility_decisions"

    opportunity_id: Mapped[UUID] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    eligible: Mapped[bool] = mapped_column(Boolean)
    reason_code: Mapped[str] = mapped_column(String(120))
    explanation: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Scorecard(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "scorecards"

    opportunity_id: Mapped[UUID] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    model_version: Mapped[str] = mapped_column(String(80))
    total_score: Mapped[Decimal] = mapped_column(Numeric(8, 3))
    dimensions: Mapped[dict[str, Any]] = mapped_column(JSON)


class ScoreEvidence(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "score_evidence"

    scorecard_id: Mapped[UUID] = mapped_column(
        ForeignKey("scorecards.id", ondelete="CASCADE"), index=True
    )
    dimension: Mapped[str] = mapped_column(String(120))
    evidence_url: Mapped[str | None] = mapped_column(Text)
    evidence_text: Mapped[str] = mapped_column(Text)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SkillRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "skill_runs"

    opportunity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL"), index=True
    )
    skill_name: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(40))
    input_hash: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class Job(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("queue_name", "idempotency_key", name="uq_job_queue_idempotency"),
        Index("ix_jobs_claim", "queue_name", "status", "available_at"),
    )

    queue_name: Mapped[str] = mapped_column(String(120))
    job_type: Mapped[str] = mapped_column(String(120))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(40), default=JobStatus.PENDING.value)
    idempotency_key: Mapped[str] = mapped_column(String(255))
    priority: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    lease_owner: Mapped[str | None] = mapped_column(String(255))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ExecutionRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "execution_runs"

    opportunity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))
    provider: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(40))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class Artifact(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "artifacts"
    __table_args__ = (UniqueConstraint("sha256", "storage_key", name="uq_artifact_hash_key"),)

    execution_run_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("execution_runs.id", ondelete="SET NULL"), index=True
    )
    storage_provider: Mapped[str] = mapped_column(String(40))
    storage_key: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    byte_size: Mapped[int] = mapped_column(BigInteger)
    media_type: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Attempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "attempts"

    opportunity_id: Mapped[UUID] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(40))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    external_url: Mapped[str | None] = mapped_column(Text)


class ApprovalRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "approval_requests"

    opportunity_id: Mapped[UUID] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    action_type: Mapped[str] = mapped_column(String(120))
    immutable_payload_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(40), default="PENDING")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_reason: Mapped[str | None] = mapped_column(Text)


class ApprovalEnvelope(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "approval_envelopes"

    approval_request_id: Mapped[UUID] = mapped_column(
        ForeignKey("approval_requests.id", ondelete="CASCADE"), unique=True, index=True
    )
    artifact_id: Mapped[UUID] = mapped_column(
        ForeignKey("artifacts.id", ondelete="RESTRICT"), index=True
    )
    artifact_sha256: Mapped[str] = mapped_column(String(64))
    target: Mapped[dict[str, Any]] = mapped_column(JSON)
    diff_summary: Mapped[dict[str, Any]] = mapped_column(JSON)
    permissions: Mapped[list[str]] = mapped_column(JSON)
    risk: Mapped[dict[str, Any]] = mapped_column(JSON)
    cost: Mapped[dict[str, Any]] = mapped_column(JSON)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ApprovalDecisionEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "approval_decision_events"
    __table_args__ = (
        UniqueConstraint("approval_request_id", "sequence", name="uq_approval_event_sequence"),
        UniqueConstraint("approval_request_id", "idempotency_key", name="uq_approval_event_key"),
    )

    approval_request_id: Mapped[UUID] = mapped_column(
        ForeignKey("approval_requests.id", ondelete="RESTRICT"), index=True
    )
    sequence: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(80))
    from_status: Mapped[str | None] = mapped_column(String(40))
    to_status: Mapped[str] = mapped_column(String(40))
    actor_type: Mapped[str] = mapped_column(String(40))
    actor_id: Mapped[str] = mapped_column(String(255))
    reason: Mapped[str | None] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(String(255))
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class NotificationDelivery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "notification_deliveries"
    __table_args__ = (
        UniqueConstraint("approval_request_id", "channel", name="uq_approval_notification"),
    )

    approval_request_id: Mapped[UUID] = mapped_column(
        ForeignKey("approval_requests.id", ondelete="CASCADE"), index=True
    )
    channel: Mapped[str] = mapped_column(String(40))
    recipient_reference: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(40))
    provider_reference: Mapped[str | None] = mapped_column(String(255))
    safe_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class ExternalAction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "external_actions"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_external_action_idempotency"),)

    opportunity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL"), index=True
    )
    approval_request_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("approval_requests.id", ondelete="RESTRICT")
    )
    action_type: Mapped[str] = mapped_column(String(120))
    idempotency_key: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(40))
    target_reference: Mapped[str] = mapped_column(Text)
    response_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class Outcome(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "outcomes"

    opportunity_id: Mapped[UUID] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    outcome_type: Mapped[str] = mapped_column(String(80))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    payout_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    payout_currency: Mapped[str | None] = mapped_column(String(3))
    evidence_url: Mapped[str | None] = mapped_column(Text)


class OutcomeObservation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "outcome_observations"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_outcome_observation_idempotency"),
        UniqueConstraint("provider", "provider_event_id", name="uq_outcome_provider_event"),
        Index("ix_outcome_observation_opportunity_time", "opportunity_id", "occurred_at"),
    )

    outcome_id: Mapped[UUID] = mapped_column(
        ForeignKey("outcomes.id", ondelete="RESTRICT"), unique=True, index=True
    )
    opportunity_id: Mapped[UUID] = mapped_column(
        ForeignKey("opportunities.id", ondelete="RESTRICT"), index=True
    )
    source: Mapped[str] = mapped_column(String(40))
    provider: Mapped[str | None] = mapped_column(String(80))
    provider_event_id: Mapped[str | None] = mapped_column(String(255))
    idempotency_key: Mapped[str] = mapped_column(String(255))
    external_reference: Mapped[str | None] = mapped_column(Text)
    evidence_sha256: Mapped[str | None] = mapped_column(String(64))
    payload_sha256: Mapped[str] = mapped_column(String(64))
    facts: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FinancialRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "financial_records"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_financial_record_idempotency"),
        Index("ix_financial_record_credit_status", "credit_date", "payment_status"),
    )

    opportunity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL"), index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(255))
    invoice_reference: Mapped[str | None] = mapped_column(String(255))
    invoice_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    payer_name: Mapped[str] = mapped_column(String(500))
    platform_name: Mapped[str | None] = mapped_column(String(255))
    payer_country: Mapped[str | None] = mapped_column(String(2))
    contract_reference: Mapped[str | None] = mapped_column(Text)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    original_currency: Mapped[str] = mapped_column(String(3))
    platform_fee_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    platform_fee_currency: Mapped[str | None] = mapped_column(String(3))
    processing_fee_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    processing_fee_currency: Mapped[str | None] = mapped_column(String(3))
    bank_fee_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    bank_fee_currency: Mapped[str | None] = mapped_column(String(3))
    direct_fees_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    exchange_rate_to_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 8))
    exchange_rate_source: Mapped[str | None] = mapped_column(String(500))
    exchange_rate_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    inr_expected: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    inr_credited: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    credit_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    payment_status: Mapped[str] = mapped_column(String(40), index=True)
    tax_provision_estimate_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    remittance_advice_reference: Mapped[str | None] = mapped_column(Text)
    bank_purpose_code: Mapped[str | None] = mapped_column(String(80))
    accountant_notes: Mapped[str | None] = mapped_column(Text)
    accountant_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, default=1)


class SupportingDocument(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "supporting_documents"
    __table_args__ = (
        UniqueConstraint("financial_record_id", "sha256", name="uq_financial_document_hash"),
    )

    financial_record_id: Mapped[UUID] = mapped_column(
        ForeignKey("financial_records.id", ondelete="RESTRICT"), index=True
    )
    artifact_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("artifacts.id", ondelete="RESTRICT"), index=True
    )
    document_type: Mapped[str] = mapped_column(String(120))
    sha256: Mapped[str] = mapped_column(String(64))
    source_reference: Mapped[str | None] = mapped_column(Text)
    media_type: Mapped[str | None] = mapped_column(String(255))
    byte_size: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FinancePolicy(Base):
    __tablename__ = "finance_policies"

    key: Mapped[str] = mapped_column(String(80), primary_key=True, default="default")
    tax_provision_percent: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    monthly_allocated_infra_inr: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    reminder_configuration: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    advice_status: Mapped[str] = mapped_column(String(80), default="unreviewed")
    advice_reference: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ComplianceReminder(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "compliance_reminders"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_compliance_reminder_idempotency"),
        Index("ix_compliance_reminder_due_status", "due_at", "review_status"),
    )

    opportunity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL"), index=True
    )
    financial_record_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("financial_records.id", ondelete="SET NULL"), index=True
    )
    category: Mapped[str] = mapped_column(String(160))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_status: Mapped[str] = mapped_column(String(80), default="unreviewed")
    advice_reference: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    configuration_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    idempotency_key: Mapped[str] = mapped_column(String(255))
    version: Mapped[int] = mapped_column(Integer, default=1)


class CostLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "cost_logs"

    opportunity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL"), index=True
    )
    execution_run_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("execution_runs.id", ondelete="SET NULL")
    )
    category: Mapped[str] = mapped_column(String(120))
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    unit: Mapped[str] = mapped_column(String(40))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    currency: Mapped[str] = mapped_column(String(3))
    incurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PricingSnapshot(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "pricing_snapshots"
    __table_args__ = (
        UniqueConstraint("provider", "sku", "effective_at", name="uq_pricing_version"),
    )

    provider: Mapped[str] = mapped_column(String(120))
    sku: Mapped[str] = mapped_column(String(160))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    currency: Mapped[str] = mapped_column(String(3))
    unit: Mapped[str] = mapped_column(String(80))
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    evidence_url: Mapped[str] = mapped_column(Text)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class HumanTimeLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "human_time_logs"

    opportunity_id: Mapped[UUID] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    minutes: Mapped[int] = mapped_column(Integer)
    activity: Mapped[str] = mapped_column(String(160))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)


class CredentialReference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "credential_references"

    provider: Mapped[str] = mapped_column(String(80))
    reference: Mapped[str] = mapped_column(String(500), unique=True)
    scopes: Mapped[list[str]] = mapped_column(JSON, default=list)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(160), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ComplianceRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "compliance_records"

    opportunity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL"), index=True
    )
    policy_key: Mapped[str] = mapped_column(String(160))
    decision: Mapped[str] = mapped_column(String(40))
    rationale: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class AuditEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        UniqueConstraint("scope", "idempotency_key", name="uq_audit_scope_idempotency"),
        UniqueConstraint("opportunity_id", "sequence", name="uq_audit_opportunity_sequence"),
        Index("ix_audit_opportunity_sequence", "opportunity_id", "sequence"),
    )

    opportunity_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="RESTRICT"), index=True
    )
    sequence: Mapped[int] = mapped_column(Integer)
    scope: Mapped[str] = mapped_column(String(160))
    event_type: Mapped[str] = mapped_column(String(160))
    actor_type: Mapped[str] = mapped_column(String(40))
    actor_id: Mapped[str] = mapped_column(String(255))
    idempotency_key: Mapped[str] = mapped_column(String(255))
    from_state: Mapped[str | None] = mapped_column(String(40))
    to_state: Mapped[str | None] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    request_id: Mapped[str] = mapped_column(String(128))
    trace_id: Mapped[str] = mapped_column(String(128))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    opportunity: Mapped[Opportunity | None] = relationship(back_populates="audit_events")


def _reject_audit_mutation(*_: object, **__: object) -> None:
    raise ValueError("audit events are append-only")


event.listen(AuditEvent, "before_update", _reject_audit_mutation)
event.listen(AuditEvent, "before_delete", _reject_audit_mutation)


def _reject_artifact_mutation(*_: object, **__: object) -> None:
    raise ValueError("artifact records and hashes are immutable")


event.listen(Artifact, "before_update", _reject_artifact_mutation)
event.listen(Artifact, "before_delete", _reject_artifact_mutation)


event.listen(ApprovalDecisionEvent, "before_update", _reject_audit_mutation)
event.listen(ApprovalDecisionEvent, "before_delete", _reject_audit_mutation)
event.listen(Outcome, "before_update", _reject_audit_mutation)
event.listen(Outcome, "before_delete", _reject_audit_mutation)
event.listen(OutcomeObservation, "before_update", _reject_audit_mutation)
event.listen(OutcomeObservation, "before_delete", _reject_audit_mutation)
event.listen(SupportingDocument, "before_update", _reject_artifact_mutation)
event.listen(SupportingDocument, "before_delete", _reject_artifact_mutation)
