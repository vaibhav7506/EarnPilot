from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.admin_auth import require_admin
from app.core.errors import DomainError
from app.db.session import get_session
from app.learning.service import monthly_learning_report

router = APIRouter(prefix="/learning", tags=["learning"], dependencies=[Depends(require_admin)])


class CohortResponse(BaseModel):
    dimension: str
    value: str
    sample_size: int
    accepted: int
    paid: int
    acceptance_rate: float | None
    mean_absolute_percentage_effort_error: float | None
    mean_absolute_percentage_payout_error: float | None
    mean_absolute_percentage_hourly_rate_error: float | None
    confirmed_payout_inr: float | None
    effective_hourly_rate_inr: float | None


class WeightProposalResponse(BaseModel):
    proposal_hash: str
    sample_size: int
    current_weights: dict[str, int]
    proposed_weights: dict[str, int]
    bounded_adjustments: dict[str, int]
    historical_simulation: dict[str, Any]
    uncertainty: float
    overfitting_risk: Literal["high", "medium", "low"]
    approval_required: bool
    auto_apply: bool
    rollback_path: str


class MonthlyLearningResponse(BaseModel):
    month: str
    generated_at: str
    period_end: str
    recommendation: Literal[
        "CONTINUE",
        "CONTINUE WITH NARROWER SCOPE",
        "ADJUST SCORING",
        "CHANGE PRIMARY SOURCE",
        "FOCUS ON A DIFFERENT TECHNOLOGY",
        "PAUSE AND COLLECT MORE DATA",
        "PIVOT TO OPEN-SOURCE REPUTATION COPILOT",
        "STOP",
    ]
    reasons: list[str]
    metrics: dict[str, int | float | str | None]
    cohorts: list[CohortResponse]
    weight_proposal: WeightProposalResponse | None
    rules: dict[str, int | float | None]
    rules_version: int
    input_hash: str
    historical_scores_mutated: bool
    automatic_weight_application: bool


@router.get(
    "/monthly/{month}",
    operation_id="get_monthly_learning_report",
    response_model=MonthlyLearningResponse,
)
def get_monthly_report(
    month: str, session: Annotated[Session, Depends(get_session)]
) -> MonthlyLearningResponse:
    try:
        return MonthlyLearningResponse.model_validate(monthly_learning_report(session, month))
    except ValueError as exc:
        raise DomainError("invalid_month", str(exc), 422) from exc
