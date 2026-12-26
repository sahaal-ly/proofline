"""Two tenants must never see or change each other's data."""

import re
import uuid
from collections.abc import Callable

import psycopg
import pytest

from app.core.config import get_settings
from app.main import create_app
from tests.conftest import UNREACHABLE_URL
from tests.integration.conftest import User

pytestmark = pytest.mark.integration
SignUp = Callable[[str], User]


def organisation_routes() -> list[tuple[str, str]]:
    """Every route under an organisation, taken from the app so new ones are covered."""
    with pytest.MonkeyPatch.context() as env:  # runs at collection time, before fixtures
        env.setenv("PROOFLINE_DATABASE_URL", UNREACHABLE_URL)
        get_settings.cache_clear()
        paths = create_app().openapi()["paths"]
        get_settings.cache_clear()
    return [(m.upper(), p) for p, methods in paths.items() if "{org_id}" in p for m in methods]


def url(path: str, org_id: str, user_id: str) -> str:
    path = path.replace("{org_id}", org_id).replace("{user_id}", user_id)
    return re.sub(r"\{\w+_id\}", str(uuid.uuid4()), path)


def test_there_are_routes_to_check() -> None:
    assert len(organisation_routes()) >= 5


@pytest.mark.parametrize(("method", "path"), organisation_routes())
def test_outsiders_and_anonymous_users_get_nothing(sign_up: SignUp, method: str, path: str) -> None:
    alice, mallory = sign_up("alice@example.com"), sign_up("mallory@example.com")
    org = alice.create_org("Alice Ltd")
    mallory.create_org("Mallory Ltd")
    body = {"email": mallory.email, "role": "owner"}
    if method == "PATCH":
        body = {"role": "owner"}
    target = url(path, org, alice.id)

    assert mallory.client.request(method, target, json=body).status_code == 404
    mallory.client.cookies.clear()
    assert mallory.client.request(method, target, json=body).status_code == 401
    assert [m["email"] for m in alice.client.get(f"/api/organisations/{org}/members").json()] == [
        alice.email
    ]


def test_each_user_lists_only_their_organisations(sign_up: SignUp) -> None:
    alice, bob = sign_up("alice@example.com"), sign_up("bob@example.com")
    alice.create_org("Alice Ltd")
    bob.create_org("Bob Ltd")
    assert [o["name"] for o in alice.client.get("/api/organisations").json()] == ["Alice Ltd"]


def test_cannot_reach_another_tenants_member_through_own_organisation(sign_up: SignUp) -> None:
    alice, bob = sign_up("alice@example.com"), sign_up("bob@example.com")
    alice.create_org("Alice Ltd")
    bobs = bob.create_org("Bob Ltd")
    mine = alice.create_org("Alice Two")
    assert alice.client.delete(f"/api/organisations/{mine}/members/{bob.id}").status_code == 404
    assert len(bob.client.get(f"/api/organisations/{bobs}/members").json()) == 1


@pytest.mark.parametrize("role", ["viewer", "analyst"])
def test_only_owners_manage_members(sign_up: SignUp, role: str) -> None:
    owner, member = sign_up("o@example.com"), sign_up("m@example.com")
    sign_up("x@example.com")
    org = owner.create_org("Acme")
    members = f"/api/organisations/{org}/members"
    assert owner.client.post(members, json={"email": member.email, "role": role}).status_code == 201

    assert member.client.get(f"/api/organisations/{org}").json()["role"] == role
    assert member.client.get(members).status_code == 200
    add = member.client.post(members, json={"email": "x@example.com", "role": "owner"})
    promote = member.client.patch(f"{members}/{member.id}", json={"role": "owner"})
    remove = member.client.delete(f"{members}/{owner.id}")
    assert [add.status_code, promote.status_code, remove.status_code] == [403, 403, 403]


def test_the_last_owner_cannot_be_removed_or_demoted(sign_up: SignUp) -> None:
    owner = sign_up("o@example.com")
    me = f"/api/organisations/{owner.create_org('Acme')}/members/{owner.id}"
    assert owner.client.delete(me).status_code == 409
    assert owner.client.patch(me, json={"role": "viewer"}).status_code == 409


def test_removed_member_loses_access_at_once(sign_up: SignUp) -> None:
    owner, member = sign_up("o@example.com"), sign_up("m@example.com")
    org = owner.create_org("Acme")
    members = f"/api/organisations/{org}/members"
    owner.client.post(members, json={"email": member.email, "role": "analyst"})
    assert owner.client.delete(f"{members}/{member.id}").status_code == 204
    assert member.client.get(f"/api/organisations/{org}").status_code == 404


# The tests below skip the application and attack the database as the application role.


def context(db: psycopg.Connection, key: str, value: str) -> None:
    db.execute("SELECT set_config(%s, %s, false)", (key, value))


def test_application_role_cannot_bypass_row_security(app_db: psycopg.Connection) -> None:
    row = app_db.execute(
        "SELECT rolsuper, rolbypassrls, rolcreaterole FROM pg_roles WHERE rolname = current_user"
    ).fetchone()
    assert row == (False, False, False)


def test_every_table_with_org_id_forces_row_security(owner_db: psycopg.Connection) -> None:
    unprotected = owner_db.execute(
        """
        SELECT c.relname FROM pg_class c
        JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'org_id'
        WHERE c.relkind IN ('r', 'p') AND NOT (c.relrowsecurity AND c.relforcerowsecurity)
        """
    ).fetchall()
    assert unprotected == []


def test_row_security_without_application_checks(
    sign_up: SignUp, app_db: psycopg.Connection
) -> None:
    alice, bob = sign_up("alice@example.com"), sign_up("bob@example.com")
    alices = alice.create_org("Alice Ltd")
    bobs = bob.create_org("Bob Ltd")

    def names() -> list[str]:
        return [r[0] for r in app_db.execute("SELECT name FROM organisations").fetchall()]

    assert names() == []  # no context, no rows
    assert app_db.execute("SELECT count(*) FROM memberships").fetchone() == (0,)

    context(app_db, "app.org_id", alices)
    assert names() == ["Alice Ltd"]
    assert (
        app_db.execute("UPDATE memberships SET role = 'viewer' WHERE org_id = %s", (bobs,)).rowcount
        == 0
    )
    assert app_db.execute("DELETE FROM memberships WHERE org_id = %s", (bobs,)).rowcount == 0
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app_db.execute(
            "INSERT INTO memberships VALUES (%s, %s, 'owner')", (bobs, uuid.UUID(alice.id))
        )
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app_db.execute("UPDATE memberships SET org_id = %s", (bobs,))
