from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.schemas import ErrorResponse
from app.core.errors import NotFoundError
from app.db.models import EligibilityDecision, Opportunity
from app.db.session import get_session
from app.scoring.models import EligibilityEvidence, LLMRequestLog, ScoringRun

router = APIRouter(prefix="/opportunities", tags=["scoring"])


class EligibilityEvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    reason_code: str
    fact_status: str
    source_snapshot_id: UUID | None
    evidence_path: str
    evidence_value: Any
    explanation: str


class EligibilityResponse(BaseModel):
    id: UUID
    eligible: bool
    reason_code: str
    explanation: str
    evidence: dict[str, Any]
    facts: list[EligibilityEvidenceResponse]


class ScoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    status: str
    input_snapshot_hash: str
    rubric_version: str
    selected_provider: str | None
    selected_model: str | None
    validated_output: dict[str, Any] | None
    uncertainty: Decimal | None
    risk_flags: list[str]
    created_at: datetime
    finished_at: datetime | None


class CostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    attempt_number: int
    provider: str
    model: str
    status: str
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int
    duration_ms: int
    pricing_snapshot_ids: list[str]
    estimated_cost_usd: Decimal
    fallback_reason: str | None
    error_code: str | None
    requested_at: datetime


def _require_opportunity(session: Session, opportunity_id: UUID) -> None:
    if session.get(Opportunity, opportunity_id) is None:
        raise NotFoundError("opportunity")


@router.get(
    "/{opportunity_id}/eligibility",
    operation_id="get_opportunity_eligibility",
    response_model=EligibilityResponse,
    responses={404: {"model": ErrorResponse}},
)
def eligibility(
    opportunity_id: UUID, session: Annotated[Session, Depends(get_session)]
) -> EligibilityResponse:
    _require_opportunity(session, opportunity_id)
    decision = session.scalar(
        select(EligibilityDecision)
        .where(EligibilityDecision.opportunity_id == opportunity_id)
        .order_by(EligibilityDecision.created_at.desc())
        .limit(1)
    )
    if decision is None:
        raise NotFoundError("eligibility decision")
    facts = list(
        session.scalars(
            select(EligibilityEvidence)
            .where(EligibilityEvidence.eligibility_decision_id == decision.id)
            .order_by(EligibilityEvidence.created_at, EligibilityEvidence.id)
        )
    )
    return EligibilityResponse(
        id=decision.id,
        eligible=decision.eligible,
        reason_code=decision.reason_code,
        explanation=decision.explanation,
        evidence=decision.evidence,
        facts=[EligibilityEvidenceResponse.model_validate(x) for x in facts],
    )


@router.get(
    "/{opportunity_id}/scores/latest",
    operation_id="get_latest_opportunity_score",
    response_model=ScoreResponse,
    responses={404: {"model": ErrorResponse}},
)
def latest_score(
    opportunity_id: UUID, session: Annotated[Session, Depends(get_session)]
) -> ScoringRun:
    _require_opportunity(session, opportunity_id)
    run = session.scalar(
        select(ScoringRun)
        .where(ScoringRun.opportunity_id == opportunity_id)
        .order_by(ScoringRun.created_at.desc(), ScoringRun.id.desc())
        .limit(1)
    )
    if run is None:
        raise NotFoundError("scoring run")
    return run


@router.get(
    "/{opportunity_id}/costs",
    operation_id="list_opportunity_scoring_costs",
    response_model=list[CostResponse],
    responses={404: {"model": ErrorResponse}},
)
def costs(
    opportunity_id: UUID, session: Annotated[Session, Depends(get_session)]
) -> list[LLMRequestLog]:
    _require_opportunity(session, opportunity_id)
    return list(
        session.scalars(
            select(LLMRequestLog)
            .where(LLMRequestLog.opportunity_id == opportunity_id)
            .order_by(LLMRequestLog.requested_at, LLMRequestLog.attempt_number)
        )
    )
