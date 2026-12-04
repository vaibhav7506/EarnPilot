from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.schemas import ErrorResponse
from app.core.errors import NotFoundError
from app.db.models import SourceAdapter
from app.db.session import get_session
from app.sources.discovery import ADAPTER_NAME
from app.sources.models import SourceHealth, SourcePollRun

router = APIRouter(prefix="/sources", tags=["sources"])


class SourceHealthResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: str
    status: str
    last_attempt_at: datetime | None
    last_success_at: datetime | None
    last_failure_at: datetime | None
    consecutive_failures: int
    last_error_code: str | None
    rate_limit_remaining: int | None
    rate_limit_reset_at: datetime | None


class SourcePollSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    started_at: datetime
    finished_at: datetime | None
    page_count: int
    item_count: int
    inserted_count: int
    updated_count: int
    stale_count: int
    snapshot_count: int


class SourceStatusResponse(BaseModel):
    health: SourceHealthResponse
    last_poll: SourcePollSummary | None


@router.get(
    "/github/status",
    operation_id="get_github_source_status",
    response_model=SourceStatusResponse,
    responses={404: {"model": ErrorResponse}},
)
def github_source_status(
    session: Annotated[Session, Depends(get_session)],
) -> SourceStatusResponse:
    adapter = session.scalar(select(SourceAdapter).where(SourceAdapter.name == ADAPTER_NAME))
    if adapter is None:
        raise NotFoundError("GitHub source adapter")
    health = session.get(SourceHealth, adapter.id)
    if health is None:
        raise NotFoundError("GitHub source health")
    last_poll = session.scalar(
        select(SourcePollRun)
        .where(SourcePollRun.source_adapter_id == adapter.id)
        .order_by(SourcePollRun.started_at.desc())
        .limit(1)
    )
    return SourceStatusResponse(
        health=SourceHealthResponse(
            source="github",
            status=health.status,
            last_attempt_at=health.last_attempt_at,
            last_success_at=health.last_success_at,
            last_failure_at=health.last_failure_at,
            consecutive_failures=health.consecutive_failures,
            last_error_code=health.last_error_code,
            rate_limit_remaining=health.rate_limit_remaining,
            rate_limit_reset_at=health.rate_limit_reset_at,
        ),
        last_poll=SourcePollSummary.model_validate(last_poll) if last_poll else None,
    )
