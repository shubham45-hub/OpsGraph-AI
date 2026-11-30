from pydantic import BaseModel, Field


class JobCreate(BaseModel):

    incident_id: str = Field(
        min_length=1,
        max_length=100
    )