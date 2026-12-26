"""Tamper with the database as its owner, the way an attacker with that access would."""

import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_engine, set_context
from app.integrity import offline
from app.integrity import service as chain_service
from tests.integration.conftest import User
from tests.integration.test_evidence import Tenant

pytestmark = pytest.mark.integration
SignUp = Callable[[str], User]
SEED = "11" * 32  # fixture signing key


@pytest.fixture(autouse=True)
def signing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROOFLINE_SIGNING_KEY", SEED)
    get_settings.cache_clear()


@pytest.fixture
def alice(sign_up: SignUp) -> Tenant:
    tenant = Tenant(sign_up("alice@example.com"), "Alice Ltd")
    tenant.collect(tenant.add())
    return tenant


def verify(tenant: Tenant, checkpoint: dict | None = None) -> dict:
    response = tenant.user.client.post(
        f"{tenant.base}/integrity/verify", json={"checkpoint": checkpoint}
    )
    assert response.status_code == 200, response.text
    return response.json()


def sign(tenant: Tenant):  # noqa: ANN201
    return tenant.user.client.post(f"{tenant.base}/integrity/checkpoints")


def kinds(report: dict) -> set[str]:
    return {p["kind"] for p in report["problems"]}


def test_untouched_data_verifies(alice: Tenant) -> None:
    report = verify(alice)
    # organisation, repository, four evidence records, ten control results
    assert (report["ok"], report["entries"], report["evidence_records"]) == (True, 16, 4)


def test_member_changes_are_chained(sign_up: SignUp, alice: Tenant) -> None:
    bob = sign_up("bob@example.com")
    members = f"{alice.base}/members"
    alice.user.client.post(members, json={"email": bob.email, "role": "viewer"})
    alice.user.client.patch(f"{members}/{bob.id}", json={"role": "analyst"})
    alice.user.client.delete(f"{members}/{bob.id}")
    export = alice.user.client.get(f"{alice.base}/integrity/chain").json()
    assert [e["event_type"] for e in export["entries"]][-3:] == [
        "member.added",
        "member.role_changed",
        "member.removed",
    ]
    assert bob.email not in str(export)
    assert verify(alice)["ok"]


@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("UPDATE evidence SET raw_redacted = 'x'::bytea", "evidence_changed"),
        ("UPDATE evidence SET normalised = '{\"protected\": true}'", "evidence_changed"),
        ("UPDATE evidence SET outcome = 'not_found'", "evidence_changed"),
        ("DELETE FROM evidence", "evidence_missing"),
        ("DELETE FROM audit_entries WHERE seq = 3", "sequence_gap"),
        ("DELETE FROM audit_entries WHERE seq = 16", "head_mismatch"),
        ("UPDATE audit_entries SET actor = NULL WHERE seq = 2", "entry_changed"),
        ("UPDATE audit_entries SET payload = '{}' WHERE seq = 3", "payload_changed"),
    ],
)
def test_tampering_is_reported_and_blocks_signing(
    alice: Tenant, owner_db: psycopg.Connection, statement: str, expected: str
) -> None:
    owner_db.execute(statement)
    report = verify(alice)
    assert not report["ok"]
    assert expected in kinds(report)
    assert sign(alice).status_code == 409


def test_an_inserted_record_is_not_on_the_chain(
    alice: Tenant, owner_db: psycopg.Connection
) -> None:
    owner_db.execute(
        """
        INSERT INTO evidence
        SELECT gen_random_uuid(), org_id, run_id, asset_id, evidence_type, source_uri,
               collected_at, collector_version, schema_version, http_status, outcome,
               raw_redacted, normalised, raw_sha256, normalised_sha256, record_sha256
        FROM evidence LIMIT 1
        """
    )
    assert "evidence_not_chained" in kinds(verify(alice))


def test_exported_checkpoint_catches_a_consistent_truncation(
    alice: Tenant, owner_db: psycopg.Connection
) -> None:
    exported = sign(alice).json()
    assert sign(alice).json() == exported  # same position is not signed twice
    assert verify(alice, exported)["anchored_to"] == 16

    # A careful attacker removes every result and the last record, then repairs the head.
    owner_db.execute("DELETE FROM evaluations")
    owner_db.execute(
        "DELETE FROM evidence WHERE id::text = "
        "(SELECT payload->>'evidence_id' FROM audit_entries WHERE seq = 6)"
    )
    owner_db.execute("DELETE FROM audit_entries WHERE seq > 5")
    owner_db.execute(
        "UPDATE audit_chain_heads SET seq = 5, head_hash = "
        "(SELECT entry_hash FROM audit_entries WHERE seq = 5)"
    )
    owner_db.execute("DELETE FROM checkpoints")

    assert verify(alice)["ok"]  # the documented limit: nothing inside can tell
    report = verify(alice, exported)
    assert kinds(report) == {"chain_truncated"}
    assert report["anchored_to"] is None


def test_offline_check_of_what_the_api_exports(alice: Tenant, tmp_path) -> None:  # noqa: ANN001
    import json

    checkpoint = sign(alice).json()
    export = alice.user.client.get(f"{alice.base}/integrity/chain").json()
    (tmp_path / "chain.json").write_text(json.dumps(export))
    (tmp_path / "checkpoint.json").write_text(json.dumps(checkpoint))
    public = alice.user.client.get(f"{alice.base}/integrity").json()["signing"]["public_key"]
    paths = [str(tmp_path / "chain.json"), str(tmp_path / "checkpoint.json")]
    assert offline.main([*paths, "--public-key", public]) == 0


def test_viewers_verify_but_do_not_sign(sign_up: SignUp, alice: Tenant) -> None:
    viewer = sign_up("viewer@example.com")
    alice.user.client.post(f"{alice.base}/members", json={"email": viewer.email, "role": "viewer"})
    base = f"{alice.base}/integrity"
    assert viewer.client.post(f"{base}/verify", json={}).json()["ok"]
    assert viewer.client.post(f"{base}/checkpoints").status_code == 403


def test_without_a_key_nothing_is_signed_or_vouched_for(
    alice: Tenant, monkeypatch: pytest.MonkeyPatch
) -> None:
    exported = sign(alice).json()
    monkeypatch.setenv("PROOFLINE_SIGNING_KEY", "")
    get_settings.cache_clear()
    assert sign(alice).status_code == 503
    assert kinds(verify(alice, exported)) == {"checkpoint_not_checked"}


def test_database_keeps_the_chain_insert_only(alice: Tenant, app_db: psycopg.Connection) -> None:
    sign(alice)
    assert app_db.execute("SELECT count(*) FROM audit_entries").fetchone() == (0,)
    app_db.execute("SELECT set_config('app.org_id', %s, false)", (alice.org,))
    for statement in (
        "UPDATE audit_entries SET actor = NULL",
        "DELETE FROM audit_entries",
        "DELETE FROM checkpoints",
        "UPDATE checkpoints SET seq = 1",
        "DELETE FROM audit_chain_heads",
    ):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            app_db.execute(statement)


def test_migration_adopts_evidence_collected_before_the_chain(
    alice: Tenant, urls: dict[str, str]
) -> None:
    config = Config("alembic.ini")
    config.attributes["url"] = urls["owner"]
    command.downgrade(config, "0002")
    command.upgrade(config, "head")
    # The downgrade removed the group grants along with the tables; upgrade restores them.
    export = alice.user.client.get(f"{alice.base}/integrity/chain").json()
    assert [e["event_type"] for e in export["entries"]] == ["evidence.adopted"] * 4
    assert verify(alice)["ok"]


def test_simultaneous_writers_cannot_fork_the_chain(alice: Tenant) -> None:
    org_id = uuid.UUID(alice.org)

    def write(n: int) -> None:
        with Session(get_engine()) as session:
            set_context(session, "app.org_id", org_id)
            chain_service.append(session, org_id, "fixture.event", None, {"n": n})
            session.commit()

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(write, range(40)))
    report = verify(alice)
    assert (report["ok"], report["entries"]) == (True, 56)
