"""A per-process limit for expensive requests. One API process is assumed."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException

_calls: defaultdict[str, deque[float]] = defaultdict(deque)


def check(key: str, limit: int = 10, window: float = 60) -> None:
    now = time.monotonic()
    calls = _calls[key]
    while calls and now - calls[0] > window:
        calls.popleft()
    if len(calls) >= limit:
        raise HTTPException(429, "too many requests; wait a minute")
    calls.append(now)
