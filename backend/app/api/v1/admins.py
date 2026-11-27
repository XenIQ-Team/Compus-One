"""Administrative account profile endpoints reserved for Super Administrators."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.schemas.users import AdminProfileInput, AdminRecordOut
from app.security.dependencies import AuthContext, get_db, require_roles
from app.services import academic_service

router = APIRouter(prefix="/admins", tags=["admins"])


@router.get("", response_model=list[AdminRecordOut])
def list_admins(
    _auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> list[AdminRecordOut]:
    return academic_service.list_admins(db)


@router.put("/{user_id}", response_model=AdminRecordOut)
def upsert_admin_profile(
    user_id: str,
    payload: AdminProfileInput,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> AdminRecordOut:
    return academic_service.upsert_admin_profile(db, admin_user_id=user_id, payload=payload, auth=auth)
