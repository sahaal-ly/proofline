"""Append to and read one organisation's audit chain."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.integrity import chain
from app.integrity.hashing import canonical_json, sha256_hex
from app.integrity.models import AuditEntry, ChainHead

__all__ = ["append", "canonical_json", "head", "links", "sha256_hex"]


def append(
    db: Session,
    org_id: uuid.UUID,
    event_type: str,
    actor_id: uuid.UUID | None,
    payload: dict[str, Any],
) -> None:
    """Part of the caller's transaction, so an event and its entry are saved together or not."""
    db.execute(
        insert(ChainHead)
        .values(org_id=org_id, seq=0, head_hash=chain.GENESIS)
        .on_conflict_do_nothing()
    )
    # Locking the head stops two writers from building on the same entry.
    locked = db.execute(
        select(ChainHead)
        .where(ChainHead.org_id == org_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one()
    occurred_at = datetime.now(UTC)
    actor = str(actor_id) if actor_id else None
    payload_sha256 = sha256_hex(canonical_json(payload))
    seq = locked.seq + 1
    hashed = chain.entry_hash(
        str(org_id),
        seq,
        locked.head_hash,
        event_type,
        actor,
        payload_sha256,
        chain.timestamp(occurred_at),
    )
    db.add(
        AuditEntry(
            org_id=org_id,
            seq=seq,
            prev_hash=locked.head_hash,
            event_type=event_type,
            actor=actor,
            payload=payload,
            payload_sha256=payload_sha256,
            occurred_at=occurred_at,
            entry_hash=hashed,
        )
    )
    locked.seq, locked.head_hash = seq, hashed
    db.flush()


def head(db: Session, org_id: uuid.UUID) -> ChainHead | None:
    query = select(ChainHead).where(ChainHead.org_id == org_id)
    return db.execute(query).scalar_one_or_none()


def links(db: Session, org_id: uuid.UUID) -> list[chain.Link]:
    query = select(AuditEntry).where(AuditEntry.org_id == org_id).order_by(AuditEntry.seq)
    return [
        chain.Link(
            org_id=str(e.org_id),
            seq=e.seq,
            prev_hash=e.prev_hash,
            event_type=e.event_type,
            actor=e.actor,
            payload=e.payload,
            payload_sha256=e.payload_sha256,
            occurred_at=chain.timestamp(e.occurred_at),
            entry_hash=e.entry_hash,
        )
        for e in db.execute(query).scalars()
    ]
