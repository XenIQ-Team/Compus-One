"""Operational and institutional configuration management service (M19)."""

from __future__ import annotations

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, ValidationAppError
from app.db.models.system import SystemSetting
from app.schemas.settings import SystemSettingOut, SystemSettingUpdateRequest
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext

_SETTING_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{1,79}$")
_SUPER_ADMIN_ONLY_PREFIXES = ("system.", "auth.", "security.")
_IMMUTABLE_TRUE_KEYS = frozenset({"ai.auto_decision_prohibited"})


def _to_out(s: SystemSetting) -> SystemSettingOut:
    return SystemSettingOut(
        key=s.key,
        scope=s.scope,
        value=json.loads(s.value_json),
        description=s.description,
        updated_by_id=s.updated_by_id,
        updated_at=s.updated_at,
    )


def list_settings(db: Session, *, auth: AuthContext) -> list[SystemSettingOut]:
    stmt = select(SystemSetting).order_by(SystemSetting.key)
    if auth.role_slug != "super_admin":
        stmt = stmt.where(SystemSetting.scope == "operational")
    return [_to_out(row) for row in db.scalars(stmt).all()]


def update_setting(
    db: Session,
    *,
    key: str,
    payload: SystemSettingUpdateRequest,
    auth: AuthContext,
) -> SystemSettingOut:
    if not _SETTING_KEY_RE.match(key):
        raise ValidationAppError("Invalid system setting key format.")

    setting = db.get(SystemSetting, key)
    if setting is None and auth.role_slug != "super_admin":
        raise ForbiddenError("Only Super Administrators may create new system settings.")

    target_scope = setting.scope if setting is not None else (payload.scope or "operational")

    if (
        target_scope == "institutional"
        or key.startswith(_SUPER_ADMIN_ONLY_PREFIXES)
        or key in _IMMUTABLE_TRUE_KEYS
    ) and auth.role_slug != "super_admin":
        raise ForbiddenError("Only Super Administrators may modify institutional or security settings.")
    if payload.scope is not None and payload.scope != target_scope and auth.role_slug != "super_admin":
        raise ForbiddenError("Only Super Administrators may change setting scope.")
    if key in _IMMUTABLE_TRUE_KEYS and payload.value is not True:
        raise ValidationAppError("Safety guardrail setting 'ai.auto_decision_prohibited' must remain true.")

    serialized = json.dumps(payload.value)
    if setting is None:
        setting = SystemSetting(
            key=key,
            scope=target_scope,
            value_json=serialized,
            description=payload.description or "",
            updated_by_id=auth.user.id,
        )
        db.add(setting)
    else:
        setting.value_json = serialized
        if payload.description is not None:
            setting.description = payload.description
        setting.updated_by_id = auth.user.id

    db.flush()
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="settings.updated",
        resource_type="system_setting",
        resource_id=key,
        ip_address=auth.ip_address,
        metadata={"scope": setting.scope},
    )
    db.commit()
    return _to_out(setting)
