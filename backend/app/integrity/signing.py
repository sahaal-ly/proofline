"""Ed25519 signatures over a chain position. The private key never enters the database."""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from app.integrity.chain import Link, Problem
from app.integrity.hashing import canonical_json, sha256_hex
from app.integrity.schemas import CheckpointData

FORMAT = "proofline-checkpoint/1"


def public_key_hex(seed_hex: str) -> str:
    return _private(seed_hex).public_key().public_bytes_raw().hex()


def key_id(public_hex: str) -> str:
    return sha256_hex(bytes.fromhex(public_hex))[:16]


def _private(seed_hex: str) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(bytes.fromhex(seed_hex))


def _signed_bytes(org_id: str, seq: int, head_hash: str, signed_at: str) -> bytes:
    return canonical_json(
        {
            "format": FORMAT,
            "org_id": org_id,
            "seq": seq,
            "head_hash": head_hash,
            "signed_at": signed_at,
        }
    )


def sign(seed_hex: str, org_id: str, seq: int, head_hash: str, signed_at: str) -> CheckpointData:
    public = public_key_hex(seed_hex)
    signature = _private(seed_hex).sign(_signed_bytes(org_id, seq, head_hash, signed_at))
    return CheckpointData(
        format=FORMAT,
        org_id=org_id,
        seq=seq,
        head_hash=head_hash,
        signed_at=signed_at,
        key_id=key_id(public),
        public_key=public,
        signature=signature.hex(),
    )


def check(
    checkpoint: CheckpointData, links: list[Link], org_id: str, trusted_public_hex: str
) -> list[Problem]:
    """The key inside the checkpoint is ignored: only the trusted key counts."""

    def problem(kind: str, detail: str) -> list[Problem]:
        return [Problem(kind, detail, seq=checkpoint.seq)]

    if checkpoint.org_id != org_id:
        return problem("checkpoint_wrong_organisation", "checkpoint is for another organisation")
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(trusted_public_hex)).verify(
            bytes.fromhex(checkpoint.signature),
            _signed_bytes(
                checkpoint.org_id, checkpoint.seq, checkpoint.head_hash, checkpoint.signed_at
            ),
        )
    except (InvalidSignature, ValueError):
        return problem("checkpoint_bad_signature", "signature does not match the trusted key")
    at = next((link for link in links if link.seq == checkpoint.seq), None)
    if at is None:
        return problem("chain_truncated", "the chain no longer reaches this signed position")
    if at.entry_hash != checkpoint.head_hash:
        return problem("chain_rewritten", "history differs from what was signed")
    return []
