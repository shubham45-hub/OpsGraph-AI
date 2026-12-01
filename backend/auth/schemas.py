from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

from auth.permissions import Permission, Role


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=254)
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def canonical_email(cls, email: str) -> str:
        return email.casefold()


class Registration(Credentials):
    password: SecretStr = Field(min_length=8, max_length=128)


class BootstrapCredentials(Credentials):
    password: SecretStr = Field(min_length=15, max_length=128)


class UserPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal[Role.VIEWER, Role.L1, Role.L2]
    enabled: bool = Field(strict=True)


class PublicUser(BaseModel):
    id: UUID
    email: str
    role: Role
    enabled: bool


class SessionView(BaseModel):
    user: PublicUser
    permissions: list[Permission]
    expires_at: int
    expires_in: float
    cloud_demo: bool = False


class AuditEntry(BaseModel):
    id: int
    at: int
    event: str
    actor_id: UUID | None
    target_id: UUID | None
    action: str | None
