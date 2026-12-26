import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.controls import service
from app.controls.catalog import CONTROLS
from app.controls.models import Evaluation
from app.controls.rules import IMPLEMENTED, Status, is_pinned
from app.evidence.service import RunRecord
from app.integrations.github import workflows

NOW = datetime.now(UTC)
CONTROL = {c.id: c for c in CONTROLS}
FULL = [
    {
        "type": "pull_request",
        "parameters": {
            "required_approving_review_count": 1,
            "dismiss_stale_reviews_on_push": True,
        },
    },
    {
        "type": "required_status_checks",
        "parameters": {"required_status_checks": [{"context": "ci"}]},
    },
    {"type": "non_fast_forward", "parameters": {}},
    {"type": "deletion", "parameters": {}},
]
BRANCH_CONTROLS = ["PL-GH-01", "PL-GH-02", "PL-GH-03", "PL-GH-04"]


def record(kind: str, normalised: dict, outcome: str = "collected", intact: bool = True):  # noqa: ANN201
    return RunRecord(uuid.uuid4(), kind, outcome, normalised, NOW, intact)


def branch(rules: list, protected: bool = False, truncated: bool = False) -> list[RunRecord]:
    return [
        record("github.default_branch", {"name": "main", "protected": protected}),
        record("github.branch_rules", {"rules": rules, "truncated": truncated}),
    ]


def judge(control: str, records: list[RunRecord]) -> Status:
    return service.judge(CONTROL[control], records)[0].status


def test_there_are_ten_controls_and_five_are_automated() -> None:
    assert [c.id for c in CONTROLS] == [f"PL-GH-{n:02}" for n in range(1, 11)]
    assert sorted(IMPLEMENTED) == [*BRANCH_CONTROLS, "PL-GH-10"]


@pytest.mark.parametrize("control", BRANCH_CONTROLS)
def test_branch_controls(control: str) -> None:
    # A ruleset that requires it is never a PASS while bypass actors are invisible.
    assert judge(control, branch(FULL, protected=True)) is Status.NEEDS_REVIEW
    assert judge(control, branch([])) is Status.FAIL
    # Classic protection might provide it, and we cannot see that.
    assert judge(control, branch([], protected=True)) is Status.NOT_TESTED
    assert judge(control, branch([], truncated=True)) is Status.NOT_TESTED


def test_partial_settings_do_not_satisfy() -> None:
    weak = [{"type": "pull_request", "parameters": {"required_approving_review_count": 0}}]
    assert judge("PL-GH-02", branch(weak)) is Status.FAIL
    assert judge("PL-GH-04", branch([{"type": "deletion", "parameters": {}}])) is Status.FAIL


@pytest.mark.parametrize("outcome", ["forbidden", "not_found", "rate_limited", "moved", "error"])
def test_a_failed_request_is_never_pass_or_fail(outcome: str) -> None:
    records = branch([])
    records[1] = record("github.branch_rules", {}, outcome)
    for control in BRANCH_CONTROLS:
        assert judge(control, records) is Status.NOT_TESTED


def test_missing_altered_or_malformed_evidence_is_not_tested() -> None:
    assert judge("PL-GH-01", branch([])[:1]) is Status.NOT_TESTED
    altered = branch([])
    altered[1] = record("github.branch_rules", {"rules": [], "truncated": False}, intact=False)
    assert judge("PL-GH-01", altered) is Status.NOT_TESTED
    assert judge("PL-GH-10", [record("github.workflows", {})]) is Status.NOT_TESTED
    assert judge("PL-GH-05", []) is Status.NOT_TESTED


def files(*uses: str, truncated: bool = False) -> list[RunRecord]:
    found = [{"path": "ci.yml", "uses": list(uses)}]
    return [record("github.workflows", {"files": found, "truncated": truncated})]


def test_pinned_actions() -> None:
    sha = "a" * 40
    assert judge("PL-GH-10", files(f"v/t@{sha}", "actions/checkout@v4", "./local")) is Status.PASS
    assert judge("PL-GH-10", files("v/t@v1")) is Status.FAIL
    assert judge("PL-GH-10", files("v/t@v1", truncated=True)) is Status.FAIL
    assert judge("PL-GH-10", files(f"v/t@{sha}", truncated=True)) is Status.NOT_TESTED
    empty = [record("github.workflows", {"files": [], "truncated": False})]
    assert judge("PL-GH-10", empty) is Status.NOT_TESTED
    assert is_pinned("docker://alpine@sha256:" + "a" * 64)
    assert not is_pinned("docker://alpine:3")
    assert not is_pinned("v/t@abc1234")


def test_reading_workflow_files() -> None:
    source = (
        b"jobs:\n  a:\n    uses: o/r/.github/workflows/x.yml@v1\n"
        b"  b:\n    steps:\n      - uses: v/t@v2\n"
    )
    assert workflows.references(source) == ["o/r/.github/workflows/x.yml@v1", "v/t@v2"]
    for bad in (
        b"a: &a [x]\njobs: {j: {steps: *a}}",  # aliases
        b"jobs: [",
        b"name: no jobs",
        b"jobs: {j: {steps: 3}}",
        b"x" * 200_000,
        b"!!python/object/apply:os.system ['true']",
    ):
        with pytest.raises(ValueError):
            workflows.references(bad)


def test_old_evidence_is_stale_and_keeps_the_last_answer() -> None:
    def at(age: timedelta, status: str) -> service.Current:
        collected = NOW - age
        return service.current(Evaluation(status=status, evidence_collected_at=collected), NOW)

    assert at(timedelta(hours=23), "PASS") == service.Current("PASS", None)
    assert at(timedelta(hours=25), "PASS") == service.Current("STALE_EVIDENCE", "PASS")
    assert at(timedelta(hours=25), "NOT_TESTED") == service.Current("STALE_EVIDENCE", None)


def test_the_worst_status_wins() -> None:
    assert service.worst(["PASS", "FAIL", "NEEDS_REVIEW"]) == "FAIL"
    assert service.worst(["PASS", "NOT_TESTED"]) == "NOT_TESTED"
    assert service.worst(["PASS", "STALE_EVIDENCE"]) == "STALE_EVIDENCE"
    assert service.worst([]) == "NOT_TESTED"
