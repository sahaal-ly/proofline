"""Lay out an audit report. All text is escaped: names and notes are untrusted."""

import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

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


def build(
    organisation: str,
    generated_at: datetime,
    head_hash: str | None,
    verification: Report,
    controls: list[ControlOut],
    findings: list[FindingOut],
    drift: list[DriftOut],
) -> bytes:
    styles = getSampleStyleSheet()
    body = styles["BodyText"]

    def text(value: object, style: str = "BodyText") -> Paragraph:
        return Paragraph(escape(str(value)), styles[style])

    def table(rows: list[list[str]], widths: list[int]) -> Table:
        made = Table([[text(cell) for cell in row] for row in rows], colWidths=widths, repeatRows=1)
        made.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        return made

    verdict = (
        "No problems found"
        if verification.ok
        else f"{verification.problem_count} PROBLEM(S) FOUND. Treat this report as unreliable."
    )
    story: list[Flowable] = [
        text("PROOFLINE evidence report", "Title"),
        text(f"Organisation: {organisation}"),
        text(f"Generated: {generated_at:%Y-%m-%d %H:%M} UTC"),
        text(f"Integrity check: {verdict} ({verification.entries} chain entries)"),
        text(f"Chain head: {head_hash or 'none'}"),
        Spacer(1, 8),
        Paragraph(escape(LIMITS), body),
        text("Control results", "Heading2"),
        table(
            [["Control", "Repository", "Result", "Reason"]]
            + [
                [f"{c.id} {c.title}", r.asset_name, r.status, r.reason]
                for c in controls
                for r in c.results
            ],
            [160, 100, 80, 180],
        ),
        text("Findings not yet resolved", "Heading2"),
    ]
    open_findings = [f for f in findings if f.status != "resolved"]
    if open_findings:
        story.append(
            table(
                [["Severity", "Finding", "Status", "Impact and fix"]]
                + [
                    [
                        f.severity,
                        f"{f.control_id} {f.title} ({f.asset_name})",
                        f"{f.status}. {f.note}",
                        f"{f.business_impact} Fix: {f.remediation}",
                    ]
                    for f in open_findings
                ],
                [55, 150, 90, 225],
            )
        )
    else:
        story.append(text("None recorded."))
    story.append(text("Recent changes (up to 50)", "Heading2"))
    if drift:
        story.append(
            table(
                [["When", "Repository", "Setting", "Before", "After"]]
                + [
                    [
                        f"{d.detected_at:%Y-%m-%d %H:%M}",
                        d.asset_name,
                        f"{d.evidence_type}: {d.field}",
                        str(d.before)[:200],
                        str(d.after)[:200],
                    ]
                    for d in drift
                ],
                [80, 90, 130, 110, 110],
            )
        )
    else:
        story.append(text("None recorded."))

    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=36, rightMargin=36, title="PROOFLINE evidence report"
    ).build(story)
    return buffer.getvalue()
