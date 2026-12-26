from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class Status(StrEnum):
    PASS = "PASS"  # noqa: S105 - a status, not a password
    FAIL = "FAIL"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    NOT_TESTED = "NOT_TESTED"
    STALE = "STALE_EVIDENCE"


@dataclass(frozen=True)
class Result:
    status: Status
    reason: str


Facts = Mapping[str, dict[str, Any]]
Rule = Callable[[Facts], Result]
