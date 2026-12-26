import json
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from app.integrity import chain, offline, signing

ORG = "00000000-0000-0000-0000-000000000001"
SEED = "11" * 32  # fixture signing key
OTHER_SEED = "22" * 32
PUBLIC = signing.public_key_hex(SEED)
WHEN = "2026-01-01T00:00:00.000000+00:00"


def build(length: int, note: str = "original") -> list[chain.Link]:
    links: list[chain.Link] = []
    previous = chain.GENESIS
    for seq in range(1, length + 1):
        payload = {"n": seq, "note": note}
        digest = chain.digest(payload)
        assert digest
        hashed = chain.entry_hash(ORG, seq, previous, "fixture.event", None, digest, WHEN)
        links.append(
            chain.Link(ORG, seq, previous, "fixture.event", None, payload, digest, WHEN, hashed)
        )
        previous = hashed
    return links


def kinds(problems: list[chain.Problem]) -> set[str]:
    return {p.kind for p in problems}


def test_an_untouched_chain_has_no_problems() -> None:
    assert chain.check(build(3), ORG) == []


def test_edits_removals_and_reordering_are_found() -> None:
    links = build(4)
    edited = [links[0], replace(links[1], payload={"n": 99}), *links[2:]]
    assert kinds(chain.check(edited, ORG)) == {"payload_changed"}
    reactored = [links[0], replace(links[1], actor="someone"), *links[2:]]
    assert kinds(chain.check(reactored, ORG)) == {"entry_changed"}
    assert "sequence_gap" in kinds(chain.check([links[0], *links[2:]], ORG))
    assert "broken_link" in kinds(chain.check([links[0], links[2], links[1], links[3]], ORG))


def test_a_checkpoint_catches_what_the_chain_alone_cannot() -> None:
    honest = build(3)
    signed = signing.sign(SEED, ORG, 3, honest[-1].entry_hash, WHEN)
    assert signing.check(signed, honest, ORG, PUBLIC) == []

    rewritten = build(3, note="rewritten")
    truncated = honest[:2]
    assert chain.check(rewritten, ORG) == chain.check(truncated, ORG) == []
    assert kinds(signing.check(signed, rewritten, ORG, PUBLIC)) == {"chain_rewritten"}
    assert kinds(signing.check(signed, truncated, ORG, PUBLIC)) == {"chain_truncated"}


def test_forged_or_edited_checkpoints_are_rejected() -> None:
    links = build(2)
    forged = signing.sign(OTHER_SEED, ORG, 2, links[-1].entry_hash, WHEN)
    edited = signing.sign(SEED, ORG, 2, links[-1].entry_hash, WHEN).model_copy(update={"seq": 1})
    for checkpoint in (forged, edited):
        assert kinds(signing.check(checkpoint, links, ORG, PUBLIC)) == {"checkpoint_bad_signature"}


def test_the_offline_verifier(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    links = build(3)
    export = tmp_path / "chain.json"
    checkpoint = tmp_path / "checkpoint.json"
    checkpoint.write_text(signing.sign(SEED, ORG, 2, links[1].entry_hash, WHEN).model_dump_json())
    args = [str(export), str(checkpoint), "--public-key", PUBLIC]

    export.write_text(json.dumps({"org_id": ORG, "entries": [asdict(x) for x in links]}))
    assert offline.main(args) == 0
    assert "Entries after 2 are not covered" in capsys.readouterr().out

    export.write_text(json.dumps({"org_id": ORG, "entries": [asdict(links[0])]}))
    assert offline.main(args) == 1
