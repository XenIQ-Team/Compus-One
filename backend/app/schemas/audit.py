"""Audit logs, database integrity, online backup, and connected session schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AuditLogOut(BaseModel):
    id: str
    actor_id: str | None
    action: str
    resource_type: str
    resource_id: str | None
    ip_address: str | None
    metadata: dict[str, Any]
    created_at: datetime


class IntegrityCheckResponse(BaseModel):
    ok: bool
    integrity_check: str
    foreign_key_violations: int


class CheckpointResponse(BaseModel):
    busy: int
    log_frames: int
    checkpointed_frames: int


class BackupRecordOut(BaseModel):
    id: str
    filename: str
    size_bytes: int
    sha256_hex: str
    includes_vault: bool
    status: str
    created_by_id: str | None
    created_at: datetime
    verified_at: datetime | None


class BackupRestoreResponse(BaseModel):
    restored_backup_id: str
    restored_filename: str
    pre_restore_backup_id: str
    pre_restore_filename: str
    message: str


class ClientSessionOut(BaseModel):
    id: str
    user_id: str
    device_id: str
    platform: str
    app_version: str
    ip_address: str | None
    last_seen_at: datetime
    is_online: bool
