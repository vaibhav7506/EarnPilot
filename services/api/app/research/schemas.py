from __future__ import annotations

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class ClaimLabel(StrEnum):
    CONFIRMED = "confirmed"
    CONFLICTED = "conflicted"
    UNCERTAIN = "uncertain"
    INFERENCE = "inference"


class ResearchClaim(BaseModel):
    claim_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,120}$")
    text: str = Field(min_length=1, max_length=4000)
    source_ids: list[UUID] = Field(default_factory=list)
    label: ClaimLabel
    inference: bool = False

    @model_validator(mode="after")
    def validate_inference_label(self) -> ResearchClaim:
        if self.inference != (self.label is ClaimLabel.INFERENCE):
            raise ValueError("inference claims must use the inference label")
        if not self.inference and not self.source_ids:
            raise ValueError("non-inference claims require at least one source")
        return self


class ResearchReport(BaseModel):
    summary: str = Field(min_length=1, max_length=12_000)
    claims: list[ResearchClaim] = Field(min_length=1, max_length=100)
    conflicts: list[str] = Field(default_factory=list, max_length=100)
    uncertainties: list[str] = Field(default_factory=list, max_length=100)
    limitations: list[str] = Field(default_factory=list, max_length=100)
    inferences: list[str] = Field(default_factory=list, max_length=100)
    report_kind: Literal["research"] = "research"

    @model_validator(mode="after")
    def validate_unique_claim_ids(self) -> ResearchReport:
        claim_ids = [claim.claim_id for claim in self.claims]
        if len(claim_ids) != len(set(claim_ids)):
            raise ValueError("research claim IDs must be unique")
        return self
