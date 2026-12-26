"""Collect due repositories on a schedule: `python -m app.worker`."""

import logging
import time
import uuid
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_engine, set_context
from app.integrations import service as integrations
from app.integrations.github.client import get_http_client

logger = logging.getLogger("proofline.worker")
PAUSE_SECONDS = 60


def due(interval: timedelta) -> list[tuple[uuid.UUID, uuid.UUID]]:
    query = text("SELECT org_id, asset_id FROM app_due_assets(:before)")
    with Session(get_engine()) as db:
        rows = db.execute(query, {"before": datetime.now(UTC) - interval})
        return [(row.org_id, row.asset_id) for row in rows]


def run_once(http: httpx.Client, interval: timedelta) -> int:
    """One pass. A failure for one repository does not stop the others."""
    done = 0
    for org_id, asset_id in due(interval):
        with Session(get_engine(), expire_on_commit=False) as db:
            set_context(db, "app.org_id", org_id)
            try:
                _, outcomes = integrations.collect(db, http, org_id, None, asset_id)
            except Exception as error:  # noqa: BLE001
                # The class name only: messages could carry request details.
                logger.error(
                    "scheduled_collection_failed asset=%s %s", asset_id, type(error).__name__
                )
                continue
        done += 1
        if "rate_limited" in outcomes.values():
            logger.warning("rate_limited; stopping this pass")
            break
    return done


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    hours = get_settings().collect_interval_hours
    if hours <= 0:
        logger.info("scheduling is turned off")
    while True:
        if hours > 0:
            try:
                for http in get_http_client():
                    run_once(http, timedelta(hours=hours))
            except Exception as error:  # noqa: BLE001 - e.g. the database restarting
                logger.error("worker_pass_failed %s", type(error).__name__)
        time.sleep(PAUSE_SECONDS)


if __name__ == "__main__":
    main()
