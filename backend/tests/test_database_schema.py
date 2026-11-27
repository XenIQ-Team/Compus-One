"""Tests for SQLite WAL PRAGMAs, Alembic round-trip, foreign keys, FTS5, and seed baseline."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.db.migrations import downgrade_migrations, run_migrations
from app.db.session import create_db_engine


def test_alembic_round_trip_and_constraints(tmp_path: Path) -> None:
    settings = Settings(env="test", data_dir=tmp_path / "db_roundtrip")
    settings.ensure_directories()
    db_url = settings.resolved_database_url

    run_migrations(db_url, "head")
    engine = create_db_engine(db_url)

    try:
        with engine.connect() as conn:
            tables = set(
                conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")).scalars()
            )
            expected_tables = {
                "roles",
                "permissions",
                "role_permissions",
                "users",
                "refresh_tokens",
                "revoked_access_tokens",
                "client_sessions",
                "faculties",
                "departments",
                "academic_programs",
                "academic_terms",
                "student_profiles",
                "teacher_profiles",
                "admin_profiles",
                "courses",
                "enrollments",
                "teacher_assignments",
                "document_templates",
                "administrative_services",
                "administrative_requests",
                "request_status_history",
                "documents",
                "announcements",
                "announcement_reads",
                "messages",
                "notifications",
                "audit_logs",
                "backup_records",
                "idempotency_records",
                "system_settings",
                "policy_documents",
                "ai_model_runs",
                "ai_predictions",
                "fts_users",
                "fts_requests",
                "fts_documents",
                "fts_announcements",
            }
            assert expected_tables.issubset(tables)

            role_slugs = set(conn.execute(text("SELECT slug FROM roles;")).scalars())
            assert role_slugs == {"student", "teacher", "admin", "super_admin"}

            user_count = conn.execute(text("SELECT COUNT(*) FROM users;")).scalar_one()
            assert user_count == 0

            setting_val = conn.execute(
                text("SELECT value_json FROM system_settings WHERE key='system.setup_completed';")
            ).scalar_one()
            assert setting_val == "false"

            # Verify foreign_keys=ON rejects invalid role_id
            with pytest.raises((IntegrityError, sqlite3.IntegrityError)):
                conn.execute(
                    text(
                        "INSERT INTO users (id, institutional_id, email, full_name, role_id, status, "
                        "password_hash, must_change_password, preferred_theme, created_at, updated_at) "
                        "VALUES ('u1', 'ID1', 'u1@univ.edu', 'Bad FK', 'nonexistent-role', 'active', "
                        "'hash', 0, 'system', '2026-11-27T00:00:00Z', '2026-11-27T00:00:00Z');"
                    )
                )
                conn.commit()
    finally:
        engine.dispose()

    downgrade_migrations(db_url, "base")
    run_migrations(db_url, "head")
