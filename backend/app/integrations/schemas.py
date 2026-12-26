import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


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
