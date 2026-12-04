from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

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
    event,
    func,
    inspect,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models import UUIDPrimaryKeyMixin


class ResearchTask(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "research_tasks"

    skill_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("skill_runs.id", ondelete="CASCADE"), unique=True, index=True
    )
    question: Mapped[str] = mapped_column(Text)
    source_urls: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(40))
    research_plan: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    report: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    execution_run_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("execution_runs.id", ondelete="SET NULL"), index=True
    )
    artifact_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("artifacts.id", ondelete="SET NULL"), index=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ResearchSourceSnapshot(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "research_source_snapshots"
    __table_args__ = (
        UniqueConstraint("task_id", "canonical_url", "content_hash", name="uq_research_snapshot"),
        Index("ix_research_snapshot_task_rank", "task_id", "credibility_score", "relevance_score"),
    )

    task_id: Mapped[UUID] = mapped_column(
        ForeignKey("research_tasks.id", ondelete="CASCADE"), index=True
    )
    canonical_url: Mapped[str] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    publisher: Mapped[str] = mapped_column(String(255))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    content_hash: Mapped[str] = mapped_column(String(64))
    extracted_content: Mapped[str] = mapped_column(Text)
    media_type: Mapped[str] = mapped_column(String(255))
    http_status: Mapped[int] = mapped_column(Integer)
    credibility_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    relevance_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    ranking_reasons: Mapped[list[str]] = mapped_column(JSON, default=list)


class ResearchCitation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "research_citations"
    __table_args__ = (
        UniqueConstraint(
            "task_id", "claim_id", "source_snapshot_id", "relation", name="uq_research_citation"
        ),
    )

    task_id: Mapped[UUID] = mapped_column(
        ForeignKey("research_tasks.id", ondelete="CASCADE"), index=True
    )
    source_snapshot_id: Mapped[UUID] = mapped_column(
        ForeignKey("research_source_snapshots.id", ondelete="RESTRICT"), index=True
    )
    claim_id: Mapped[str] = mapped_column(String(120))
    relation: Mapped[str] = mapped_column(String(40))
    locator: Mapped[str | None] = mapped_column(String(500))
    excerpt_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ResearchCostLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "research_cost_logs"
    __table_args__ = (Index("ix_research_cost_skill_time", "skill_run_id", "requested_at"),)

    skill_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("skill_runs.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))
    cost_kind: Mapped[str] = mapped_column(String(40))
    provider: Mapped[str] = mapped_column(String(80))
    model_or_service: Mapped[str] = mapped_column(String(160))
    operation: Mapped[str] = mapped_column(String(80))
    usage: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    duration_ms: Mapped[int] = mapped_column(Integer)
    pricing_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    estimated_cost_usd: Mapped[Decimal] = mapped_column(Numeric(18, 10), default=0)
    status: Mapped[str] = mapped_column(String(40))
    fallback_reason: Mapped[str | None] = mapped_column(String(160))
    error_code: Mapped[str | None] = mapped_column(String(120))
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


def _guard_research_snapshot(
    _mapper: object, _connection: object, snapshot: ResearchSourceSnapshot
) -> None:
    state = inspect(snapshot)
    immutable = (
        "task_id",
        "canonical_url",
        "title",
        "publisher",
        "retrieved_at",
        "content_hash",
        "extracted_content",
        "media_type",
        "http_status",
    )
    if any(state.attrs[name].history.has_changes() for name in immutable):
        raise ValueError("research source evidence and citations are append-only")
    for name in ("credibility_score", "relevance_score", "ranking_reasons"):
        history = state.attrs[name].history
        if history.has_changes() and history.deleted and history.deleted[0] not in (None, []):
            raise ValueError("research source rankings cannot be rewritten")


def _reject_research_evidence_mutation(*_: object, **__: object) -> None:
    raise ValueError("research source evidence and citations are append-only")


event.listen(ResearchSourceSnapshot, "before_update", _guard_research_snapshot)
event.listen(ResearchSourceSnapshot, "before_delete", _reject_research_evidence_mutation)
event.listen(ResearchCitation, "before_update", _reject_research_evidence_mutation)
event.listen(ResearchCitation, "before_delete", _reject_research_evidence_mutation)
