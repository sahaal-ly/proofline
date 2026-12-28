from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.identity.dependencies import Db
from app.integrity import dependencies, report, service, signing
from app.integrity.schemas import (
    ActivityOut,
    ChainExport,
    CheckpointData,
    IntegrityOut,
    Report,
    Signing,
    VerifyRequest,
)
from app.organisations.dependencies import Access, require_role
from app.organisations.schemas import Role

router = APIRouter(prefix="/organisations/{org_id}/integrity", tags=["integrity"])

AnyMember = Annotated[Access, Depends(require_role(*Role))]
Editor = Annotated[Access, Depends(require_role(Role.OWNER, Role.ANALYST))]


def _seed() -> str | None:
    key = get_settings().signing_key
    return key.get_secret_value() if key else None


def _public() -> str | None:
    seed = _seed()
    return signing.public_key_hex(seed) if seed else None


@router.get("")
def overview(access: AnyMember, db: Db) -> IntegrityOut:
    head = service.head(db, access.org_id)
    public = _public()
    return IntegrityOut(
        entries=head.seq if head else 0,
        head_hash=head.head_hash if head else None,
        signing=Signing(
            available=public is not None,
            public_key=public,
            key_id=signing.key_id(public) if public else None,
        ),
        checkpoints=report.checkpoints(db, access.org_id),
    )


@router.post("/verify")
def verify(body: VerifyRequest, access: AnyMember, db: Db) -> Report:
    return dependencies.verify_now(db, access.org_id, body.checkpoint)


@router.post("/checkpoints", status_code=201)
def create_checkpoint(access: Editor, db: Db) -> CheckpointData:
    seed = _seed()
    if seed is None:
        raise HTTPException(503, "no signing key is configured")
    try:
        return report.create_checkpoint(db, access.org_id, seed)
    except report.BrokenChain:
        raise HTTPException(409, "verification fails, so nothing was signed") from None
    except report.EmptyChain:
        raise HTTPException(409, "there is nothing to sign yet") from None
    except IntegrityError:  # the same position was signed at the same moment
        db.rollback()
        raise HTTPException(409, "already signed; reload") from None


@router.get("/activity")
def activity(access: AnyMember, db: Db) -> list[ActivityOut]:
    """The latest entries, without payloads."""
    return [
        ActivityOut(
            seq=link.seq,
            event_type=link.event_type,
            occurred_at=link.occurred_at,
            automatic=link.actor is None,
        )
        for link in reversed(service.links(db, access.org_id)[-15:])
    ]


@router.get("/chain")
def export_chain(access: AnyMember, db: Db) -> ChainExport:
    return ChainExport(
        format="proofline-chain/1",
        org_id=str(access.org_id),
        entries=[vars(link) for link in service.links(db, access.org_id)],
    )
