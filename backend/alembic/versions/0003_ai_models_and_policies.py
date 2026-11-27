"""Add policy_documents, ai_model_runs, ai_predictions tables and AI governance settings.

Revision ID: 0003_ai_models_and_policies
Revises: 0002_auth_lockout_and_permissions
Create Date: 2026-11-27
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "0003_ai_models_and_policies"
down_revision: str | None = "0002_auth_lockout_and_permissions"
branch_labels: tuple[str, ...] | None = None
depends_on: str | None = None

AI_PERMISSIONS = [
    ("ai.assist", "M13", "Use advisory local CPU AI triage, completeness, and document analysis"),
    ("ai.manage_policies", "M13", "Create, edit, and delete local policy documents for TF-IDF search"),
    ("ai.manage_models", "M13", "Train and activate local CPU scikit-learn models"),
]

AI_ROLE_GRANTS = {
    "teacher": ["ai.assist"],
    "admin": ["ai.assist", "ai.manage_policies"],
    "super_admin": ["ai.assist", "ai.manage_policies", "ai.manage_models"],
}

AI_SETTINGS = [
    ("ai.enabled", "institutional", "true", "Master toggle for local CPU AI assistance features"),
    ("ai.min_confidence_threshold", "operational", "0.55", "Threshold below which AI outputs are flagged low confidence"),
    ("ai.max_memory_mb", "institutional", "1024", "Soft RSS memory budget (MB) monitored by the local AI resource monitor"),
    (
        "ai.auto_decision_prohibited",
        "institutional",
        "true",
        "Enforces that AI outputs remain advisory only and cannot approve or reject requests",
    ),
]


def upgrade() -> None:
    op.create_table(
        "policy_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("content_text", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by_id"], ["users.id"], name=op.f("fk_policy_documents_created_by_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_policy_documents")),
    )
    op.create_index(op.f("ix_policy_documents_category"), "policy_documents", ["category"], unique=False)
    op.create_index(op.f("ix_policy_documents_is_active"), "policy_documents", ["is_active"], unique=False)

    op.create_table(
        "ai_model_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("algorithm", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("sample_count", sa.Integer(), nullable=False),
        sa.Column("class_count", sa.Integer(), nullable=False),
        sa.Column("metrics_json", sa.Text(), nullable=False),
        sa.Column("limitations_json", sa.Text(), nullable=False),
        sa.Column("artifact_path", sa.Text(), nullable=True),
        sa.Column("artifact_sha256", sa.String(length=64), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("trained_by_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["trained_by_id"], ["users.id"], name=op.f("fk_ai_model_runs_trained_by_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_model_runs")),
    )
    op.create_index(op.f("ix_ai_model_runs_created_at"), "ai_model_runs", ["created_at"], unique=False)
    op.create_index(op.f("ix_ai_model_runs_model_name"), "ai_model_runs", ["model_name"], unique=False)
    op.create_index("ix_ai_model_runs_name_active", "ai_model_runs", ["model_name", "is_active"], unique=False)
    op.create_index(op.f("ix_ai_model_runs_status"), "ai_model_runs", ["status"], unique=False)

    op.create_table(
        "ai_predictions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("task_type", sa.String(length=48), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=True),
        sa.Column("document_id", sa.String(length=36), nullable=True),
        sa.Column("model_run_id", sa.String(length=36), nullable=True),
        sa.Column("inference_mode", sa.String(length=32), nullable=False),
        sa.Column("predicted_label", sa.String(length=128), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("advisory_only", sa.Boolean(), nullable=False),
        sa.Column("details_json", sa.Text(), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=False),
        sa.Column("actor_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_ai_predictions_actor_id_users"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["documents.id"], name=op.f("fk_ai_predictions_document_id_documents"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["model_run_id"], ["ai_model_runs.id"], name=op.f("fk_ai_predictions_model_run_id_ai_model_runs"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["administrative_requests.id"],
            name=op.f("fk_ai_predictions_request_id_administrative_requests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_predictions")),
    )
    op.create_index(op.f("ix_ai_predictions_document_id"), "ai_predictions", ["document_id"], unique=False)
    op.create_index(op.f("ix_ai_predictions_request_id"), "ai_predictions", ["request_id"], unique=False)
    op.create_index("ix_ai_predictions_task_created", "ai_predictions", ["task_type", "created_at"], unique=False)

    conn = op.get_bind()
    role_rows = conn.execute(sa.text("SELECT id, slug FROM roles")).fetchall()
    role_ids = {slug: rid for rid, slug in role_rows}
    existing_perms = dict(conn.execute(sa.text("SELECT code, id FROM permissions")).fetchall())

    for code, module_id, desc in AI_PERMISSIONS:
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

    for role_slug, perm_codes in AI_ROLE_GRANTS.items():
        rid = role_ids.get(role_slug)
        if not rid:
            continue
        for pcode in perm_codes:
            pid = existing_perms.get(pcode)
            if not pid:
                continue
            exists = conn.execute(
                sa.text("SELECT 1 FROM role_permissions WHERE role_id = :rid AND permission_id = :pid"),
                {"rid": rid, "pid": pid},
            ).first()
            if not exists:
                conn.execute(
                    sa.text("INSERT INTO role_permissions (role_id, permission_id) VALUES (:rid, :pid)"),
                    {"rid": rid, "pid": pid},
                )

    now = datetime.now(UTC)
    for key, scope, val_json, desc in AI_SETTINGS:
        exists = conn.execute(sa.text("SELECT 1 FROM system_settings WHERE key = :key"), {"key": key}).first()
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
            "('ai.enabled', 'ai.min_confidence_threshold', 'ai.max_memory_mb', 'ai.auto_decision_prohibited')"
        )
    )
    for code, _, _ in AI_PERMISSIONS:
        row = conn.execute(sa.text("SELECT id FROM permissions WHERE code = :code"), {"code": code}).first()
        if row:
            conn.execute(sa.text("DELETE FROM role_permissions WHERE permission_id = :pid"), {"pid": row[0]})
            conn.execute(sa.text("DELETE FROM permissions WHERE id = :pid"), {"pid": row[0]})

    op.drop_index("ix_ai_predictions_task_created", table_name="ai_predictions")
    op.drop_index(op.f("ix_ai_predictions_request_id"), table_name="ai_predictions")
    op.drop_index(op.f("ix_ai_predictions_document_id"), table_name="ai_predictions")
    op.drop_table("ai_predictions")

    op.drop_index(op.f("ix_ai_model_runs_status"), table_name="ai_model_runs")
    op.drop_index("ix_ai_model_runs_name_active", table_name="ai_model_runs")
    op.drop_index(op.f("ix_ai_model_runs_model_name"), table_name="ai_model_runs")
    op.drop_index(op.f("ix_ai_model_runs_created_at"), table_name="ai_model_runs")
    op.drop_table("ai_model_runs")

    op.drop_index(op.f("ix_policy_documents_is_active"), table_name="policy_documents")
    op.drop_index(op.f("ix_policy_documents_category"), table_name="policy_documents")
    op.drop_table("policy_documents")
