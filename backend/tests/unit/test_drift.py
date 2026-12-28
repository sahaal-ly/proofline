import pytest
from fastapi import HTTPException

from app.core import limits
from app.drift import service
from app.reports import html


def test_only_real_setting_changes_are_reported() -> None:
    before = {"as_of": "a", "default": "read", "can_approve_pull_requests": False}
    after = {"as_of": "b", "default": "write", "can_approve_pull_requests": False}
    assert service.changes("github.workflow_permissions", before, after) == [
        ("default", "read", "write")
    ]
    scan = "github.code_scanning"
    assert service.changes(scan, {"latest_analysis": "a"}, {"latest_analysis": "b"}) == []
    one = {"files": [{"path": "ci.yml", "blob_sha": "1", "uses": ["a@1"]}]}
    two = {"files": [{"path": "ci.yml", "blob_sha": "2", "uses": ["a@1"]}]}
    assert service.changes("github.workflows", one, two) == []


def test_expensive_requests_are_limited() -> None:
    for _ in range(3):
        limits.check("fixture-key", limit=3)
    with pytest.raises(HTTPException):
        limits.check("fixture-key", limit=3)


def test_hostile_names_are_escaped_in_the_report() -> None:
    from datetime import UTC, datetime

    from app.integrity.schemas import Report

    checked = Report(
        ok=False, verified_at=datetime.now(UTC), entries=0, evidence_records=0, evaluations=0,
        stored_checkpoints=0, anchored_to=None, problem_count=1, problems=[],
    )  # fmt: skip
    hostile = '<img src="http://attacker.example/x"/> <b>unclosed & "quoted"'
    report = html.build(hostile, datetime.now(UTC), None, checked, [], [], [])
    assert b"<img" not in report and b"&lt;img" in report
