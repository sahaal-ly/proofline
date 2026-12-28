import logging
import uuid
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.controls import service as controls
from app.drift import service as drift
from app.evidence import service as evidence
from app.evidence.schemas import Outcome
from app.findings import service as findings
from app.integrations import credentials
from app.integrations.github import collector
from app.integrations.models import Asset, CollectionRun, Integration
from app.integrity import service as integrity

logger = logging.getLogger("proofline.collection")

KIND = "github_public"
MAX_ACTIVE = 20
COOLDOWN = timedelta(seconds=60)


class InvalidName(Exception):
    pass


class TooManyRepositories(Exception):
    pass


class Conflict(Exception):
    pass


class UnknownRepository(Exception):
    pass


class CoolingDown(Exception):
    pass


def repositories(db: Session, org_id: uuid.UUID) -> list[Asset]:
    query = select(Asset).where(Asset.org_id == org_id).order_by(Asset.name)
    return list(db.execute(query).scalars())


def _integration(db: Session, org_id: uuid.UUID) -> Integration:
    query = select(Integration).where(Integration.org_id == org_id, Integration.kind == KIND)
    found = db.execute(query).scalar_one_or_none()
    if found is None:
        found = Integration(org_id=org_id, kind=KIND)
        db.add(found)
        db.flush()
    return found


def add_repository(db: Session, org_id: uuid.UUID, actor_id: uuid.UUID, full_name: str) -> Asset:
    """Register a repository, or resume one that was stopped. Contacts nobody."""
    if not collector.FULL_NAME.fullmatch(full_name):
        raise InvalidName
    try:
        integration = _integration(db, org_id)
        query = select(Asset).where(Asset.org_id == org_id, Asset.external_id == full_name.lower())
        asset = db.execute(query).scalar_one_or_none()
        if asset is not None and asset.active:
            raise Conflict
        active = db.execute(
            select(func.count()).select_from(Asset).where(Asset.org_id == org_id, Asset.active)
        ).scalar_one()
        if active >= MAX_ACTIVE:
            raise TooManyRepositories
        if asset is None:
            asset = Asset(
                org_id=org_id,
                integration_id=integration.id,
                kind="github.repository",
                external_id=full_name.lower(),
                name=full_name,
            )
            db.add(asset)
        asset.active = True
        db.flush()
        integrity.append(
            db, org_id, "repository.added", actor_id, {"asset_id": str(asset.id), "name": full_name}
        )
        db.commit()
    except IntegrityError as error:  # someone added it at the same moment
        db.rollback()
        raise Conflict from error
    return asset


def _locked_asset(db: Session, org_id: uuid.UUID, asset_id: uuid.UUID) -> Asset:
    query = select(Asset).where(Asset.org_id == org_id, Asset.id == asset_id).with_for_update()
    asset = db.execute(query).scalar_one_or_none()
    if asset is None:
        raise UnknownRepository
    return asset


def stop_monitoring(
    db: Session, org_id: uuid.UUID, actor_id: uuid.UUID | None, asset_id: uuid.UUID
) -> None:
    """Evidence already collected is kept."""
    _locked_asset(db, org_id, asset_id).active = False
    integrity.append(db, org_id, "repository.stopped", actor_id, {"asset_id": str(asset_id)})
    db.commit()


def collect(
    db: Session,
    http: httpx.Client,
    org_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    asset_id: uuid.UUID,
) -> tuple[CollectionRun, dict[str, str]]:
    asset = _locked_asset(db, org_id, asset_id)
    if not asset.active:
        raise UnknownRepository
    token = credentials.token_for(db, org_id)
    now = datetime.now(UTC)
    if asset.last_attempt_at and now - asset.last_attempt_at < COOLDOWN:
        raise CoolingDown
    asset.last_attempt_at = now
    run = CollectionRun(
        org_id=org_id, integration_id=asset.integration_id, started_at=now, status="running"
    )
    db.add(run)
    db.commit()  # release the lock and the transaction before talking to the network

    observations = collector.collect(http, asset.name, token)
    for seen in observations:
        evidence.add(db, org_id, run.id, asset.id, actor_id, seen)
    good = sum(seen.outcome is Outcome.COLLECTED for seen in observations)
    run.status = "succeeded" if good == len(observations) else "partial" if good else "failed"
    run.finished_at = datetime.now(UTC)
    drift.detect(db, org_id, actor_id, asset.id, run.id)
    results = controls.evaluate_run(db, org_id, actor_id, asset.id, run.id)
    findings.apply(db, org_id, actor_id, asset.id, results)
    db.commit()
    logger.info("collection_finished org=%s run=%s status=%s", org_id, run.id, run.status)
    return run, {seen.evidence_type: str(seen.outcome) for seen in observations}
