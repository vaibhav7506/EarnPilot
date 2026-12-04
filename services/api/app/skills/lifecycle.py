from __future__ import annotations

from collections.abc import Callable, Mapping
from enum import StrEnum
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import current_request_id, current_trace_id
from app.db.models import AuditEvent, SkillRun


class LifecycleStage(StrEnum):
    DISCOVER = "discover"
    NORMALIZE = "normalize"
    CHECK_ELIGIBILITY = "checkEligibility"
    SCORE = "score"
    PLAN = "plan"
    EXECUTE = "execute"
    TRACK = "track"


STAGES = tuple(LifecycleStage)
StageHandler = Callable[[Session, dict[str, Any]], Mapping[str, Any] | None]


def run_lifecycle(
    session: Session,
    *,
    skill_run: SkillRun,
    handlers: Mapping[LifecycleStage, StageHandler],
    initial_context: dict[str, Any],
) -> dict[str, Any]:
    if set(handlers) != set(STAGES):
        raise ValueError("skill plugin must implement the complete shared lifecycle")
    context = dict(initial_context)
    skill_run.status = "RUNNING"
    for sequence, stage in enumerate(STAGES, start=1):
        update = handlers[stage](session, context)
        if update:
            context.update(update)
        session.add(
            AuditEvent(
                opportunity_id=skill_run.opportunity_id,
                sequence=sequence,
                scope=f"skill-run:{skill_run.id}",
                event_type=f"skill.{stage.value}.completed",
                actor_type="SYSTEM",
                actor_id=skill_run.skill_name,
                idempotency_key=f"{skill_run.input_hash}:{stage.value}",
                payload={
                    "skill_run_id": str(skill_run.id),
                    "skill_name": skill_run.skill_name,
                    "stage": stage.value,
                    "context_keys": sorted(context),
                },
                request_id=current_request_id(),
                trace_id=current_trace_id(),
            )
        )
        session.flush()
    skill_run.status = "SUCCEEDED"
    skill_run.result = {
        "lifecycle": [stage.value for stage in STAGES],
        "task_id": context.get("task_id"),
        "execution_run_id": context.get("execution_run_id"),
        "artifact_id": context.get("artifact_id"),
        "artifact_sha256": context.get("artifact_sha256"),
    }
    session.flush()
    return context
