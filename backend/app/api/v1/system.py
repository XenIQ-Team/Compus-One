"""System health, capabilities, database diagnostics, backups, and LAN client sessions."""

from __future__ import annotations

import importlib.util
import time
from pathlib import Path

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import DatabaseUnavailableError
from app.db.models.identity import Role, User
from app.db.session import check_database_health
from app.schemas.audit import (
    BackupRecordOut,
    BackupRestoreResponse,
    CheckpointResponse,
    ClientSessionOut,
    IntegrityCheckResponse,
)
from app.schemas.system import (
    CapabilitiesSchema,
    DatabaseHealthSchema,
    DatabaseStatusResponse,
    HealthResponse,
    SystemInfoResponse,
)
from app.security.dependencies import AuthContext, get_db, require_roles
from app.services import db_ops_service

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/health", response_model=HealthResponse)
def get_system_health(request: Request) -> HealthResponse:
    """Return service health and live SQLite WAL readiness."""
    settings = request.app.state.settings
    engine = request.app.state.db_engine
    started_at: float = request.app.state.started_at
    try:
        db_info = check_database_health(engine)
    except Exception as exc:
        raise DatabaseUnavailableError("SQLite database health check failed.") from exc

    return HealthResponse(
        status="ok" if db_info["ok"] else "degraded",
        service="campus-one-backend",
        version=settings.app_version,
        environment=settings.env,
        uptime_seconds=round(max(0.0, time.monotonic() - started_at), 3),
        database=DatabaseHealthSchema(**db_info),
    )


@router.get("/info", response_model=SystemInfoResponse)
def get_system_info(
    request: Request,
    db: Session = Depends(get_db),
) -> SystemInfoResponse:
    """Return non-sensitive platform capabilities and setup readiness."""
    settings = request.app.state.settings
    pdf_ready = importlib.util.find_spec("reportlab") is not None and importlib.util.find_spec("pymupdf") is not None
    ai_ready = importlib.util.find_spec("sklearn") is not None
    super_count = int(
        db.scalar(select(func.count()).select_from(User).join(Role, Role.id == User.role_id).where(Role.slug == "super_admin"))
        or 0
    )
    return SystemInfoResponse(
        product="CAMPUS ONE",
        api_version="v1",
        version=settings.app_version,
        environment=settings.env,
        setup_completed=super_count > 0,
        capabilities=CapabilitiesSchema(
            pdf_engine=pdf_ready,
            local_ai_cpu=ai_ready,
            fts5_search=True,
        ),
    )


@router.get("/database/status", response_model=DatabaseStatusResponse)
def get_database_status(
    request: Request,
    _auth: AuthContext = Depends(require_roles("super_admin")),
) -> DatabaseStatusResponse:
    """Return SQLite WAL configuration, schema revision, and file size (Super Admin only)."""
    settings = request.app.state.settings
    engine = request.app.state.db_engine
    try:
        db_info = check_database_health(engine)
    except Exception as exc:
        raise DatabaseUnavailableError("Unable to inspect SQLite database status.") from exc

    db_path: Path = settings.resolved_db_path
    size_bytes = db_path.stat().st_size if db_path.exists() else 0
    return DatabaseStatusResponse(
        ok=db_info["ok"],
        journal_mode=db_info["journal_mode"],
        foreign_keys=db_info["foreign_keys"],
        sqlite_version=db_info["sqlite_version"],
        schema_revision=db_info["schema_revision"],
        tables_count=db_info["tables_count"],
        database_size_bytes=size_bytes,
    )


@router.post("/database/integrity-check", response_model=IntegrityCheckResponse)
def run_database_integrity_check(
    request: Request,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> IntegrityCheckResponse:
    return db_ops_service.run_integrity_check(request.app.state.db_engine, db, auth=auth)


@router.post("/database/checkpoint", response_model=CheckpointResponse)
def run_database_checkpoint(
    request: Request,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> CheckpointResponse:
    return db_ops_service.run_wal_checkpoint(request.app.state.db_engine, db, auth=auth)


@router.post("/backups", response_model=BackupRecordOut, status_code=status.HTTP_201_CREATED)
def create_backup(
    request: Request,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> BackupRecordOut:
    return db_ops_service.create_online_backup(request.app.state.settings, db, auth=auth)


@router.get("/backups", response_model=list[BackupRecordOut])
def list_backups(
    _auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> list[BackupRecordOut]:
    return db_ops_service.list_backups(db)


@router.post("/backups/{backup_id}/verify", response_model=BackupRecordOut)
def verify_backup(
    backup_id: str,
    request: Request,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> BackupRecordOut:
    return db_ops_service.verify_backup(request.app.state.settings, db, backup_id=backup_id, auth=auth)


@router.post("/backups/{backup_id}/restore", response_model=BackupRestoreResponse)
def restore_backup(
    backup_id: str,
    request: Request,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> BackupRestoreResponse:
    return db_ops_service.restore_backup(
        request.app.state.db_engine,
        request.app.state.settings,
        db,
        backup_id=backup_id,
        auth=auth,
    )


@router.get("/clients", response_model=list[ClientSessionOut])
def list_connected_clients(
    _auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> list[ClientSessionOut]:
    return db_ops_service.list_client_sessions(db)
