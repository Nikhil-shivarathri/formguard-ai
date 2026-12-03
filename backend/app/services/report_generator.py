"""ReportLab PDF generation for the FormGuard AI Final Submission Readiness Report."""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.db_models import Analysis

NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")
BLUE = colors.HexColor("#2563EB")
RED = colors.HexColor("#DC2626")
AMBER = colors.HexColor("#D97706")
GREEN = colors.HexColor("#16A34A")


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text or "")), style)


def generate_analysis_pdf(analysis: Analysis) -> bytes:
    """Build a structured, readable PDF analysis & submission checklist report."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"FormGuard AI Report - {analysis.title}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "FGTitle", parent=styles["Heading1"], fontSize=18, textColor=NAVY, spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        "FGSub", parent=styles["Normal"], fontSize=9.5, textColor=SLATE, spaceAfter=14
    )
    h2_style = ParagraphStyle(
        "FGH2", parent=styles["Heading2"], fontSize=12.5, textColor=NAVY, spaceBefore=12, spaceAfter=6
    )
    body_style = ParagraphStyle(
        "FGBody", parent=styles["Normal"], fontSize=9, leading=13, textColor=NAVY
    )
    muted_style = ParagraphStyle(
        "FGMuted", parent=styles["Normal"], fontSize=8.5, leading=11.5, textColor=SLATE
    )
    disclaimer_style = ParagraphStyle(
        "FGDisclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=SLATE,
        backColor=LIGHT_BG,
        borderPadding=8,
    )

    elements = []

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    elements.append(_p("FormGuard AI — Pre-Submission Readiness Report", title_style))
    elements.append(
        _p(
            f"Package: {analysis.title}  |  Category: {analysis.category}  |  Generated: {generated_at}",
            subtitle_style,
        )
    )

    # 1. Summary Table
    summary_data = [
        ["Readiness Score", "Errors", "Warnings", "Info", "Passed Checks"],
        [
            f"{analysis.readiness_score} / 100",
            str(analysis.error_count),
            str(analysis.warning_count),
            str(analysis.info_count),
            str(analysis.passed_count),
        ],
    ]
    summary_table = Table(summary_data, colWidths=[1.4 * inch, 1.3 * inch, 1.3 * inch, 1.3 * inch, 1.5 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BACKGROUND", (0, 1), (-1, 1), LIGHT_BG),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 10))

    # 2. Documents List
    elements.append(_p("Analyzed Documents", h2_style))
    doc_rows = [["Filename", "Type", "Role", "Pages", "Extraction"]]
    for d in analysis.documents:
        doc_rows.append(
            [
                _p(d.filename, body_style),
                _p(d.document_type.replace("_", " ").title(), body_style),
                _p(d.document_role.replace("_", " ").title(), body_style),
                str(d.page_count),
                f"{int(d.extraction_confidence * 100)}%",
            ]
        )
    doc_table = Table(doc_rows, colWidths=[2.3 * inch, 1.4 * inch, 1.4 * inch, 0.7 * inch, 1.0 * inch])
    doc_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(doc_table)

    # 3. Errors & Warnings
    issues_err_warn = [i for i in analysis.issues if i.severity in {"ERROR", "WARNING"}]
    elements.append(_p(f"Errors & Warnings ({len(issues_err_warn)})", h2_style))
    if not issues_err_warn:
        elements.append(_p("No errors or warnings detected.", body_style))
    else:
        for idx, issue in enumerate(issues_err_warn, start=1):
            sev_color = "#DC2626" if issue.severity == "ERROR" else "#D97706"
            elements.append(
                Paragraph(
                    f"<b>{idx}. [<font color='{sev_color}'>{escape(issue.severity)}</font>] {escape(issue.title)}</b> "
                    f"({escape(issue.review_status.replace('_', ' '))})",
                    body_style,
                )
            )
            elements.append(
                _p(
                    f"Document: {issue.document_name} | Field: {issue.field_name or 'N/A'} | "
                    f"Detected: {issue.detected_value or 'N/A'} | Expected: {issue.expected_value or 'N/A'}",
                    muted_style,
                )
            )
            elements.append(_p(f"Explanation: {issue.explanation}", body_style))
            elements.append(_p(f"Suggested Fix: {issue.suggested_correction}", muted_style))
            elements.append(Spacer(1, 5))

    # 4. Suggested Corrections & Approved Changes
    elements.append(_p(f"User Corrections & Unresolved Items", h2_style))
    if analysis.corrections:
        corr_rows = [["Field", "Original", "Updated Value", "Action"]]
        for c in analysis.corrections:
            if c.is_active:
                corr_rows.append(
                    [
                        _p(c.field_name, body_style),
                        _p(c.original_value or "[empty]", body_style),
                        _p(c.new_value or "[resolved]", body_style),
                        _p(c.action_type.replace("_", " ").title(), body_style),
                    ]
                )
        if len(corr_rows) > 1:
            corr_table = Table(corr_rows, colWidths=[1.7 * inch, 1.7 * inch, 2.0 * inch, 1.4 * inch])
            corr_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            elements.append(corr_table)
        else:
            elements.append(_p("No active user-confirmed corrections applied yet.", muted_style))
    else:
        elements.append(_p("No active user-confirmed corrections applied yet.", muted_style))

    unresolved = [i for i in analysis.issues if i.severity in {"ERROR", "WARNING", "INFO"} and i.review_status == "unresolved"]
    if unresolved:
        elements.append(Spacer(1, 4))
        elements.append(_p(f"Remaining Unresolved Issues ({len(unresolved)}):", body_style))
        for item in unresolved:
            elements.append(_p(f"• [{item.severity}] {item.title} — {item.suggested_correction}", muted_style))

    # 5. Successful Validations
    passed = [i for i in analysis.issues if i.severity == "SUCCESS"]
    elements.append(_p(f"Successful Validations ({len(passed)})", h2_style))
    if passed:
        for p_item in passed:
            elements.append(_p(f"✓ {p_item.title}: {p_item.explanation}", body_style))
    else:
        elements.append(_p("No passed validation items recorded.", muted_style))

    # 6. Final Submission Checklist
    elements.append(_p("Final Submission Checklist", h2_style))
    for item in sorted(analysis.checklists, key=lambda x: x.sort_order):
        box = "[x]" if item.is_completed else "[ ]"
        req_tag = "Required" if item.is_required else "Optional"
        elements.append(_p(f"{box} {item.title} ({req_tag}) — {item.description}", body_style))

    # 7. Disclaimer
    elements.append(Spacer(1, 14))
    elements.append(
        _p(
            "IMPORTANT DISCLAIMER: FormGuard AI assists with pre-submission document review, consistency checking, and "
            "readiness analysis. A high readiness score or resolved checklist does NOT guarantee application acceptance, "
            "approval, or legal compliance, nor does FormGuard AI replace official institutional guidance or qualified legal advice.",
            disclaimer_style,
        )
    )

    doc.build(elements)
    return buffer.getvalue()
