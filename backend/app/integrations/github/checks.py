"""Evidence that needs a token. Only the fields a rule uses are kept, never the response.

No decision here depends on the wording of an error message: GitHub does not document them.
"""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import httpx

from app.evidence.schemas import Observation, Outcome
from app.integrations.github import client as github

SCHEMA_VERSION = 1
MAX_RULESETS = 10

Extract = Callable[[Any, github.Reply], dict[str, Any]]


def observation(
    evidence_type: str,
    path: str,
    version: str,
    collected_at: datetime,
    status: int | None,
    outcome: Outcome,
    normalised: dict[str, Any],
) -> Observation:
    """For records built from extracted fields: what is extracted is what gets stored."""
    raw = json.dumps(normalised, separators=(",", ":"), sort_keys=True).encode()
    return Observation(
        evidence_type=evidence_type,
        source_uri=f"{github.API}{path}",
        collected_at=collected_at,
        collector_version=version,
        schema_version=SCHEMA_VERSION,
        http_status=status,
        outcome=outcome,
        raw_redacted=raw if normalised else b"",
        normalised=normalised,
    )


def outcome_of(reply: github.Reply) -> Outcome:
    if reply.rate_limited:
        return Outcome.RATE_LIMITED
    if reply.status == 200:
        return Outcome.COLLECTED
    if reply.status in (401, 403):
        return Outcome.FORBIDDEN
    if reply.status == 404:
        return Outcome.NOT_FOUND
    if reply.status in (301, 302, 307, 308):
        return Outcome.MOVED
    return Outcome.ERROR


def _classic(body: Any, _: github.Reply) -> dict[str, Any]:
    reviews = body.get("required_pull_request_reviews")
    checks = body.get("required_status_checks") or {}
    allowances = (reviews or {}).get("bypass_pull_request_allowances") or {}
    return {
        "require_pull_request": reviews is not None,
        "approvals": int((reviews or {}).get("required_approving_review_count", 0)),
        "dismiss_stale": bool((reviews or {}).get("dismiss_stale_reviews", False)),
        "status_checks": bool(checks.get("contexts") or checks.get("checks")),
        "blocks_force_push": not body["allow_force_pushes"]["enabled"],
        "blocks_deletion": not body["allow_deletions"]["enabled"],
        "enforce_admins": bool(body["enforce_admins"]["enabled"]),
        "bypass_allowances": sum(len(v) for v in allowances.values()),
    }


def _security(body: Any, _: github.Reply) -> dict[str, Any]:
    block = body.get("security_and_analysis") or {}

    def state(name: str) -> str | None:  # None: GitHub did not show it to this token
        found = block.get(name)
        return str(found["status"]) if found else None

    return {
        "secret_scanning": state("secret_scanning"),
        "push_protection": state("secret_scanning_push_protection"),
    }


def _secret_alerts(body: Any, reply: github.Reply) -> dict[str, Any]:
    if not isinstance(body, list):
        raise TypeError("alerts must be a list")
    return {"open": len(body), "truncated": reply.has_more}


def _dependabot(body: Any, reply: github.Reply) -> dict[str, Any]:
    if not isinstance(body, list):
        raise TypeError("alerts must be a list")
    alerts = [
        {
            "severity": str(a["security_vulnerability"]["severity"]),
            "created_at": str(a["created_at"]),
        }
        for a in body
    ]
    return {"alerts": alerts, "truncated": reply.has_more}


def _code_scanning(body: Any, _: github.Reply) -> dict[str, Any]:
    if not isinstance(body, list):
        raise TypeError("analyses must be a list")
    return {"latest_analysis": str(body[0]["created_at"]) if body else None}


def _workflow_permissions(body: Any, _: github.Reply) -> dict[str, Any]:
    return {
        "default": str(body["default_workflow_permissions"]),
        "can_approve_pull_requests": bool(body["can_approve_pull_request_reviews"]),
    }


def _one(
    http: httpx.Client, token: str, version: str, evidence_type: str, path: str, extract: Extract
) -> Observation:
    collected_at = datetime.now(UTC)
    reply = github.get(http, path, token)
    outcome = outcome_of(reply)
    normalised: dict[str, Any] = {}
    if outcome is Outcome.COLLECTED:
        try:
            normalised = {"as_of": collected_at.isoformat(), **extract(reply.body, reply)}
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            outcome = Outcome.ERROR
    return observation(
        evidence_type, path, version, collected_at, reply.status, outcome, normalised
    )


def _rulesets(
    http: httpx.Client, token: str, version: str, base: str, ids: list[int]
) -> Observation:
    """Who may bypass the rulesets in force. GitHub hides this unless the token can write them."""
    path = f"{base}/rulesets"
    collected_at = datetime.now(UTC)
    status: int | None = 200
    outcome = Outcome.COLLECTED if len(ids) <= MAX_RULESETS else Outcome.ERROR
    found = []
    for ruleset_id in ids if outcome is Outcome.COLLECTED else []:
        reply = github.get(http, f"{path}/{int(ruleset_id)}", token)
        status, outcome = reply.status, outcome_of(reply)
        if outcome is not Outcome.COLLECTED:
            break
        if not isinstance(reply.body, dict):
            outcome = Outcome.ERROR
            break
        actors = reply.body.get("bypass_actors")
        found.append(
            {
                "id": ruleset_id,
                "bypass_visible": isinstance(actors, list),
                "bypass_count": len(actors) if isinstance(actors, list) else 0,
            }
        )
    normalised = {"rulesets": found} if outcome is Outcome.COLLECTED else {}
    return observation("github.rulesets", path, version, collected_at, status, outcome, normalised)


def collect(
    http: httpx.Client,
    token: str,
    version: str,
    base: str,
    branch: str,
    ruleset_ids: list[int],
) -> list[Observation]:
    ref = quote(f"refs/heads/{branch}", safe="")
    plain = quote(branch, safe="")
    wanted: list[tuple[str, str, Extract]] = [
        ("github.branch_protection", f"{base}/branches/{plain}/protection", _classic),
        ("github.security_settings", base, _security),
        (
            "github.secret_alerts",
            f"{base}/secret-scanning/alerts?state=open&hide_secret=true&per_page=100",
            _secret_alerts,
        ),
        (
            "github.dependabot_alerts",
            f"{base}/dependabot/alerts?state=open&severity=critical,high&per_page=100",
            _dependabot,
        ),
        (
            "github.code_scanning",
            f"{base}/code-scanning/analyses?ref={ref}&per_page=1",
            _code_scanning,
        ),
        (
            "github.workflow_permissions",
            f"{base}/actions/permissions/workflow",
            _workflow_permissions,
        ),
    ]
    seen = [_one(http, token, version, kind, path, extract) for kind, path, extract in wanted]
    return [*seen, _rulesets(http, token, version, base, ruleset_ids)]
