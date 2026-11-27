"""Shared pagination, message, and LAN-compatible email validation schemas."""

from __future__ import annotations

import re
from typing import Annotated, Generic, TypeVar

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel

T = TypeVar("T")

_LOCAL_LAN_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.(local|lan|internal)$", re.IGNORECASE)


def validate_institutional_email(value: str) -> str:
    """Validate email syntax while supporting offline university LAN domains (.local/.lan)."""
    cleaned = value.strip().lower()
    if _LOCAL_LAN_EMAIL_RE.match(cleaned):
        return cleaned
    try:
        info = validate_email(cleaned, check_deliverability=False)
        return str(info.normalized).lower()
    except EmailNotValidError as exc:
        raise ValueError(str(exc)) from exc


InstitutionalEmail = Annotated[str, AfterValidator(validate_institutional_email)]


class PaginatedResponse(BaseModel, Generic[T]):
    """Consistent paginated list response envelope."""

    items: list[T]
    page: int
    page_size: int
    total: int
    total_pages: int


class MessageResponse(BaseModel):
    """Simple confirmation payload."""

    message: str
