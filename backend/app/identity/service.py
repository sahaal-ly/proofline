"""Passwords, sessions and login rate limiting."""

import hashlib
import hmac
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.identity.models import LoginAttempt, User, UserSession

logger = logging.getLogger("proofline.security")
_hasher = PasswordHasher()  # Argon2id with the library's recommended parameters


class EmailTaken(Exception):
    pass


class BadCredentials(Exception):
    pass


class TooManyAttempts(Exception):
    pass


@dataclass(frozen=True)
class NewSession:
    user: User
    token: str
    csrf_token: str


def normalise_email(email: str) -> str:
    return email.strip().lower()


def digest(token: str) -> str:
    """Tokens are long and random, so a fast hash is enough to store them safely."""
    return hashlib.sha256(token.encode()).hexdigest()


@lru_cache
def _dummy_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe(16))


def _password_matches(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def register(db: Session, email: str, password: str) -> User:
    user = User(email=normalise_email(email), password_hash=_hasher.hash(password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise EmailTaken from error
    logger.info("user_registered user=%s", user.id)
    return user


def _record_attempt(db: Session, email: str, ip: str) -> None:
    """Count the attempt before checking the password, so parallel guesses also count."""
    settings = get_settings()
    now = datetime.now(UTC)
    since = now - timedelta(minutes=settings.login_window_minutes)
    db.execute(delete(LoginAttempt).where(LoginAttempt.at < since))
    db.add(LoginAttempt(email=email, ip=ip, at=now))
    db.commit()

    def count(*where: object) -> int:
        query = select(func.count()).select_from(LoginAttempt).where(LoginAttempt.at >= since)
        return db.execute(query.where(*where)).scalar_one()  # type: ignore[arg-type]

    if (
        count(LoginAttempt.email == email, LoginAttempt.ip == ip) > settings.login_max_per_email_ip
        or count(LoginAttempt.email == email) > settings.login_max_per_email
        or count(LoginAttempt.ip == ip) > settings.login_max_per_ip
    ):
        logger.warning("login_rate_limited")
        raise TooManyAttempts


def login(db: Session, email: str, password: str, ip: str) -> NewSession:
    email = normalise_email(email)
    _record_attempt(db, email, ip)
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    # Hash even for unknown emails so response time does not reveal which accounts exist.
    matches = _password_matches(user.password_hash if user else _dummy_hash(), password)
    if user is None or not matches or user.disabled_at is not None:
        logger.warning("login_failed")
        raise BadCredentials

    db.execute(delete(LoginAttempt).where(LoginAttempt.email == email, LoginAttempt.ip == ip))
    now = datetime.now(UTC)
    token, csrf_token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=digest(token),
            csrf_hash=digest(csrf_token),
            expires_at=now + timedelta(minutes=get_settings().session_lifetime_minutes),
            last_seen_at=now,
        )
    )
    db.commit()
    logger.info("login_succeeded user=%s", user.id)
    return NewSession(user, token, csrf_token)


def resolve_session(db: Session, token: str) -> tuple[User, UserSession] | None:
    row = db.execute(
        select(User, UserSession)
        .join(UserSession, UserSession.user_id == User.id)
        .where(UserSession.token_hash == digest(token))
    ).one_or_none()
    if row is None:
        return None
    user, session = row
    now = datetime.now(UTC)
    idle_limit = timedelta(minutes=get_settings().session_idle_minutes)
    if (
        session.revoked_at is not None
        or user.disabled_at is not None
        or session.expires_at <= now
        or session.last_seen_at + idle_limit <= now
    ):
        return None
    if now - session.last_seen_at > timedelta(minutes=1):
        session.last_seen_at = now
        db.commit()
    return user, session


def csrf_matches(session: UserSession, csrf_token: str) -> bool:
    return hmac.compare_digest(session.csrf_hash, digest(csrf_token))


def revoke(db: Session, session: UserSession) -> None:
    session.revoked_at = datetime.now(UTC)
    db.commit()
    logger.info("logout user=%s", session.user_id)


def find_by_email(db: Session, email: str) -> User | None:
    query = select(User).where(User.email == normalise_email(email), User.disabled_at.is_(None))
    return db.execute(query).scalar_one_or_none()


def emails_for(db: Session, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    rows = db.execute(select(User.id, User.email).where(User.id.in_(user_ids)))
    return {row.id: row.email for row in rows}
