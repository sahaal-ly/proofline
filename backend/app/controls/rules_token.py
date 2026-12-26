"""Rules for evidence that only a token can read."""

from datetime import datetime, timedelta

from app.controls.status import Facts, Result, Status

OVERDUE = {"critical": timedelta(days=7), "high": timedelta(days=30)}
SCAN_MAX_AGE = timedelta(days=30)


def secret_scanning(facts: Facts) -> Result:
    found = facts["github.security_settings"]
    states = (found["secret_scanning"], found["push_protection"])
    if None in states:
        return Result(Status.NOT_TESTED, "GitHub did not show these settings to this token.")
    if states == ("enabled", "enabled"):
        return Result(Status.PASS, "Secret scanning and push protection are enabled.")
    return Result(Status.FAIL, f"Secret scanning: {states[0]}. Push protection: {states[1]}.")


def secret_alerts(facts: Facts) -> Result:
    found = facts["github.secret_alerts"]
    if found["open"]:
        more = "at least " if found["truncated"] else ""
        return Result(Status.FAIL, f"Open secret scanning alerts: {more}{found['open']}.")
    return Result(Status.PASS, "No open secret scanning alerts.")


def dependabot(facts: Facts) -> Result:
    found = facts["github.dependabot_alerts"]
    now = datetime.fromisoformat(found["as_of"])
    overdue = [
        a
        for a in found["alerts"]
        if a["severity"] in OVERDUE
        and now - datetime.fromisoformat(a["created_at"]) > OVERDUE[a["severity"]]
    ]
    if overdue:
        return Result(
            Status.FAIL,
            f"Critical or high alerts past their age limit (7 and 30 days): {len(overdue)}.",
        )
    if found["truncated"]:
        return Result(Status.NOT_TESTED, "Not every open alert was read.")
    return Result(Status.PASS, "No critical or high alert is past its age limit.")


def code_scanning(facts: Facts) -> Result:
    found = facts["github.code_scanning"]
    latest = found["latest_analysis"]
    if latest is None:
        return Result(Status.FAIL, "No code scanning analysis exists for the default branch.")
    age = datetime.fromisoformat(found["as_of"]) - datetime.fromisoformat(latest)
    if age > SCAN_MAX_AGE:
        return Result(Status.FAIL, f"The latest analysis is {age.days} days old.")
    return Result(Status.PASS, f"The latest analysis is {max(age.days, 0)} days old.")


def workflow_token(facts: Facts) -> Result:
    found = facts["github.workflow_permissions"]
    if found["default"] == "read" and not found["can_approve_pull_requests"]:
        return Result(Status.PASS, "The workflow token is read-only and cannot approve.")
    approve = "can" if found["can_approve_pull_requests"] else "cannot"
    return Result(
        Status.FAIL,
        f"Default permission: {found['default']}; workflows {approve} approve pull requests.",
    )
