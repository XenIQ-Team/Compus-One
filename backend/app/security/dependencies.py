"""FastAPI authentication, DB session, and server-side RBAC dependencies."""

from __future__ import annotations

from collections.abc import Callable, Generator
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AccountLockedError, ForbiddenError, UnauthorizedError
from app.db.models.identity import RevokedAccessToken, Role, RolePermission, User
from app.security.tokens import decode_access_token, ensure_utc

_BEARER = HTTPBearer(auto_error=False)
_PASSWORD_CHANGE_ALLOWED_PATHS = frozenset(
    {
        "/api/v1/auth/change-password",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
        "/api/v1/auth/refresh",
        "/api/v1/auth/heartbeat",
    }
)


@dataclass(frozen=True)
class AuthContext:
    """Resolved authenticated caller identity and server-side permissions."""

    user: User
    role_slug: str
    permissions: frozenset[str]
    ip_address: str | None
    token_jti: str | None = None
    token_exp: datetime | None = None


def get_db(request: Request) -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session from the app state factory."""
    session = request.app.state.db_session_factory()
    try:
        yield session
    finally:
        session.close()


def get_client_ip(request: Request) -> str | None:
    """Extract client IP safely; only honor X-Forwarded-For from explicit trusted proxies."""
    peer_ip = request.client.host if request.client else None
    settings = getattr(request.app.state, "settings", None)
    if (
        settings is not None
        and getattr(settings, "trust_proxy_headers", False)
        and peer_ip
        and peer_ip in getattr(settings, "trusted_proxies", [])
    ):
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return peer_ip


def get_current_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER),
    db: Session = Depends(get_db),
) -> AuthContext:
    """Authenticate Bearer JWT and verify live SQLite user status, token_version, JTI revocation, and role permissions."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing Bearer access token.", code="UNAUTHORIZED")

    settings = request.app.state.settings
    secret: str = request.app.state.jwt_secret
    payload = decode_access_token(credentials.credentials, secret, settings.jwt_algorithm)
    user_id = str(payload["sub"])
    jti = str(payload.get("jti") or "")
    raw_tv = payload.get("tv")
    raw_exp = payload.get("exp")
    token_exp = datetime.fromtimestamp(int(raw_exp), tz=UTC) if isinstance(raw_exp, (int, float)) else None

    stmt = (
        select(User)
        .options(joinedload(User.role).joinedload(Role.permissions).joinedload(RolePermission.permission))
        .where(User.id == user_id)
    )
    user = db.scalars(stmt).unique().first()
    if user is None:
        raise UnauthorizedError("Authenticated user no longer exists.", code="UNAUTHORIZED")

    now = datetime.now(UTC)
    locked_until = ensure_utc(user.locked_until)
    if locked_until is not None and locked_until > now:
        raise AccountLockedError(
            "Account is temporarily locked due to failed login attempts.",
            details={"locked_until": locked_until.isoformat()},
        )

    if user.status != "active":
        raise ForbiddenError(
            f"Account is not active (status: {user.status}).",
            details={"status": user.status},
        )

    if raw_tv is None or int(raw_tv) != int(user.token_version):
        raise UnauthorizedError("Access token has been revoked.", code="TOKEN_REVOKED")

    if jti and db.get(RevokedAccessToken, jti) is not None:
        raise UnauthorizedError("Access token has been revoked.", code="TOKEN_REVOKED")

    if user.must_change_password and request.url.path not in _PASSWORD_CHANGE_ALLOWED_PATHS:
        raise ForbiddenError(
            "Password change is required before accessing institutional services.",
            code="PASSWORD_CHANGE_REQUIRED",
        )

    perms = frozenset(rp.permission.code for rp in user.role.permissions)
    return AuthContext(
        user=user,
        role_slug=user.role.slug,
        permissions=perms,
        ip_address=get_client_ip(request),
        token_jti=jti or None,
        token_exp=token_exp,
    )


def require_roles(*allowed_roles: str) -> Callable[[AuthContext], AuthContext]:
    """Enforce caller role membership server-side."""
    allowed = frozenset(allowed_roles)

    def _dependency(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if auth.role_slug not in allowed:
            raise ForbiddenError(
                "You do not have the required role for this operation.",
                details={"required_roles": sorted(allowed), "actual_role": auth.role_slug},
            )
        return auth

    return _dependency


def require_permissions(*required_perms: str) -> Callable[[AuthContext], AuthContext]:
    """Enforce granular permission codes server-side."""
    required = frozenset(required_perms)

    def _dependency(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if not required.issubset(auth.permissions):
            missing = sorted(required - auth.permissions)
            raise ForbiddenError(
                "You lack required permission(s) for this operation.",
                details={"missing_permissions": missing},
            )
        return auth

    return _dependency
