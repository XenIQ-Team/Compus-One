"""Input/output sanitization, CSV formula neutralization, LIKE escaping, and secret log redaction."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from pathlib import Path
from typing import Any

_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")

_REDACT_BEARER_RE = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-~+/]+=*")
_REDACT_KV_RE = re.compile(
    r'(?i)(["\']?(?:password|current_password|new_password|access_token|refresh_token|jwt_secret|token)["\']?\s*[:=]\s*["\']?)([^"\'\s,}&]+)'
)


def sanitize_csv_cell(value: object) -> str:
    """Neutralize spreadsheet formula/DDE injection in exported CSV cells."""
    text = "" if value is None else str(value)
    stripped = text.lstrip()
    if text.startswith(_CSV_FORMULA_PREFIXES) or stripped.startswith(_CSV_FORMULA_PREFIXES):
        return "'" + text
    return text


def escape_like(term: str) -> str:
    """Escape SQL LIKE wildcards (\\, %, _) for parameterized .ilike(..., escape='\\\\')."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal, control characters, and quotes from uploaded filenames."""
    cleaned = _CONTROL_CHARS_RE.sub("", str(filename or ""))
    cleaned = cleaned.replace("\\", "/").split("/")[-1]
    cleaned = cleaned.replace('"', "").replace("'", "").strip()
    if not cleaned or cleaned in {".", ".."}:
        return "attachment"
    name = Path(cleaned).name
    if not name or name in {".", ".."}:
        return "attachment"
    return name[:255]


def sanitize_request_id(raw: str | None) -> str:
    """Validate X-Request-Id header or replace with a clean UUIDv4."""
    if raw and _REQUEST_ID_RE.match(raw):
        return raw
    return str(uuid.uuid4())


def canonical_payload_hash(payload: Any) -> str:
    """Compute SHA-256 hex digest over canonical JSON for Idempotency-Key integrity."""
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def redact_sensitive_text(text: str) -> str:
    """Mask Bearer tokens and credential values in diagnostic/log strings."""
    if not text:
        return text
    masked = _REDACT_BEARER_RE.sub(r"\1[REDACTED]", text)
    return _REDACT_KV_RE.sub(r"\1[REDACTED]", masked)
