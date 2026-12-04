from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.artifacts.r2 import R2ArtifactStorage, R2StorageError
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError
from app.db.models import Artifact, ExecutionRun
from app.execution.models import ExecutionPlan
from app.production.capabilities import (
    capability_fingerprint,
    issue_capability,
    verify_capability,
)
from app.production.fly import FlyMachinesClient, MachineLimits
from app.production.models import RunnerMachine, RunnerMachineStatus


def _runner_dependencies(
    settings: Settings,
) -> tuple[R2ArtifactStorage, FlyMachinesClient, str]:
    if not settings.production_runner_enabled:
        raise ConflictError("production_runner_disabled", "Production runner is disabled")
    assert settings.r2_account_id
    assert settings.r2_bucket
    assert settings.r2_access_key_id
    assert settings.r2_secret_access_key
    assert settings.fly_api_token
    assert settings.runner_capability_secret
    return (
        R2ArtifactStorage(
            account_id=settings.r2_account_id,
            bucket=settings.r2_bucket,
            access_key_id=settings.r2_access_key_id,
            secret_access_key=settings.r2_secret_access_key.get_secret_value(),
        ),
        FlyMachinesClient(settings.fly_api_token.get_secret_value()),
        settings.runner_capability_secret.get_secret_value(),
    )


def _cost_used(session: Session, since: datetime) -> Decimal:
    value = session.scalar(
        select(func.coalesce(func.sum(RunnerMachine.estimated_cost_usd), 0)).where(
            RunnerMachine.created_at >= since
        )
    )
    return Decimal(str(value or 0))


def enforce_runner_budget(session: Session, settings: Settings, estimate: Decimal) -> None:
    now = datetime.now(UTC)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = day_start.replace(day=1)
    if _cost_used(session, day_start) + estimate > Decimal(str(settings.runner_daily_budget_usd)):
        raise ConflictError("runner_daily_budget_exceeded", "Daily runner budget is exhausted")
    if _cost_used(session, month_start) + estimate > Decimal(
        str(settings.runner_monthly_budget_usd)
    ):
        raise ConflictError("runner_monthly_budget_exceeded", "Monthly runner budget is exhausted")


def prepare_production_input(
    session: Session,
    settings: Settings,
    *,
    execution_run_id: UUID,
    plan: ExecutionPlan,
    snapshot_artifact: Artifact,
    storage: R2ArtifactStorage | None = None,
) -> Artifact:
    configured_storage, _fly, _secret = _runner_dependencies(settings)
    storage = storage or configured_storage
    if snapshot_artifact.storage_provider != "r2":
        raise ConflictError("production_input_not_r2", "Production snapshot must be stored in R2")
    snapshot = storage.get(snapshot_artifact.storage_key)
    if len(snapshot) != snapshot_artifact.byte_size:
        raise ConflictError("snapshot_size_mismatch", "Production snapshot size is invalid")
    if hashlib.sha256(snapshot).hexdigest() != plan.snapshot_sha256:
        raise ConflictError("snapshot_hash_mismatch", "Production snapshot hash is invalid")
    manifest = {
        "format": "earnpilot.production-input.v1",
        "execution_plan_id": str(plan.id),
        "snapshot_sha256": plan.snapshot_sha256,
        "commands": plan.commands,
        "timeout_seconds": 120,
    }
    output = io.BytesIO()
    entries = {
        "changes.diff": plan.proposed_patch.encode(),
        "plan.md": plan.plan_markdown.encode(),
        "runner-manifest.json": json.dumps(
            manifest, sort_keys=True, separators=(",", ":")
        ).encode(),
        "snapshot.tar": snapshot,
    }
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, entries[name])
    content = output.getvalue()
    digest = hashlib.sha256(content).hexdigest()
    key = f"production/runs/temporary/{execution_run_id}/input-{digest}.zip"
    existing = session.scalar(
        select(Artifact).where(Artifact.storage_key == key, Artifact.sha256 == digest)
    )
    if existing is not None:
        return existing
    storage.put(key, content)
    artifact = Artifact(
        execution_run_id=execution_run_id,
        storage_provider="r2",
        storage_key=key,
        sha256=digest,
        byte_size=len(content),
        media_type="application/zip",
    )
    session.add(artifact)
    session.flush()
    return artifact


def launch_execution_machine(
    session: Session,
    settings: Settings,
    *,
    execution_run_id: UUID,
    input_artifact_id: UUID,
    idempotency_key: str,
    limits: MachineLimits | None = None,
    storage: R2ArtifactStorage | None = None,
    fly: FlyMachinesClient | None = None,
    now: datetime | None = None,
) -> RunnerMachine:
    moment = now or datetime.now(UTC)
    replay = session.scalar(
        select(RunnerMachine).where(RunnerMachine.idempotency_key == idempotency_key)
    )
    if replay is not None:
        return replay
    run = session.get(ExecutionRun, execution_run_id)
    artifact = session.get(Artifact, input_artifact_id)
    if run is None:
        raise NotFoundError("execution run")
    if artifact is None:
        raise NotFoundError("input artifact")
    if artifact.storage_provider != "r2":
        raise ConflictError("production_input_not_r2", "Production runner input must be in R2")
    configured_storage, configured_fly, secret = _runner_dependencies(settings)
    storage = storage or configured_storage
    fly = fly or configured_fly
    selected_limits = limits or MachineLimits()
    # Conservative configured estimate; reconciliation records actual runtime later.
    estimate = Decimal("0.001000")
    enforce_runner_budget(session, settings, estimate)
    binding = f"earnpilot-run-{uuid4().hex[:20]}"
    output_key = f"production/runs/{execution_run_id}/result.zip"
    token, capability = issue_capability(
        secret,
        run_id=str(execution_run_id),
        machine_id=binding,
        stage="execute",
        input_key=artifact.storage_key,
        input_sha256=artifact.sha256,
        output_key=output_key,
        now=moment,
    )
    assert settings.fly_runner_app
    assert settings.fly_runner_region
    assert settings.fly_runner_image_digest
    assert settings.public_api_base_url
    record = RunnerMachine(
        execution_run_id=execution_run_id,
        idempotency_key=idempotency_key,
        fly_app=settings.fly_runner_app,
        machine_binding=binding,
        stage="execute",
        status=RunnerMachineStatus.CREATING.value,
        image_digest=settings.fly_runner_image_digest,
        region=settings.fly_runner_region,
        capability_fingerprint=capability_fingerprint(token),
        capability_expires_at=datetime.fromtimestamp(capability.expires_at, UTC),
        input_storage_key=artifact.storage_key,
        input_sha256=artifact.sha256,
        output_storage_key=output_key,
        cpus=selected_limits.cpus,
        memory_mb=selected_limits.memory_mb,
        rootfs_gb=selected_limits.rootfs_gb,
        wall_seconds=selected_limits.wall_seconds,
        estimated_cost_usd=estimate,
        expires_at=moment + timedelta(seconds=selected_limits.wall_seconds + 120),
    )
    session.add(record)
    session.flush()
    response = fly.create_runner(
        app=settings.fly_runner_app,
        region=settings.fly_runner_region,
        image_digest=settings.fly_runner_image_digest,
        machine_name=binding,
        capability=token,
        api_base_url=settings.public_api_base_url,
        stage="execute",
        limits=selected_limits,
    )
    machine_id = response.get("id")
    if not isinstance(machine_id, str) or not machine_id:
        raise RuntimeError("Fly Machines API did not return a machine ID")
    record.fly_machine_id = machine_id
    record.status = RunnerMachineStatus.RUNNING.value
    record.started_at = moment
    run.status = "EXECUTING"
    run.started_at = moment
    session.flush()
    return record


def bootstrap_runner(
    session: Session,
    settings: Settings,
    *,
    token: str,
    now: datetime | None = None,
) -> dict[str, str | int]:
    moment = now or datetime.now(UTC)
    storage, _fly, secret = _runner_dependencies(settings)
    capability = verify_capability(secret, token, now=moment)
    record = session.scalar(
        select(RunnerMachine)
        .where(
            RunnerMachine.machine_binding == capability.machine_id,
            RunnerMachine.capability_fingerprint == capability_fingerprint(token),
        )
        .with_for_update()
    )
    if record is None:
        raise ConflictError("runner_capability_unknown", "Runner capability is not recognized")
    if record.capability_used_at is not None:
        raise ConflictError("runner_capability_reused", "Runner capability is single use")
    if record.status != RunnerMachineStatus.RUNNING.value:
        raise ConflictError("runner_machine_not_running", "Runner machine is not active")
    record.capability_used_at = moment
    session.flush()
    return {
        "run_id": capability.run_id,
        "stage": capability.stage,
        "input_url": storage.presign("GET", capability.input_key, expires_seconds=300, now=moment),
        "input_sha256": capability.input_sha256,
        "output_url": storage.presign(
            "PUT", capability.output_key, expires_seconds=300, now=moment
        ),
        "expires_at": capability.expires_at,
    }


def reap_expired_machines(
    session: Session,
    settings: Settings,
    *,
    fly: FlyMachinesClient | None = None,
    now: datetime | None = None,
) -> tuple[int, int]:
    moment = now or datetime.now(UTC)
    _storage, configured_fly, _secret = _runner_dependencies(settings)
    fly = fly or configured_fly
    candidates = session.scalars(
        select(RunnerMachine)
        .where(
            RunnerMachine.status.in_(
                [
                    RunnerMachineStatus.CREATING.value,
                    RunnerMachineStatus.RUNNING.value,
                    RunnerMachineStatus.FAILED.value,
                    RunnerMachineStatus.REAP_FAILED.value,
                ]
            ),
            RunnerMachine.expires_at <= moment,
        )
        .with_for_update(skip_locked=True)
    ).all()
    destroyed = 0
    failed = 0
    for record in candidates:
        if record.fly_machine_id is None:
            record.status = RunnerMachineStatus.REAP_FAILED.value
            record.last_error = "machine ID was never recorded"
            failed += 1
            continue
        record.status = RunnerMachineStatus.DESTROYING.value
        record.destroy_attempts += 1
        try:
            fly.destroy(record.fly_app, record.fly_machine_id)
        except Exception as exc:
            record.status = RunnerMachineStatus.REAP_FAILED.value
            record.last_error = f"destroy failed: {type(exc).__name__}"[:8000]
            failed += 1
        else:
            record.status = RunnerMachineStatus.DESTROYED.value
            record.destroyed_at = moment
            record.finished_at = record.finished_at or moment
            record.last_error = None
            destroyed += 1
    session.flush()
    return destroyed, failed


def collect_machine_results(
    session: Session,
    settings: Settings,
    *,
    storage: R2ArtifactStorage | None = None,
    fly: FlyMachinesClient | None = None,
    now: datetime | None = None,
) -> tuple[int, int]:
    moment = now or datetime.now(UTC)
    configured_storage, configured_fly, _secret = _runner_dependencies(settings)
    storage = storage or configured_storage
    fly = fly or configured_fly
    candidates = session.scalars(
        select(RunnerMachine)
        .where(
            RunnerMachine.status == RunnerMachineStatus.RUNNING.value,
            RunnerMachine.capability_used_at.is_not(None),
        )
        .with_for_update(skip_locked=True)
    ).all()
    collected = 0
    failed = 0
    for record in candidates:
        try:
            content = storage.get(record.output_storage_key)
        except R2StorageError as exc:
            if exc.status_code == 404:
                continue
            raise
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                names = archive.namelist()
                if (
                    "result.json" not in names
                    or len(names) != len(set(names))
                    or any(
                        name.startswith("/") or ".." in name.replace("\\", "/").split("/")
                        for name in names
                    )
                ):
                    raise ValueError("unexpected result bundle contents")
                payload = json.loads(archive.read("result.json"))
            if payload.get("run_id") != str(record.execution_run_id):
                raise ValueError("result run ID mismatch")
            status = payload.get("status")
            if status not in {"REVIEW_READY", "EXECUTION_FAILED"}:
                raise ValueError("result status is invalid")
            sha256 = hashlib.sha256(content).hexdigest()
            existing = session.scalar(
                select(Artifact).where(
                    Artifact.storage_key == record.output_storage_key,
                    Artifact.sha256 == sha256,
                )
            )
            if existing is None:
                session.add(
                    Artifact(
                        execution_run_id=record.execution_run_id,
                        storage_provider="r2",
                        storage_key=record.output_storage_key,
                        sha256=sha256,
                        byte_size=len(content),
                        media_type="application/zip",
                    )
                )
            run = session.get(ExecutionRun, record.execution_run_id)
            if run is None:
                raise ValueError("execution run disappeared")
            run.status = str(status)
            run.finished_at = moment
            run.result_summary = {
                "artifact_sha256": sha256,
                "machine_id": record.fly_machine_id,
                "image_digest": record.image_digest,
                "external_actions": 0,
            }
            usage = payload.get("resource_usage")
            record.resource_usage = usage if isinstance(usage, dict) else {}
            record.status = (
                RunnerMachineStatus.SUCCEEDED.value
                if status == "REVIEW_READY"
                else RunnerMachineStatus.FAILED.value
            )
            record.finished_at = moment
            if record.fly_machine_id is None:
                raise ValueError("machine ID was not recorded")
            fly.destroy(record.fly_app, record.fly_machine_id)
            record.status = RunnerMachineStatus.DESTROYED.value
            record.destroyed_at = moment
            record.destroy_attempts += 1
            collected += 1
        except Exception as exc:
            record.status = RunnerMachineStatus.FAILED.value
            record.last_error = f"collection failed: {type(exc).__name__}"[:8000]
            failed += 1
    session.flush()
    return collected, failed
