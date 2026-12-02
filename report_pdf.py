"""
PDF report generator for the AI Code Debugger.

Requires:
    reportlab
"""

from io import BytesIO
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Preformatted,
    PageBreak,
)


def _safe(value):
    if value is None:
        return ""
    return str(value)


def build_pdf_report(code: str, response: dict, language: str = "python") -> bytes:
    """Build and return the complete debugging report as PDF bytes."""
    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title="AI Code Debugger Report",
        author="AI-Powered Multi-Agent Code Debugger",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        fontSize=20,
        leading=24,
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "ReportHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=16,
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=13,
        spaceAfter=5,
    )
    code_style = ParagraphStyle(
        "ReportCode",
        parent=styles["Code"],
        fontName="Courier",
        fontSize=7.5,
        leading=9.5,
        leftIndent=5,
        rightIndent=5,
        spaceBefore=4,
        spaceAfter=8,
    )

    health = response.get("health_score", 0)
    risk = response.get("risk_radar", {}) or {}
    corrected = response.get("applied_fix", "")
    if not corrected:
        corrected = response.get("final_observations", "")

    story = [
        Paragraph("AI-Powered Multi-Agent Code Debugger", title_style),
        Paragraph("Code Debugging & Optimization Report", styles["Heading2"]),
        Paragraph(
            f"<b>Generated:</b> {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}<br/>"
            f"<b>Language:</b> {_safe(language).title()}<br/>"
            f"<b>Health Score:</b> {_safe(health)} / 100",
            body_style,
        ),
        Spacer(1, 5),
    ]

    loc = response.get("loc_metrics", {}) or response.get("metrics", {}).get("loc", {}) or {}
    physical = loc.get("physical_lines", len(code.splitlines()))
    non_empty = loc.get("non_empty_lines", len([l for l in code.splitlines() if l.strip()]))
    blank_lines = loc.get("blank_lines", max(0, physical - non_empty))
    comments = loc.get("comment_lines", 0)
    executable_loc = loc.get("executable_loc", max(0, non_empty - comments))

    bugs_detected = response.get("bugs_detected", response.get("metrics", {}).get("bugs_detected", 0))
    bugs_fixed = response.get("bugs_fixed", response.get("metrics", {}).get("bugs_fixed", 0))
    fixes_verified = response.get("fixes_verified", response.get("metrics", {}).get("fixes_verified", 0))

    metric_data = [
        ["Metric", "Value"],
        ["Health Score", f"{health} / 100"],
        ["Language", _safe(language).title()],
        ["Physical Lines", str(physical)],
        ["Executable LOC", str(executable_loc)],
        ["Blank Lines (Excluded)", str(blank_lines)],
        ["Comment-Only Lines", str(comments)],
        ["Bugs Detected", str(bugs_detected)],
        ["Bugs Fixed", str(bugs_fixed)],
        ["Fixes Verified", str(fixes_verified)],
        ["Security Findings", str(len(response.get("security_static_findings", []) or []))],
        ["Commit Message", _safe(response.get("commit_message", "Not generated"))],
    ]
    metric_table = Table(metric_data, colWidths=[55 * mm, 120 * mm])
    metric_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#172554")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.extend([metric_table, Spacer(1, 8)])

    sections = [
        ("Errors / Findings", response.get("error", "No errors reported.")),
        ("Performance Analysis", response.get("performance_analysis", "No performance analysis.")),
        ("Dependency Vulnerabilities", response.get("dependency_vulnerabilities", "No dependency issues reported.")),
        ("Security Review", response.get("security_findings", "No security review available.")),
        ("Hindi Explanation", response.get("hindi_explanation", "No Hindi explanation generated.")),
        ("Unit Tests", response.get("unit_tests", "No unit tests generated.")),
    ]

    for heading, content in sections:
        story.append(Paragraph(heading, heading_style))
        story.append(Paragraph(_safe(content).replace("\n", "<br/>"), body_style))

    if risk:
        story.append(Paragraph("Risk Radar", heading_style))
        risk_data = [["Category", "Score"]]
        risk_data.extend([[str(k), str(v)] for k, v in risk.items()])
        risk_table = Table(risk_data, colWidths=[100 * mm, 75 * mm])
        risk_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#172554")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ]
            )
        )
        story.extend([risk_table, Spacer(1, 8)])

    story.append(PageBreak())
    story.append(Paragraph("Original Code", heading_style))
    story.append(
        Preformatted(_safe(code), code_style, maxLineLength=105)
    )

    story.append(Paragraph("Corrected Code / Final Patch", heading_style))
    story.append(
        Preformatted(_safe(corrected), code_style, maxLineLength=105)
    )

    doc.build(story)
    return buffer.getvalue()
