"""User provisioning, CRUD, search/filtering/pagination, status & FTS5 sync (M02)."""

from __future__ import annotations

import math
from datetime import UTC, datetime

from sqlalchemy import func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.db.models.academics import (
    AcademicProgram,
    AdminProfile,
    Department,
    StudentProfile,
    TeacherProfile,
)
from app.db.models.identity import ClientSession, RefreshToken, Role, User
from app.schemas.auth import AuthUserSummary, ProfileUpdateRequest
from app.schemas.common import PaginatedResponse
from app.schemas.users import UserCreateRequest, UserOut, UserUpdateRequest
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext
from app.security.ownership import assert_user_management_scope
from app.security.passwords import hash_password, validate_password_strength
from app.security.sanitization import escape_like


def to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        institutional_id=user.institutional_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.slug,
        status=user.status,
        must_change_password=user.must_change_password,
        phone=user.phone,
        preferred_theme=user.preferred_theme,
        failed_login_attempts=user.failed_login_attempts,
        locked_until=user.locked_until,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


def _sync_fts_user(db: Session, user: User) -> None:
    db.execute(text("DELETE FROM fts_users WHERE user_id = :uid"), {"uid": user.id})
    db.execute(
        text("INSERT INTO fts_users (user_id, institutional_id, full_name, email) VALUES (:uid, :inst_id, :full_name, :email)"),
        {
            "uid": user.id,
            "inst_id": user.institutional_id,
            "full_name": user.full_name,
            "email": user.email,
        },
    )


def _count_active_super_admins(db: Session) -> int:
    super_role = db.scalars(select(Role).where(Role.slug == "super_admin")).first()
    if super_role is None:
        return 0
    count = db.scalar(select(func.count()).select_from(User).where(User.role_id == super_role.id, User.status == "active"))
    return int(count or 0)


def list_users(
    db: Session,
    *,
    auth: AuthContext,
    q: str | None = None,
    role: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> PaginatedResponse[UserOut]:
    stmt = select(User).join(User.role).options(joinedload(User.role))
    count_stmt = select(func.count()).select_from(User).join(User.role)

    # Administrators only browse Students and Teachers
    if auth.role_slug == "admin":
        stmt = stmt.where(Role.slug.in_(["student", "teacher"]))
        count_stmt = count_stmt.where(Role.slug.in_(["student", "teacher"]))

    if role:
        stmt = stmt.where(Role.slug == role)
        count_stmt = count_stmt.where(Role.slug == role)
    if status:
        stmt = stmt.where(User.status == status)
        count_stmt = count_stmt.where(User.status == status)
    if q and q.strip():
        pattern = f"%{escape_like(q.strip())}%"
        filter_expr = or_(
            User.full_name.ilike(pattern, escape="\\"),
            User.email.ilike(pattern, escape="\\"),
            User.institutional_id.ilike(pattern, escape="\\"),
        )
        stmt = stmt.where(filter_expr)
        count_stmt = count_stmt.where(filter_expr)

    total = int(db.scalar(count_stmt) or 0)
    offset = (page - 1) * page_size
    rows = db.scalars(stmt.order_by(User.created_at.desc()).offset(offset).limit(page_size)).unique().all()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 0
    return PaginatedResponse(
        items=[to_user_out(u) for u in rows],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


def get_user_by_id(db: Session, *, user_id: str, auth: AuthContext) -> UserOut:
    user = db.scalars(select(User).options(joinedload(User.role)).where(User.id == user_id)).first()
    if user is None:
        raise NotFoundError("User not found.")
    assert_user_management_scope(auth, user.role.slug)
    return to_user_out(user)


def create_user(db: Session, *, payload: UserCreateRequest, auth: AuthContext) -> UserOut:
    assert_user_management_scope(auth, payload.role)
    validate_password_strength(payload.password)

    role = db.scalars(select(Role).where(Role.slug == payload.role)).first()
    if role is None:
        raise NotFoundError(f"Role '{payload.role}' not found.")

    email_norm = payload.email.strip().lower()
    inst_id = payload.institutional_id.strip()
    dup = db.scalars(select(User).where(or_(User.email == email_norm, User.institutional_id == inst_id))).first()
    if dup is not None:
        raise ConflictError("A user with this email or institutional ID already exists.")

    user = User(
        institutional_id=inst_id,
        email=email_norm,
        full_name=payload.full_name.strip(),
        role_id=role.id,
        status=payload.status,
        password_hash=hash_password(payload.password),
        must_change_password=payload.must_change_password,
        phone=payload.phone.strip() if payload.phone else None,
    )
    db.add(user)
    db.flush()

    if payload.student_profile is not None:
        if payload.role != "student":
            raise ValidationAppError("student_profile can only be supplied for role 'student'.")
        if db.get(AcademicProgram, payload.student_profile.program_id) is None:
            raise NotFoundError("Referenced academic program not found.")
        db.add(
            StudentProfile(
                user_id=user.id,
                student_number=payload.student_profile.student_number.strip(),
                program_id=payload.student_profile.program_id,
                admission_year=payload.student_profile.admission_year,
                academic_standing=payload.student_profile.academic_standing,
                advisor_id=payload.student_profile.advisor_id,
            )
        )

    if payload.teacher_profile is not None:
        if payload.role != "teacher":
            raise ValidationAppError("teacher_profile can only be supplied for role 'teacher'.")
        if db.get(Department, payload.teacher_profile.department_id) is None:
            raise NotFoundError("Referenced department not found.")
        db.add(
            TeacherProfile(
                user_id=user.id,
                employee_number=payload.teacher_profile.employee_number.strip(),
                department_id=payload.teacher_profile.department_id,
                academic_rank=payload.teacher_profile.academic_rank,
                office_location=payload.teacher_profile.office_location,
            )
        )

    if payload.admin_profile is not None:
        if payload.role not in {"admin", "super_admin"}:
            raise ValidationAppError("admin_profile can only be supplied for admin roles.")
        db.add(
            AdminProfile(
                user_id=user.id,
                staff_number=payload.admin_profile.staff_number.strip(),
                office_unit=payload.admin_profile.office_unit.strip(),
                department_id=payload.admin_profile.department_id,
            )
        )

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Duplicate profile identifier or invalid foreign key reference.") from exc

    _sync_fts_user(db, user)
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="user.created",
        resource_type="user",
        resource_id=user.id,
        ip_address=auth.ip_address,
        metadata={"role": payload.role, "institutional_id": inst_id},
    )
    db.commit()
    loaded = db.scalars(select(User).options(joinedload(User.role)).where(User.id == user.id)).one()
    return to_user_out(loaded)


def update_user(
    db: Session,
    *,
    user_id: str,
    payload: UserUpdateRequest,
    auth: AuthContext,
) -> UserOut:
    user = db.scalars(select(User).options(joinedload(User.role)).where(User.id == user_id)).first()
    if user is None:
        raise NotFoundError("User not found.")

    assert_user_management_scope(auth, user.role.slug)
    old_role = user.role.slug

    role_changed = False
    if payload.role is not None and payload.role != old_role:
        assert_user_management_scope(auth, payload.role)
        if old_role == "super_admin" and _count_active_super_admins(db) <= 1:
            raise ValidationAppError("Cannot demote the last active Super Administrator.")
        new_role = db.scalars(select(Role).where(Role.slug == payload.role)).first()
        if new_role is None:
            raise NotFoundError(f"Role '{payload.role}' not found.")
        user.role_id = new_role.id
        user.role = new_role
        role_changed = True

    if payload.email is not None:
        email_norm = payload.email.strip().lower()
        existing = db.scalars(select(User).where(User.email == email_norm, User.id != user.id)).first()
        if existing is not None:
            raise ConflictError("Another user already uses that email address.")
        user.email = email_norm

    deactivated = False
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.status is not None:
        if user.id == auth.user.id and payload.status != "active":
            raise ValidationAppError("You cannot deactivate or suspend your own active account.")
        if user.role.slug == "super_admin" and payload.status != "active" and _count_active_super_admins(db) <= 1:
            raise ValidationAppError("Cannot deactivate the last active Super Administrator.")
        user.status = payload.status
        if payload.status != "active":
            deactivated = True

    if role_changed or deactivated:
        user.token_version += 1
        now = datetime.now(UTC)
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.execute(update(ClientSession).where(ClientSession.user_id == user.id).values(is_online=False))
    if payload.must_change_password is not None:
        user.must_change_password = payload.must_change_password
    if payload.phone is not None:
        user.phone = payload.phone.strip() or None
    if payload.preferred_theme is not None:
        user.preferred_theme = payload.preferred_theme

    db.flush()
    _sync_fts_user(db, user)
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="user.role_changed" if payload.role and payload.role != old_role else "user.updated",
        resource_type="user",
        resource_id=user.id,
        ip_address=auth.ip_address,
        metadata={"old_role": old_role, "new_role": user.role.slug, "status": user.status},
    )
    db.commit()
    return to_user_out(user)


def set_user_activation(
    db: Session,
    *,
    user_id: str,
    active: bool,
    auth: AuthContext,
) -> UserOut:
    user = db.scalars(select(User).options(joinedload(User.role)).where(User.id == user_id)).first()
    if user is None:
        raise NotFoundError("User not found.")
    assert_user_management_scope(auth, user.role.slug)

    if not active:
        if user.id == auth.user.id:
            raise ValidationAppError("You cannot deactivate your own active account.")
        if user.role.slug == "super_admin" and _count_active_super_admins(db) <= 1:
            raise ValidationAppError("Cannot deactivate the last active Super Administrator.")
        user.status = "suspended"
        user.token_version += 1
        now = datetime.now(UTC)
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.execute(update(ClientSession).where(ClientSession.user_id == user.id).values(is_online=False))
        action = "user.deactivated"
    else:
        user.status = "active"
        user.failed_login_attempts = 0
        user.locked_until = None
        action = "user.activated"

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action=action,
        resource_type="user",
        resource_id=user.id,
        ip_address=auth.ip_address,
    )
    db.commit()
    return to_user_out(user)


def revoke_user_sessions(db: Session, *, user_id: str, auth: AuthContext) -> None:
    user = db.scalars(select(User).options(joinedload(User.role)).where(User.id == user_id)).first()
    if user is None:
        raise NotFoundError("User not found.")
    assert_user_management_scope(auth, user.role.slug)

    user.token_version += 1
    now = datetime.now(UTC)
    db.execute(
        update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=now)
    )
    db.execute(update(ClientSession).where(ClientSession.user_id == user.id).values(is_online=False))
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="user.sessions_revoked",
        resource_type="user",
        resource_id=user.id,
        ip_address=auth.ip_address,
    )
    db.commit()


def delete_user(db: Session, *, user_id: str, auth: AuthContext) -> None:
    user = db.scalars(select(User).options(joinedload(User.role)).where(User.id == user_id)).first()
    if user is None:
        raise NotFoundError("User not found.")
    assert_user_management_scope(auth, user.role.slug)

    if user.id == auth.user.id:
        raise ValidationAppError("You cannot delete your own account.")
    if user.role.slug == "super_admin" and _count_active_super_admins(db) <= 1:
        raise ValidationAppError("Cannot delete the last active Super Administrator.")

    db.execute(text("DELETE FROM fts_users WHERE user_id = :uid"), {"uid": user.id})
    db.delete(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("User has dependent historical records and cannot be deleted; deactivate instead.") from exc

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="user.deleted",
        resource_type="user",
        resource_id=user_id,
        ip_address=auth.ip_address,
    )
    db.commit()


def update_self_profile(
    db: Session,
    *,
    auth: AuthContext,
    payload: ProfileUpdateRequest,
) -> AuthUserSummary:
    """Allow authenticated user to update only non-privileged personal fields."""
    user = auth.user
    if payload.phone is not None:
        user.phone = payload.phone.strip() or None
    if payload.preferred_theme is not None:
        user.preferred_theme = payload.preferred_theme

    record_audit_event(
        db,
        actor_id=user.id,
        action="user.self_profile_updated",
        resource_type="user",
        resource_id=user.id,
        ip_address=auth.ip_address,
    )
    db.commit()
    perms = sorted(auth.permissions)
    return AuthUserSummary(
        id=user.id,
        institutional_id=user.institutional_id,
        email=user.email,
        full_name=user.full_name,
        role=auth.role_slug,
        status=user.status,
        must_change_password=user.must_change_password,
        phone=user.phone,
        preferred_theme=user.preferred_theme,
        permissions=perms,
        last_login_at=user.last_login_at,
    )
