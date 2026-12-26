import logging
import re
import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import set_context
from app.integrity import service as integrity
from app.organisations.models import Membership, Organisation
from app.organisations.schemas import Role

logger = logging.getLogger("proofline.security")


class AlreadyMember(Exception):
    pass


class NotAMember(Exception):
    pass


class LastOwner(Exception):
    pass


def create(db: Session, name: str, owner_id: uuid.UUID) -> Organisation:
    org_id = uuid.uuid4()
    set_context(db, "app.org_id", org_id)  # the insert policies require this
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "org"
    organisation = Organisation(id=org_id, name=name, slug=f"{base}-{secrets.token_hex(3)}")
    db.add(organisation)
    db.flush()
    db.add(Membership(org_id=org_id, user_id=owner_id, role=Role.OWNER))
    db.flush()
    integrity.append(db, org_id, "organisation.created", owner_id, {"org_id": str(org_id)})
    db.commit()
    logger.info("organisation_created org=%s by=%s", org_id, owner_id)
    return organisation


def list_for_user(db: Session, user_id: uuid.UUID) -> list[tuple[Organisation, Role]]:
    rows = db.execute(
        select(Organisation, Membership.role)
        .join(Membership, Membership.org_id == Organisation.id)
        .where(Membership.user_id == user_id)
        .order_by(Organisation.name)
    )
    return [(organisation, Role(role)) for organisation, role in rows]


def get(db: Session, org_id: uuid.UUID) -> Organisation:
    return db.execute(select(Organisation).where(Organisation.id == org_id)).scalar_one()


def role_of(db: Session, org_id: uuid.UUID, user_id: uuid.UUID) -> Role | None:
    query = select(Membership.role).where(
        Membership.org_id == org_id, Membership.user_id == user_id
    )
    role = db.execute(query).scalar_one_or_none()
    return Role(role) if role else None


def members(db: Session, org_id: uuid.UUID) -> list[Membership]:
    query = select(Membership).where(Membership.org_id == org_id)
    return list(db.execute(query).scalars())


def add_member(
    db: Session, org_id: uuid.UUID, actor_id: uuid.UUID, user_id: uuid.UUID, role: Role
) -> None:
    db.add(Membership(org_id=org_id, user_id=user_id, role=role))
    try:
        db.flush()
        payload = {"user_id": str(user_id), "role": str(role)}
        integrity.append(db, org_id, "member.added", actor_id, payload)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise AlreadyMember from error
    logger.info("member_added org=%s user=%s role=%s", org_id, user_id, role)


def change_member(
    db: Session, org_id: uuid.UUID, actor_id: uuid.UUID, user_id: uuid.UUID, role: Role | None
) -> None:
    """Change a role, or remove the member when role is None."""
    # Lock the whole membership list so two owners cannot demote each other at once.
    query = select(Membership).where(Membership.org_id == org_id).with_for_update()
    everyone = {m.user_id: m for m in db.execute(query).scalars()}
    # The actor may have been demoted while waiting for the lock.
    if actor_id not in everyone or everyone[actor_id].role != Role.OWNER:
        raise NotAMember
    target = everyone.get(user_id)
    if target is None:
        raise NotAMember
    owners = [m for m in everyone.values() if m.role == Role.OWNER]
    if target.role == Role.OWNER and role != Role.OWNER and len(owners) == 1:
        raise LastOwner
    if role is None:
        db.delete(target)
    else:
        target.role = role
    event = "member.removed" if role is None else "member.role_changed"
    payload = {"user_id": str(user_id), "role": str(role) if role else None}
    integrity.append(db, org_id, event, actor_id, payload)
    db.commit()
    logger.info("member_changed org=%s user=%s role=%s by=%s", org_id, user_id, role, actor_id)
