import logging

from fastapi import APIRouter, Response, status
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from app.core import db

router = APIRouter(prefix="/health", tags=["health"])
logger = logging.getLogger(__name__)


class Liveness(BaseModel):
    status: str


class Readiness(BaseModel):
    status: str
    database: str


@router.get("/live")
def live() -> Liveness:
    """The process is running. Says nothing about dependencies."""
    return Liveness(status="ok")


@router.get("/ready")
def ready(response: Response) -> Readiness:
    """The API can reach the database."""
    try:
        reachable = db.database_is_reachable()
    except SQLAlchemyError as error:
        # Log the error type only: driver messages can include connection details.
        logger.warning("database check failed: %s", type(error).__name__)
        reachable = False
    if not reachable:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Readiness(status="unavailable", database="unreachable")
    return Readiness(status="ok", database="reachable")
