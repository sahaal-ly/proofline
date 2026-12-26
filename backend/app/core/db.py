"""Engine, sessions and the tenant context that row-level security reads."""

import uuid
from collections.abc import Iterator
from functools import lru_cache
from typing import Any

from sqlalchemy import Connection, Engine, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, SessionTransaction

from app.core.config import get_settings

CONTEXT_KEYS = ("app.user_id", "app.org_id")
_SET_CONFIG = text("SELECT set_config(:key, :value, true)")


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        get_settings().database_url.get_secret_value(),
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 3},
    )


def database_is_reachable() -> bool:
    with get_engine().connect() as connection:
        return bool(connection.execute(text("SELECT 1")).scalar_one() == 1)


def get_db() -> Iterator[Session]:
    """One session per request. Uncommitted work is rolled back on close."""
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session


def set_context(session: Session, key: str, value: uuid.UUID) -> None:
    """Set a tenant context value for this and every later transaction of the session."""
    if key not in CONTEXT_KEYS:
        raise ValueError(f"unknown context key: {key}")
    session.info[key] = str(value)
    if session.in_transaction():
        session.execute(_SET_CONFIG, {"key": key, "value": str(value)})


@event.listens_for(Session, "after_begin")
def _apply_context(
    session: Session, transaction: SessionTransaction, connection: Connection, *_: Any
) -> None:
    # set_config(..., true) lasts only for the transaction, so pooled connections stay clean.
    for key in CONTEXT_KEYS:
        if key in session.info:
            connection.execute(_SET_CONFIG, {"key": key, "value": session.info[key]})
