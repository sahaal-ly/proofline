import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class DriftOut(BaseModel):
    id: uuid.UUID
    asset_id: uuid.UUID
    asset_name: str
    evidence_type: str
    field: str
    before: Any
    after: Any
    before_evidence_id: uuid.UUID
    after_evidence_id: uuid.UUID
    detected_at: datetime
