"""ReportLab official institutional PDF generator with dynamic templates and QR verification."""

from __future__ import annotations

import re
import textwrap
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def _draw_qr_code(c: canvas.Canvas, payload: str, x: float, y: float, size: float = 82) -> None:
    """Draw a vector QR code onto the ReportLab canvas."""
    widget = qr.QrCodeWidget(payload)
    bounds = widget.getBounds()
    width = max(bounds[2] - bounds[0], 1.0)
    height = max(bounds[3] - bounds[1], 1.0)
    drawing = Drawing(size, size, transform=[size / width, 0, 0, size / height, 0, 0])
    drawing.add(widget)
    renderPDF.draw(drawing, c, x, y)


def _draw_wrapped_lines(
    c: canvas.Canvas,
    text: str,
    *,
    x: float,
    y: float,
    max_chars: int = 86,
    line_height: float = 13.5,
    font_name: str = "Helvetica",
    font_size: float = 9.5,
    color: colors.Color = colors.HexColor("#18181b"),
) -> float:
    """Draw wrapped multi-line text and return the resulting Y cursor."""
    c.setFont(font_name, font_size)
    c.setFillColor(color)
    for paragraph in (text or "").splitlines() or [""]:
        wrapped = textwrap.wrap(paragraph, width=max_chars) or [""]
        for line in wrapped:
            c.drawString(x, y, line)
            y -= line_height
    return y


def _format_label(key: str) -> str:
    return key.replace("_", " ").strip().title()


_PLACEHOLDER_RE = re.compile(r"\{([a-z_]+)\}")


def _render_safe_clause(clause: str, variables: dict[str, Any]) -> str:
    """Substitute only exact flat placeholder names, blocking attribute/index format traversal."""
    return _PLACEHOLDER_RE.sub(
        lambda m: str(variables[m.group(1)]) if m.group(1) in variables else m.group(0),
        clause,
    )


def generate_official_request_pdf(
    output_path: Path,
    *,
    reference_code: str,
    verification_code: str,
    service_title: str,
    owner_name: str,
    owner_institutional_id: str,
    reason: str | None = None,
    issued_by_name: str = "CAMPUS ONE Registrar",
    issued_at: datetime | None = None,
    institution_name: str = "CAMPUS ONE University",
    layout_config: dict[str, Any] | None = None,
    student_profile: dict[str, Any] | None = None,
    enrolled_courses: list[dict[str, Any]] | None = None,
    request_payload: dict[str, Any] | None = None,
) -> None:
    """Generate an A4 institutional PDF document with metadata, branding, and QR code."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    issued_dt = (issued_at or datetime.now(UTC)).astimezone(UTC)
    issued_str = issued_dt.strftime("%Y-%m-%d %H:%M UTC")
    cfg = layout_config or {}
    profile = student_profile or {}
    courses = enrolled_courses or []
    payload = request_payload or {}

    document_heading = str(cfg.get("document_heading") or service_title).strip()
    header_subtitle = str(
        cfg.get("header_subtitle") or "Office of the University Registrar & Academic Affairs"
    ).strip()
    signatory_title = str(
        cfg.get("signatory_title") or "Authorized Institutional Signatory"
    ).strip()
    seal_label = str(
        cfg.get("seal_label") or "OFFICIAL INSTITUTIONAL RECORD"
    ).strip()
    footer_note = str(
        cfg.get("footer_note")
        or f"{institution_name} — Issued over local institutional vault. Authenticity verifiable offline."
    ).strip()
    include_courses = bool(cfg.get("include_courses_table", True)) and bool(courses)

    c = canvas.Canvas(str(output_path), pagesize=A4)
    page_w, page_h = A4

    # Embed real PDF document metadata
    c.setTitle(f"{document_heading} ({reference_code})")
    c.setAuthor(issued_by_name)
    c.setSubject(f"Official Institutional Document — {service_title} [{verification_code}]")
    c.setCreator("CAMPUS ONE Document Engine (ReportLab)")

    def draw_header(page_num: int) -> float:
        c.setFillColor(colors.HexColor("#09090b"))
        c.rect(0, page_h - 92, page_w, 92, stroke=0, fill=1)

        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 17)
        c.drawString(42, page_h - 42, institution_name.upper())
        c.setFont("Helvetica", 9.5)
        c.setFillColor(colors.HexColor("#d4d4d8"))
        c.drawString(42, page_h - 60, header_subtitle)
        c.drawString(42, page_h - 75, f"Document Reference: {reference_code}")

        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(colors.white)
        c.drawRightString(page_w - 42, page_h - 42, seal_label)
        c.setFont("Helvetica", 8.5)
        c.setFillColor(colors.HexColor("#d4d4d8"))
        c.drawRightString(page_w - 42, page_h - 58, f"Issued: {issued_str}")
        c.drawRightString(page_w - 42, page_h - 74, f"Page {page_num}")
        return float(page_h - 122)

    def draw_footer(page_num: int) -> None:
        c.setStrokeColor(colors.HexColor("#e4e4e7"))
        c.setLineWidth(0.75)
        c.line(42, 42, page_w - 42, 42)
        c.setFont("Helvetica", 8)
        c.setFillColor(colors.HexColor("#71717a"))
        c.drawString(42, 28, footer_note[:95])
        c.drawRightString(page_w - 42, 28, f"Ref {reference_code} | Page {page_num}")

    page_num = 1
    y = draw_header(page_num)

    # Title banner
    c.setFillColor(colors.HexColor("#09090b"))
    c.setFont("Helvetica-Bold", 15)
    c.drawString(42, y, document_heading)
    y -= 10
    c.setStrokeColor(colors.HexColor("#18181b"))
    c.setLineWidth(1.2)
    c.line(42, y, page_w - 42, y)
    y -= 20

    # Student / Holder metadata card
    card_top = y
    meta_rows: list[tuple[str, str]] = [
        ("Full Name", owner_name),
        ("Institutional ID", owner_institutional_id),
    ]
    if profile.get("student_number"):
        meta_rows.append(("Student Number", str(profile["student_number"])))
    if profile.get("program_name"):
        degree = profile.get("degree_level")
        prog_text = f"{profile['program_name']} ({degree})" if degree else str(profile["program_name"])
        meta_rows.append(("Academic Program", prog_text))
    if profile.get("department_name"):
        meta_rows.append(("Department", str(profile["department_name"])))
    if profile.get("admission_year"):
        standing = profile.get("academic_standing") or "active"
        meta_rows.append(("Cohort / Standing", f"{profile['admission_year']} — {str(standing).title()}"))
    meta_rows.append(("Service Category", service_title))
    meta_rows.append(("Verification Code", verification_code))

    card_height = 18 + len(meta_rows) * 16 + 10
    c.setFillColor(colors.HexColor("#fafafa"))
    c.setStrokeColor(colors.HexColor("#e4e4e7"))
    c.setLineWidth(0.8)
    c.roundRect(42, card_top - card_height, page_w - 84, card_height, 6, stroke=1, fill=1)

    row_y = card_top - 18
    for label, value in meta_rows:
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(colors.HexColor("#52525b"))
        c.drawString(54, row_y, f"{label}:")
        c.setFont("Helvetica", 9.5)
        c.setFillColor(colors.HexColor("#09090b"))
        c.drawString(180, row_y, str(value)[:70])
        row_y -= 16

    y = card_top - card_height - 22

    # Attestation clauses (template-driven or standard institutional default)
    raw_clauses = cfg.get("clauses") or cfg.get("attestation_clauses") or cfg.get("body_paragraphs")
    if isinstance(raw_clauses, list) and raw_clauses:
        clauses = [str(item).strip() for item in raw_clauses if str(item).strip()]
    else:
        clauses = [
            (
                f"This document officially certifies that {owner_name} "
                f"(Institutional ID: {owner_institutional_id}) is recorded in the institutional "
                f"registry of {institution_name} and has been approved for '{service_title}'."
            ),
            (
                "All records referenced herein correspond to persisted academic and administrative "
                "entries as of the UTC issuance timestamp shown above."
            ),
        ]

    c.setFont("Helvetica-Bold", 10.5)
    c.setFillColor(colors.HexColor("#09090b"))
    c.drawString(42, y, "Official Certification & Attestation")
    y -= 16

    clause_vars = {
        "owner_name": owner_name,
        "institutional_id": owner_institutional_id,
        "service_title": service_title,
        "reference_code": reference_code,
        "institution_name": institution_name,
        "program_name": profile.get("program_name", "Enrolled Program"),
    }
    for clause in clauses:
        rendered = _render_safe_clause(clause, clause_vars) if "{" in clause else clause
        y = _draw_wrapped_lines(c, rendered, x=42, y=y, max_chars=88)
        y -= 6

    # Request statement & dynamic form fields
    extra_fields = {
        k: v
        for k, v in payload.items()
        if k not in {"reason", "notes"} and v not in (None, "", [], {})
    }
    if reason or extra_fields:
        y -= 4
        c.setFont("Helvetica-Bold", 10.5)
        c.setFillColor(colors.HexColor("#09090b"))
        c.drawString(42, y, "Request Particulars")
        y -= 15
        if reason:
            y = _draw_wrapped_lines(
                c,
                f"Stated Purpose: {reason}",
                x=42,
                y=y,
                max_chars=88,
                color=colors.HexColor("#27272a"),
            )
            y -= 4
        for key, value in list(extra_fields.items())[:8]:
            y = _draw_wrapped_lines(
                c,
                f"{_format_label(str(key))}: {value}",
                x=42,
                y=y,
                max_chars=88,
                color=colors.HexColor("#3f3f46"),
            )

    # Academic course summary table if available
    if include_courses:
        if y < 230:
            draw_footer(page_num)
            c.showPage()
            page_num += 1
            y = draw_header(page_num)

        y -= 10
        c.setFont("Helvetica-Bold", 10.5)
        c.setFillColor(colors.HexColor("#09090b"))
        c.drawString(42, y, "Recorded Course Enrollments")
        y -= 14

        c.setFillColor(colors.HexColor("#f4f4f5"))
        c.setStrokeColor(colors.HexColor("#d4d4d8"))
        c.rect(42, y - 16, page_w - 84, 18, stroke=1, fill=1)
        c.setFont("Helvetica-Bold", 8.5)
        c.setFillColor(colors.HexColor("#18181b"))
        c.drawString(48, y - 11, "Course Code")
        c.drawString(135, y - 11, "Course Title")
        c.drawString(395, y - 11, "Credits")
        c.drawString(460, y - 11, "Status")
        y -= 18

        for course in courses[:14]:
            if y < 175:
                draw_footer(page_num)
                c.showPage()
                page_num += 1
                y = draw_header(page_num)
            c.setStrokeColor(colors.HexColor("#e4e4e7"))
            c.rect(42, y - 16, page_w - 84, 17, stroke=1, fill=0)
            c.setFont("Helvetica", 8.5)
            c.setFillColor(colors.HexColor("#18181b"))
            c.drawString(48, y - 11, str(course.get("code", ""))[:14])
            c.drawString(135, y - 11, str(course.get("title", ""))[:44])
            c.drawString(402, y - 11, str(course.get("credits", "")))
            c.drawString(460, y - 11, str(course.get("status", "")).title()[:16])
            y -= 17

    # Ensure sufficient space for signature & QR verification block
    if y < 170:
        draw_footer(page_num)
        c.showPage()
        page_num += 1
        y = draw_header(page_num)

    # Signature & Seal block (left)
    sig_base_y = 74
    c.setStrokeColor(colors.HexColor("#d4d4d8"))
    c.setFillColor(colors.HexColor("#fafafa"))
    c.roundRect(42, sig_base_y, 320, 76, 6, stroke=1, fill=1)
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor("#09090b"))
    c.drawString(54, sig_base_y + 58, signatory_title)
    c.setFont("Helvetica", 9.5)
    c.drawString(54, sig_base_y + 42, f"Issued By: {issued_by_name}")
    c.setStrokeColor(colors.HexColor("#52525b"))
    c.line(54, sig_base_y + 24, 240, sig_base_y + 24)
    c.setFont("Helvetica", 7.8)
    c.setFillColor(colors.HexColor("#52525b"))
    c.drawString(54, sig_base_y + 11, f"Digitally sealed {issued_str} | Ref: {reference_code}")

    # QR Verification box (right)
    qr_x = page_w - 42 - 84
    _draw_qr_code(c, f"CAMPUSONE:VERIFY:{verification_code}", qr_x, sig_base_y + 8, size=82)
    c.setFont("Helvetica-Bold", 7.8)
    c.setFillColor(colors.HexColor("#09090b"))
    c.drawRightString(page_w - 42, sig_base_y - 2, f"Verify: {verification_code}")

    draw_footer(page_num)
    c.showPage()
    c.save()
