"""PyMuPDF-powered PDF validation, metadata inspection, and page rendering."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

_JS_ACTION_PATTERN = re.compile(r"/(?:JavaScript|JS|Launch)\b")


class PdfValidationError(ValueError):
    """Raised when a PDF fails structural, security, or bounds validation."""


@dataclass(frozen=True)
class PdfInspectionResult:
    """Structured inspection summary for a validated PDF document."""

    page_count: int
    is_encrypted: bool
    has_javascript: bool
    metadata: dict[str, str]
    title: str | None
    author: str | None
    subject: str | None
    creator: str | None


def inspect_and_validate_pdf(
    raw_bytes: bytes,
    *,
    max_pages: int = 100,
    reject_javascript: bool = True,
) -> PdfInspectionResult:
    """Validate PDF bytes for structure, encryption, page limits, and embedded JS."""
    if not raw_bytes or not raw_bytes.lstrip().startswith(b"%PDF-"):
        raise PdfValidationError("Invalid PDF signature; file is not a valid PDF document.")

    try:
        doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
    except Exception as exc:
        raise PdfValidationError("Corrupted or unreadable PDF document.") from exc

    try:
        is_encrypted = bool(doc.is_encrypted or doc.needs_pass)
        if is_encrypted:
            raise PdfValidationError("Encrypted or password-protected PDFs are not permitted.")

        page_count = int(doc.page_count)
        if page_count < 1:
            raise PdfValidationError("PDF document must contain at least one page.")
        if page_count > max_pages:
            raise PdfValidationError(
                f"PDF exceeds maximum allowed page count ({page_count} > {max_pages})."
            )

        has_javascript = False
        for xref in range(1, doc.xref_length()):
            try:
                obj_str = doc.xref_object(xref, compressed=False)
            except Exception:
                continue
            if obj_str and _JS_ACTION_PATTERN.search(obj_str):
                has_javascript = True
                break

        if reject_javascript and has_javascript:
            raise PdfValidationError(
                "PDF contains prohibited JavaScript actions and was rejected."
            )

        raw_meta = doc.metadata or {}
        cleaned_meta: dict[str, str] = {
            str(key): str(val).strip()
            for key, val in raw_meta.items()
            if val is not None and str(val).strip()
        }
        return PdfInspectionResult(
            page_count=page_count,
            is_encrypted=is_encrypted,
            has_javascript=has_javascript,
            metadata=cleaned_meta,
            title=cleaned_meta.get("title"),
            author=cleaned_meta.get("author"),
            subject=cleaned_meta.get("subject"),
            creator=cleaned_meta.get("creator"),
        )
    finally:
        doc.close()


def inspect_pdf_file(
    pdf_path: Path,
    *,
    max_pages: int = 100,
    reject_javascript: bool = True,
) -> PdfInspectionResult:
    """Validate an on-disk PDF file without retaining open OS file handles."""
    if not pdf_path.exists():
        raise PdfValidationError("PDF file not found on disk.")
    return inspect_and_validate_pdf(
        pdf_path.read_bytes(),
        max_pages=max_pages,
        reject_javascript=reject_javascript,
    )


def render_pdf_page_png(
    pdf_path: Path,
    *,
    page_number: int = 1,
    dpi: int = 144,
) -> tuple[bytes, int]:
    """Render a 1-indexed PDF page to PNG bytes and return (png_bytes, total_pages)."""
    if not pdf_path.exists():
        raise PdfValidationError("PDF file not found on disk.")
    if dpi < 36 or dpi > 300:
        raise PdfValidationError("Render DPI must be between 36 and 300.")

    try:
        doc = pymupdf.open(str(pdf_path))
    except Exception as exc:
        raise PdfValidationError("Corrupted or unreadable PDF document.") from exc

    try:
        if doc.is_encrypted or doc.needs_pass:
            raise PdfValidationError("Encrypted PDFs cannot be previewed.")
        total_pages = int(doc.page_count)
        if total_pages < 1:
            raise PdfValidationError("PDF contains no renderable pages.")
        if page_number < 1 or page_number > total_pages:
            raise PdfValidationError(
                f"Page {page_number} is out of bounds for {total_pages}-page document."
            )
        page = doc.load_page(page_number - 1)
        scale = dpi / 72.0
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
        return pixmap.tobytes("png"), total_pages
    finally:
        doc.close()
