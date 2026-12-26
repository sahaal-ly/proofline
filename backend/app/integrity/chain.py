"""The chain's arithmetic, with no database, so it can also run offline."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.integrity.hashing import canonical_json, sha256_hex

GENESIS = "0" * 64


@dataclass(frozen=True)
class Problem:
    kind: str
    detail: str
    seq: int | None = None
    evidence_id: str | None = None


@dataclass(frozen=True)
class Link:
    org_id: str
    seq: int
    prev_hash: str
    event_type: str
    actor: str | None
    payload: dict[str, Any]
    payload_sha256: str
    occurred_at: str
    entry_hash: str


def timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def digest(value: Any) -> str | None:
    """None when the value has no canonical form, which stored data never should."""
    try:
        return sha256_hex(canonical_json(value))
    except (ValueError, TypeError):  # rfc8785's errors are ValueErrors
        return None


def entry_hash(
    org_id: str,
    seq: int,
    prev_hash: str,
    event_type: str,
    actor: str | None,
    payload_sha256: str,
    occurred_at: str,
) -> str:
    return sha256_hex(
        canonical_json(
            {
                "org_id": org_id,
                "seq": seq,
                "prev_hash": prev_hash,
                "event_type": event_type,
                "actor": actor,
                "payload_sha256": payload_sha256,
                "occurred_at": occurred_at,
            }
        )
    )


def check(links: Sequence[Link], org_id: str) -> list[Problem]:
    """Links must be ordered by seq. Every problem is reported, not only the first."""
    problems = []
    previous, expected = GENESIS, 1
    for link in links:

        def bad(kind: str, detail: str, seq: int = link.seq) -> None:
            problems.append(Problem(kind, detail, seq=seq))

        if link.org_id != org_id:
            bad("wrong_organisation", "entry belongs to another organisation")
        if link.seq != expected:
            bad("sequence_gap", f"expected entry {expected}, found {link.seq}")
        if link.prev_hash != previous:
            bad("broken_link", "does not follow the entry before it")
        if digest(link.payload) != link.payload_sha256:
            bad("payload_changed", "payload does not match its hash")
        recomputed = entry_hash(
            link.org_id,
            link.seq,
            link.prev_hash,
            link.event_type,
            link.actor,
            link.payload_sha256,
            link.occurred_at,
        )
        if recomputed != link.entry_hash:
            bad("entry_changed", "entry does not match its hash")
        previous, expected = link.entry_hash, link.seq + 1
    return problems
