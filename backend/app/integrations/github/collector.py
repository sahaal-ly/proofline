"""Turn GitHub replies into observations. See docs/04-controls-and-github.md."""

import base64
import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import httpx

from app.evidence.schemas import Observation, Outcome
from app.integrations.github import client as github
from app.integrations.github import workflows

COLLECTOR_VERSION = "github-public/2"
SCHEMA_VERSION = 1

_OWNER = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})"
_REPO = r"(?!\.{1,2}$)[A-Za-z0-9._-]{1,100}"
FULL_NAME = re.compile(rf"{_OWNER}/{_REPO}")

_SENSITIVE = re.compile(r"token|secret|password|private_key|email|credential", re.IGNORECASE)


# Parts of a response that no control needs and that carry names or free text.
UNNEEDED = {"github.default_branch": {"commit"}}


def redact(value: Any) -> Any:
    """Drop any field whose name suggests a secret or a personal address, at any depth."""
    if isinstance(value, dict):
        return {k: redact(v) for k, v in value.items() if not _SENSITIVE.search(k)}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


def _outcome(reply: github.Reply) -> Outcome:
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


def _repository(body: Any, _: github.Reply) -> dict[str, Any]:
    return {
        "full_name": str(body["full_name"]),
        "private": bool(body["private"]),
        "archived": bool(body["archived"]),
        "fork": bool(body["fork"]),
        "default_branch": str(body["default_branch"]),
    }


def _branch(body: Any, _: github.Reply) -> dict[str, Any]:
    return {"name": str(body["name"]), "protected": bool(body["protected"])}


def _rules(body: Any, reply: github.Reply) -> dict[str, Any]:
    if not isinstance(body, list):
        raise TypeError("rules must be a list")
    rules = [
        {
            "type": str(rule["type"]),
            "ruleset_id": rule.get("ruleset_id"),
            "parameters": redact(rule.get("parameters") or {}),
        }
        for rule in body
    ]
    rules.sort(key=lambda r: json.dumps(r, sort_keys=True))
    return {"rules": rules, "truncated": reply.has_more}


def _observe(
    http: httpx.Client, evidence_type: str, path: str, normalise: Callable[..., dict[str, Any]]
) -> Observation:
    collected_at = datetime.now(UTC)
    reply = github.get(http, path)
    outcome = _outcome(reply)
    raw = b""
    normalised: dict[str, Any] = {}
    try:
        if reply.body is not None:
            body = reply.body
            if isinstance(body, dict):
                unneeded = UNNEEDED.get(evidence_type, set())
                body = {k: v for k, v in body.items() if k not in unneeded}
            raw = json.dumps(redact(body), separators=(",", ":"), sort_keys=True).encode()
        if outcome is Outcome.COLLECTED:
            normalised = normalise(reply.body, reply)
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        # A 200 that does not look as expected is not evidence of any configuration.
        outcome, normalised = Outcome.ERROR, {}
    return Observation(
        evidence_type=evidence_type,
        source_uri=f"{github.API}{path}",
        collected_at=collected_at,
        collector_version=COLLECTOR_VERSION,
        schema_version=SCHEMA_VERSION,
        http_status=reply.status,
        outcome=outcome,
        raw_redacted=raw,
        normalised=normalised,
    )


MAX_WORKFLOWS = 10


def _workflows(http: httpx.Client, base: str) -> Observation:
    """One record listing the actions each workflow uses. File contents are not stored."""
    path = f"{base}/contents/.github/workflows"
    collected_at = datetime.now(UTC)
    reply = github.get(http, path)
    outcome = _outcome(reply)
    normalised: dict[str, Any] = {}
    if outcome is Outcome.COLLECTED:
        try:
            names = sorted(
                str(entry["name"])
                for entry in reply.body
                if entry["type"] == "file" and str(entry["name"]).endswith((".yml", ".yaml"))
            )
            files = []
            for name in names[:MAX_WORKFLOWS]:
                reply = github.get(http, f"{path}/{quote(name, safe='')}")
                outcome = _outcome(reply)
                if outcome is not Outcome.COLLECTED:
                    break
                source = base64.b64decode(reply.body["content"])
                files.append(
                    {
                        "path": f".github/workflows/{name}",
                        "blob_sha": str(reply.body["sha"]),
                        "uses": workflows.references(source),
                    }
                )
            else:
                normalised = {"files": files, "truncated": len(names) > MAX_WORKFLOWS}
        except (KeyError, TypeError, ValueError):
            outcome = Outcome.ERROR
    return Observation(
        evidence_type="github.workflows",
        source_uri=f"{github.API}{path}",
        collected_at=collected_at,
        collector_version=COLLECTOR_VERSION,
        schema_version=SCHEMA_VERSION,
        http_status=reply.status,
        outcome=outcome,
        # What was extracted is what gets kept.
        raw_redacted=json.dumps(normalised, separators=(",", ":"), sort_keys=True).encode()
        if normalised
        else b"",
        normalised=normalised,
    )


def collect(http: httpx.Client, full_name: str) -> list[Observation]:
    if not FULL_NAME.fullmatch(full_name):
        raise ValueError("not a repository name")
    base = f"/repos/{full_name}"
    repository = _observe(http, "github.repository", base, _repository)
    if repository.outcome is not Outcome.COLLECTED:
        return [repository]  # without the repository there is no default branch to read
    branch = quote(repository.normalised["default_branch"], safe="")
    return [
        repository,
        _observe(http, "github.default_branch", f"{base}/branches/{branch}", _branch),
        _observe(
            http, "github.branch_rules", f"{base}/rules/branches/{branch}?per_page=100", _rules
        ),
        _workflows(http, base),
    ]
