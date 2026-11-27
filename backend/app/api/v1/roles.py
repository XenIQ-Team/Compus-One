"""Role and permission administration endpoints (M03)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.schemas.roles import PermissionOut, RoleOut, RolePermissionsUpdateRequest
from app.security.dependencies import AuthContext, get_db, require_roles
from app.services import role_service

router = APIRouter(tags=["roles"])


@router.get("/roles", response_model=list[RoleOut])
def list_roles(
    _auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> list[RoleOut]:
    return role_service.list_roles(db)


@router.get("/permissions", response_model=list[PermissionOut])
def list_permissions(
    _auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> list[PermissionOut]:
    return role_service.list_permissions(db)


@router.put("/roles/{role_id}/permissions", response_model=RoleOut)
def update_role_permissions(
    role_id: str,
    payload: RolePermissionsUpdateRequest,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> RoleOut:
    return role_service.update_role_permissions(
        db,
        role_id=role_id,
        permission_codes=payload.permission_codes,
        auth=auth,
    )
