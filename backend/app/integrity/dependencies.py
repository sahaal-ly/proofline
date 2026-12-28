"""What other modules may ask of verification."""

import uuid

from sqlalchemy.orm import Session

from app.core import limits
from app.core.config import get_settings
from app.integrity import report, signing
from app.integrity.schemas import CheckpointData, Report


def public_key() -> str | None:
    key = get_settings().signing_key
    return signing.public_key_hex(key.get_secret_value()) if key else None


def verify_now(db: Session, org_id: uuid.UUID, supplied: CheckpointData | None = None) -> Report:
    limits.check(f"verify:{org_id}")
    return report.verify(db, org_id, public_key(), supplied)
