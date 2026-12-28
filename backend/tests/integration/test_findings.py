import uuid
from collections.abc import Callable

import httpx
import psycopg
import pytest

from tests.integration.conftest import User
from tests.integration.test_evidence import Tenant, use_fixtures

pytestmark = pytest.mark.integration
SignUp = Callable[[str], User]
NAME = "fixture-org/fixture-repo"


def unprotected(request: httpx.Request) -> httpx.Response | None:
    path = request.url.raw_path.decode().split("?")[0]
    if path.endswith("/rules/branches/release%2F1"):
        return httpx.Response(200, json=[])
    if path.endswith("/branches/release%2F1"):
        return httpx.Response(200, json={"name": "release/1", "protected": False})
    return None


def ruled(request: httpx.Request) -> httpx.Response | None:
    if "/rules/branches/" in request.url.path:
        return httpx.Response(200, json=[{"type": "pull_request", "ruleset_id": 1}])
    return None


@pytest.fixture
def alice(sign_up: SignUp) -> Tenant:
    return Tenant(sign_up("alice@example.com"), "Alice Ltd")


class Repo:
    def __init__(self, tenant: Tenant, db: psycopg.Connection) -> None:
        self.tenant, self.db, self.id = tenant, db, tenant.add()

    def collect(self, override=None) -> None:  # noqa: ANN001
        use_fixtures(self.tenant.user, override)
        self.db.execute("UPDATE assets SET last_attempt_at = NULL")
        assert self.tenant.collect(self.id).status_code == 201


def get(tenant: Tenant, what: str) -> list[dict]:
    response = tenant.user.client.get(f"{tenant.base}/{what}")
    assert response.status_code == 200, response.text
    return response.json()


def findings(tenant: Tenant) -> dict[str, dict]:
    return {f["control_id"]: f for f in get(tenant, "findings")}


def verify(tenant: Tenant) -> dict:
    return tenant.user.client.post(f"{tenant.base}/integrity/verify", json={}).json()


def test_a_removed_protection_is_drift_and_opens_findings(
    alice: Tenant, owner_db: psycopg.Connection
) -> None:
    repo = Repo(alice, owner_db)
    repo.collect()
    assert get(alice, "drift") == []
    assert findings(alice) == {}

    repo.collect(unprotected)
    changed = {(d["evidence_type"], d["field"]) for d in get(alice, "drift")}
    assert ("github.default_branch", "protected") in changed
    assert ("github.branch_rules", "rules") in changed
    assert set(findings(alice)) == {"PL-GH-01", "PL-GH-02", "PL-GH-03", "PL-GH-04"}
    assert findings(alice)["PL-GH-01"]["business_impact"]
    assert verify(alice)["ok"]


def test_only_new_evidence_resolves_and_uncertainty_changes_nothing(
    alice: Tenant, owner_db: psycopg.Connection
) -> None:
    repo = Repo(alice, owner_db)
    repo.collect(unprotected)
    repo.collect(lambda _: httpx.Response(500, json={}))
    assert {f["status"] for f in findings(alice).values()} == {"open"}
    assert findings(alice)["PL-GH-01"]["current_result"] == "NOT_TESTED"
    assert get(alice, "drift") == []  # an error is not a change

    finding = findings(alice)["PL-GH-01"]["id"]
    path = f"{alice.base}/findings/{finding}"

    def change(**body: str) -> int:
        return alice.user.client.patch(path, json=body).status_code

    assert change(status="resolved") == 409
    assert change(status="accepted") == 409
    assert change(status="accepted", note="fixture reason") == 204
    repo.collect(ruled)  # NEEDS_REVIEW is not a pass
    assert findings(alice)["PL-GH-01"]["status"] == "accepted"

    repo.collect(unprotected)
    assert len(get(alice, "findings")) == 4  # not opened twice
    assert verify(alice)["ok"]


def test_a_passing_control_resolves_and_a_later_failure_opens_a_new_finding(
    alice: Tenant, owner_db: psycopg.Connection
) -> None:
    repo = Repo(alice, owner_db)

    def unpinned(request: httpx.Request) -> httpx.Response | None:
        if request.url.path.endswith("ci.yml"):
            # jobs: {a: {uses: v/t@v1}}
            content = "am9iczoge2E6IHt1c2VzOiB2L3RAdjF9fQ=="
            return httpx.Response(200, json={"sha": "c", "content": content})
        return None

    repo.collect(unpinned)
    assert findings(alice)["PL-GH-10"]["status"] == "open"
    repo.collect()
    assert findings(alice)["PL-GH-10"]["status"] == "resolved"
    path = f"{alice.base}/findings/{findings(alice)['PL-GH-10']['id']}"
    assert alice.user.client.patch(path, json={"status": "open"}).status_code == 409
    repo.collect(unpinned)
    states = sorted(f["status"] for f in get(alice, "findings"))
    assert states == ["open", "resolved"]


@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("UPDATE findings SET status = 'resolved'", "finding_changed"),
        ("DELETE FROM findings", "finding_missing"),
        ("UPDATE drift_events SET after = 'true'", "drift_changed"),
        ("DELETE FROM drift_events", "drift_missing"),
    ],
)
def test_editing_findings_or_changes_is_detected(
    alice: Tenant, owner_db: psycopg.Connection, statement: str, expected: str
) -> None:
    repo = Repo(alice, owner_db)
    repo.collect()
    repo.collect(unprotected)
    owner_db.execute(statement)
    assert expected in {p["kind"] for p in verify(alice)["problems"]}


def test_report_and_activity(alice: Tenant, owner_db: psycopg.Connection) -> None:
    Repo(alice, owner_db).collect(unprotected)
    response = alice.user.client.post(f"{alice.base}/reports")
    assert response.status_code == 200, response.text
    assert response.content.startswith(b"<!doctype html>")
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    latest = get(alice, "integrity/activity")[0]
    assert latest["event_type"] == "report.generated"
    export = alice.user.client.get(f"{alice.base}/integrity/chain").json()
    assert export["entries"][-1]["payload"]["sha256"] == response.headers["x-report-sha256"]


def test_viewers_read_only_and_tenants_stay_apart(sign_up: SignUp, alice: Tenant,
    owner_db: psycopg.Connection) -> None:  # fmt: skip
    Repo(alice, owner_db).collect(unprotected)
    finding = findings(alice)["PL-GH-01"]["id"]
    viewer = sign_up("viewer@example.com")
    alice.user.client.post(f"{alice.base}/members", json={"email": viewer.email, "role": "viewer"})
    path = f"{alice.base}/findings/{finding}"
    assert viewer.client.patch(path, json={"status": "in_progress"}).status_code == 403
    assert viewer.client.post(f"{alice.base}/reports").status_code == 403

    bob = Tenant(sign_up("bob@example.com"), "Bob Ltd")
    assert get(bob, "findings") == [] and get(bob, "drift") == []
    stolen = f"{bob.base}/findings/{finding}"
    assert bob.user.client.patch(stolen, json={"status": "in_progress"}).status_code == 404
    assert uuid.UUID(finding)
