
from typing import Literal

from pydantic import BaseModel, Field


class Evidence(BaseModel):

    evidence_id: str

    source: Literal["log", "monitoring"]

    description: str


class RootCauseAnalysis(BaseModel):

    probable_root_cause: str = Field(
        min_length=1
    )

    evidence_ids: list[str] = Field(
        default_factory=list
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0
    )

    diagnostic_steps: list[str] = Field(
        default_factory=list
    )

    recovery_plan: list[str] = Field(
        default_factory=list
    )

    missing_information: list[str] = Field(
        default_factory=list
    )
