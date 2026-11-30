
from pydantic import BaseModel, Field


class EvidenceClaim(BaseModel):

    claim: str

    evidence_ids: list[str] = Field(
        min_length=1
    )


class GroundedRCA(BaseModel):

    probable_root_cause: str

    confidence: float = Field(
        ge=0,
        le=1
    )

    supporting_claims: list[EvidenceClaim]

    knowledge_evidence_ids: list[str]

    diagnostic_steps: list[str]

    recommended_resolution: list[str]

    missing_evidence: list[str]

    requires_human_review: bool = True
