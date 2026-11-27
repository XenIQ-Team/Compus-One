"""Add user lockout tracking columns, granular RBAC permissions, and auth policy settings.

Revision ID: 0002_auth_lockout_and_permissions
Revises: 0001_initial_schema
Create Date: 2026-11-27
"""

from __future__ import annotations

from datetime import UTC, datetime
import uuid

from alembic import op
import sqlalchemy as sa

revision: str = "0002_auth_lockout_and_permissions"
down_revision: str | None = "0001_initial_schema"
branch_labels: tuple[str, ...] | None = None
depends_on: str | None = None

NEW_PERMISSIONS = [
    ("users.read", "M02", "List and inspect users within allowed role scope"),
    ("academics.read", "M06", "Read institutional academic hierarchy and course catalog"),
    ("academics.manage_hierarchy", "M06", "Create and update faculties, departments, programs, and terms"),
    ("academics.manage_courses", "M06", "Create and update courses, enrollments, and teacher assignments"),
    ("students.read_own", "M04", "Read own student academic record and enrollments"),
    ("students.read_scoped", "M04", "Read student records for assigned courses"),
    ("students.manage", "M04", "Create and update student records and enrollments"),
    ("teachers.read_own", "M05", "Read own teacher profile and course assignments"),
    ("teachers.manage", "M05", "Create and update teacher records and assignments"),
    ("settings.operational", "M19", "Read and update operational system settings"),
    ("settings.institutional", "M19", "Read and update institutional system settings"),
    ("audit.read_scoped", "M16", "Read operational audit log entries"),
    ("audit.read_all", "M16", "Read all audit logs across the platform"),
    ("database.manage", "M18", "Run SQLite integrity checks and WAL checkpoints"),
    ("backups.manage", "M20", "Create and inspect SQLite database backups"),
]

ROLE_GRANTS = {
    "student": ["students.read_own", "academics.read"],
    "teacher": ["teachers.read_own", "students.read_scoped", "academics.read"],
    "admin": [
        "users.read",
        "academics.read",
        "academics.manage_courses",
        "students.read_scoped",
        "students.manage",
        "teachers.manage",
        "settings.operational",
        "audit.read_scoped",
    ],
    "super_admin": [
        "users.read",
        "academics.read",
        "academics.manage_hierarchy",
        "academics.manage_courses",
        "students.read_scoped",
        "students.manage",
        "teachers.manage",
        "settings.operational",
        "settings.institutional",
        "audit.read_scoped",
        "audit.read_all",
        "database.manage",
        "backups.manage",
    ],
}


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("failed_login_attempts", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.add_column(sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))

    conn = op.get_bind()

    role_rows = conn.execute(sa.text("SELECT id, slug FROM roles")).fetchall()
    role_ids = {slug: rid for rid, slug in role_rows}

    existing_perms = dict(conn.execute(sa.text("SELECT code, id FROM permissions")).fetchall())
    for code, module_id, desc in NEW_PERMISSIONS:
        if code not in existing_perms:
            pid = str(uuid.uuid4())
            conn.execute(
                sa.text(
                    "INSERT INTO permissions (id, code, module_id, description) "
                    "VALUES (:id, :code, :module_id, :description)"
                ),
                {"id": pid, "code": code, "module_id": module_id, "description": desc},
            )
            existing_perms[code] = pid

    for role_slug, perm_codes in ROLE_GRANTS.items():
        rid = role_ids.get(role_slug)
        if not rid:
            continue
        for pcode in perm_codes:
            pid = existing_perms.get(pcode)
            if not pid:
                continue
            exists = conn.execute(
                sa.text(
                    "SELECT 1 FROM role_permissions WHERE role_id = :rid AND permission_id = :pid"
                ),
                {"rid": rid, "pid": pid},
            ).first()
            if not exists:
                conn.execute(
                    sa.text("INSERT INTO role_permissions (role_id, permission_id) VALUES (:rid, :pid)"),
                    {"rid": rid, "pid": pid},
                )

    now = datetime.now(UTC)
    default_settings = [
        (
            "auth.self_registration_enabled",
            "institutional",
            "false",
            "Whether students can self-register via /api/v1/auth/register",
        ),
        (
            "auth.self_registration_requires_approval",
            "institutional",
            "true",
            "Whether self-registered student accounts start in pending_activation status",
        ),
        (
            "institution.contact_email",
            "operational",
            '"registrar@campusone.local"',
            "Official institutional administrative contact email",
        ),
    ]
    for key, scope, val_json, desc in default_settings:
        exists = conn.execute(
            sa.text("SELECT 1 FROM system_settings WHERE key = :key"),
            {"key": key},
        ).first()
        if not exists:
            conn.execute(
                sa.text(
                    "INSERT INTO system_settings (key, scope, value_json, description, updated_by_id, updated_at) "
                    "VALUES (:key, :scope, :val, :desc, NULL, :ts)"
                ),
                {"key": key, "scope": scope, "val": val_json, "desc": desc, "ts": now},
            )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(
        sa.text(
            "DELETE FROM system_settings WHERE key IN "
            "('auth.self_registration_enabled', 'auth.self_registration_requires_approval', 'institution.contact_email')"
        )
    )
    codes = [c for c, _, _ in NEW_PERMISSIONS]
    for code in codes:
        row = conn.execute(
            sa.text("SELECT id FROM permissions WHERE code = :code"), {"code": code}
        ).first()
        if row:
            conn.execute(
                sa.text("DELETE FROM role_permissions WHERE permission_id = :pid"), {"pid": row[0]}
            )
            conn.execute(sa.text("DELETE FROM permissions WHERE id = :pid"), {"pid": row[0]})

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("last_login_at")
        batch_op.drop_column("locked_until")
        batch_op.drop_column("failed_login_attempts")
