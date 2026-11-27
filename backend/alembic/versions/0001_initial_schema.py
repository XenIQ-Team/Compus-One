"""Initial CAMPUS ONE SQLite schema (tables, indexes, FTS5, and canonical roles/settings).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-27
"""

from __future__ import annotations

from datetime import UTC, datetime
import uuid

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: tuple[str, ...] | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("slug", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.String(length=64), nullable=False),
        sa.Column("is_system", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("slug", name=op.f("uq_roles_slug")),
    )
    op.create_index(op.f("ix_roles_slug"), "roles", ["slug"], unique=True)

    op.create_table(
        "permissions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("module_id", sa.String(length=16), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permissions")),
        sa.UniqueConstraint("code", name=op.f("uq_permissions_code")),
    )
    op.create_index(op.f("ix_permissions_code"), "permissions", ["code"], unique=True)
    op.create_index(op.f("ix_permissions_module_id"), "permissions", ["module_id"], unique=False)

    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.String(length=36), nullable=False),
        sa.Column("permission_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["permission_id"], ["permissions.id"], name=op.f("fk_role_permissions_permission_id_permissions"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name=op.f("fk_role_permissions_role_id_roles"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("role_id", "permission_id", name=op.f("pk_role_permissions")),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("institutional_id", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("role_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("must_change_password", sa.Boolean(), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("preferred_theme", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name=op.f("fk_users_role_id_roles"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
        sa.UniqueConstraint("institutional_id", name=op.f("uq_users_institutional_id")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)
    op.create_index(op.f("ix_users_institutional_id"), "users", ["institutional_id"], unique=True)
    op.create_index("ix_users_role_status", "users", ["role_id", "status"], unique=False)
    op.create_index(op.f("ix_users_status"), "users", ["status"], unique=False)

    op.create_table(
        "system_settings",
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("value_json", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("updated_by_id", sa.String(length=36), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], name=op.f("fk_system_settings_updated_by_id_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_system_settings")),
    )
    op.create_index(op.f("ix_system_settings_scope"), "system_settings", ["scope"], unique=False)

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("actor_id", sa.String(length=36), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], name=op.f("fk_audit_logs_actor_id_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index("ix_audit_logs_actor_action", "audit_logs", ["actor_id", "action"], unique=False)
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"], unique=False)
    op.create_index("ix_audit_logs_resource", "audit_logs", ["resource_type", "resource_id"], unique=False)

    op.create_table(
        "backup_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_hex", sa.String(length=64), nullable=False),
        sa.Column("includes_vault", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_by_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], name=op.f("fk_backup_records_created_by_id_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_backup_records")),
    )
    op.create_index(op.f("ix_backup_records_created_at"), "backup_records", ["created_at"], unique=False)
    op.create_index(op.f("ix_backup_records_status"), "backup_records", ["status"], unique=False)

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("family_id", sa.String(length=36), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_refresh_tokens_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refresh_tokens")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_refresh_tokens_token_hash")),
    )
    op.create_index(op.f("ix_refresh_tokens_family_id"), "refresh_tokens", ["family_id"], unique=False)
    op.create_index("ix_refresh_tokens_user_family", "refresh_tokens", ["user_id", "family_id"], unique=False)

    op.create_table(
        "client_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=64), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("app_version", sa.String(length=32), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_online", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_client_sessions_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_sessions")),
    )
    op.create_index(op.f("ix_client_sessions_device_id"), "client_sessions", ["device_id"], unique=False)
    op.create_index("ix_client_sessions_online_seen", "client_sessions", ["is_online", "last_seen_at"], unique=False)
    op.create_index(op.f("ix_client_sessions_user_id"), "client_sessions", ["user_id"], unique=False)

    op.create_table(
        "faculties",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_faculties")),
        sa.UniqueConstraint("code", name=op.f("uq_faculties_code")),
    )
    op.create_index(op.f("ix_faculties_code"), "faculties", ["code"], unique=True)

    op.create_table(
        "departments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("faculty_id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["faculty_id"], ["faculties.id"], name=op.f("fk_departments_faculty_id_faculties"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_departments")),
        sa.UniqueConstraint("code", name=op.f("uq_departments_code")),
    )
    op.create_index(op.f("ix_departments_code"), "departments", ["code"], unique=True)
    op.create_index(op.f("ix_departments_faculty_id"), "departments", ["faculty_id"], unique=False)

    op.create_table(
        "academic_programs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("department_id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("degree_level", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], name=op.f("fk_academic_programs_department_id_departments"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_academic_programs")),
        sa.UniqueConstraint("code", name=op.f("uq_academic_programs_code")),
    )
    op.create_index(op.f("ix_academic_programs_code"), "academic_programs", ["code"], unique=True)
    op.create_index(op.f("ix_academic_programs_department_id"), "academic_programs", ["department_id"], unique=False)

    op.create_table(
        "academic_terms",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_academic_terms")),
        sa.UniqueConstraint("code", name=op.f("uq_academic_terms_code")),
    )
    op.create_index(op.f("ix_academic_terms_code"), "academic_terms", ["code"], unique=True)
    op.create_index(op.f("ix_academic_terms_is_active"), "academic_terms", ["is_active"], unique=False)

    op.create_table(
        "student_profiles",
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("student_number", sa.String(length=64), nullable=False),
        sa.Column("program_id", sa.String(length=36), nullable=False),
        sa.Column("admission_year", sa.Integer(), nullable=False),
        sa.Column("academic_standing", sa.String(length=32), nullable=False),
        sa.Column("advisor_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["advisor_id"], ["users.id"], name=op.f("fk_student_profiles_advisor_id_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["program_id"], ["academic_programs.id"], name=op.f("fk_student_profiles_program_id_academic_programs"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_student_profiles_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_student_profiles")),
        sa.UniqueConstraint("student_number", name=op.f("uq_student_profiles_student_number")),
    )
    op.create_index(op.f("ix_student_profiles_program_id"), "student_profiles", ["program_id"], unique=False)
    op.create_index(op.f("ix_student_profiles_student_number"), "student_profiles", ["student_number"], unique=True)

    op.create_table(
        "teacher_profiles",
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("employee_number", sa.String(length=64), nullable=False),
        sa.Column("department_id", sa.String(length=36), nullable=False),
        sa.Column("academic_rank", sa.String(length=64), nullable=False),
        sa.Column("office_location", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], name=op.f("fk_teacher_profiles_department_id_departments"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_teacher_profiles_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_teacher_profiles")),
        sa.UniqueConstraint("employee_number", name=op.f("uq_teacher_profiles_employee_number")),
    )
    op.create_index(op.f("ix_teacher_profiles_department_id"), "teacher_profiles", ["department_id"], unique=False)
    op.create_index(op.f("ix_teacher_profiles_employee_number"), "teacher_profiles", ["employee_number"], unique=True)

    op.create_table(
        "admin_profiles",
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("staff_number", sa.String(length=64), nullable=False),
        sa.Column("office_unit", sa.String(length=128), nullable=False),
        sa.Column("department_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], name=op.f("fk_admin_profiles_department_id_departments"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_admin_profiles_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_admin_profiles")),
        sa.UniqueConstraint("staff_number", name=op.f("uq_admin_profiles_staff_number")),
    )
    op.create_index(op.f("ix_admin_profiles_staff_number"), "admin_profiles", ["staff_number"], unique=True)

    op.create_table(
        "courses",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("department_id", sa.String(length=36), nullable=False),
        sa.Column("term_id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("schedule_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], name=op.f("fk_courses_department_id_departments"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["term_id"], ["academic_terms.id"], name=op.f("fk_courses_term_id_academic_terms"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_courses")),
        sa.UniqueConstraint("code", "term_id", name="uq_courses_code_term"),
    )
    op.create_index(op.f("ix_courses_code"), "courses", ["code"], unique=False)
    op.create_index(op.f("ix_courses_department_id"), "courses", ["department_id"], unique=False)
    op.create_index(op.f("ix_courses_term_id"), "courses", ["term_id"], unique=False)

    op.create_table(
        "enrollments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("course_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("enrolled_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], name=op.f("fk_enrollments_course_id_courses"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], name=op.f("fk_enrollments_student_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_enrollments")),
        sa.UniqueConstraint("student_id", "course_id", name="uq_enrollments_student_course"),
    )
    op.create_index(op.f("ix_enrollments_course_id"), "enrollments", ["course_id"], unique=False)
    op.create_index(op.f("ix_enrollments_student_id"), "enrollments", ["student_id"], unique=False)

    op.create_table(
        "teacher_assignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("teacher_id", sa.String(length=36), nullable=False),
        sa.Column("course_id", sa.String(length=36), nullable=False),
        sa.Column("assignment_role", sa.String(length=32), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], name=op.f("fk_teacher_assignments_course_id_courses"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["teacher_id"], ["users.id"], name=op.f("fk_teacher_assignments_teacher_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_teacher_assignments")),
        sa.UniqueConstraint("teacher_id", "course_id", name="uq_teacher_assignments_teacher_course"),
    )
    op.create_index(op.f("ix_teacher_assignments_course_id"), "teacher_assignments", ["course_id"], unique=False)
    op.create_index(op.f("ix_teacher_assignments_teacher_id"), "teacher_assignments", ["teacher_id"], unique=False)

    op.create_table(
        "document_templates",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("form_schema_json", sa.Text(), nullable=False),
        sa.Column("pdf_layout_config_json", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_templates")),
        sa.UniqueConstraint("slug", name=op.f("uq_document_templates_slug")),
    )
    op.create_index(op.f("ix_document_templates_is_active"), "document_templates", ["is_active"], unique=False)
    op.create_index(op.f("ix_document_templates_slug"), "document_templates", ["slug"], unique=True)

    op.create_table(
        "administrative_services",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("template_id", sa.String(length=36), nullable=False),
        sa.Column("requires_teacher_endorsement", sa.Boolean(), nullable=False),
        sa.Column("sla_hours", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["template_id"], ["document_templates.id"], name=op.f("fk_administrative_services_template_id_document_templates"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_administrative_services")),
        sa.UniqueConstraint("code", name=op.f("uq_administrative_services_code")),
    )
    op.create_index(op.f("ix_administrative_services_category"), "administrative_services", ["category"], unique=False)
    op.create_index(op.f("ix_administrative_services_code"), "administrative_services", ["code"], unique=True)
    op.create_index(op.f("ix_administrative_services_is_active"), "administrative_services", ["is_active"], unique=False)

    op.create_table(
        "administrative_requests",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("reference_code", sa.String(length=48), nullable=False),
        sa.Column("service_id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("course_id", sa.String(length=36), nullable=True),
        sa.Column("assigned_teacher_id", sa.String(length=36), nullable=True),
        sa.Column("assigned_admin_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["assigned_admin_id"], ["users.id"], name=op.f("fk_administrative_requests_assigned_admin_id_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_teacher_id"], ["users.id"], name=op.f("fk_administrative_requests_assigned_teacher_id_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], name=op.f("fk_administrative_requests_course_id_courses"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["service_id"], ["administrative_services.id"], name=op.f("fk_administrative_requests_service_id_administrative_services"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], name=op.f("fk_administrative_requests_student_id_users"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_administrative_requests")),
        sa.UniqueConstraint("reference_code", name=op.f("uq_administrative_requests_reference_code")),
    )
    op.create_index(op.f("ix_administrative_requests_assigned_admin_id"), "administrative_requests", ["assigned_admin_id"], unique=False)
    op.create_index(op.f("ix_administrative_requests_assigned_teacher_id"), "administrative_requests", ["assigned_teacher_id"], unique=False)
    op.create_index(op.f("ix_administrative_requests_reference_code"), "administrative_requests", ["reference_code"], unique=True)
    op.create_index(op.f("ix_administrative_requests_service_id"), "administrative_requests", ["service_id"], unique=False)
    op.create_index(op.f("ix_administrative_requests_status"), "administrative_requests", ["status"], unique=False)
    op.create_index(op.f("ix_administrative_requests_student_id"), "administrative_requests", ["student_id"], unique=False)
    op.create_index("ix_requests_status_submitted", "administrative_requests", ["status", "submitted_at"], unique=False)
    op.create_index("ix_requests_student_status", "administrative_requests", ["student_id", "status"], unique=False)

    op.create_table(
        "request_status_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("actor_id", sa.String(length=36), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], name=op.f("fk_request_status_history_actor_id_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["request_id"], ["administrative_requests.id"], name=op.f("fk_request_status_history_request_id_administrative_requests"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_request_status_history")),
    )
    op.create_index("ix_request_history_req_time", "request_status_history", ["request_id", "created_at"], unique=False)

    op.create_table(
        "documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=True),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_hex", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=64), nullable=False),
        sa.Column("verification_code", sa.String(length=64), nullable=True),
        sa.Column("issued_by_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["issued_by_id"], ["users.id"], name=op.f("fk_documents_issued_by_id_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], name=op.f("fk_documents_owner_id_users"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["request_id"], ["administrative_requests.id"], name=op.f("fk_documents_request_id_administrative_requests"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_documents")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_documents_storage_key")),
        sa.UniqueConstraint("verification_code", name=op.f("uq_documents_verification_code")),
    )
    op.create_index(op.f("ix_documents_created_at"), "documents", ["created_at"], unique=False)
    op.create_index(op.f("ix_documents_kind"), "documents", ["kind"], unique=False)
    op.create_index(op.f("ix_documents_owner_id"), "documents", ["owner_id"], unique=False)
    op.create_index(op.f("ix_documents_request_id"), "documents", ["request_id"], unique=False)
    op.create_index(op.f("ix_documents_verification_code"), "documents", ["verification_code"], unique=True)

    op.create_table(
        "announcements",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("author_id", sa.String(length=36), nullable=True),
        sa.Column("scope_type", sa.String(length=32), nullable=False),
        sa.Column("scope_target_id", sa.String(length=64), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("is_pinned", sa.Boolean(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], name=op.f("fk_announcements_author_id_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_announcements")),
    )
    op.create_index(op.f("ix_announcements_published_at"), "announcements", ["published_at"], unique=False)
    op.create_index("ix_announcements_scope", "announcements", ["scope_type", "scope_target_id"], unique=False)

    op.create_table(
        "announcement_reads",
        sa.Column("announcement_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["announcement_id"], ["announcements.id"], name=op.f("fk_announcement_reads_announcement_id_announcements"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_announcement_reads_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("announcement_id", "user_id", name=op.f("pk_announcement_reads")),
    )

    op.create_table(
        "messages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("thread_id", sa.String(length=36), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=True),
        sa.Column("sender_id", sa.String(length=36), nullable=False),
        sa.Column("recipient_id", sa.String(length=36), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["recipient_id"], ["users.id"], name=op.f("fk_messages_recipient_id_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["request_id"], ["administrative_requests.id"], name=op.f("fk_messages_request_id_administrative_requests"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"], name=op.f("fk_messages_sender_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages")),
    )
    op.create_index(op.f("ix_messages_recipient_id"), "messages", ["recipient_id"], unique=False)
    op.create_index(op.f("ix_messages_request_id"), "messages", ["request_id"], unique=False)
    op.create_index(op.f("ix_messages_thread_id"), "messages", ["thread_id"], unique=False)
    op.create_index("ix_messages_thread_created", "messages", ["thread_id", "created_at"], unique=False)

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("kind", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=True),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_notifications_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
    )
    op.create_index("ix_notifications_user_read_time", "notifications", ["user_id", "is_read", "created_at"], unique=False)

    # SQLite FTS5 virtual tables for M14 Search
    op.execute("CREATE VIRTUAL TABLE IF NOT EXISTS fts_users USING fts5(user_id UNINDEXED, institutional_id, full_name, email);")
    op.execute("CREATE VIRTUAL TABLE IF NOT EXISTS fts_requests USING fts5(request_id UNINDEXED, reference_code, service_title, payload_text);")
    op.execute("CREATE VIRTUAL TABLE IF NOT EXISTS fts_documents USING fts5(document_id UNINDEXED, original_filename, verification_code);")
    op.execute("CREATE VIRTUAL TABLE IF NOT EXISTS fts_announcements USING fts5(announcement_id UNINDEXED, title, body);")

    # Seed ONLY canonical system roles, baseline permissions, and non-sensitive settings (ZERO fake users)
    roles_table = sa.table(
        "roles",
        sa.column("id", sa.String),
        sa.column("slug", sa.String),
        sa.column("display_name", sa.String),
        sa.column("is_system", sa.Boolean),
    )
    role_ids = {
        "student": str(uuid.uuid4()),
        "teacher": str(uuid.uuid4()),
        "admin": str(uuid.uuid4()),
        "super_admin": str(uuid.uuid4()),
    }
    op.bulk_insert(
        roles_table,
        [
            {"id": role_ids["student"], "slug": "student", "display_name": "Student", "is_system": True},
            {"id": role_ids["teacher"], "slug": "teacher", "display_name": "Teacher", "is_system": True},
            {"id": role_ids["admin"], "slug": "admin", "display_name": "Administrator", "is_system": True},
            {"id": role_ids["super_admin"], "slug": "super_admin", "display_name": "Super Administrator", "is_system": True},
        ],
    )

    permissions_table = sa.table(
        "permissions",
        sa.column("id", sa.String),
        sa.column("code", sa.String),
        sa.column("module_id", sa.String),
        sa.column("description", sa.Text),
    )
    perm_specs = [
        ("requests.submit", "M08", "Submit own administrative document requests"),
        ("requests.endorse_scoped", "M11", "Endorse or return student requests for assigned courses"),
        ("requests.process", "M11", "Review, approve, reject, and issue administrative requests"),
        ("documents.generate", "M09", "Generate official QR-verified institutional PDFs"),
        ("users.manage_operational", "M02", "Manage student and teacher accounts"),
        ("users.manage_admins", "M02", "Manage administrator and super administrator accounts"),
        ("roles.manage", "M03", "Configure roles and permissions"),
        ("system.server_control", "M17", "Manage backend server, health, and backups"),
        ("audit.export", "M16", "Review and export full system audit logs"),
    ]
    perm_ids: dict[str, str] = {}
    perm_rows = []
    for code, module_id, desc in perm_specs:
        pid = str(uuid.uuid4())
        perm_ids[code] = pid
        perm_rows.append({"id": pid, "code": code, "module_id": module_id, "description": desc})
    op.bulk_insert(permissions_table, perm_rows)

    rp_table = sa.table(
        "role_permissions",
        sa.column("role_id", sa.String),
        sa.column("permission_id", sa.String),
    )
    role_map = {
        "student": ["requests.submit"],
        "teacher": ["requests.endorse_scoped"],
        "admin": ["requests.process", "documents.generate", "users.manage_operational"],
        "super_admin": [c for c, _, _ in perm_specs if c != "requests.submit"],
    }
    rp_rows = [
        {"role_id": role_ids[r_slug], "permission_id": perm_ids[p_code]}
        for r_slug, p_codes in role_map.items()
        for p_code in p_codes
    ]
    op.bulk_insert(rp_table, rp_rows)

    now = datetime.now(UTC)
    settings_table = sa.table(
        "system_settings",
        sa.column("key", sa.String),
        sa.column("scope", sa.String),
        sa.column("value_json", sa.Text),
        sa.column("description", sa.Text),
        sa.column("updated_by_id", sa.String),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        settings_table,
        [
            {
                "key": "institution.name",
                "scope": "institutional",
                "value_json": '"CAMPUS ONE University"',
                "description": "Display name used on institutional headers and official PDFs",
                "updated_by_id": None,
                "updated_at": now,
            },
            {
                "key": "system.setup_completed",
                "scope": "institutional",
                "value_json": "false",
                "description": "Tracks whether initial Super Administrator onboarding is completed",
                "updated_by_id": None,
                "updated_at": now,
            },
        ],
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS fts_announcements;")
    op.execute("DROP TABLE IF EXISTS fts_documents;")
    op.execute("DROP TABLE IF EXISTS fts_requests;")
    op.execute("DROP TABLE IF EXISTS fts_users;")
    op.drop_table("notifications")
    op.drop_table("messages")
    op.drop_table("announcement_reads")
    op.drop_table("announcements")
    op.drop_table("documents")
    op.drop_table("request_status_history")
    op.drop_table("administrative_requests")
    op.drop_table("administrative_services")
    op.drop_table("document_templates")
    op.drop_table("teacher_assignments")
    op.drop_table("enrollments")
    op.drop_table("courses")
    op.drop_table("admin_profiles")
    op.drop_table("teacher_profiles")
    op.drop_table("student_profiles")
    op.drop_table("academic_terms")
    op.drop_table("academic_programs")
    op.drop_table("departments")
    op.drop_table("faculties")
    op.drop_table("client_sessions")
    op.drop_table("refresh_tokens")
    op.drop_table("backup_records")
    op.drop_table("audit_logs")
    op.drop_table("system_settings")
    op.drop_table("users")
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_table("roles")
