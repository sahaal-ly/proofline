"""Encrypt stored tokens. The key comes from the environment and never enters the database."""

import os
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class Unreadable(Exception):
    """The key changed, or the stored value was altered or moved."""


def encrypt(key_hex: str, org_id: uuid.UUID, value: str) -> tuple[bytes, bytes]:
    nonce = os.urandom(12)
    # Binding to the organisation stops a ciphertext being copied to another one.
    return nonce, AESGCM(bytes.fromhex(key_hex)).encrypt(nonce, value.encode(), org_id.bytes)


def decrypt(key_hex: str, org_id: uuid.UUID, nonce: bytes, ciphertext: bytes) -> str:
    try:
        return AESGCM(bytes.fromhex(key_hex)).decrypt(nonce, ciphertext, org_id.bytes).decode()
    except (InvalidTag, ValueError) as error:
        raise Unreadable from error
