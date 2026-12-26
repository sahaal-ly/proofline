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
        if path in routes:
            return httpx.Response(200, json=routes[path])
        return httpx.Response(404, json={"message": "Not Found"})

    return httpx.Client(base_url="https://api.github.com", transport=httpx.MockTransport(handle))
