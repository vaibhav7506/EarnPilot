from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models import UUIDPrimaryKeyMixin


class RunnerMachineStatus(StrEnum):
    CREATING = "CREATING"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    DESTROYING = "DESTROYING"
    DESTROYED = "DESTROYED"
    REAP_FAILED = "REAP_FAILED"


class RunnerMachine(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "runner_machines"
    __table_args__ = (
        UniqueConstraint("fly_app", "machine_binding", name="uq_runner_machine_binding"),
        Index("ix_runner_machine_reap", "status", "expires_at"),
    )

    execution_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("execution_runs.id", ondelete="CASCADE"), index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(255), unique=True)
    fly_app: Mapped[str] = mapped_column(String(255))
    fly_machine_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    machine_binding: Mapped[str] = mapped_column(String(255))
    stage: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(40))
    image_digest: Mapped[str] = mapped_column(String(255))
    region: Mapped[str] = mapped_column(String(40))
    capability_fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    capability_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    capability_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    input_storage_key: Mapped[str] = mapped_column(Text)
    input_sha256: Mapped[str] = mapped_column(String(64))
    output_storage_key: Mapped[str] = mapped_column(Text)
    cpus: Mapped[int] = mapped_column(Integer)
    memory_mb: Mapped[int] = mapped_column(Integer)
    rootfs_gb: Mapped[int] = mapped_column(Integer)
    wall_seconds: Mapped[int] = mapped_column(Integer)
    resource_usage: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    estimated_cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    destroy_attempts: Mapped[int] = mapped_column(Integer, default=0)
    destroyed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
