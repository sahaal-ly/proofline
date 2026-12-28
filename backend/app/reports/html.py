"""Lay out an audit report as one self-contained HTML file.

Every value is escaped, because names, notes and settings are untrusted. The file has no
scripts and its content policy blocks all remote resources.
"""

from collections.abc import Sequence
from datetime import datetime
from html import escape

from app.controls.schemas import ControlOut
from app.drift.schemas import DriftOut
from app.findings.schemas import FindingOut
from app.integrity.schemas import Report

LIMITS = (
    "This report shows what the collected evidence showed when it was generated. It is not a "
    "certification or an audit opinion. ISO/IEC 27001:2022 references are indicative mappings. "
    "NOT_TESTED and STALE_EVIDENCE are not passes. Hashes show that stored data is consistent, "
    "not that it was true at the source."
)
STYLE = (
    "body{font:13px/1.5 system-ui,sans-serif;margin:2rem;color:#111}"
    "table{border-collapse:collapse;width:100%}"
    "th,td{border:1px solid #999;padding:4px 6px;text-align:left;vertical-align:top;"
    "overflow-wrap:anywhere}th{background:#e5e7eb}"
)


def _paragraph(text: str) -> str:
    return f"<p>{escape(text)}</p>"


def _section(title: str, head: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    if not rows:
        return f"<h2>{escape(title)}</h2><p>None recorded.</p>"
    cells = "".join(f"<th>{escape(h)}</th>" for h in head)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>" for row in rows
    )
    return f"<h2>{escape(title)}</h2><table><tr>{cells}</tr>{body}</table>"


def build(
    organisation: str,
    generated_at: datetime,
    head_hash: str | None,
    verification: Report,
    controls: list[ControlOut],
    findings: list[FindingOut],
    drift: list[DriftOut],
) -> bytes:
    verdict = (
        "No problems found"
        if verification.ok
        else f"{verification.problem_count} PROBLEM(S) FOUND. Treat this report as unreliable."
    )
    parts = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta http-equiv="Content-Security-Policy" ',
        "content=\"default-src 'none'; style-src 'unsafe-inline'\">",
        f"<title>PROOFLINE evidence report</title><style>{STYLE}</style></head><body>",
        "<h1>PROOFLINE evidence report</h1>",
        _paragraph(f"Organisation: {organisation}"),
        _paragraph(f"Generated: {generated_at:%Y-%m-%d %H:%M} UTC"),
        _paragraph(f"Integrity check: {verdict} ({verification.entries} chain entries)"),
        _paragraph(f"Chain head: {head_hash or 'none'}"),
        _paragraph(LIMITS),
        _section(
            "Control results",
            ["Control", "Repository", "Result", "Reason"],
            [
                [f"{c.id} {c.title}", r.asset_name, r.status, r.reason]
                for c in controls
                for r in c.results
            ],
        ),
        _section(
            "Findings not yet resolved",
            ["Severity", "Finding", "Status", "Impact and fix"],
            [
                [
                    f.severity,
                    f"{f.control_id} {f.title} ({f.asset_name})",
                    f"{f.status}. {f.note}",
                    f"{f.business_impact} Fix: {f.remediation}",
                ]
                for f in findings
                if f.status != "resolved"
            ],
        ),
        _section(
            "Recent changes (up to 50)",
            ["When", "Repository", "Setting", "Before", "After"],
            [
                [
                    f"{d.detected_at:%Y-%m-%d %H:%M}",
                    d.asset_name,
                    f"{d.evidence_type}: {d.field}",
                    str(d.before)[:200],
                    str(d.after)[:200],
                ]
                for d in drift
            ],
        ),
        "</body></html>",
    ]
    return "".join(parts).encode()
