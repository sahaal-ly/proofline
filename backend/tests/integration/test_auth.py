import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.integration.conftest import PASSWORD

pytestmark = pytest.mark.integration
ACCOUNT = {"email": "ana@example.com", "password": PASSWORD}


def signed_in(client: TestClient) -> None:
    assert client.post("/api/auth/register", json=ACCOUNT).status_code == 201
    assert client.post("/api/auth/login", json=ACCOUNT).status_code == 200


def test_login_me_logout(client: TestClient) -> None:
    signed_in(client)
    assert client.get("/api/auth/me").json()["email"] == "ana@example.com"
    stolen = client.cookies["proofline_session"]
    csrf = {"x-csrf-token": client.cookies["proofline_csrf"]}
    assert client.post("/api/auth/logout", headers=csrf).status_code == 204
    # A copy of the cookie is useless after logout: revocation is server side.
    client.cookies.set("proofline_session", stolen)
    assert client.get("/api/auth/me").status_code == 401


def test_cookie_flags(client: TestClient) -> None:
    client.post("/api/auth/register", json=ACCOUNT)
    cookies = client.post("/api/auth/login", json=ACCOUNT).headers.get_list("set-cookie")
    session = next(c for c in cookies if c.startswith("proofline_session="))
    assert "HttpOnly" in session and "Secure" in session and "SameSite=lax" in session


def test_secrets_are_stored_only_as_hashes(client: TestClient, owner_db) -> None:
    signed_in(client)
    password_hash = owner_db.execute("SELECT password_hash FROM users").fetchone()[0]
    assert password_hash.startswith("$argon2id$") and PASSWORD not in password_hash
    token_hash = owner_db.execute("SELECT token_hash FROM sessions").fetchone()[0]
    assert token_hash != client.cookies["proofline_session"]


@pytest.mark.parametrize(
    "body",
    [
        {"email": "ana@example.com", "password": "short-pw"},
        {"email": "not-an-email", "password": PASSWORD},
        {**ACCOUNT, "role": "owner"},
    ],
)
def test_invalid_registration_never_echoes_the_password(client: TestClient, body: dict) -> None:
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 422
    assert body["password"] not in response.text


def test_duplicate_email_is_case_insensitive(client: TestClient) -> None:
    client.post("/api/auth/register", json=ACCOUNT)
    again = {**ACCOUNT, "email": "ANA@example.com"}
    assert client.post("/api/auth/register", json=again).status_code == 409


def test_unknown_email_and_wrong_password_look_the_same(client: TestClient) -> None:
    client.post("/api/auth/register", json=ACCOUNT)
    wrong = client.post("/api/auth/login", json={**ACCOUNT, "password": "nope"})
    unknown = client.post("/api/auth/login", json={**ACCOUNT, "email": "who@example.com"})
    assert (wrong.status_code, wrong.json()) == (unknown.status_code, unknown.json())
    assert wrong.status_code == 401


def test_repeated_failures_are_rate_limited(client: TestClient) -> None:
    client.post("/api/auth/register", json=ACCOUNT)
    bad = {**ACCOUNT, "password": "nope"}
    codes = [client.post("/api/auth/login", json=bad).status_code for _ in range(5)]
    assert codes == [401] * 5
    # Even the right password is refused while the limit applies.
    assert client.post("/api/auth/login", json=ACCOUNT).status_code == 429


@pytest.mark.parametrize(
    "change",
    [
        "expires_at = now() - interval '1 second'",
        "last_seen_at = now() - interval '2 hours'",
        "revoked_at = now()",
    ],
)
def test_dead_sessions_are_refused(client: TestClient, owner_db, change: str) -> None:
    signed_in(client)
    owner_db.execute(f"UPDATE sessions SET {change}")  # noqa: S608 - fixed test strings
    assert client.get("/api/auth/me").status_code == 401


def test_disabled_account_loses_access(client: TestClient, owner_db) -> None:
    signed_in(client)
    owner_db.execute("UPDATE users SET disabled_at = now()")
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json=ACCOUNT).status_code == 401


@pytest.mark.parametrize("token", [None, "wrong"])
def test_writes_need_the_csrf_token(client: TestClient, token: str | None) -> None:
    signed_in(client)
    headers = {"x-csrf-token": token} if token else {}
    response = client.post("/api/organisations", json={"name": "Acme"}, headers=headers)
    assert response.status_code == 403
    assert client.get("/api/organisations").json() == []


def test_cross_origin_writes_are_refused(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login", json=ACCOUNT, headers={"origin": "https://attacker.example"}
    )
    assert response.status_code == 403


def test_registration_can_be_disabled(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROOFLINE_ALLOW_REGISTRATION", "false")
    get_settings.cache_clear()
    assert client.post("/api/auth/register", json=ACCOUNT).status_code == 403
