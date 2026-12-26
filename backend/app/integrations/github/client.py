"""Read-only calls to GitHub. A token, when given, is sent with that request only."""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

API = "https://api.github.com"
MAX_BYTES = 1_000_000
HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "proofline",
    "X-GitHub-Api-Version": "2022-11-28",
}


@dataclass(frozen=True)
class Reply:
    status: int | None  # None when no usable HTTP response arrived
    body: Any  # parsed JSON, or None
    rate_limited: bool = False
    has_more: bool = False
    token_expires: datetime | None = None


def get_http_client() -> Iterator[httpx.Client]:
    # Redirects are not followed, so a response can never send us to another host.
    with httpx.Client(base_url=API, headers=HEADERS, timeout=10, follow_redirects=False) as client:
        yield client


def _expiry(value: str) -> datetime | None:
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=UTC)
    except ValueError:
        return None


def get(client: httpx.Client, path: str, token: str | None = None) -> Reply:
    """Never raises: a failed request is something to record, not to crash on."""
    try:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        with client.stream("GET", path, headers=headers) as response:
            content = bytearray()
            for chunk in response.iter_bytes():
                content += chunk
                if len(content) > MAX_BYTES:
                    return Reply(None, None)
            limited = response.status_code == 429 or (
                response.status_code == 403
                and (
                    response.headers.get("x-ratelimit-remaining") == "0"
                    or "retry-after" in response.headers
                )
            )
            try:
                body = json.loads(bytes(content))
            except (ValueError, RecursionError):
                body = None
            has_more = 'rel="next"' in response.headers.get("link", "")
            expires = _expiry(response.headers.get("github-authentication-token-expiration", ""))
            return Reply(response.status_code, body, limited, has_more, expires)
    except httpx.HTTPError:
        return Reply(None, None)
