import logging
import uuid
from collections.abc import Callable
from datetime import timedelta

import httpx
import psycopg
import pytest

from app import worker
from app.core.config import get_settings
from tests.fixtures import github as fixtures
from tests.integration.conftest import User
from tests.integration.test_evidence import Tenant, use_fixtures

pytestmark = pytest.mark.integration
SignUp = Callable[[str], User]
TOKEN = fixtures.TOKEN


@pytest.fixture(autouse=True)
def keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROOFLINE_ENCRYPTION_KEY", "33" * 32)  # fixture key
    get_settings.cache_clear()


@pytest.fixture
def alice(sign_up: SignUp) -> Tenant:
    return Tenant(sign_up("alice@example.com"), "Alice Ltd")


def connect(tenant: Tenant, token: str = TOKEN) -> httpx.Response:
    return tenant.user.client.put(f"{tenant.base}/github-token", json={"token": token})


def test_the_token_is_stored_encrypted_and_never_shown(
    alice: Tenant, owner_db: psycopg.Connection, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    connected = connect(alice)
    assert connected.status_code == 200, connected.text
    assert (connected.json()["login"], connected.json()["hint"]) == ("fixture-user", TOKEN[-4:])
    alice.collect(alice.add())

    shown = connected.text + alice.user.client.get(f"{alice.base}/github-token").text
    export = alice.user.client.get(f"{alice.base}/integrity/chain").text
    items = alice.evidence(limit=50)["items"]
    details = "".join(
        alice.user.client.get(f"{alice.base}/evidence/{item['id']}").text for item in items
    )
    stored = owner_db.execute("SELECT nonce || ciphertext FROM github_credentials").fetchone()
    assert stored and TOKEN.encode() not in bytes(stored[0])
    for text in (shown, export, details, caplog.text):
        assert TOKEN not in text
        assert "CANARY" not in text


def test_a_token_unlocks_the_remaining_controls(alice: Tenant) -> None:
    connect(alice)
    assert alice.collect(alice.add()).json()["status"] == "succeeded"
    assert alice.evidence(limit=50)["total"] == 11
    found = {c["id"]: c["status"] for c in alice.user.client.get(f"{alice.base}/controls").json()}
    assert [found[f"PL-GH-{n:02}"] for n in range(1, 11)] == [
        "PASS", "PASS", "PASS", "PASS", "PASS",
        "FAIL", "PASS", "FAIL", "PASS", "PASS",
    ]  # fmt: skip
    assert alice.user.client.post(f"{alice.base}/integrity/verify", json={}).json()["ok"]


@pytest.mark.parametrize(
    ("token", "reply", "status"),
    [
        ("ghp_" + "a" * 36, None, 422),  # classic tokens are refused outright
        ("not a token", None, 422),
        (TOKEN, 401, 422),
        (TOKEN, 500, 502),
    ],
)
def test_bad_tokens_are_not_stored(
    alice: Tenant, token: str, reply: int | None, status: int
) -> None:
    if reply:
        use_fixtures(alice.user, lambda _: httpx.Response(reply, json={}))
    response = connect(alice, token)
    assert response.status_code == status
    assert token not in response.text
    assert alice.user.client.get(f"{alice.base}/github-token").json()["connected"] is False


def test_only_owners_connect_or_remove(sign_up: SignUp, alice: Tenant) -> None:
    analyst = sign_up("analyst@example.com")
    use_fixtures(analyst)
    member = {"email": analyst.email, "role": "analyst"}
    alice.user.client.post(f"{alice.base}/members", json=member)
    path = f"{alice.base}/github-token"
    assert analyst.client.put(path, json={"token": TOKEN}).status_code == 403
    assert analyst.client.delete(path).status_code == 403
    assert analyst.client.get(path).status_code == 200

    connect(alice)
    assert alice.user.client.delete(path).status_code == 204
    assert alice.user.client.get(path).json()["connected"] is False


def test_a_ciphertext_copied_to_another_organisation_is_useless(
    sign_up: SignUp, alice: Tenant, owner_db: psycopg.Connection
) -> None:
    bob = Tenant(sign_up("bob@example.com"), "Bob Ltd")
    connect(alice)
    owner_db.execute(
        "INSERT INTO github_credentials SELECT %s, nonce, ciphertext, login, hint, "
        "expires_at, created_by, created_at FROM github_credentials",
        (uuid.UUID(bob.org),),
    )
    assert bob.collect(bob.add()).status_code == 409
    assert bob.evidence()["total"] == 0


def test_without_an_encryption_key_nothing_is_accepted(
    alice: Tenant, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PROOFLINE_ENCRYPTION_KEY", "")
    get_settings.cache_clear()
    assert connect(alice).status_code == 503


def test_the_worker_collects_only_what_is_due(
    sign_up: SignUp, alice: Tenant, owner_db: psycopg.Connection
) -> None:
    bob = Tenant(sign_up("bob@example.com"), "Bob Ltd")
    connect(alice)
    alice.add()
    bob.add()
    interval = timedelta(hours=12)

    assert worker.run_once(fixtures.client(), interval) == 2
    assert worker.run_once(fixtures.client(), interval) == 0
    # Each organisation gets its own credential, or none.
    assert (alice.evidence()["total"], bob.evidence()["total"]) == (11, 4)
    actors = owner_db.execute(
        "SELECT DISTINCT actor FROM audit_entries WHERE event_type = 'evidence.recorded'"
    ).fetchall()
    assert actors == [(None,)]

    owner_db.execute("UPDATE assets SET last_attempt_at = now() - interval '13 hours'")
    assert worker.run_once(fixtures.client(), interval) == 2


def test_the_worker_function_returns_ids_only(alice: Tenant, app_db: psycopg.Connection) -> None:
    alice.add()
    cursor = app_db.execute("SELECT * FROM app_due_assets(now())")
    assert [column.name for column in cursor.description or []] == ["org_id", "asset_id"]
    assert app_db.execute("SELECT count(*) FROM assets").fetchone() == (0,)
    assert app_db.execute("SELECT count(*) FROM github_credentials").fetchone() == (0,)
