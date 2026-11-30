
from typing import Literal

from pydantic import BaseModel, Field


class KnowledgeSearch(BaseModel):

    query: str = Field(
        min_length=1,
        max_length=2000
    )

    top_k: int = Field(
        default=4,
        ge=1,
        le=10
    )

    source_type: Literal[
        "runbooks",
        "sops",
        "documents",
        "historical_incident"
    ] | None = None
