import uuid
from collections.abc import Callable, Iterator

import httpx
import psycopg
import pytest

from app.evidence import service as evidence
from app.evidence.models import Evidence
from app.integrations.github.client import get_http_client
from app.integrity import service as integrity
from tests.fixtures import github as fixtures
from tests.integration.conftest import User

pytestmark = pytest.mark.integration
SignUp = Callable[[str], User]
NAME = "fixture-org/fixture-repo"


def use_fixtures(user: User, override: fixtures.Override | None = None) -> None:
    def client() -> Iterator[httpx.Client]:
        yield fixtures.client(override)

    user.client.app.dependency_overrides[get_http_client] = client


class Tenant:
    def __init__(self, user: User, name: str) -> None:
        use_fixtures(user)
        self.user = user
        self.org = user.create_org(name)
        self.base = f"/api/organisations/{self.org}"

    def add(self, full_name: str = NAME) -> str:
        response = self.user.client.post(f"{self.base}/repositories", json={"full_name": full_name})
        assert response.status_code == 201, response.text
        return response.json()["id"]

    def collect(self, asset: str) -> httpx.Response:
        return self.user.client.post(f"{self.base}/repositories/{asset}/collect")

    def evidence(self, **params: str | int) -> dict:
        return self.user.client.get(f"{self.base}/evidence", params=params).json()


@pytest.fixture
def alice(sign_up: SignUp) -> Tenant:
    return Tenant(sign_up("alice@example.com"), "Alice Ltd")


def test_collect_stores_evidence_with_verifiable_hashes(
    alice: Tenant, owner_db: psycopg.Connection
) -> None:
    run = alice.collect(alice.add()).json()
    assert run["status"] == "succeeded"
    assert alice.evidence()["total"] == 3

    cursor = owner_db.cursor(row_factory=psycopg.rows.dict_row)
    for row in cursor.execute("SELECT * FROM evidence").fetchall():
        # Recompute from what the database returns, as verification will in Phase 5.
        assert row["raw_sha256"] == integrity.sha256_hex(bytes(row["raw_redacted"]))
        assert row["normalised_sha256"] == integrity.sha256_hex(
            integrity.canonical_json(row["normalised"])
        )
        record = evidence.record_fields(Evidence(**row))
        assert row["record_sha256"] == integrity.sha256_hex(integrity.canonical_json(record))


def test_detail_filters_and_paging(alice: Tenant) -> None:
    asset = alice.add()
    alice.collect(asset)
    only = alice.evidence(evidence_type="github.default_branch", asset_id=asset)
    assert only["total"] == 1
    detail = alice.user.client.get(f"{alice.base}/evidence/{only['items'][0]['id']}").json()
    assert detail["normalised"] == {"name": "release/1", "protected": True}
    assert detail["source_uri"].startswith("https://api.github.com/repos/")
    assert len(alice.evidence(limit=2)["items"]) == 2
    assert len(alice.evidence(limit=2, offset=2)["items"]) == 1
    assert alice.evidence(outcome="forbidden")["total"] == 0


def test_partial_collection_is_labelled_partial(alice: Tenant) -> None:
    use_fixtures(
        alice.user,
        lambda r: httpx.Response(403, json={}) if "/rules/" in r.url.path else None,
    )
    run = alice.collect(alice.add()).json()
    assert run["status"] == "partial"
    assert run["outcomes"]["github.branch_rules"] == "forbidden"


def test_missing_repository_fails_but_is_recorded(alice: Tenant) -> None:
    run = alice.collect(alice.add("fixture-org/nope")).json()
    assert run["status"] == "failed"
    assert alice.evidence()["items"][0]["outcome"] == "not_found"


def test_collection_has_a_cooldown(alice: Tenant) -> None:
    asset = alice.add()
    assert alice.collect(asset).status_code == 201
    assert alice.collect(asset).status_code == 429
    assert alice.evidence()["total"] == 3


def test_stopping_keeps_evidence_and_can_be_resumed(alice: Tenant) -> None:
    asset = alice.add()
    alice.collect(asset)
    path = f"{alice.base}/repositories/{asset}"
    assert alice.user.client.delete(path).status_code == 204
    assert alice.collect(asset).status_code == 404
    assert alice.evidence()["total"] == 3
    assert alice.add() == asset


def test_duplicates_bad_names_and_limit(alice: Tenant) -> None:
    alice.add()
    post = f"{alice.base}/repositories"

    def status(name: str) -> int:
        return alice.user.client.post(post, json={"full_name": name}).status_code

    assert status(NAME.upper()) == 409
    assert status("https://github.com/a/b") == 422
    assert [status(f"fixture-org/r{i}") for i in range(20)] == [201] * 19 + [409]


def test_viewers_can_read_but_not_collect(sign_up: SignUp, alice: Tenant) -> None:
    viewer = sign_up("viewer@example.com")
    use_fixtures(viewer)
    asset = alice.add()
    alice.user.client.post(f"{alice.base}/members", json={"email": viewer.email, "role": "viewer"})
    repositories = f"{alice.base}/repositories"
    assert viewer.client.get(repositories).status_code == 200
    assert viewer.client.get(f"{alice.base}/evidence").status_code == 200
    assert viewer.client.post(repositories, json={"full_name": "a/b"}).status_code == 403
    assert viewer.client.post(f"{repositories}/{asset}/collect").status_code == 403
    assert viewer.client.delete(f"{repositories}/{asset}").status_code == 403


def test_another_tenants_ids_do_not_work_through_my_organisation(
    sign_up: SignUp, alice: Tenant
) -> None:
    bob = Tenant(sign_up("bob@example.com"), "Bob Ltd")
    asset = bob.add()
    bob.collect(asset)
    stolen = bob.evidence()["items"][0]["id"]
    client = alice.user.client

    assert client.get(f"{alice.base}/evidence/{stolen}").status_code == 404
    assert client.delete(f"{alice.base}/repositories/{asset}").status_code == 404
    assert alice.collect(asset).status_code == 404
    assert alice.evidence(asset_id=asset)["total"] == 0


def test_database_keeps_evidence_insert_only_and_tenant_bound(
    sign_up: SignUp, alice: Tenant, app_db: psycopg.Connection
) -> None:
    alice.collect(alice.add())
    bob = Tenant(sign_up("bob@example.com"), "Bob Ltd")
    bobs_asset = bob.add()
    assert app_db.execute("SELECT count(*) FROM evidence").fetchone() == (0,)

    app_db.execute("SELECT set_config('app.org_id', %s, false)", (alice.org,))
    for statement in (
        "UPDATE evidence SET outcome = 'collected'",
        "DELETE FROM evidence",
        "TRUNCATE evidence",
        "DELETE FROM assets",
    ):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            app_db.execute(statement)
    # A row of mine cannot point at another tenant's asset.
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        app_db.execute(
            """
            INSERT INTO evidence
            SELECT %s, org_id, run_id, %s, evidence_type, source_uri, collected_at,
                   collector_version, schema_version, http_status, outcome, raw_redacted,
                   normalised, raw_sha256, normalised_sha256, record_sha256
            FROM evidence LIMIT 1
            """,
            (uuid.uuid4(), bobs_asset),
        )
