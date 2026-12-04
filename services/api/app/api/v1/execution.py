from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.artifacts.factory import create_artifact_storage
from app.core.admin_auth import AdminIdentity, require_admin
from app.core.config import Settings, get_settings
from app.core.errors import ConflictError, NotFoundError
from app.core.logging import current_request_id, current_trace_id
from app.db.models import Artifact, AuditEvent, ExecutionRun, Opportunity, OpportunityState
from app.db.session import get_session
from app.domain.state_machine import transition_opportunity
from app.execution.models import ExecutionPlan, ExecutionPlanStatus, ExecutionRunSecurity
from app.execution.policy import canonical_sha256, findings_payload, plan_content_hash, review_plan
from app.production.fly import MachineLimits
from app.production.models import RunnerMachine
from app.production.service import launch_execution_machine, prepare_production_input

router = APIRouter(prefix="/execution", tags=["execution"], dependencies=[Depends(require_admin)])


class PlanCreateRequest(BaseModel):
    snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    context_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    objective: str = Field(min_length=1, max_length=8_000)
    plan_markdown: str = Field(min_length=1, max_length=64_000)
    proposed_patch: str = Field(default="", max_length=2_000_000)
    commands: list[list[str]] = Field(min_length=1, max_length=20)

    @field_validator("commands")
    @classmethod
    def validate_commands(cls, value: list[list[str]]) -> list[list[str]]:
        if any(not command or len(command) > 32 for command in value):
            raise ValueError("each command must contain between 1 and 32 arguments")
        return value


class PlanReviewRequest(BaseModel):
    expected_version: int = Field(ge=1)


class PlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    opportunity_id: UUID
    snapshot_sha256: str
    context_hash: str
    content_hash: str
    objective: str
    plan_markdown: str
    proposed_patch: str
    commands: list[list[str]]
    status: str
    review_findings: list[dict[str, Any]]
    version: int
    created_at: datetime
    reviewed_at: datetime | None


class PlanMutationResponse(BaseModel):
    plan: PlanResponse
    opportunity_state: str
    opportunity_version: int
    replayed: bool


class ExecutionRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    opportunity_id: UUID
    execution_plan_id: UUID | None = None
    provider: str
    status: str
    snapshot_sha256: str | None = None
    runner_image_digest: str | None = None
    policy_hash: str | None = None
    security_summary: dict[str, Any] | None = None
    started_at: datetime | None
    finished_at: datetime | None
    result_summary: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class ArtifactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    execution_run_id: UUID | None
    storage_provider: str
    storage_key: str
    sha256: str
    byte_size: int
    media_type: str
    created_at: datetime


class ProductionRunCreate(BaseModel):
    input_artifact_id: UUID
    cpus: int = Field(default=1, ge=1, le=2)
    memory_mb: int = Field(default=512, ge=256, le=2048)
    rootfs_gb: int = Field(default=2, ge=1, le=10)
    wall_seconds: int = Field(default=600, ge=30, le=1800)


class ProductionRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    execution_run_id: UUID
    fly_machine_id: str | None
    machine_binding: str
    stage: str
    status: str
    image_digest: str
    region: str
    expires_at: datetime


def _opportunity(session: Session, opportunity_id: UUID) -> Opportunity:
    opportunity = session.get(Opportunity, opportunity_id)
    if opportunity is None:
        raise NotFoundError("opportunity")
    return opportunity


@router.post("/opportunities/{opportunity_id}/plans", response_model=PlanMutationResponse)
def create_plan(
    opportunity_id: UUID,
    payload: PlanCreateRequest,
    session: Annotated[Session, Depends(get_session)],
    identity: Annotated[AdminIdentity, Depends(require_admin)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=255)],
) -> PlanMutationResponse:
    content_hash = plan_content_hash(
        objective=payload.objective,
        plan_markdown=payload.plan_markdown,
        proposed_patch=payload.proposed_patch,
        commands=payload.commands,
    )
    existing = session.scalar(
        select(ExecutionPlan).where(
            ExecutionPlan.opportunity_id == opportunity_id,
            ExecutionPlan.snapshot_sha256 == payload.snapshot_sha256,
            ExecutionPlan.content_hash == content_hash,
        )
    )
    if existing is not None:
        opportunity = _opportunity(session, opportunity_id)
        return PlanMutationResponse(
            plan=PlanResponse.model_validate(existing),
            opportunity_state=opportunity.state,
            opportunity_version=opportunity.version,
            replayed=True,
        )

    opportunity = _opportunity(session, opportunity_id)
    if opportunity.state != OpportunityState.SELECTED.value:
        raise ConflictError("opportunity_not_selected", "planning requires a selected opportunity")
    transition_opportunity(
        session,
        opportunity_id=opportunity_id,
        target=OpportunityState.PLANNING,
        expected_version=opportunity.version,
        idempotency_key=f"{idempotency_key}:planning",
        actor_type="ADMIN",
        actor_id=str(identity.github_user_id),
        request_id=current_request_id(),
        trace_id=current_trace_id(),
        reason="Phase 9 bounded execution plan created",
    )
    plan = ExecutionPlan(
        opportunity_id=opportunity_id,
        snapshot_sha256=payload.snapshot_sha256,
        context_hash=payload.context_hash,
        content_hash=content_hash,
        objective=payload.objective,
        plan_markdown=payload.plan_markdown,
        proposed_patch=payload.proposed_patch,
        commands=payload.commands,
        status=ExecutionPlanStatus.DRAFT.value,
    )
    session.add(plan)
    session.flush()
    session.commit()
    return PlanMutationResponse(
        plan=PlanResponse.model_validate(plan),
        opportunity_state=opportunity.state,
        opportunity_version=opportunity.version,
        replayed=False,
    )


@router.post("/plans/{plan_id}/review", response_model=PlanMutationResponse)
def review_execution_plan(
    plan_id: UUID,
    payload: PlanReviewRequest,
    session: Annotated[Session, Depends(get_session)],
    identity: Annotated[AdminIdentity, Depends(require_admin)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=255)],
) -> PlanMutationResponse:
    plan = session.scalar(
        select(ExecutionPlan).where(ExecutionPlan.id == plan_id).with_for_update()
    )
    if plan is None:
        raise NotFoundError("execution plan")
    opportunity = _opportunity(session, plan.opportunity_id)
    scope = f"execution-plan:{plan.id}:review"
    replay = session.scalar(
        select(AuditEvent).where(
            or_(
                and_(
                    AuditEvent.scope == scope,
                    AuditEvent.idempotency_key == idempotency_key,
                ),
                and_(
                    AuditEvent.scope == f"opportunity:{opportunity.id}:transition",
                    AuditEvent.idempotency_key == f"{idempotency_key}:plan-ready",
                ),
            )
        )
    )
    if replay is not None:
        return PlanMutationResponse(
            plan=PlanResponse.model_validate(plan),
            opportunity_state=opportunity.state,
            opportunity_version=opportunity.version,
            replayed=True,
        )
    if plan.version != payload.expected_version:
        raise ConflictError(
            "version_conflict",
            "execution plan was changed by another request",
            expected_version=payload.expected_version,
            current_version=plan.version,
        )
    if opportunity.state != OpportunityState.PLANNING.value:
        raise ConflictError("opportunity_not_planning", "plan review requires PLANNING state")

    findings = review_plan(
        plan_markdown=plan.plan_markdown,
        proposed_patch=plan.proposed_patch,
        commands=plan.commands,
    )
    blocked = any(finding.severity == "BLOCK" for finding in findings)
    plan.review_findings = findings_payload(findings)
    plan.status = (
        ExecutionPlanStatus.REJECTED.value if blocked else ExecutionPlanStatus.REVIEWED.value
    )
    plan.reviewed_at = datetime.now(UTC)
    plan.version += 1

    if not blocked:
        transition_opportunity(
            session,
            opportunity_id=opportunity.id,
            target=OpportunityState.PLAN_READY,
            expected_version=opportunity.version,
            idempotency_key=f"{idempotency_key}:plan-ready",
            actor_type="SYSTEM",
            actor_id="phase9-plan-review",
            request_id=current_request_id(),
            trace_id=current_trace_id(),
            reason="Internal execution-plan policy review passed",
        )
    else:
        sequence = session.scalar(
            select(func.coalesce(func.max(AuditEvent.sequence), 0)).where(
                AuditEvent.opportunity_id == opportunity.id
            )
        )
        session.add(
            AuditEvent(
                opportunity_id=opportunity.id,
                sequence=int(sequence or 0) + 1,
                scope=scope,
                event_type="execution_plan.review_rejected",
                actor_type="SYSTEM",
                actor_id="phase9-plan-review",
                idempotency_key=idempotency_key,
                from_state=opportunity.state,
                to_state=opportunity.state,
                payload={"findings": plan.review_findings},
                request_id=current_request_id(),
                trace_id=current_trace_id(),
            )
        )
    session.flush()
    session.commit()
    return PlanMutationResponse(
        plan=PlanResponse.model_validate(plan),
        opportunity_state=opportunity.state,
        opportunity_version=opportunity.version,
        replayed=False,
    )


@router.get("/plans/{plan_id}", response_model=PlanResponse)
def get_plan(plan_id: UUID, session: Annotated[Session, Depends(get_session)]) -> PlanResponse:
    plan = session.get(ExecutionPlan, plan_id)
    if plan is None:
        raise NotFoundError("execution plan")
    return PlanResponse.model_validate(plan)


@router.get("/runs/{run_id}", response_model=ExecutionRunResponse)
def get_execution_run(
    run_id: UUID, session: Annotated[Session, Depends(get_session)]
) -> ExecutionRunResponse:
    run = session.get(ExecutionRun, run_id)
    if run is None:
        raise NotFoundError("execution run")
    response = ExecutionRunResponse.model_validate(run)
    security = session.get(ExecutionRunSecurity, run_id)
    if security is None:
        return response
    return response.model_copy(
        update={
            "execution_plan_id": security.execution_plan_id,
            "snapshot_sha256": security.snapshot_sha256,
            "runner_image_digest": security.runner_image_digest,
            "policy_hash": security.policy_hash,
            "security_summary": security.security_summary,
        }
    )


@router.post("/plans/{plan_id}/production-runs", response_model=ProductionRunResponse)
def create_production_run(
    plan_id: UUID,
    payload: ProductionRunCreate,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    identity: Annotated[AdminIdentity, Depends(require_admin)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=255)],
) -> ProductionRunResponse:
    plan = session.get(ExecutionPlan, plan_id)
    if plan is None:
        raise NotFoundError("execution plan")
    if plan.status != ExecutionPlanStatus.REVIEWED.value:
        raise ConflictError("execution_plan_not_reviewed", "Production execution requires review")
    opportunity = _opportunity(session, plan.opportunity_id)
    if opportunity.state != OpportunityState.PLAN_READY.value:
        raise ConflictError(
            "opportunity_not_plan_ready", "Production execution requires PLAN_READY"
        )
    artifact = session.get(Artifact, payload.input_artifact_id)
    if artifact is None:
        raise NotFoundError("input artifact")
    if artifact.sha256 != plan.snapshot_sha256:
        raise ConflictError(
            "snapshot_artifact_mismatch", "Input artifact does not match the reviewed snapshot"
        )
    replay = session.scalar(
        select(RunnerMachine).where(RunnerMachine.idempotency_key == idempotency_key)
    )
    if replay is not None:
        return ProductionRunResponse.model_validate(replay)
    run = ExecutionRun(
        opportunity_id=opportunity.id,
        provider="fly.machine.v1",
        status="CREATING",
        result_summary={"execution_plan_id": str(plan.id)},
    )
    session.add(run)
    session.flush()
    production_input = prepare_production_input(
        session,
        settings,
        execution_run_id=run.id,
        plan=plan,
        snapshot_artifact=artifact,
    )
    machine = launch_execution_machine(
        session,
        settings,
        execution_run_id=run.id,
        input_artifact_id=production_input.id,
        idempotency_key=idempotency_key,
        limits=MachineLimits(
            cpus=payload.cpus,
            memory_mb=payload.memory_mb,
            rootfs_gb=payload.rootfs_gb,
            wall_seconds=payload.wall_seconds,
        ),
    )
    session.add(
        ExecutionRunSecurity(
            execution_run_id=run.id,
            execution_plan_id=plan.id,
            snapshot_sha256=artifact.sha256,
            runner_image_digest=machine.image_digest,
            policy_hash=canonical_sha256(
                {
                    "cpus": payload.cpus,
                    "memory_mb": payload.memory_mb,
                    "rootfs_gb": payload.rootfs_gb,
                    "wall_seconds": payload.wall_seconds,
                    "network": "bubblewrap-unshare-all",
                    "inbound_services": [],
                }
            ),
            security_summary={
                "machine_binding": machine.machine_binding,
                "capability_expires_at": machine.capability_expires_at.isoformat(),
                "guest_long_lived_credentials": [],
                "inbound_services": [],
                "network_during_execution": "isolated-bubblewrap-namespace",
            },
        )
    )
    transition_opportunity(
        session,
        opportunity_id=opportunity.id,
        target=OpportunityState.EXECUTING,
        expected_version=opportunity.version,
        idempotency_key=f"{idempotency_key}:executing",
        actor_type="ADMIN",
        actor_id=str(identity.github_user_id),
        request_id=current_request_id(),
        trace_id=current_trace_id(),
        reason="Approved production execution launched on a disposable Fly Machine",
    )
    session.commit()
    return ProductionRunResponse.model_validate(machine)


@router.get("/runs/{run_id}/artifacts", response_model=list[ArtifactResponse])
def list_execution_artifacts(
    run_id: UUID, session: Annotated[Session, Depends(get_session)]
) -> list[ArtifactResponse]:
    if session.get(ExecutionRun, run_id) is None:
        raise NotFoundError("execution run")
    artifacts = session.scalars(
        select(Artifact).where(Artifact.execution_run_id == run_id).order_by(Artifact.created_at)
    ).all()
    return [ArtifactResponse.model_validate(artifact) for artifact in artifacts]


@router.get("/runs/{run_id}/artifacts/{artifact_id}/download")
def download_execution_artifact(
    run_id: UUID,
    artifact_id: UUID,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    artifact = session.get(Artifact, artifact_id)
    if artifact is None or artifact.execution_run_id != run_id:
        raise NotFoundError("artifact")
    content = create_artifact_storage(settings).get(artifact.storage_key)
    if len(content) != artifact.byte_size:
        raise ConflictError("artifact_size_mismatch", "stored artifact size is invalid")
    if hashlib.sha256(content).hexdigest() != artifact.sha256:
        raise ConflictError("artifact_hash_mismatch", "stored artifact hash is invalid")
    return Response(
        content=content,
        media_type=artifact.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{artifact.sha256}.zip"',
            "ETag": f'"sha256:{artifact.sha256}"',
            "Cache-Control": "private, immutable, max-age=31536000",
        },
    )
