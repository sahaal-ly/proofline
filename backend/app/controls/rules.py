"""Deterministic rules: the same facts always give the same answer. No network, no database.

Facts are the normalised evidence of ONE collection run, by evidence type. Only evidence that
was collected successfully and passed its hash check is given to a rule.
"""

import re
from collections.abc import Callable
from typing import Any

from app.controls import rules_token
from app.controls.status import Facts, Result, Rule, Status

__all__ = ["IMPLEMENTED", "Facts", "Result", "Rule", "Status", "is_pinned"]

BRANCH = "github.default_branch"
RULES = "github.branch_rules"
WORKFLOWS = "github.workflows"

_SHA = re.compile(r"[0-9a-f]{40}")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
FIRST_PARTY = ("actions/", "github/")


CLASSIC = "github.branch_protection"
RULESETS = "github.rulesets"


def _of_type(rules: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [r for r in rules if r["type"] == kind]


# A requirement is met by one or more rules; returns the rules that provide it, if any.
FromRules = Callable[[list[dict[str, Any]]], list[dict[str, Any]]]
FromClassic = Callable[[dict[str, Any]], bool]


def _branch(facts: Facts, needs: list[tuple[FromRules, FromClassic]]) -> Result:
    """Merge rulesets and classic protection, one requirement at a time.

    PASS needs every requirement to come from a source nobody can be shown to bypass.
    """
    rules = facts[RULES]
    classic = facts.get(CLASSIC)
    firm_classic = bool(classic and classic["enforce_admins"] and not classic["bypass_allowances"])
    closed = {
        r["id"]
        for r in facts.get(RULESETS, {}).get("rulesets", [])
        if r["bypass_visible"] and r["bypass_count"] == 0
    }
    present, firm = [], []
    for from_rules, from_classic in needs:
        providers = from_rules(rules["rules"])
        by_classic = bool(classic and from_classic(classic))
        present.append(bool(providers) or by_classic)
        firm.append(
            (by_classic and firm_classic) or any(r.get("ruleset_id") in closed for r in providers)
        )
    if all(firm):
        return Result(Status.PASS, "Required, with no way to bypass it that GitHub reports.")
    if all(present):
        return Result(
            Status.NEEDS_REVIEW,
            "This is required, but administrators or listed actors may be able to bypass it, "
            "or the token cannot see who can.",
        )
    if rules["truncated"]:
        return Result(Status.NOT_TESTED, "Only part of the branch rules was returned.")
    if classic is None and facts[BRANCH]["protected"]:
        return Result(
            Status.NOT_TESTED,
            "No ruleset provides this, but the branch is protected and its classic protection "
            "settings could not be read.",
        )
    return Result(Status.FAIL, "Neither a ruleset nor branch protection requires this.")


def pull_request(facts: Facts) -> Result:
    return _branch(
        facts,
        [(lambda r: _of_type(r, "pull_request"), lambda c: c["require_pull_request"])],
    )


def approvals(facts: Facts) -> Result:
    def with_approval(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
        found = _of_type(rules, "pull_request")
        return [r for r in found if r["parameters"].get("required_approving_review_count", 0) >= 1]

    def dismissing(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
        found = _of_type(rules, "pull_request")
        return [r for r in found if r["parameters"].get("dismiss_stale_reviews_on_push") is True]

    return _branch(
        facts,
        [
            (with_approval, lambda c: c["approvals"] >= 1),
            (dismissing, lambda c: c["dismiss_stale"]),
        ],
    )


def status_checks(facts: Facts) -> Result:
    def with_checks(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
        found = _of_type(rules, "required_status_checks")
        return [r for r in found if r["parameters"].get("required_status_checks")]

    return _branch(facts, [(with_checks, lambda c: c["status_checks"])])


def no_force_push(facts: Facts) -> Result:
    return _branch(
        facts,
        [
            (lambda r: _of_type(r, "non_fast_forward"), lambda c: c["blocks_force_push"]),
            (lambda r: _of_type(r, "deletion"), lambda c: c["blocks_deletion"]),
        ],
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


# Control id -> (evidence it must have, evidence it uses if readable, rule).
_BRANCH = ((BRANCH, RULES), (CLASSIC, RULESETS))
IMPLEMENTED: dict[str, tuple[tuple[str, ...], tuple[str, ...], Rule]] = {
    "PL-GH-01": (*_BRANCH, pull_request),
    "PL-GH-02": (*_BRANCH, approvals),
    "PL-GH-03": (*_BRANCH, status_checks),
    "PL-GH-04": (*_BRANCH, no_force_push),
    "PL-GH-05": (("github.security_settings",), (), rules_token.secret_scanning),
    "PL-GH-06": (("github.secret_alerts",), (), rules_token.secret_alerts),
    "PL-GH-07": (("github.dependabot_alerts",), (), rules_token.dependabot),
    "PL-GH-08": (("github.code_scanning",), (), rules_token.code_scanning),
    "PL-GH-09": (("github.workflow_permissions",), (), rules_token.workflow_token),
    "PL-GH-10": ((WORKFLOWS,), (), pinned_actions),
}
