"""Check everything an organisation has stored against its chain and checkpoints."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.controls import service as controls
from app.drift import service as drift
from app.evidence import service as evidence
from app.findings import service as findings
from app.integrity import chain, service, signing
from app.integrity.chain import Problem
from app.integrity.models import Checkpoint
from app.integrity.schemas import CheckpointData, ProblemOut, Report

MAX_REPORTED = 50
EVIDENCE_EVENTS = {"evidence.recorded", "evidence.adopted"}


class BrokenChain(Exception):
    pass


class EmptyChain(Exception):
    pass


def checkpoints(db: Session, org_id: uuid.UUID) -> list[CheckpointData]:
    query = select(Checkpoint).where(Checkpoint.org_id == org_id).order_by(Checkpoint.seq.desc())
    return [
        CheckpointData(
            format=signing.FORMAT,
            org_id=str(c.org_id),
            seq=c.seq,
            head_hash=c.head_hash,
            signed_at=c.signed_at,
            key_id=c.key_id,
            public_key=c.public_key,
            signature=c.signature,
        )
        for c in db.execute(query).scalars()
    ]


def _snapshot(db: Session) -> None:
    """Read everything as of one moment, so a collection finishing now is not a false alarm."""
    db.commit()
    db.connection(execution_options={"isolation_level": "REPEATABLE READ"})


def _check_evidence(
    db: Session, org_id: uuid.UUID, links: list[chain.Link]
) -> tuple[int, list[Problem]]:
    chained: dict[str, str] = {}
    problems = []
    for link in links:
        if link.event_type not in EVIDENCE_EVENTS:
            continue
        evidence_id = str(link.payload.get("evidence_id"))
        if evidence_id in chained:
            problems.append(
                Problem("duplicate_entry", "record is chained twice", link.seq, evidence_id)
            )
        chained[evidence_id] = str(link.payload.get("record_sha256"))

    count = 0
    for record in evidence.check_all(db, org_id):
        count += 1
        key = str(record.id)
        for part in record.changed:
            problems.append(
                Problem("evidence_changed", f"{part} no longer matches its hash", evidence_id=key)
            )
        expected = chained.pop(key, None)
        if expected is None:
            problems.append(
                Problem("evidence_not_chained", "record has no chain entry", evidence_id=key)
            )
        elif expected != record.record_sha256:
            problems.append(
                Problem("evidence_replaced", "differs from what was chained", evidence_id=key)
            )
    problems += [
        Problem("evidence_missing", "chained record no longer exists", evidence_id=key)
        for key in chained
    ]
    return count, problems


def _check_evaluations(
    db: Session, org_id: uuid.UUID, links: list[chain.Link]
) -> tuple[int, list[Problem]]:
    chained = {
        str(link.payload.get("evaluation_id")): str(link.payload.get("evaluation_sha256"))
        for link in links
        if link.event_type == "evaluation.recorded"
    }
    count, problems = 0, []
    for evaluation_id, digest in controls.digests(db, org_id):
        count += 1
        expected = chained.pop(evaluation_id, None)
        if expected is None:
            problems.append(Problem("evaluation_not_chained", "a control result has no entry"))
        elif expected != digest:
            problems.append(Problem("evaluation_changed", "a control result was altered"))
    problems += [
        Problem("evaluation_missing", "a chained control result no longer exists") for _ in chained
    ]
    return count, problems


def _check_drift_and_findings(
    db: Session, org_id: uuid.UUID, links: list[chain.Link]
) -> list[Problem]:
    drifted = {
        str(link.payload.get("drift_id")): str(link.payload.get("drift_sha256"))
        for link in links
        if link.event_type == "drift.detected"
    }
    problems = []
    for drift_id, digest in drift.digests(db, org_id):
        if drifted.pop(drift_id, None) != digest:
            problems.append(Problem("drift_changed", "a change record was altered or added"))
    problems += [Problem("drift_missing", "a chained change record is gone") for _ in drifted]

    # A finding must still say what the latest chain entry for it says.
    latest = {
        str(link.payload.get("finding_id")): {k: v for k, v in link.payload.items() if k != "note"}
        for link in links
        if link.event_type == "finding.changed"
    }
    for finding in findings.all_for(db, org_id):
        if latest.pop(str(finding.id), None) != findings.fingerprint(finding):
            problems.append(Problem("finding_changed", "a finding differs from its history"))
    problems += [Problem("finding_missing", "a chained finding no longer exists") for _ in latest]
    return problems


def verify(
    db: Session,
    org_id: uuid.UUID,
    public_key: str | None,
    supplied: CheckpointData | None = None,
) -> Report:
    _snapshot(db)
    links = service.links(db, org_id)
    problems = chain.check(links, str(org_id))

    head = service.head(db, org_id)
    last = (links[-1].seq, links[-1].entry_hash) if links else (0, chain.GENESIS)
    if (head.seq, head.head_hash) != last if head else bool(links):
        problems.append(Problem("head_mismatch", "the chain does not end where its head says"))

    records, evidence_problems = _check_evidence(db, org_id, links)
    problems += evidence_problems
    evaluations, evaluation_problems = _check_evaluations(db, org_id, links)
    problems += evaluation_problems
    problems += _check_drift_and_findings(db, org_id, links)

    stored = checkpoints(db, org_id)
    anchored_to = None
    for checkpoint in [*stored, *([supplied] if supplied else [])]:
        if public_key is None:
            problems.append(
                Problem("checkpoint_not_checked", "no signing key is configured", checkpoint.seq)
            )
            continue
        found = signing.check(checkpoint, links, str(org_id), public_key)
        problems += found
        if checkpoint is supplied and not found:
            anchored_to = checkpoint.seq

    return Report(
        ok=not problems,
        verified_at=datetime.now(UTC),
        entries=len(links),
        evidence_records=records,
        evaluations=evaluations,
        stored_checkpoints=len(stored),
        anchored_to=anchored_to,
        problem_count=len(problems),
        problems=[ProblemOut(**vars(p)) for p in problems[:MAX_REPORTED]],
    )


def create_checkpoint(db: Session, org_id: uuid.UUID, seed_hex: str) -> CheckpointData:
    """Signing a chain that is already wrong would vouch for it, so verify first."""
    public = signing.public_key_hex(seed_hex)
    if not verify(db, org_id, public).ok:
        raise BrokenChain
    links = service.links(db, org_id)
    if not links:
        raise EmptyChain
    last = links[-1]
    checkpoint = signing.sign(
        seed_hex, str(org_id), last.seq, last.entry_hash, chain.timestamp(datetime.now(UTC))
    )
    db.commit()  # leave the read-only snapshot before writing
    for existing in checkpoints(db, org_id):
        if (existing.seq, existing.key_id) == (checkpoint.seq, checkpoint.key_id):
            return existing
    db.add(
        Checkpoint(
            org_id=org_id,
            **checkpoint.model_dump(exclude={"format", "org_id"}),
        )
    )
    db.commit()
    return checkpoint
