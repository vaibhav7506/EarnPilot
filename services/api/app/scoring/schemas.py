from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DimensionScore(BaseModel):
    model_config = ConfigDict(extra="forbid")
    score: int = Field(ge=0)
    rationale: str = Field(min_length=1, max_length=2000)
    evidence_ids: list[UUID] = Field(min_length=1)
    uncertainty: Decimal = Field(ge=0, le=1)


class EffortRange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    low: Decimal = Field(ge=0)
    likely: Decimal = Field(ge=0)
    high: Decimal = Field(ge=0)

    @model_validator(mode="after")
    def ordered(self) -> EffortRange:
        if not self.low <= self.likely <= self.high:
            raise ValueError("effort must satisfy low <= likely <= high")
        return self


class ExpectedValue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: Decimal = Field(ge=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    basis: str = Field(min_length=1, max_length=1000)


class ScoringOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skill_stack_match: DimensionScore
    task_clarity: DimensionScore
    competition_claim_status: DimensionScore
    estimated_payout: DimensionScore
    estimated_effort: DimensionScore
    maintainer_responsiveness: DimensionScore
    payment_confidence: DimensionScore
    effort_hours: EffortRange
    expected_value: ExpectedValue
    overall_uncertainty: Decimal = Field(ge=0, le=1)
    risk_flags: list[str]

    @model_validator(mode="after")
    def enforce_rubric_maxima(self) -> ScoringOutput:
        maxima = {
            "skill_stack_match": 20,
            "task_clarity": 15,
            "competition_claim_status": 20,
            "estimated_payout": 15,
            "estimated_effort": 15,
            "maintainer_responsiveness": 10,
            "payment_confidence": 5,
        }
        for name, maximum in maxima.items():
            if getattr(self, name).score > maximum:
                raise ValueError(f"{name} exceeds rubric maximum {maximum}")
        return self

    def total_score(self) -> int:
        return sum(
            getattr(self, name).score
            for name in (
                "skill_stack_match",
                "task_clarity",
                "competition_claim_status",
                "estimated_payout",
                "estimated_effort",
                "maintainer_responsiveness",
                "payment_confidence",
            )
        )
