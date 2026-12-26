"""Deterministic rules: the same facts always give the same answer. No network, no database.

Facts are the normalised evidence of ONE collection run, by evidence type. Only evidence that
was collected successfully and passed its hash check is given to a rule.
"""

import re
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

BRANCH = "github.default_branch"
RULES = "github.branch_rules"
WORKFLOWS = "github.workflows"

_SHA = re.compile(r"[0-9a-f]{40}")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
FIRST_PARTY = ("actions/", "github/")


def _from_rules(facts: Facts, satisfied: Callable[[list[dict[str, Any]]], bool]) -> Result:
    """Shared judgement for branch controls, from what is visible without a token."""
    rules = facts[RULES]
    if satisfied(rules["rules"]):
        return Result(
            Status.NEEDS_REVIEW,
            "A ruleset requires this, but who may bypass it is not visible without a token.",
        )
    if rules["truncated"]:
        return Result(Status.NOT_TESTED, "Only part of the branch rules was returned.")
    if facts[BRANCH]["protected"]:
        return Result(
            Status.NOT_TESTED,
            "No ruleset provides this, but the branch is protected and classic protection "
            "settings are not visible without a token.",
        )
    return Result(Status.FAIL, "The default branch is not protected and no ruleset requires this.")


def _of_type(rules: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [r["parameters"] for r in rules if r["type"] == kind]


def pull_request(facts: Facts) -> Result:
    return _from_rules(facts, lambda rules: bool(_of_type(rules, "pull_request")))


def approvals(facts: Facts) -> Result:
    def satisfied(rules: list[dict[str, Any]]) -> bool:
        # Several rulesets combine to the strictest setting of each.
        found = _of_type(rules, "pull_request")
        return any(p.get("required_approving_review_count", 0) >= 1 for p in found) and any(
            p.get("dismiss_stale_reviews_on_push") is True for p in found
        )

    return _from_rules(facts, satisfied)


def status_checks(facts: Facts) -> Result:
    return _from_rules(
        facts,
        lambda rules: any(
            p.get("required_status_checks") for p in _of_type(rules, "required_status_checks")
        ),
    )


def no_force_push(facts: Facts) -> Result:
    return _from_rules(
        facts, lambda rules: {"non_fast_forward", "deletion"} <= {r["type"] for r in rules}
    )


def is_pinned(reference: str) -> bool:
    _, _, version = reference.rpartition("@")
    if reference.startswith("docker://"):
        return bool(_DIGEST.fullmatch(version))
    return bool(_SHA.fullmatch(version))


def pinned_actions(facts: Facts) -> Result:
    found = facts[WORKFLOWS]
    third_party = [
        (workflow["path"], reference)
        for workflow in found["files"]
        for reference in workflow["uses"]
        if not reference.startswith("./") and not reference.lower().startswith(FIRST_PARTY)
    ]
    unpinned = [f"{path}: {ref}" for path, ref in third_party if not is_pinned(ref)]
    if unpinned:
        more = f" and {len(unpinned) - 5} more" if len(unpinned) > 5 else ""
        return Result(Status.FAIL, f"Not pinned: {'; '.join(unpinned[:5])}{more}.")
    if found["truncated"]:
        return Result(Status.NOT_TESTED, "Not every workflow file was read.")
    if not found["files"]:
        return Result(Status.NOT_TESTED, "No workflow files were found.")
    return Result(
        Status.PASS,
        f"All third-party references are pinned (references: {len(third_party)}, "
        f"workflow files read: {len(found['files'])}).",
    )


# Control id -> evidence it needs and how to judge it. Controls not listed have no collector.
IMPLEMENTED: dict[str, tuple[tuple[str, ...], Rule]] = {
    "PL-GH-01": ((BRANCH, RULES), pull_request),
    "PL-GH-02": ((BRANCH, RULES), approvals),
    "PL-GH-03": ((BRANCH, RULES), status_checks),
    "PL-GH-04": ((BRANCH, RULES), no_force_push),
    "PL-GH-10": ((WORKFLOWS,), pinned_actions),
}
