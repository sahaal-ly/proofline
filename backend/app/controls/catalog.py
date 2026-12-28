"""The ten controls. Annex A references are indicative mappings, not certification."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Control:
    id: str
    title: str
    iso_refs: tuple[str, ...]
    severity: str
    remediation: str
    rule_version: int = 1

    @property
    def business_impact(self) -> str:
        return IMPACT[self.id]


CONTROLS = (
    Control(
        "PL-GH-01",
        "Changes require a pull request",
        ("8.32", "8.4"),
        "high",
        "Add a branch ruleset for the default branch that requires a pull request.",
        rule_version=2,
    ),
    Control(
        "PL-GH-02",
        "At least one approval, and stale approvals dismissed",
        ("8.32", "5.3"),
        "high",
        "In the pull request rule, require one approval and dismiss approvals on new commits.",
        rule_version=2,
    ),
    Control(
        "PL-GH-03",
        "A status check is required before merge",
        ("8.29",),
        "medium",
        "Require at least one status check, such as your CI job, on the default branch.",
        rule_version=2,
    ),
    Control(
        "PL-GH-04",
        "Force push and branch deletion are blocked",
        ("8.4",),
        "high",
        "In a ruleset, restrict deletions and block force pushes on the default branch.",
        rule_version=2,
    ),
    Control(
        "PL-GH-05",
        "Secret scanning and push protection are enabled",
        ("8.12", "5.17"),
        "high",
        "Enable secret scanning and push protection under Code security.",
    ),
    Control(
        "PL-GH-06",
        "No open secret scanning alerts",
        ("5.17",),
        "critical",
        "Revoke each exposed secret, then resolve its alert.",
    ),
    Control(
        "PL-GH-07",
        "No overdue critical or high Dependabot alerts",
        ("8.8",),
        "high",
        "Enable Dependabot alerts and update vulnerable dependencies.",
    ),
    Control(
        "PL-GH-08",
        "Code scanning ran in the last 30 days",
        ("8.28",),
        "medium",
        "Configure code scanning, for example CodeQL default setup.",
    ),
    Control(
        "PL-GH-09",
        "Workflow token is read-only and cannot approve pull requests",
        ("8.2", "8.9"),
        "high",
        "Set Actions workflow permissions to read and disallow approving pull requests.",
    ),
    Control(
        "PL-GH-10",
        "Third-party Actions are pinned to a full commit SHA",
        ("5.21", "8.9"),
        "medium",
        "Replace tags such as @v4 with the full 40-character commit SHA.",
    ),
)

IMPACT = {
    "PL-GH-01": "Code can reach the main branch with no review or record of why.",
    "PL-GH-02": "One person can introduce a harmful change without a second pair of eyes.",
    "PL-GH-03": "Broken or unsafe code can be merged without any automated test.",
    "PL-GH-04": "History can be rewritten or the branch deleted, losing work and evidence.",
    "PL-GH-05": "Passwords or keys can be committed and exposed before anyone notices.",
    "PL-GH-06": "A leaked credential may still be usable by an attacker.",
    "PL-GH-07": "Known vulnerable dependencies stay in the product past the agreed time.",
    "PL-GH-08": "Flaws in the code itself can go unnoticed.",
    "PL-GH-09": "A compromised build step could change code or approve its own work.",
    "PL-GH-10": "A moved tag could silently replace a build tool with a malicious one.",
}
