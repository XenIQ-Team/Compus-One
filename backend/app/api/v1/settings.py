"""Operational and institutional configuration endpoints (M19)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.schemas.settings import SystemSettingOut, SystemSettingUpdateRequest
from app.security.dependencies import AuthContext, get_db, require_roles
from app.services import settings_service

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=list[SystemSettingOut])
def list_settings(
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> list[SystemSettingOut]:
    return settings_service.list_settings(db, auth=auth)


@router.put("/{key}", response_model=SystemSettingOut)
def update_setting(
    key: str,
    payload: SystemSettingUpdateRequest,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> SystemSettingOut:
    return settings_service.update_setting(db, key=key, payload=payload, auth=auth)
