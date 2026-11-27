"""Local PDF text extraction (PyMuPDF), text normalization, metadata extraction, and PII log redaction."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pymupdf

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_ID_RE = re.compile(r"\b(?:STU|TCH|ADM|SUP|REQ|VER|EMP)-\d{2,10}\b", re.IGNORECASE)
_LONG_DIGITS_RE = re.compile(r"\b\d{6,}\b")
_WHITESPACE_RE = re.compile(r"\s+")

_REQ_CODE_RE = re.compile(r"\bREQ-[A-Z0-9-]{4,32}\b")
_VER_CODE_RE = re.compile(r"\bVER-[A-Z0-9]{6,24}\b")
_COURSE_CODE_RE = re.compile(r"\b[A-Z]{2,5}[- ]?\d{3}\b")
_DATE_RE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\b")
_TERM_RE = re.compile(r"\b(?:Fall|Spring|Summer|Winter)\s+20\d{2}\b|\b20\d{2}-20\d{2}\b", re.IGNORECASE)


@dataclass(frozen=True)
class PdfTextExtractionResult:
    """Extracted text and structural diagnostics from a PDF file."""

    raw_text: str
    normalized_text: str
    page_count: int
    extracted_pages: int
    char_count: int
    word_count: int
    needs_ocr: bool
    pdf_metadata: dict[str, str]


def normalize_text(text: str) -> str:
    """Apply Unicode NFKC normalization, strip control chars, and collapse whitespace cleanly."""
    cleaned = unicodedata.normalize("NFKC", text or "")
    cleaned = "".join(ch if ch.isprintable() or ch in "\n\t " else " " for ch in cleaned)
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def redact_pii_for_logs(text: str, *, max_len: int = 160) -> str:
    """Redact emails, institutional IDs, and long digit tokens before debug logging."""
    masked = _EMAIL_RE.sub("[EMAIL]", text or "")
    masked = _ID_RE.sub("[ID]", masked)
    masked = _LONG_DIGITS_RE.sub("[NUM]", masked)
    masked = _WHITESPACE_RE.sub(" ", masked).strip()
    return masked[:max_len]


def extract_pdf_text(pdf_path: Path, *, max_pages: int = 30) -> PdfTextExtractionResult:
    """Extract embedded text from up to max_pages of a PDF using PyMuPDF (CPU-only, no OCR)."""
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF binary not found: {pdf_path.name}")

    doc = pymupdf.open(str(pdf_path))
    try:
        total_pages = int(doc.page_count)
        pages_to_read = min(total_pages, max(1, max_pages)) if total_pages > 0 else 0
        chunks: list[str] = []
        low_text_pages = 0

        for idx in range(pages_to_read):
            page = doc.load_page(idx)
            page_text = str(page.get_text("text") or "").strip()
            if len(page_text) < 20:
                low_text_pages += 1
            if page_text:
                chunks.append(page_text)

        raw_text = "\n".join(chunks).strip()
        normalized = normalize_text(raw_text)
        raw_meta = doc.metadata or {}
        cleaned_meta = {
            str(k): str(v).strip()
            for k, v in raw_meta.items()
            if v is not None and str(v).strip()
        }
        needs_ocr = total_pages > 0 and (low_text_pages == pages_to_read or len(normalized) < 20)
        words = normalized.split() if normalized else []
        return PdfTextExtractionResult(
            raw_text=raw_text,
            normalized_text=normalized,
            page_count=total_pages,
            extracted_pages=pages_to_read,
            char_count=len(normalized),
            word_count=len(words),
            needs_ocr=needs_ocr,
            pdf_metadata=cleaned_meta,
        )
    finally:
        doc.close()


def extract_document_metadata(
    raw_text: str,
    pdf_metadata: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Extract structured administrative identifiers, course codes, and dates from text."""
    text = raw_text or ""
    meta = pdf_metadata or {}
    refs = sorted(set(_REQ_CODE_RE.findall(text)))[:10]
    vers = sorted(set(_VER_CODE_RE.findall(text)))[:10]
    courses = sorted(set(_COURSE_CODE_RE.findall(text)))[:15]
    dates = sorted(set(_DATE_RE.findall(text)))[:15]
    terms = sorted({m.strip() for m in _TERM_RE.findall(text)})[:10]
    words = normalize_text(text).split()

    return {
        "reference_codes": refs,
        "verification_codes": vers,
        "course_codes": courses,
        "dates": dates,
        "academic_terms": terms,
        "word_count": len(words),
        "pdf_title": meta.get("title"),
        "pdf_author": meta.get("author"),
        "pdf_creator": meta.get("creator"),
    }
