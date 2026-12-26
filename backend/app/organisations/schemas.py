import uuid
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class Role(StrEnum):
    OWNER = "owner"
    ANALYST = "analyst"
    VIEWER = "viewer"


class OrganisationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=80)

    @field_validator("name")
    @classmethod
    def printable(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2 or not value.isprintable():
            raise ValueError("name needs at least two visible characters")
        return value


class OrganisationOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    role: Role


class MemberAdd(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    role: Role


class MemberUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role


class MemberOut(BaseModel):
    user_id: uuid.UUID
    email: str
    role: Role
