from collections.abc import Callable

import httpx
import psycopg
import pytest

from tests.integration.conftest import User
from tests.integration.test_evidence import Tenant, use_fixtures

pytestmark = pytest.mark.integration
SignUp = Callable[[str], User]


@pytest.fixture
def alice(sign_up: SignUp) -> Tenant:
    return Tenant(sign_up("alice@example.com"), "Alice Ltd")


def controls(tenant: Tenant) -> dict[str, dict]:
    response = tenant.user.client.get(f"{tenant.base}/controls")
    assert response.status_code == 200, response.text
    return {c["id"]: c for c in response.json()}


def verify(tenant: Tenant) -> dict:
    return tenant.user.client.post(f"{tenant.base}/integrity/verify", json={}).json()


def test_nothing_is_tested_before_collection(alice: Tenant) -> None:
    assert {c["status"] for c in controls(alice).values()} == {"NOT_TESTED"}
    alice.add()
    assert {c["status"] for c in controls(alice).values()} == {"NOT_TESTED"}


def test_collection_evaluates_and_cites_its_evidence(alice: Tenant) -> None:
    alice.collect(alice.add())
    found = controls(alice)
    # Fixture branch is protected (classic) with force push and deletion rules only.
    assert found["PL-GH-01"]["status"] == "NOT_TESTED"
    assert found["PL-GH-04"]["status"] == "NEEDS_REVIEW"
    assert found["PL-GH-10"]["status"] == "PASS"
    assert "Connect a GitHub token" in found["PL-GH-06"]["results"][0]["reason"]
    cited = found["PL-GH-10"]["results"][0]["evidence_ids"]
    detail = alice.user.client.get(f"{alice.base}/evidence/{cited[0]}").json()
    assert detail["evidence_type"] == "github.workflows"
    assert "CANARY" not in detail["raw_redacted"]
    report = verify(alice)
    assert (report["ok"], report["evaluations"]) == (True, 10)


def test_a_later_failed_collection_withdraws_the_result(
    alice: Tenant, owner_db: psycopg.Connection
) -> None:
    asset = alice.add()
    alice.collect(asset)
    use_fixtures(alice.user, lambda _: httpx.Response(403, json={}))
    owner_db.execute("UPDATE assets SET last_attempt_at = NULL")
    alice.collect(asset)
    assert controls(alice)["PL-GH-10"]["status"] == "NOT_TESTED"


@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("UPDATE evaluations SET status = 'PASS' WHERE control_id = 'PL-GH-01'",
         "evaluation_changed"),
        ("DELETE FROM evaluations WHERE control_id = 'PL-GH-01'", "evaluation_missing"),
    ],
)  # fmt: skip
def test_editing_a_result_is_detected(
    alice: Tenant, owner_db: psycopg.Connection, statement: str, expected: str
) -> None:
    alice.collect(alice.add())
    owner_db.execute(statement)
    assert expected in {p["kind"] for p in verify(alice)["problems"]}


def test_results_are_insert_only_and_per_tenant(
    sign_up: SignUp, alice: Tenant, app_db: psycopg.Connection
) -> None:
    alice.collect(alice.add())
    bob = Tenant(sign_up("bob@example.com"), "Bob Ltd")
    bob.add()
    assert {c["status"] for c in controls(bob).values()} == {"NOT_TESTED"}
    assert app_db.execute("SELECT count(*) FROM evaluations").fetchone() == (0,)
    app_db.execute("SELECT set_config('app.org_id', %s, false)", (alice.org,))
    for statement in ("UPDATE evaluations SET status = 'PASS'", "DELETE FROM evaluations"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            app_db.execute(statement)
