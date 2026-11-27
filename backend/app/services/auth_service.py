"""Authentication, bootstrap, registration, token rotation, and lockout service (M01)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.errors import (
    AccountLockedError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationAppError,
)
from app.db.models.academics import AdminProfile
from app.db.models.identity import ClientSession, RefreshToken, RevokedAccessToken, Role, RolePermission, User
from app.db.models.system import SystemSetting
from app.schemas.auth import (
    AuthUserSummary,
    BootstrapRequest,
    ChangePasswordRequest,
    HeartbeatRequest,
    LoginRequest,
    RegisterRequest,
    TokenPairResponse,
)
from app.security.audit import record_audit_event
from app.security.passwords import (
    hash_password,
    needs_rehash,
    validate_password_strength,
    verify_dummy_password,
    verify_password,
)
from app.security.tokens import (
    create_access_token,
    ensure_utc,
    generate_refresh_token,
    hash_refresh_token,
)


def _load_user_with_role(db: Session, user_id: str) -> User | None:
    stmt = (
        select(User)
        .options(joinedload(User.role).joinedload(Role.permissions).joinedload(RolePermission.permission))
        .where(User.id == user_id)
    )
    return db.scalars(stmt).unique().first()


def _to_auth_summary(user: User) -> AuthUserSummary:
    perms = sorted(rp.permission.code for rp in user.role.permissions)
    return AuthUserSummary(
        id=user.id,
        institutional_id=user.institutional_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.slug,
        status=user.status,
        must_change_password=user.must_change_password,
        phone=user.phone,
        preferred_theme=user.preferred_theme,
        permissions=perms,
        last_login_at=user.last_login_at,
    )


def _get_setting_bool(db: Session, key: str, default: bool) -> bool:
    setting = db.get(SystemSetting, key)
    if setting is None:
        return default
    try:
        return bool(json.loads(setting.value_json))
    except ValueError:
        return default


def _issue_token_pair(
    db: Session,
    *,
    user: User,
    settings: Settings,
    jwt_secret: str,
    family_id: str | None = None,
) -> tuple[TokenPairResponse, RefreshToken]:
    perms = [rp.permission.code for rp in user.role.permissions]
    access_token, expires_in = create_access_token(
        user_id=user.id,
        role_slug=user.role.slug,
        permissions=perms,
        secret=jwt_secret,
        expires_minutes=settings.access_token_minutes,
        token_version=user.token_version,
        algorithm=settings.jwt_algorithm,
    )
    raw_refresh, refresh_hash = generate_refresh_token()
    now = datetime.now(UTC)
    rt = RefreshToken(
        user_id=user.id,
        family_id=family_id or str(uuid.uuid4()),
        token_hash=refresh_hash,
        expires_at=now + timedelta(days=settings.refresh_token_days),
    )
    db.add(rt)
    db.flush()
    return (
        TokenPairResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in=expires_in,
            user=_to_auth_summary(user),
        ),
        rt,
    )


def _upsert_client_session(
    db: Session,
    *,
    user_id: str,
    device_id: str,
    platform: str,
    app_version: str,
    ip_address: str | None,
) -> None:
    now = datetime.now(UTC)
    existing = db.scalars(
        select(ClientSession).where(
            ClientSession.user_id == user_id,
            ClientSession.device_id == device_id,
        )
    ).first()
    if existing is None:
        db.add(
            ClientSession(
                user_id=user_id,
                device_id=device_id,
                platform=platform,
                app_version=app_version,
                ip_address=ip_address,
                last_seen_at=now,
                is_online=True,
            )
        )
    else:
        existing.platform = platform
        existing.app_version = app_version
        existing.ip_address = ip_address
        existing.last_seen_at = now
        existing.is_online = True


def bootstrap_super_admin(
    db: Session,
    *,
    payload: BootstrapRequest,
    settings: Settings,
    jwt_secret: str,
    ip_address: str | None,
) -> TokenPairResponse:
    """Create the initial Super Administrator only when setup is incomplete."""
    super_role = db.scalars(select(Role).where(Role.slug == "super_admin")).first()
    if super_role is None:
        raise NotFoundError("Canonical role 'super_admin' was not found.")

    existing_count = db.scalar(select(func.count()).select_from(User).where(User.role_id == super_role.id))
    if existing_count and existing_count > 0:
        raise ConflictError("Initial Super Administrator has already been provisioned.")

    validate_password_strength(payload.password)

    email_norm = payload.email.strip().lower()
    inst_id = payload.institutional_id.strip()
    dup = db.scalars(select(User).where(or_(User.email == email_norm, User.institutional_id == inst_id))).first()
    if dup is not None:
        raise ConflictError("A user with that email or institutional ID already exists.")

    now = datetime.now(UTC)
    user = User(
        institutional_id=inst_id,
        email=email_norm,
        full_name=payload.full_name.strip(),
        role_id=super_role.id,
        status="active",
        password_hash=hash_password(payload.password),
        must_change_password=False,
        last_login_at=now,
    )
    db.add(user)
    db.flush()

    db.add(
        AdminProfile(
            user_id=user.id,
            staff_number=payload.staff_number.strip(),
            office_unit=payload.office_unit.strip(),
        )
    )

    setup_setting = db.get(SystemSetting, "system.setup_completed")
    if setup_setting is not None:
        setup_setting.value_json = "true"
        setup_setting.updated_by_id = user.id
    if payload.institution_name:
        inst_setting = db.get(SystemSetting, "institution.name")
        if inst_setting is not None:
            inst_setting.value_json = json.dumps(payload.institution_name.strip())
            inst_setting.updated_by_id = user.id

    db.flush()
    loaded = _load_user_with_role(db, user.id)
    assert loaded is not None

    tokens, _ = _issue_token_pair(db, user=loaded, settings=settings, jwt_secret=jwt_secret)
    record_audit_event(
        db,
        actor_id=loaded.id,
        action="auth.bootstrap_super_admin",
        resource_type="user",
        resource_id=loaded.id,
        ip_address=ip_address,
        metadata={"institutional_id": loaded.institutional_id},
    )
    db.commit()
    return tokens


def register_student(
    db: Session,
    *,
    payload: RegisterRequest,
    ip_address: str | None,
) -> User:
    """Institutional self-registration workflow for students when enabled."""
    if not _get_setting_bool(db, "auth.self_registration_enabled", False):
        raise ForbiddenError(
            "Student self-registration is disabled by institutional configuration.",
        )

    validate_password_strength(payload.password)
    student_role = db.scalars(select(Role).where(Role.slug == "student")).first()
    if student_role is None:
        raise NotFoundError("Canonical role 'student' was not found.")

    email_norm = payload.email.strip().lower()
    inst_id = payload.institutional_id.strip()
    dup = db.scalars(select(User).where(or_(User.email == email_norm, User.institutional_id == inst_id))).first()
    if dup is not None:
        raise ConflictError("An account with this email or institutional ID already exists.")

    requires_approval = _get_setting_bool(db, "auth.self_registration_requires_approval", True)
    initial_status = "pending_activation" if requires_approval else "active"

    user = User(
        institutional_id=inst_id,
        email=email_norm,
        full_name=payload.full_name.strip(),
        role_id=student_role.id,
        status=initial_status,
        password_hash=hash_password(payload.password),
        must_change_password=False,
        phone=payload.phone.strip() if payload.phone else None,
    )
    db.add(user)
    db.flush()

    record_audit_event(
        db,
        actor_id=user.id,
        action="auth.student_registered",
        resource_type="user",
        resource_id=user.id,
        ip_address=ip_address,
        metadata={"status": initial_status},
    )
    db.commit()
    loaded = _load_user_with_role(db, user.id)
    assert loaded is not None
    return loaded


def login(
    db: Session,
    *,
    payload: LoginRequest,
    settings: Settings,
    jwt_secret: str,
    ip_address: str | None,
) -> TokenPairResponse:
    """Authenticate user credentials, enforce lockout rules, and issue tokens."""
    ident = payload.identifier.strip()
    stmt = (
        select(User)
        .options(joinedload(User.role).joinedload(Role.permissions).joinedload(RolePermission.permission))
        .where(or_(User.email == ident.lower(), User.institutional_id == ident))
    )
    user = db.scalars(stmt).unique().first()
    if user is None:
        verify_dummy_password(payload.password)
        record_audit_event(
            db,
            actor_id=None,
            action="auth.login_failed",
            resource_type="user",
            resource_id=None,
            ip_address=ip_address,
            metadata={"identifier": ident, "reason": "unknown_user"},
        )
        db.commit()
        raise UnauthorizedError("Invalid credentials.", code="INVALID_CREDENTIALS")

    now = datetime.now(UTC)
    locked_until = ensure_utc(user.locked_until)
    if locked_until is not None and locked_until > now:
        record_audit_event(
            db,
            actor_id=user.id,
            action="auth.login_blocked_locked",
            resource_type="user",
            resource_id=user.id,
            ip_address=ip_address,
            metadata={"locked_until": locked_until.isoformat()},
        )
        db.commit()
        raise AccountLockedError(
            "Account is temporarily locked due to repeated failed login attempts.",
            details={"locked_until": locked_until.isoformat()},
        )
    if locked_until is not None and locked_until <= now:
        user.locked_until = None
        user.failed_login_attempts = 0

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.max_failed_login_attempts:
            user.locked_until = now + timedelta(minutes=settings.account_lockout_minutes)
            record_audit_event(
                db,
                actor_id=user.id,
                action="auth.account_locked",
                resource_type="user",
                resource_id=user.id,
                ip_address=ip_address,
                metadata={"failed_attempts": user.failed_login_attempts},
            )
            db.commit()
            raise AccountLockedError(
                "Account locked due to too many failed login attempts.",
                details={"locked_until": user.locked_until.isoformat()},
            )

        record_audit_event(
            db,
            actor_id=user.id,
            action="auth.login_failed",
            resource_type="user",
            resource_id=user.id,
            ip_address=ip_address,
            metadata={"failed_attempts": user.failed_login_attempts},
        )
        db.commit()
        raise UnauthorizedError("Invalid credentials.", code="INVALID_CREDENTIALS")

    if user.status != "active":
        record_audit_event(
            db,
            actor_id=user.id,
            action="auth.login_blocked_inactive",
            resource_type="user",
            resource_id=user.id,
            ip_address=ip_address,
            metadata={"status": user.status},
        )
        db.commit()
        raise ForbiddenError(f"Account is not active (status: {user.status}).")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    if payload.device_id:
        _upsert_client_session(
            db,
            user_id=user.id,
            device_id=payload.device_id,
            platform=payload.platform,
            app_version=payload.app_version,
            ip_address=ip_address,
        )

    tokens, _ = _issue_token_pair(db, user=user, settings=settings, jwt_secret=jwt_secret)
    record_audit_event(
        db,
        actor_id=user.id,
        action="auth.login_success",
        resource_type="user",
        resource_id=user.id,
        ip_address=ip_address,
        metadata={"platform": payload.platform, "device_id": payload.device_id},
    )
    db.commit()
    return tokens


def refresh_session(
    db: Session,
    *,
    raw_refresh_token: str,
    settings: Settings,
    jwt_secret: str,
    ip_address: str | None,
) -> TokenPairResponse:
    """Rotate refresh token and revoke entire token family on reuse detection."""
    token_hash = hash_refresh_token(raw_refresh_token)
    rt = db.scalars(select(RefreshToken).where(RefreshToken.token_hash == token_hash)).first()
    if rt is None:
        record_audit_event(
            db,
            actor_id=None,
            action="auth.refresh_failed",
            resource_type="refresh_token",
            resource_id=None,
            ip_address=ip_address,
            metadata={"reason": "unknown_token"},
        )
        db.commit()
        raise UnauthorizedError("Refresh token is invalid.", code="INVALID_REFRESH_TOKEN")

    now = datetime.now(UTC)
    if rt.revoked_at is not None or rt.replaced_by_id is not None:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == rt.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        compromised_user = db.get(User, rt.user_id)
        if compromised_user is not None:
            compromised_user.token_version += 1
        record_audit_event(
            db,
            actor_id=rt.user_id,
            action="auth.refresh_reuse_detected",
            resource_type="refresh_token",
            resource_id=rt.family_id,
            ip_address=ip_address,
        )
        db.commit()
        raise UnauthorizedError(
            "Refresh token reuse detected; session family revoked.",
            code="REFRESH_TOKEN_REUSED",
        )

    expires_at = ensure_utc(rt.expires_at)
    if expires_at is not None and expires_at <= now:
        rt.revoked_at = now
        record_audit_event(
            db,
            actor_id=rt.user_id,
            action="auth.refresh_failed",
            resource_type="refresh_token",
            resource_id=rt.id,
            ip_address=ip_address,
            metadata={"reason": "expired"},
        )
        db.commit()
        raise UnauthorizedError("Refresh token has expired.", code="REFRESH_TOKEN_EXPIRED")

    user = _load_user_with_role(db, rt.user_id)
    if user is None or user.status != "active":
        rt.revoked_at = now
        db.commit()
        raise ForbiddenError("Account is inactive or unavailable.")

    locked_until = ensure_utc(user.locked_until)
    if locked_until is not None and locked_until > now:
        rt.revoked_at = now
        record_audit_event(
            db,
            actor_id=user.id,
            action="auth.refresh_blocked_locked",
            resource_type="refresh_token",
            resource_id=rt.id,
            ip_address=ip_address,
            metadata={"locked_until": locked_until.isoformat()},
        )
        db.commit()
        raise AccountLockedError(
            "Account is temporarily locked due to failed login attempts.",
            details={"locked_until": locked_until.isoformat()},
        )

    tokens, new_rt = _issue_token_pair(db, user=user, settings=settings, jwt_secret=jwt_secret, family_id=rt.family_id)
    rt.revoked_at = now
    rt.replaced_by_id = new_rt.id
    record_audit_event(
        db,
        actor_id=user.id,
        action="auth.token_refreshed",
        resource_type="refresh_token",
        resource_id=new_rt.id,
        ip_address=ip_address,
    )
    db.commit()
    return tokens


def logout(
    db: Session,
    *,
    user_id: str,
    raw_refresh_token: str | None,
    device_id: str | None,
    token_jti: str | None = None,
    token_exp: datetime | None = None,
    ip_address: str | None = None,
) -> None:
    """Revoke refresh token family, denylist the caller's active JWT JTI, and mark client session offline."""
    now = datetime.now(UTC)
    db.execute(delete(RevokedAccessToken).where(RevokedAccessToken.expires_at < now))
    if token_jti and db.get(RevokedAccessToken, token_jti) is None:
        db.add(
            RevokedAccessToken(
                jti=token_jti,
                user_id=user_id,
                expires_at=token_exp or (now + timedelta(minutes=30)),
                revoked_at=now,
            )
        )
    if raw_refresh_token:
        token_hash = hash_refresh_token(raw_refresh_token)
        rt = db.scalars(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash, RefreshToken.user_id == user_id)
        ).first()
        if rt is not None:
            db.execute(
                update(RefreshToken)
                .where(RefreshToken.family_id == rt.family_id, RefreshToken.revoked_at.is_(None))
                .values(revoked_at=now)
            )
    else:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    if device_id:
        db.execute(
            update(ClientSession)
            .where(ClientSession.user_id == user_id, ClientSession.device_id == device_id)
            .values(is_online=False)
        )

    record_audit_event(
        db,
        actor_id=user_id,
        action="auth.logout",
        resource_type="user",
        resource_id=user_id,
        ip_address=ip_address,
        metadata={"device_id": device_id},
    )
    db.commit()


def record_heartbeat(
    db: Session,
    *,
    user_id: str,
    payload: HeartbeatRequest,
    ip_address: str | None,
) -> None:
    _upsert_client_session(
        db,
        user_id=user_id,
        device_id=payload.device_id,
        platform=payload.platform,
        app_version=payload.app_version,
        ip_address=ip_address,
    )
    db.commit()


def change_password(
    db: Session,
    *,
    user: User,
    payload: ChangePasswordRequest,
    ip_address: str | None,
) -> None:
    """Verify current password, enforce complexity, update Argon2id hash, bump token_version, and revoke tokens."""
    if not verify_password(payload.current_password, user.password_hash):
        record_audit_event(
            db,
            actor_id=user.id,
            action="auth.password_change_failed",
            resource_type="user",
            resource_id=user.id,
            ip_address=ip_address,
        )
        db.commit()
        raise UnauthorizedError("Current password is incorrect.", code="INVALID_CREDENTIALS")
    if payload.current_password == payload.new_password:
        raise ValidationAppError("New password must differ from current password.")
    validate_password_strength(payload.new_password)

    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    user.token_version += 1

    now = datetime.now(UTC)
    db.execute(
        update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=now)
    )
    record_audit_event(
        db,
        actor_id=user.id,
        action="auth.password_changed",
        resource_type="user",
        resource_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
