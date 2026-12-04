from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.artifacts.protocol import ArtifactStorage
from app.core.errors import ConflictError, NotFoundError
from app.db.models import (
    ApprovalDecisionEvent,
    ApprovalEnvelope,
    ApprovalRequest,
    Artifact,
    Job,
    JobStatus,
    Opportunity,
    OpportunityState,
)
from app.domain.state_machine import transition_opportunity
from app.submissions.models import ApprovalStatus

SUBMISSION_QUEUE = "github-submissions"


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def approval_payload_hash(envelope: ApprovalEnvelope) -> str:
    canonical = json.dumps(
        {
            "artifact_id": str(envelope.artifact_id),
            "artifact_sha256": envelope.artifact_sha256,
            "target": envelope.target,
            "diff_summary": envelope.diff_summary,
            "permissions": envelope.permissions,
            "risk": envelope.risk,
            "cost": envelope.cost,
            "expires_at": _utc(envelope.expires_at).isoformat(),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def _event(
    session: Session,
    approval: ApprovalRequest,
    *,
    event_type: str,
    previous: str | None,
    current: str,
    actor_id: str,
    idempotency_key: str,
    reason: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ApprovalDecisionEvent:
    sequence = session.scalar(
        select(func.coalesce(func.max(ApprovalDecisionEvent.sequence), 0)).where(
            ApprovalDecisionEvent.approval_request_id == approval.id
        )
    )
    item = ApprovalDecisionEvent(
        approval_request_id=approval.id,
        sequence=int(sequence or 0) + 1,
        event_type=event_type,
        from_status=previous,
        to_status=current,
        actor_type="ADMIN" if actor_id.isdigit() else "SYSTEM",
        actor_id=actor_id,
        reason=reason,
        idempotency_key=idempotency_key,
        metadata_json=metadata or {},
    )
    session.add(item)
    return item


def verified_artifact(
    session: Session, storage: ArtifactStorage, artifact_id: UUID, expected_sha256: str
) -> Artifact:
    artifact = session.get(Artifact, artifact_id)
    if artifact is None:
        raise NotFoundError("artifact")
    if artifact.sha256 != expected_sha256:
        raise ConflictError("artifact_record_changed", "artifact hash no longer matches approval")
    content = storage.get(artifact.storage_key)
    digest = hashlib.sha256(content).hexdigest()
    if len(content) != artifact.byte_size or digest != expected_sha256:
        raise ConflictError(
            "artifact_content_changed", "stored artifact no longer matches approval"
        )
    return artifact


def create_approval(
    session: Session,
    storage: ArtifactStorage,
    *,
    opportunity: Opportunity,
    artifact_id: UUID,
    target: dict[str, Any],
    diff_summary: dict[str, Any],
    permissions: list[str],
    risk: dict[str, Any],
    cost: dict[str, Any],
    expires_at: datetime,
    actor_id: str,
    idempotency_key: str,
    request_id: str,
    trace_id: str,
) -> tuple[ApprovalRequest, ApprovalEnvelope, bool]:
    existing_event = session.scalar(
        select(ApprovalDecisionEvent).where(
            ApprovalDecisionEvent.idempotency_key == idempotency_key
        )
    )
    if existing_event is not None:
        approval = session.get(ApprovalRequest, existing_event.approval_request_id)
        assert approval is not None
        envelope = session.scalar(
            select(ApprovalEnvelope).where(ApprovalEnvelope.approval_request_id == approval.id)
        )
        assert envelope is not None
        return approval, envelope, True
    if opportunity.state != OpportunityState.REVIEW_READY.value:
        raise ConflictError("artifact_not_review_ready", "approval requires REVIEW_READY state")
    now = datetime.now(UTC)
    if expires_at <= now:
        raise ConflictError("invalid_expiration", "approval expiration must be in the future")
    artifact = session.get(Artifact, artifact_id)
    if artifact is None or artifact.execution_run_id is None:
        raise NotFoundError("artifact")
    from app.db.models import ExecutionRun

    execution_run = session.get(ExecutionRun, artifact.execution_run_id)
    if execution_run is None or execution_run.opportunity_id != opportunity.id:
        raise ConflictError(
            "artifact_opportunity_mismatch", "artifact belongs to another opportunity"
        )
    verified_artifact(session, storage, artifact.id, artifact.sha256)
    approval = ApprovalRequest(
        opportunity_id=opportunity.id,
        action_type="GITHUB_PULL_REQUEST",
        immutable_payload_hash="pending",
        status=ApprovalStatus.PENDING.value,
    )
    session.add(approval)
    session.flush()
    envelope = ApprovalEnvelope(
        approval_request_id=approval.id,
        artifact_id=artifact.id,
        artifact_sha256=artifact.sha256,
        target=target,
        diff_summary=diff_summary,
        permissions=permissions,
        risk=risk,
        cost=cost,
        expires_at=expires_at,
    )
    session.add(envelope)
    session.flush()
    approval.immutable_payload_hash = approval_payload_hash(envelope)
    _event(
        session,
        approval,
        event_type="approval.created",
        previous=None,
        current=ApprovalStatus.PENDING.value,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        metadata={"artifact_sha256": artifact.sha256},
    )
    transition_opportunity(
        session,
        opportunity_id=opportunity.id,
        target=OpportunityState.APPROVAL_PENDING,
        expected_version=opportunity.version,
        idempotency_key=f"{idempotency_key}:pending",
        actor_type="ADMIN",
        actor_id=actor_id,
        request_id=request_id,
        trace_id=trace_id,
        reason="Exact artifact submitted for approval review",
    )
    session.flush()
    return approval, envelope, False


def decide_approval(
    session: Session,
    storage: ArtifactStorage,
    *,
    approval_id: UUID,
    approve: bool,
    actor_id: str,
    reason: str | None,
    idempotency_key: str,
    request_id: str,
    trace_id: str,
    now: datetime | None = None,
) -> tuple[ApprovalRequest, ApprovalEnvelope, bool]:
    replay = session.scalar(
        select(ApprovalDecisionEvent).where(
            ApprovalDecisionEvent.approval_request_id == approval_id,
            ApprovalDecisionEvent.idempotency_key == idempotency_key,
        )
    )
    approval = session.scalar(
        select(ApprovalRequest).where(ApprovalRequest.id == approval_id).with_for_update()
    )
    if approval is None:
        raise NotFoundError("approval")
    envelope = session.scalar(
        select(ApprovalEnvelope).where(ApprovalEnvelope.approval_request_id == approval.id)
    )
    assert envelope is not None
    if replay is not None:
        return approval, envelope, True
    current = now or datetime.now(UTC)
    if approval.status != ApprovalStatus.PENDING.value:
        raise ConflictError("approval_not_pending", "approval decision cannot be reused")
    opportunity = session.get(Opportunity, approval.opportunity_id)
    assert opportunity is not None
    if approval_payload_hash(envelope) != approval.immutable_payload_hash:
        approval.status = ApprovalStatus.INVALIDATED.value
        approval.decided_at = current
        envelope.invalidated_at = current
        _event(
            session,
            approval,
            event_type="approval.invalidated",
            previous=ApprovalStatus.PENDING.value,
            current=ApprovalStatus.INVALIDATED.value,
            actor_id="approval-payload-verifier",
            idempotency_key=f"{idempotency_key}:payload-invalidated",
        )
        session.flush()
        return approval, envelope, False
    if _utc(envelope.expires_at) <= current:
        approval.status = ApprovalStatus.EXPIRED.value
        approval.decided_at = current
        _event(
            session,
            approval,
            event_type="approval.expired",
            previous=ApprovalStatus.PENDING.value,
            current=ApprovalStatus.EXPIRED.value,
            actor_id="approval-clock",
            idempotency_key=f"{idempotency_key}:expired",
        )
        transition_opportunity(
            session,
            opportunity_id=opportunity.id,
            target=OpportunityState.REJECTED,
            expected_version=opportunity.version,
            idempotency_key=f"{idempotency_key}:opportunity-expired",
            actor_type="SYSTEM",
            actor_id="approval-clock",
            request_id=request_id,
            trace_id=trace_id,
            reason="Approval expired before confirmation",
        )
        session.flush()
        return approval, envelope, False
    try:
        verified_artifact(session, storage, envelope.artifact_id, envelope.artifact_sha256)
    except ConflictError:
        approval.status = ApprovalStatus.INVALIDATED.value
        approval.decided_at = current
        envelope.invalidated_at = current
        _event(
            session,
            approval,
            event_type="approval.invalidated",
            previous=ApprovalStatus.PENDING.value,
            current=ApprovalStatus.INVALIDATED.value,
            actor_id="artifact-verifier",
            idempotency_key=f"{idempotency_key}:invalidated",
        )
        transition_opportunity(
            session,
            opportunity_id=opportunity.id,
            target=OpportunityState.REJECTED,
            expected_version=opportunity.version,
            idempotency_key=f"{idempotency_key}:opportunity-invalidated",
            actor_type="SYSTEM",
            actor_id="artifact-verifier",
            request_id=request_id,
            trace_id=trace_id,
            reason="Approval invalidated because artifact evidence changed",
        )
        session.flush()
        return approval, envelope, False

    target_status = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
    approval.status = target_status.value
    approval.decided_at = current
    approval.decision_reason = reason
    _event(
        session,
        approval,
        event_type="approval.approved" if approve else "approval.rejected",
        previous=ApprovalStatus.PENDING.value,
        current=target_status.value,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        reason=reason,
    )
    transition_opportunity(
        session,
        opportunity_id=opportunity.id,
        target=OpportunityState.APPROVED if approve else OpportunityState.REJECTED,
        expected_version=opportunity.version,
        idempotency_key=f"{idempotency_key}:opportunity",
        actor_type="ADMIN",
        actor_id=actor_id,
        request_id=request_id,
        trace_id=trace_id,
        reason=reason or ("Exact artifact approved" if approve else "Artifact rejected"),
    )
    if approve:
        session.add(
            Job(
                queue_name=SUBMISSION_QUEUE,
                job_type="github.pull_request",
                payload={"approval_request_id": str(approval.id)},
                status=JobStatus.PENDING.value,
                idempotency_key=f"approval:{approval.id}",
                max_attempts=1,
            )
        )
    session.flush()
    return approval, envelope, False


def record_execution(
    session: Session,
    *,
    approval: ApprovalRequest,
    success: bool,
    actor_id: str,
    idempotency_key: str,
    metadata: dict[str, Any],
) -> None:
    previous = approval.status
    target = ApprovalStatus.EXECUTED if success else ApprovalStatus.EXECUTION_FAILED
    approval.status = target.value
    envelope = session.scalar(
        select(ApprovalEnvelope).where(ApprovalEnvelope.approval_request_id == approval.id)
    )
    assert envelope is not None
    envelope.executed_at = datetime.now(UTC)
    _event(
        session,
        approval,
        event_type="approval.executed" if success else "approval.execution_failed",
        previous=previous,
        current=target.value,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        metadata=metadata,
    )


def record_preflight_failure(
    session: Session,
    *,
    approval: ApprovalRequest,
    error_code: str,
    actor_id: str,
    idempotency_key: str,
) -> None:
    previous = approval.status
    if error_code == "approval_expired":
        target = ApprovalStatus.EXPIRED
        event_type = "approval.expired"
    elif error_code in {
        "artifact_content_changed",
        "artifact_record_changed",
        "approval_payload_changed",
    }:
        target = ApprovalStatus.INVALIDATED
        event_type = "approval.invalidated"
    else:
        target = ApprovalStatus.EXECUTION_FAILED
        event_type = "approval.execution_failed"
    approval.status = target.value
    envelope = session.scalar(
        select(ApprovalEnvelope).where(ApprovalEnvelope.approval_request_id == approval.id)
    )
    assert envelope is not None
    if target is ApprovalStatus.INVALIDATED:
        envelope.invalidated_at = datetime.now(UTC)
    _event(
        session,
        approval,
        event_type=event_type,
        previous=previous,
        current=target.value,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        metadata={"error_code": error_code},
    )
