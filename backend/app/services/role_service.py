"""Role and permission management service (M03)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import NotFoundError, ValidationAppError
from app.db.models.identity import Permission, Role, RolePermission
from app.schemas.roles import PermissionOut, RoleOut
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext


def list_roles(db: Session) -> list[RoleOut]:
    roles = (
        db.scalars(select(Role).options(joinedload(Role.permissions).joinedload(RolePermission.permission)).order_by(Role.slug))
        .unique()
        .all()
    )
    return [
        RoleOut(
            id=r.id,
            slug=r.slug,
            display_name=r.display_name,
            is_system=r.is_system,
            permissions=sorted(rp.permission.code for rp in r.permissions),
        )
        for r in roles
    ]


def list_permissions(db: Session) -> list[PermissionOut]:
    perms = db.scalars(select(Permission).order_by(Permission.module_id, Permission.code)).all()
    return [
        PermissionOut(
            id=p.id,
            code=p.code,
            module_id=p.module_id,
            description=p.description,
        )
        for p in perms
    ]


def update_role_permissions(
    db: Session,
    *,
    role_id: str,
    permission_codes: list[str],
    auth: AuthContext,
) -> RoleOut:
    role = (
        db.scalars(
            select(Role).options(joinedload(Role.permissions).joinedload(RolePermission.permission)).where(Role.id == role_id)
        )
        .unique()
        .first()
    )
    if role is None:
        raise NotFoundError("Role not found.")

    requested_codes = set(permission_codes)
    if role.slug == "super_admin":
        required_admin_codes = {"roles.manage", "users.manage_admins"}
        if not required_admin_codes.issubset(requested_codes):
            raise ValidationAppError("Super Administrator role must retain 'roles.manage' and 'users.manage_admins'.")

    perms = db.scalars(select(Permission).where(Permission.code.in_(requested_codes))).all()
    found_map = {p.code: p for p in perms}
    unknown = sorted(requested_codes - set(found_map.keys()))
    if unknown:
        raise ValidationAppError("Unknown permission codes supplied.", {"unknown": unknown})

    role.permissions.clear()
    db.flush()
    for code in sorted(requested_codes):
        role.permissions.append(RolePermission(role_id=role.id, permission_id=found_map[code].id))

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="rbac.role_permissions_updated",
        resource_type="role",
        resource_id=role.id,
        ip_address=auth.ip_address,
        metadata={"role_slug": role.slug, "permissions": sorted(requested_codes)},
    )
    db.commit()
    return RoleOut(
        id=role.id,
        slug=role.slug,
        display_name=role.display_name,
        is_system=role.is_system,
        permissions=sorted(requested_codes),
    )
