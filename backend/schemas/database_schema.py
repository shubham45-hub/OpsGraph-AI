
from typing import Literal

from pydantic import BaseModel, Field


class IncidentCreate(BaseModel):

    service_name: str = Field(
        min_length=1,
        max_length=100
    )

    logs: str = Field(
        min_length=1,
        max_length=12000
    )


class IncidentUpdate(BaseModel):

    status: Literal[
        "RESOLVED",
        "CLOSED"
    ]

    reason: str = Field(
        min_length=5,
        max_length=500
    )
