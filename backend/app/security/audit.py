"""Tier-0 immutable scalar audit log writer (zero circular domain dependencies)."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.db.models.system import AuditLog


def record_audit_event(
    db: Session,
    *,
    actor_id: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    ip_address: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an immutable audit log entry inside the active transaction."""
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        metadata_json=json.dumps(metadata or {}, default=str),
    )
    db.add(entry)
    return entry
