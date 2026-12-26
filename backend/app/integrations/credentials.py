"""One optional read-only GitHub token per organisation."""

import re
import uuid
from datetime import UTC, datetime

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations import secrets
from app.integrations.github import client as github
from app.integrations.models import GitHubCredential
from app.integrity import service as integrity

# Fine-grained tokens only: classic tokens cannot be limited to reading.
TOKEN_FORMAT = re.compile(r"github_pat_[A-Za-z0-9_]{20,244}")


class NotConfigured(Exception):
    pass


class WrongKind(Exception):
    pass


class Rejected(Exception):
    pass


class Unreachable(Exception):
    pass


def _key() -> str:
    key = get_settings().encryption_key
    if key is None:
        raise NotConfigured
    return key.get_secret_value()


def find(db: Session, org_id: uuid.UUID) -> GitHubCredential | None:
    query = select(GitHubCredential).where(GitHubCredential.org_id == org_id)
    return db.execute(query).scalar_one_or_none()


def token_for(db: Session, org_id: uuid.UUID) -> str | None:
    found = find(db, org_id)
    if found is None:
        return None
    return secrets.decrypt(_key(), org_id, found.nonce, found.ciphertext)


def connect(
    db: Session, http: httpx.Client, org_id: uuid.UUID, actor_id: uuid.UUID, token: str
) -> GitHubCredential:
    """Store the token only after GitHub accepts it. Replaces any earlier one."""
    key = _key()
    if not TOKEN_FORMAT.fullmatch(token):
        raise WrongKind
    reply = github.get(http, "/user", token)
    if reply.status == 401:
        raise Rejected
    if reply.status != 200 or not isinstance(reply.body, dict):
        raise Unreachable
    nonce, ciphertext = secrets.encrypt(key, org_id, token)
    found = find(db, org_id) or GitHubCredential(org_id=org_id)
    found.nonce, found.ciphertext = nonce, ciphertext
    found.login = str(reply.body.get("login", ""))[:60]
    found.hint = token[-4:]
    found.expires_at = reply.token_expires
    found.created_by = actor_id
    found.created_at = datetime.now(UTC)
    db.add(found)
    db.flush()
    integrity.append(db, org_id, "github_token.connected", actor_id, {"login": found.login})
    db.commit()
    return found


def disconnect(db: Session, org_id: uuid.UUID, actor_id: uuid.UUID) -> None:
    found = find(db, org_id)
    if found is None:
        return
    db.delete(found)
    integrity.append(db, org_id, "github_token.removed", actor_id, {"login": found.login})
    db.commit()
