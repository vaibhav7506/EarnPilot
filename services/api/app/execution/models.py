from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models import UUIDPrimaryKeyMixin


class ExecutionPlanStatus(StrEnum):
    DRAFT = "DRAFT"
    REVIEWED = "REVIEWED"
    REJECTED = "REJECTED"


class DependencyAcquisitionStatus(StrEnum):
    SKIPPED = "SKIPPED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"


class ExecutionPlan(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "execution_plans"
    __table_args__ = (
        UniqueConstraint(
            "opportunity_id",
            "snapshot_sha256",
            "content_hash",
            name="uq_execution_plan_content",
        ),
    )

    opportunity_id: Mapped[UUID] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    snapshot_sha256: Mapped[str] = mapped_column(String(64))
    context_hash: Mapped[str] = mapped_column(String(64))
    content_hash: Mapped[str] = mapped_column(String(64))
    objective: Mapped[str] = mapped_column(Text)
    plan_markdown: Mapped[str] = mapped_column(Text)
    proposed_patch: Mapped[str] = mapped_column(Text)
    commands: Mapped[list[list[str]]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(40), default=ExecutionPlanStatus.DRAFT.value)
    review_findings: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ExecutionRunSecurity(Base):
    __tablename__ = "execution_run_security"

    execution_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("execution_runs.id", ondelete="CASCADE"), primary_key=True
    )
    execution_plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("execution_plans.id", ondelete="RESTRICT"), index=True
    )
    snapshot_sha256: Mapped[str] = mapped_column(String(64))
    runner_image_digest: Mapped[str] = mapped_column(String(128))
    policy_hash: Mapped[str] = mapped_column(String(64))
    security_summary: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DependencyAcquisition(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "dependency_acquisitions"

    execution_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("execution_runs.id", ondelete="CASCADE"), index=True
    )
    ecosystem: Mapped[str] = mapped_column(String(40))
    lockfile_path: Mapped[str] = mapped_column(Text)
    lockfile_sha256: Mapped[str] = mapped_column(String(64))
    allowed_hosts: Mapped[list[str]] = mapped_column(JSON)
    contacted_hosts: Mapped[list[str]] = mapped_column(JSON)
    lifecycle_scripts: Mapped[dict[str, Any]] = mapped_column(JSON)
    installed_manifest: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(40))
    output_sha256: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
