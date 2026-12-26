import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class RepositoryAdd(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=3, max_length=140)


class RepositoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    active: bool
    last_attempt_at: datetime | None


class RunOut(BaseModel):
    id: uuid.UUID
    status: str
    outcomes: dict[str, str]  # evidence type -> outcome


class TokenIn(BaseModel):
    token: SecretStr = Field(max_length=300)


class TokenStatus(BaseModel):
    connected: bool
    login: str | None = None
    hint: str | None = None  # last four characters; the token itself is never returned
    expires_at: datetime | None = None
    connected_at: datetime | None = None
