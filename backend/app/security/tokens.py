"""JWT access tokens and SHA-256 hashed opaque refresh tokens."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from jwt import ExpiredSignatureError, InvalidTokenError

from app.core.errors import UnauthorizedError


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize SQLite naive/aware datetimes into timezone-aware UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def create_access_token(
    *,
    user_id: str,
    role_slug: str,
    permissions: list[str],
    secret: str,
    expires_minutes: int,
    token_version: int = 1,
    algorithm: str = "HS256",
) -> tuple[str, int]:
    """Create a signed JWT access token and return (token, expires_in_seconds)."""
    now = datetime.now(UTC)
    expires_delta = timedelta(minutes=expires_minutes)
    payload = {
        "sub": user_id,
        "role": role_slug,
        "perms": sorted(permissions),
        "tv": int(token_version),
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    token = jwt.encode(payload, secret, algorithm=algorithm)
    return token, int(expires_delta.total_seconds())


def decode_access_token(token: str, secret: str, algorithm: str = "HS256") -> dict[str, Any]:
    """Decode and validate a signed JWT access token."""
    try:
        payload = jwt.decode(token, secret, algorithms=[algorithm])
    except ExpiredSignatureError as exc:
        raise UnauthorizedError("Access token has expired.", code="TOKEN_EXPIRED") from exc
    except InvalidTokenError as exc:
        raise UnauthorizedError("Access token is invalid.", code="INVALID_TOKEN") from exc

    if payload.get("type") != "access" or not payload.get("sub"):
        raise UnauthorizedError("Access token payload is invalid.", code="INVALID_TOKEN")
    return dict(payload)


def hash_refresh_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of an opaque refresh token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_refresh_token() -> tuple[str, str]:
    """Generate a cryptographically random refresh token and its SHA-256 hash."""
    raw = secrets.token_urlsafe(48)
    return raw, hash_refresh_token(raw)
