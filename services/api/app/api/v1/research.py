from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.admin_auth import AdminIdentity, require_admin
from app.core.errors import NotFoundError
from app.db.models import Artifact, AuditEvent, SkillRun
from app.db.session import get_session
from app.research.models import (
    ResearchCitation,
    ResearchCostLog,
    ResearchSourceSnapshot,
    ResearchTask,
)
from app.research.service import create_research_task

router = APIRouter(prefix="/research", tags=["research"], dependencies=[Depends(require_admin)])


class ResearchTaskCreate(BaseModel):
    question: str = Field(min_length=5, max_length=8000)
    source_urls: list[AnyHttpUrl] = Field(min_length=1, max_length=20)

    @field_validator("source_urls")
    @classmethod
    def no_credentials(cls, value: list[AnyHttpUrl]) -> list[AnyHttpUrl]:
        if any(item.username or item.password for item in value):
            raise ValueError("source URLs cannot contain credentials")
        return value


class ResearchTaskCreated(BaseModel):
    task_id: UUID
    skill_run_id: UUID
    job_id: UUID
    status: str
    replayed: bool


class ResearchSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    canonical_url: str
    title: str | None
    publisher: str
    retrieved_at: datetime
    content_hash: str
    media_type: str
    http_status: int
    credibility_score: Decimal | None
    relevance_score: Decimal | None
    ranking_reasons: list[str]


class ResearchCitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    claim_id: str
    source_snapshot_id: UUID
    relation: str
    locator: str | None
    excerpt_hash: str


class ResearchCostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cost_kind: str
    provider: str
    model_or_service: str
    operation: str
    usage: dict[str, Any]
    duration_ms: int
    pricing_snapshot: dict[str, Any]
    estimated_cost_usd: Decimal
    status: str
    fallback_reason: str | None
    error_code: str | None


class ResearchTaskResponse(BaseModel):
    id: UUID
    skill_run_id: UUID
    status: str
    question: str
    research_plan: dict[str, Any] | None
    report: dict[str, Any] | None
    execution_run_id: UUID | None
    artifact_id: UUID | None
    artifact_sha256: str | None
    sources: list[ResearchSourceResponse]
    citations: list[ResearchCitationResponse]
    costs: list[ResearchCostResponse]
    total_estimated_cost_usd: Decimal
    lifecycle: list[str]
    external_writes: bool = False


@router.post("/tasks", operation_id="create_research_task", response_model=ResearchTaskCreated)
def create_task(
    payload: ResearchTaskCreate,
    session: Annotated[Session, Depends(get_session)],
    _identity: Annotated[AdminIdentity, Depends(require_admin)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=255)],
) -> ResearchTaskCreated:
    task, job, replayed = create_research_task(
        session,
        question=payload.question,
        source_urls=[str(item) for item in payload.source_urls],
        idempotency_key=idempotency_key,
    )
    session.commit()
    return ResearchTaskCreated(
        task_id=task.id,
        skill_run_id=task.skill_run_id,
        job_id=job.id,
        status=task.status,
        replayed=replayed,
    )


@router.get(
    "/tasks/{task_id}",
    operation_id="get_research_task",
    response_model=ResearchTaskResponse,
)
def get_task(
    task_id: UUID,
    session: Annotated[Session, Depends(get_session)],
) -> ResearchTaskResponse:
    task = session.get(ResearchTask, task_id)
    if task is None:
        raise NotFoundError("research task")
    skill_run = session.get(SkillRun, task.skill_run_id)
    if skill_run is None:
        raise NotFoundError("research skill run")
    sources = list(
        session.scalars(
            select(ResearchSourceSnapshot)
            .where(ResearchSourceSnapshot.task_id == task.id)
            .order_by(
                ResearchSourceSnapshot.relevance_score.desc(),
                ResearchSourceSnapshot.credibility_score.desc(),
            )
        )
    )
    citations = list(
        session.scalars(
            select(ResearchCitation)
            .where(ResearchCitation.task_id == task.id)
            .order_by(ResearchCitation.claim_id, ResearchCitation.source_snapshot_id)
        )
    )
    costs = list(
        session.scalars(
            select(ResearchCostLog)
            .where(ResearchCostLog.skill_run_id == task.skill_run_id)
            .order_by(ResearchCostLog.requested_at, ResearchCostLog.id)
        )
    )
    total = Decimal(
        session.scalar(
            select(func.coalesce(func.sum(ResearchCostLog.estimated_cost_usd), 0)).where(
                ResearchCostLog.skill_run_id == task.skill_run_id
            )
        )
        or 0
    )
    lifecycle = list(
        session.scalars(
            select(AuditEvent.event_type)
            .where(AuditEvent.scope == f"skill-run:{task.skill_run_id}")
            .order_by(AuditEvent.sequence)
        )
    )
    artifact = session.get(Artifact, task.artifact_id) if task.artifact_id else None
    return ResearchTaskResponse(
        id=task.id,
        skill_run_id=task.skill_run_id,
        status=task.status,
        question=task.question,
        research_plan=task.research_plan,
        report=task.report,
        execution_run_id=task.execution_run_id,
        artifact_id=task.artifact_id,
        artifact_sha256=artifact.sha256 if artifact else None,
        sources=[ResearchSourceResponse.model_validate(item) for item in sources],
        citations=[ResearchCitationResponse.model_validate(item) for item in citations],
        costs=[ResearchCostResponse.model_validate(item) for item in costs],
        total_estimated_cost_usd=total,
        lifecycle=lifecycle,
    )
