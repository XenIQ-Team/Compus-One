"""Audit log query and export service (M16)."""

from __future__ import annotations

import csv
import io
import json
import math
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.system import AuditLog
from app.schemas.audit import AuditLogOut
from app.schemas.common import PaginatedResponse
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext
from app.security.sanitization import sanitize_csv_cell

SUPER_ADMIN_ONLY_AUDIT_RESOURCES = (
    "system_setting",
    "backup_record",
    "role",
    "database",
    "refresh_token",
    "ai_model_run",
    "audit_log",
    "system",
)


def _to_out(row: AuditLog) -> AuditLogOut:
    return AuditLogOut(
        id=row.id,
        actor_id=row.actor_id,
        action=row.action,
        resource_type=row.resource_type,
        resource_id=row.resource_id,
        ip_address=row.ip_address,
        metadata=json.loads(row.metadata_json),
        created_at=row.created_at,
    )


def list_audit_logs(
    db: Session,
    *,
    auth: AuthContext,
    actor_id: str | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = 1,
    page_size: int = 50,
) -> PaginatedResponse[AuditLogOut]:
    stmt = select(AuditLog)
    count_stmt = select(func.count()).select_from(AuditLog)

    # Admins view scoped non-security/non-system operational logs unless super_admin
    if auth.role_slug != "super_admin":
        stmt = stmt.where(AuditLog.resource_type.notin_(SUPER_ADMIN_ONLY_AUDIT_RESOURCES))
        count_stmt = count_stmt.where(AuditLog.resource_type.notin_(SUPER_ADMIN_ONLY_AUDIT_RESOURCES))

    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
        count_stmt = count_stmt.where(AuditLog.actor_id == actor_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
        count_stmt = count_stmt.where(AuditLog.action == action)
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type)
        count_stmt = count_stmt.where(AuditLog.resource_type == resource_type)
    if date_from:
        stmt = stmt.where(AuditLog.created_at >= date_from)
        count_stmt = count_stmt.where(AuditLog.created_at >= date_from)
    if date_to:
        stmt = stmt.where(AuditLog.created_at <= date_to)
        count_stmt = count_stmt.where(AuditLog.created_at <= date_to)

    total = int(db.scalar(count_stmt) or 0)
    offset = (page - 1) * page_size
    rows = db.scalars(stmt.order_by(AuditLog.created_at.desc()).offset(offset).limit(page_size)).all()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 0
    return PaginatedResponse(
        items=[_to_out(r) for r in rows],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


def export_audit_logs_csv(db: Session, *, auth: AuthContext) -> str:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(5000)).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "created_at", "actor_id", "action", "resource_type", "resource_id", "ip_address", "metadata_json"])
    for r in rows:
        writer.writerow(
            [
                sanitize_csv_cell(r.id),
                sanitize_csv_cell(r.created_at.isoformat()),
                sanitize_csv_cell(r.actor_id or ""),
                sanitize_csv_cell(r.action),
                sanitize_csv_cell(r.resource_type),
                sanitize_csv_cell(r.resource_id or ""),
                sanitize_csv_cell(r.ip_address or ""),
                sanitize_csv_cell(r.metadata_json),
            ]
        )
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="audit.exported",
        resource_type="audit_log",
        resource_id=None,
        ip_address=auth.ip_address,
        metadata={"format": "csv", "rows": len(rows)},
    )
    db.commit()
    return buf.getvalue()
