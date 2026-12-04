from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import OpportunityState


class OpportunityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    external_id: str
    title: str
    canonical_url: str
    organization: str | None
    repository: str | None
    state: OpportunityState
    version: int
    normalized_data: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class OpportunityPage(BaseModel):
    items: list[OpportunityResponse]
    next_cursor: str | None


class TransitionRequest(BaseModel):
    target_state: OpportunityState
    expected_version: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=2000)


class TransitionResponse(BaseModel):
    opportunity: OpportunityResponse
    audit_event_id: UUID
    replayed: bool


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sequence: int
    event_type: str
    actor_type: str
    actor_id: str
    from_state: OpportunityState | None
    to_state: OpportunityState | None
    payload: dict[str, Any]
    request_id: str
    trace_id: str
    occurred_at: datetime


class AuditHistoryResponse(BaseModel):
    items: list[AuditEventResponse]


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any]
    request_id: str
    trace_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody
