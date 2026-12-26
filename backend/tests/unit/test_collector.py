import httpx
import pytest

from app.evidence.schemas import Outcome
from app.integrations.github import client as github
from app.integrations.github import collector
from app.integrity import service as integrity
from tests.fixtures import github as fixtures

NAME = "fixture-org/fixture-repo"


def answer(response: httpx.Response) -> httpx.Client:
    return fixtures.client(lambda _: response)


def test_collects_four_kinds_of_evidence() -> None:
    seen = collector.collect(fixtures.client(), NAME)
    assert [(s.evidence_type, s.outcome) for s in seen] == [
        ("github.repository", Outcome.COLLECTED),
        ("github.default_branch", Outcome.COLLECTED),
        ("github.branch_rules", Outcome.COLLECTED),
        ("github.workflows", Outcome.COLLECTED),
    ]
    assert seen[1].normalised == {"name": "release/1", "protected": True}
    assert [r["type"] for r in seen[2].normalised["rules"]] == ["deletion", "non_fast_forward"]


def test_secrets_and_addresses_are_removed_before_storage() -> None:
    stored = b"".join(s.raw_redacted for s in collector.collect(fixtures.client(), NAME))
    assert b"CANARY" not in stored.upper()
    assert b"canary@example.com" not in stored


@pytest.mark.parametrize(
    ("response", "outcome"),
    [
        (httpx.Response(404, json={}), Outcome.NOT_FOUND),
        (httpx.Response(403, json={}), Outcome.FORBIDDEN),
        (httpx.Response(403, json={}, headers={"x-ratelimit-remaining": "0"}), "rate_limited"),
        (httpx.Response(429, json={}), Outcome.RATE_LIMITED),
        (httpx.Response(301, headers={"location": "https://attacker.example/x"}), Outcome.MOVED),
        (httpx.Response(500, text="oops"), Outcome.ERROR),
        (httpx.Response(200, text="<html>not json"), Outcome.ERROR),
        (httpx.Response(200, json={"unexpected": True}), Outcome.ERROR),
        (httpx.Response(200, json=["a list"]), Outcome.ERROR),
        (httpx.Response(200, content=b"x" * (github.MAX_BYTES + 1)), Outcome.ERROR),
    ],
)
def test_failures_are_recorded_and_never_read_as_configuration(
    response: httpx.Response, outcome: str
) -> None:
    seen = collector.collect(answer(response), NAME)
    assert len(seen) == 1  # nothing else is asked for without the repository
    assert seen[0].outcome == outcome
    assert seen[0].normalised == {}


def test_timeout_is_an_error_with_no_http_status() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("fixture", request=request)

    seen = collector.collect(fixtures.client(fail), NAME)
    assert (seen[0].outcome, seen[0].http_status, seen[0].raw_redacted) == ("error", None, b"")


@pytest.mark.parametrize(
    "name",
    [
        "owner",
        "owner/..",
        "owner/.",
        "a/b/c",
        "owner/repo?x=1",
        "owner/repo#x",
        "../orgs/x",
        "https://attacker.example/x",
        "owner/re po",
        "-owner/repo",
        "owner/repo\n",
    ],
)
def test_names_that_could_change_the_request_are_refused(name: str) -> None:
    with pytest.raises(ValueError, match="not a repository name"):
        collector.collect(fixtures.client(), name)


def test_canonical_json_ignores_key_order() -> None:
    assert integrity.canonical_json({"b": 1, "a": 2}) == b'{"a":2,"b":1}'


def workflows_only(override: fixtures.Override) -> Outcome:
    seen = collector.collect(fixtures.client(override), NAME)[-1]
    assert seen.evidence_type == "github.workflows"
    if seen.outcome is not Outcome.COLLECTED:
        assert (seen.normalised, seen.raw_redacted) == ({}, b"")
    return seen.outcome


def test_one_unreadable_workflow_file_spoils_the_whole_record() -> None:
    def file_reply(response: httpx.Response) -> fixtures.Override:
        return lambda r: response if r.url.path.endswith("ci.yml") else None

    assert workflows_only(file_reply(httpx.Response(403, json={}))) is Outcome.FORBIDDEN
    assert workflows_only(file_reply(httpx.Response(200, json={}))) is Outcome.ERROR
    broken = httpx.Response(200, json={"sha": "x", "content": "am9iczogWw=="})
    assert workflows_only(file_reply(broken)) is Outcome.ERROR


def test_more_workflows_than_the_limit_is_marked_truncated() -> None:
    def many(request: httpx.Request) -> httpx.Response | None:
        if request.url.path.endswith("/workflows"):
            names = [{"name": f"w{n}.yml", "type": "file"} for n in range(11)]
            return httpx.Response(200, json=names)
        if "/workflows/w" in request.url.path:
            return httpx.Response(200, json={"sha": "x", "content": "am9iczoge30="})
        return None

    seen = collector.collect(fixtures.client(many), NAME)[-1]
    assert seen.normalised["truncated"] is True
    assert len(seen.normalised["files"]) == collector.MAX_WORKFLOWS
