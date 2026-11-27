"""SQLite WAL checkpoint, integrity verification, online backups, and LAN sessions (M17/M18/M20)."""

from __future__ import annotations

import contextlib
import hashlib
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import NotFoundError, ValidationAppError
from app.db.models.identity import ClientSession, User
from app.db.models.system import BackupRecord
from app.schemas.audit import (
    BackupRecordOut,
    BackupRestoreResponse,
    CheckpointResponse,
    ClientSessionOut,
    IntegrityCheckResponse,
)
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext
from app.security.file_permissions import assert_path_within, harden_private_path


def run_integrity_check(engine: Engine, db: Session, *, auth: AuthContext) -> IntegrityCheckResponse:
    """Execute SQLite integrity_check and foreign_key_check PRAGMAs."""
    with engine.connect() as conn:
        integrity = str(conn.execute(text("PRAGMA integrity_check;")).scalar_one())
        fk_rows = conn.execute(text("PRAGMA foreign_key_check;")).fetchall()
    ok = integrity.lower() == "ok" and len(fk_rows) == 0
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="database.integrity_checked",
        resource_type="database",
        resource_id="campus_one.db",
        ip_address=auth.ip_address,
        metadata={"ok": ok, "fk_violations": len(fk_rows)},
    )
    db.commit()
    return IntegrityCheckResponse(
        ok=ok,
        integrity_check=integrity,
        foreign_key_violations=len(fk_rows),
    )


def run_wal_checkpoint(engine: Engine, db: Session, *, auth: AuthContext) -> CheckpointResponse:
    """Checkpoint WAL frames safely back into the main SQLite database file."""
    with engine.connect() as conn:
        row = conn.execute(text("PRAGMA wal_checkpoint(TRUNCATE);")).one()
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="database.wal_checkpoint",
        resource_type="database",
        resource_id="campus_one.db",
        ip_address=auth.ip_address,
        metadata={"busy": row[0], "log_frames": row[1], "checkpointed_frames": row[2]},
    )
    db.commit()
    return CheckpointResponse(
        busy=int(row[0]),
        log_frames=int(row[1]),
        checkpointed_frames=int(row[2]),
    )


def create_online_backup(
    settings: Settings,
    db: Session,
    *,
    auth: AuthContext,
) -> BackupRecordOut:
    """Perform an atomic online SQLite backup via sqlite3.Connection.backup() with integrity verification."""
    settings.ensure_directories()
    backup_dir = settings.resolved_data_dir / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    filename = f"campus_one_backup_{ts}_{uuid.uuid4().hex[:8]}.db"
    target_path = assert_path_within(backup_dir, backup_dir / filename)

    src_path = settings.resolved_db_path
    with contextlib.closing(sqlite3.connect(str(src_path))) as src_conn, contextlib.closing(
        sqlite3.connect(str(target_path))
    ) as dst_conn:
        src_conn.backup(dst_conn)
        dst_conn.execute("PRAGMA journal_mode = DELETE;")
        integrity_row = dst_conn.execute("PRAGMA integrity_check;").fetchone()
        if not integrity_row or str(integrity_row[0]).lower() != "ok":
            raise ValidationAppError("Online backup failed SQLite integrity check.")

    harden_private_path(target_path, apply_windows_acl=(settings.env == "production"))

    sha = hashlib.sha256()
    with target_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            sha.update(chunk)
    digest = sha.hexdigest()
    size_bytes = target_path.stat().st_size

    rec = BackupRecord(
        filename=filename,
        storage_path=str(target_path),
        size_bytes=size_bytes,
        sha256_hex=digest,
        includes_vault=False,
        status="created",
        created_by_id=auth.user.id,
        verified_at=datetime.now(UTC),
    )
    db.add(rec)
    db.flush()
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="backup.created",
        resource_type="backup_record",
        resource_id=rec.id,
        ip_address=auth.ip_address,
        metadata={"filename": filename, "size_bytes": size_bytes, "sha256": digest},
    )
    db.commit()
    return BackupRecordOut(
        id=rec.id,
        filename=rec.filename,
        size_bytes=rec.size_bytes,
        sha256_hex=rec.sha256_hex,
        includes_vault=rec.includes_vault,
        status=rec.status,
        created_by_id=rec.created_by_id,
        created_at=rec.created_at,
        verified_at=rec.verified_at,
    )


def verify_backup(
    settings: Settings,
    db: Session,
    *,
    backup_id: str,
    auth: AuthContext,
) -> BackupRecordOut:
    """Verify backup presence inside backups dir, SHA-256 digest match, and SQLite PRAGMA integrity_check."""
    rec = db.get(BackupRecord, backup_id)
    if rec is None:
        raise NotFoundError("Backup record not found.")

    backup_dir = settings.resolved_data_dir / "backups"
    path = assert_path_within(backup_dir, Path(rec.storage_path))
    now = datetime.now(UTC)

    error_reason: str | None = None
    if not path.exists():
        error_reason = "Backup file is missing on disk."
    else:
        sha = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                sha.update(chunk)
        actual_sha = sha.hexdigest()
        if actual_sha != rec.sha256_hex:
            error_reason = "Backup SHA-256 checksum mismatch."
        else:
            try:
                with contextlib.closing(sqlite3.connect(str(path))) as conn:
                    res = conn.execute("PRAGMA integrity_check;").fetchone()
                    if not res or str(res[0]).lower() != "ok":
                        error_reason = f"SQLite integrity_check returned '{res[0] if res else 'unknown'}'."
            except sqlite3.Error as exc:
                error_reason = f"SQLite verification failed: {exc}"

    rec.status = "verified" if error_reason is None else "corrupted"
    rec.verified_at = now
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="backup.verified",
        resource_type="backup_record",
        resource_id=rec.id,
        ip_address=auth.ip_address,
        metadata={"ok": error_reason is None, "reason": error_reason},
    )
    db.commit()
    if error_reason is not None:
        raise ValidationAppError(error_reason)

    return BackupRecordOut(
        id=rec.id,
        filename=rec.filename,
        size_bytes=rec.size_bytes,
        sha256_hex=rec.sha256_hex,
        includes_vault=rec.includes_vault,
        status=rec.status,
        created_by_id=rec.created_by_id,
        created_at=rec.created_at,
        verified_at=rec.verified_at,
    )


def restore_backup(
    engine: Engine,
    settings: Settings,
    db: Session,
    *,
    backup_id: str,
    auth: AuthContext,
) -> BackupRestoreResponse:
    """Verify backup integrity, snapshot current DB first, and restore SQLite atomically."""
    rec = db.get(BackupRecord, backup_id)
    if rec is None:
        raise NotFoundError("Backup record not found.")

    backup_dir = settings.resolved_data_dir / "backups"
    backup_path = assert_path_within(backup_dir, Path(rec.storage_path))
    if not backup_path.exists():
        raise ValidationAppError("Backup file is missing on disk.")

    sha = hashlib.sha256()
    with backup_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            sha.update(chunk)
    if sha.hexdigest() != rec.sha256_hex:
        raise ValidationAppError("Backup SHA-256 checksum mismatch; restore aborted.")

    try:
        with contextlib.closing(sqlite3.connect(str(backup_path))) as chk_conn:
            chk_row = chk_conn.execute("PRAGMA integrity_check;").fetchone()
            if not chk_row or str(chk_row[0]).lower() != "ok":
                raise ValidationAppError("Backup failed SQLite integrity_check; restore aborted.")
    except sqlite3.Error as exc:
        raise ValidationAppError(f"Backup SQLite verification failed: {exc}") from exc

    # Capture target backup metadata before taking snapshot / closing session
    orig_id = rec.id
    orig_filename = rec.filename
    orig_storage_path = str(backup_path)
    orig_size = rec.size_bytes
    orig_sha = rec.sha256_hex
    orig_created_by = rec.created_by_id
    orig_created_at = rec.created_at

    # Take a mandatory pre-restore safety snapshot of current live state
    pre_snap = create_online_backup(settings, db, auth=auth)
    pre_id = pre_snap.id
    pre_filename = pre_snap.filename
    pre_storage_path = str(assert_path_within(backup_dir, backup_dir / pre_filename))
    pre_size = pre_snap.size_bytes
    pre_sha = pre_snap.sha256_hex
    pre_created_by = pre_snap.created_by_id
    pre_created_at = pre_snap.created_at

    # Release ORM / pooled SQLite connections before overwriting live database on Windows
    db.close()
    engine.dispose()

    live_path = settings.resolved_db_path
    with contextlib.closing(sqlite3.connect(str(backup_path))) as src_conn, contextlib.closing(
        sqlite3.connect(str(live_path))
    ) as dst_conn:
        src_conn.backup(dst_conn)
        dst_conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        integrity_row = dst_conn.execute("PRAGMA integrity_check;").fetchone()
        if not integrity_row or str(integrity_row[0]).lower() != "ok":
            raise ValidationAppError("Restored database failed SQLite integrity_check.")

    harden_private_path(live_path, apply_windows_acl=(settings.env == "production"))

    now = datetime.now(UTC)
    if db.get(BackupRecord, orig_id) is None:
        creator_id = orig_created_by if (orig_created_by and db.get(User, orig_created_by) is not None) else None
        db.add(
            BackupRecord(
                id=orig_id,
                filename=orig_filename,
                storage_path=orig_storage_path,
                size_bytes=orig_size,
                sha256_hex=orig_sha,
                includes_vault=False,
                status="restored",
                created_by_id=creator_id,
                created_at=orig_created_at,
                verified_at=now,
            )
        )
    else:
        existing_orig = db.get(BackupRecord, orig_id)
        if existing_orig is not None:
            existing_orig.status = "restored"
            existing_orig.verified_at = now

    if db.get(BackupRecord, pre_id) is None:
        pre_creator = pre_created_by if (pre_created_by and db.get(User, pre_created_by) is not None) else None
        db.add(
            BackupRecord(
                id=pre_id,
                filename=pre_filename,
                storage_path=pre_storage_path,
                size_bytes=pre_size,
                sha256_hex=pre_sha,
                includes_vault=False,
                status="created",
                created_by_id=pre_creator,
                created_at=pre_created_at,
                verified_at=pre_created_at,
            )
        )

    actor_id = auth.user.id if db.get(User, auth.user.id) is not None else None
    record_audit_event(
        db,
        actor_id=actor_id,
        action="backup.restored",
        resource_type="backup_record",
        resource_id=orig_id,
        ip_address=auth.ip_address,
        metadata={
            "restored_filename": orig_filename,
            "pre_restore_backup_id": pre_id,
            "pre_restore_filename": pre_filename,
        },
    )
    db.commit()
    return BackupRestoreResponse(
        restored_backup_id=orig_id,
        restored_filename=orig_filename,
        pre_restore_backup_id=pre_id,
        pre_restore_filename=pre_filename,
        message=f"Database restored from {orig_filename}. Pre-restore safety snapshot saved as {pre_filename}.",
    )


def list_backups(db: Session) -> list[BackupRecordOut]:
    rows = db.scalars(select(BackupRecord).order_by(BackupRecord.created_at.desc())).all()
    return [
        BackupRecordOut(
            id=r.id,
            filename=r.filename,
            size_bytes=r.size_bytes,
            sha256_hex=r.sha256_hex,
            includes_vault=r.includes_vault,
            status=r.status,
            created_by_id=r.created_by_id,
            created_at=r.created_at,
            verified_at=r.verified_at,
        )
        for r in rows
    ]


def list_client_sessions(db: Session) -> list[ClientSessionOut]:
    rows = db.scalars(select(ClientSession).order_by(ClientSession.last_seen_at.desc())).all()
    return [
        ClientSessionOut(
            id=r.id,
            user_id=r.user_id,
            device_id=r.device_id,
            platform=r.platform,
            app_version=r.app_version,
            ip_address=r.ip_address,
            last_seen_at=r.last_seen_at,
            is_online=r.is_online,
        )
        for r in rows
    ]
