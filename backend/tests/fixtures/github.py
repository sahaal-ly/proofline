"""FIXTURE DATA. Hand-written, shaped like GitHub's public API. Never used by the application."""

import base64
from collections.abc import Callable

import httpx

REPOSITORY = {
    "full_name": "fixture-org/fixture-repo",
    "private": False,
    "archived": False,
    "fork": False,
    "default_branch": "release/1",
    "temp_clone_token": "FIXTURE-CANARY-TOKEN",
    "owner": {"login": "fixture-org", "email": "canary@example.com"},
}
BRANCH = {
    "name": "release/1",
    "protected": True,
    "commit": {"commit": {"message": "FIXTURE-CANARY-SECRET in free text"}},
}
RULES = [
    {"type": "non_fast_forward", "ruleset_id": 2},
    {"type": "deletion", "ruleset_id": 1},
]

PINNED = "a" * 40
WORKFLOW = f"""
jobs:
  build:
    steps:
      - uses: actions/checkout@v4
      - uses: fixture-vendor/tool@{PINNED}
      - run: echo FIXTURE-CANARY-SECRET
"""

TOKEN = "github_pat_FIXTURE00000000000000000000"  # fixture, not a real token
ON = {"enabled": True}
OFF = {"enabled": False}


def token_routes(base: str) -> dict[str, object]:
    """Answers only a request that carries the token."""
    return {
        "/user": {"login": "fixture-user"},
        f"{base}/branches/release%2F1/protection": {
            "required_pull_request_reviews": {
                "required_approving_review_count": 1,
                "dismiss_stale_reviews": True,
                "bypass_pull_request_allowances": {"users": [], "teams": []},
            },
            "required_status_checks": {"contexts": ["ci"]},
            "enforce_admins": ON,
            "allow_force_pushes": OFF,
            "allow_deletions": OFF,
        },
        f"{base}/secret-scanning/alerts": [{"secret": "FIXTURE-CANARY-SECRET"}],
        f"{base}/dependabot/alerts": [],
        f"{base}/code-scanning/analyses": [{"created_at": "2026-01-01T00:00:00Z"}],
        f"{base}/actions/permissions/workflow": {
            "default_workflow_permissions": "read",
            "can_approve_pull_request_reviews": False,
        },
        f"{base}/rulesets/1": {"id": 1},
        f"{base}/rulesets/2": {"id": 2, "bypass_actors": []},
    }


Override = Callable[[httpx.Request], httpx.Response | None]


def client(override: Override | None = None) -> httpx.Client:
    """An httpx client that answers from the fixtures and never touches the network."""

    def handle(request: httpx.Request) -> httpx.Response:
        if override and (response := override(request)) is not None:
            return response
        path = request.url.raw_path.decode().split("?")[0]
        base = "/repos/fixture-org/fixture-repo"
        routes = {
            base: REPOSITORY,
            f"{base}/branches/release%2F1": BRANCH,
            f"{base}/rules/branches/release%2F1": RULES,
            f"{base}/contents/.github/workflows": [{"name": "ci.yml", "type": "file"}],
            f"{base}/contents/.github/workflows/ci.yml": {
                "sha": "b" * 40,
                "content": base64.b64encode(WORKFLOW.encode()).decode(),
            },
        }
        if request.headers.get("authorization") == f"Bearer {TOKEN}":
            routes |= token_routes(base)
            routes[base] = REPOSITORY | {
                "security_and_analysis": {
                    "secret_scanning": {"status": "enabled"},
                    "secret_scanning_push_protection": {"status": "enabled"},
                }
            }
        if path in routes:
            return httpx.Response(200, json=routes[path])
        return httpx.Response(404, json={"message": "Not Found"})

    return httpx.Client(base_url="https://api.github.com", transport=httpx.MockTransport(handle))
