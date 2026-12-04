from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import Select, and_, func, or_, select, text
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.db.models import Job, JobStatus


def queue_depths(session: Session) -> dict[str, dict[str, int]]:
    rows = session.execute(
        select(Job.queue_name, Job.status, func.count()).group_by(Job.queue_name, Job.status)
    )
    result: dict[str, dict[str, int]] = {}
    for queue_name, status, count in rows:
        result.setdefault(str(queue_name), {})[str(status)] = int(count)
    return result


def claim_statement(queue_name: str, now: datetime) -> Select[tuple[Job]]:
    """Build the row-locking half of a PostgreSQL lease claim."""
    return (
        select(Job)
        .where(
            Job.queue_name == queue_name,
            Job.status.in_([JobStatus.PENDING.value, JobStatus.RETRY.value]),
            Job.available_at <= now,
            or_(Job.lease_expires_at.is_(None), Job.lease_expires_at < now),
        )
        .order_by(Job.priority.desc(), Job.available_at, Job.created_at)
        .with_for_update(skip_locked=True)
        .limit(1)
    )


def claim_job(
    session: Session,
    *,
    queue_name: str,
    worker_id: str,
    lease_seconds: int = 60,
    now: datetime | None = None,
) -> Job | None:
    claimed_at = now or datetime.now(UTC)
    lock_acquired = session.scalar(
        text("SELECT pg_try_advisory_xact_lock(hashtext(:queue_name))"),
        {"queue_name": queue_name},
    )
    if not lock_acquired:
        return None
    job = session.scalar(claim_statement(queue_name, claimed_at))
    if job is None:
        return None
    job.status = JobStatus.RUNNING.value
    job.lease_owner = worker_id
    job.lease_expires_at = claimed_at + timedelta(seconds=lease_seconds)
    job.heartbeat_at = claimed_at
    job.attempts += 1
    session.flush()
    return job


def heartbeat_job(
    session: Session,
    *,
    job_id: UUID,
    worker_id: str,
    lease_seconds: int = 60,
    now: datetime | None = None,
) -> Job:
    heartbeat_at = now or datetime.now(UTC)
    job = session.scalar(select(Job).where(Job.id == job_id).with_for_update())
    if job is None:
        raise NotFoundError("job")
    if job.status != JobStatus.RUNNING.value or job.lease_owner != worker_id:
        raise ConflictError("lease_not_owned", "job lease is not owned by this worker")
    if job.lease_expires_at is None or job.lease_expires_at < heartbeat_at:
        raise ConflictError("lease_expired", "job lease has expired")
    job.heartbeat_at = heartbeat_at
    job.lease_expires_at = heartbeat_at + timedelta(seconds=lease_seconds)
    session.flush()
    return job


def fail_job(
    session: Session,
    *,
    job_id: UUID,
    worker_id: str,
    error: str,
    retry_delay_seconds: int = 30,
    now: datetime | None = None,
) -> Job:
    failed_at = now or datetime.now(UTC)
    job = session.scalar(select(Job).where(Job.id == job_id).with_for_update())
    if job is None:
        raise NotFoundError("job")
    if job.status != JobStatus.RUNNING.value or job.lease_owner != worker_id:
        raise ConflictError("lease_not_owned", "job lease is not owned by this worker")
    job.last_error = error[:8000]
    job.lease_owner = None
    job.lease_expires_at = None
    job.heartbeat_at = None
    if job.attempts >= job.max_attempts:
        job.status = JobStatus.DEAD_LETTER.value
        job.completed_at = failed_at
    else:
        job.status = JobStatus.RETRY.value
        job.available_at = failed_at + timedelta(seconds=retry_delay_seconds)
    session.flush()
    return job


def complete_job(
    session: Session, *, job_id: UUID, worker_id: str, now: datetime | None = None
) -> Job:
    completed_at = now or datetime.now(UTC)
    job = session.scalar(select(Job).where(Job.id == job_id).with_for_update())
    if job is None:
        raise NotFoundError("job")
    if job.status != JobStatus.RUNNING.value or job.lease_owner != worker_id:
        raise ConflictError("lease_not_owned", "job lease is not owned by this worker")
    job.status = JobStatus.SUCCEEDED.value
    job.completed_at = completed_at
    job.lease_owner = None
    job.lease_expires_at = None
    session.flush()
    return job


def reclaim_expired_jobs(session: Session, *, now: datetime | None = None) -> int:
    current = now or datetime.now(UTC)
    jobs = session.scalars(
        select(Job)
        .where(
            and_(
                Job.status == JobStatus.RUNNING.value,
                Job.lease_expires_at.is_not(None),
                Job.lease_expires_at < current,
            )
        )
        .with_for_update(skip_locked=True)
    ).all()
    for job in jobs:
        job.lease_owner = None
        job.lease_expires_at = None
        job.heartbeat_at = None
        if job.attempts >= job.max_attempts:
            job.status = JobStatus.DEAD_LETTER.value
            job.completed_at = current
        else:
            job.status = JobStatus.RETRY.value
            job.available_at = current
    session.flush()
    return len(jobs)
