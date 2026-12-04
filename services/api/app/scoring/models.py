from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EligibilityPolicy(Base):
    __tablename__ = "eligibility_policies"

    key: Mapped[str] = mapped_column(String(80), primary_key=True, default="default")
    minimum_verified_payout: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    payout_currency: Mapped[str] = mapped_column(String(3), default="USD")
    available_platforms: Mapped[list[str]] = mapped_column(JSON, default=list)
    available_payout_methods: Mapped[list[str]] = mapped_column(JSON, default=list)
    excluded_stacks: Mapped[list[str]] = mapped_column(JSON, default=list)
    maximum_maintainer_inactivity_days: Mapped[int] = mapped_column(Integer, default=180)
    contribution_capabilities: Mapped[list[str]] = mapped_column(JSON, default=list)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class EligibilityEvidence(Base):
    __tablename__ = "eligibility_evidence"
    __table_args__ = (Index("ix_eligibility_evidence_decision", "eligibility_decision_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    eligibility_decision_id: Mapped[UUID] = mapped_column(
        ForeignKey("eligibility_decisions.id", ondelete="CASCADE")
    )
    reason_code: Mapped[str] = mapped_column(String(120))
    fact_status: Mapped[str] = mapped_column(String(24))
    source_snapshot_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("opportunity_source_snapshots.id", ondelete="RESTRICT")
    )
    evidence_path: Mapped[str] = mapped_column(String(500))
    evidence_value: Mapped[Any] = mapped_column(JSON, nullable=True)
    explanation: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ScoringBudgetPolicy(Base):
    __tablename__ = "scoring_budget_policies"

    key: Mapped[str] = mapped_column(String(80), primary_key=True, default="default")
    per_call_usd: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    per_opportunity_usd: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    daily_usd: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    monthly_usd: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    max_retries_per_provider: Mapped[int] = mapped_column(Integer, default=1)
    max_input_tokens: Mapped[int] = mapped_column(Integer, default=16000)
    max_output_tokens: Mapped[int] = mapped_column(Integer, default=2000)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ScoringRun(Base):
    __tablename__ = "scoring_runs"
    __table_args__ = (
        UniqueConstraint(
            "opportunity_id", "input_snapshot_hash", name="uq_scoring_reproducible_input"
        ),
        Index("ix_scoring_runs_opportunity_created", "opportunity_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    opportunity_id: Mapped[UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"))
    eligibility_decision_id: Mapped[UUID] = mapped_column(
        ForeignKey("eligibility_decisions.id", ondelete="RESTRICT")
    )
    scorecard_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("scorecards.id", ondelete="SET NULL")
    )
    input_snapshot_hash: Mapped[str] = mapped_column(String(64))
    rubric_version: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(40))
    primary_provider: Mapped[str] = mapped_column(String(40))
    primary_model: Mapped[str] = mapped_column(String(160))
    selected_provider: Mapped[str | None] = mapped_column(String(40))
    selected_model: Mapped[str | None] = mapped_column(String(160))
    prompt_hash: Mapped[str] = mapped_column(String(64))
    output_hash: Mapped[str | None] = mapped_column(String(64))
    validated_output: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    uncertainty: Mapped[Decimal | None] = mapped_column(Numeric(6, 5))
    risk_flags: Mapped[list[str]] = mapped_column(JSON, default=list)
    effort_hours_low: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    effort_hours_likely: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    effort_hours_high: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    expected_value_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    expected_value_currency: Mapped[str | None] = mapped_column(String(3))
    error_code: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ScoringEvidenceLink(Base):
    __tablename__ = "scoring_evidence_links"
    __table_args__ = (
        UniqueConstraint(
            "scoring_run_id",
            "dimension",
            "source_snapshot_id",
            "evidence_path",
            name="uq_scoring_evidence_link",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    scoring_run_id: Mapped[UUID] = mapped_column(ForeignKey("scoring_runs.id", ondelete="CASCADE"))
    dimension: Mapped[str] = mapped_column(String(80))
    source_snapshot_id: Mapped[UUID] = mapped_column(
        ForeignKey("opportunity_source_snapshots.id", ondelete="RESTRICT")
    )
    evidence_path: Mapped[str] = mapped_column(String(500))
    evidence_text: Mapped[str] = mapped_column(Text)


class LLMRequestLog(Base):
    __tablename__ = "llm_request_logs"
    __table_args__ = (
        UniqueConstraint("scoring_run_id", "attempt_number", name="uq_scoring_request_attempt"),
        Index("ix_llm_cost_incurred", "requested_at", "estimated_cost_usd"),
        Index("ix_llm_cost_opportunity", "opportunity_id", "requested_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    scoring_run_id: Mapped[UUID] = mapped_column(ForeignKey("scoring_runs.id", ondelete="CASCADE"))
    opportunity_id: Mapped[UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"))
    attempt_number: Mapped[int] = mapped_column(Integer)
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(40))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cached_input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    pricing_snapshot_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    estimated_cost_usd: Mapped[Decimal] = mapped_column(Numeric(18, 10), default=0)
    fallback_reason: Mapped[str | None] = mapped_column(String(160))
    error_code: Mapped[str | None] = mapped_column(String(120))
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
