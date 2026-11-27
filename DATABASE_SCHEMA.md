# DATABASE_SCHEMA.md — CAMPUS ONE SQLite Logical Schema Specification

> **Status:** `Migrations 0001_initial_schema through 0005_security_hardening Implemented & Tested` — Includes `users` lockout & `token_version` columns, `revoked_access_tokens` JTI denylist, `admin_profiles`, granular `permissions` / `role_permissions`, `policy_documents`, `ai_model_runs`, `ai_predictions`, `idempotency_records` (with `request_hash` payload integrity), `system_settings` auth & AI governance policies, and Alembic schema upgrade/downgrade verification.  
> **Engine:** SQLite `3.45.1` (`THREADSAFE=1`, `ENABLE_FTS5`), managed via SQLAlchemy 2.0 (`backend/app/db/models/`) + Alembic (`backend/alembic/versions/`).

---

## 1. Mandatory SQLite WAL Configuration & Conventions

Every backend SQLite connection MUST execute these PRAGMAs on connect:

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;
PRAGMA temp_store = MEMORY;
```

- **Primary Keys:** `TEXT` UUIDv7/UUIDv4 strings for non-enumerable identifiers across APIs and files.
- **Timestamps:** UTC ISO-8601 strings stored consistently in UTC.
- **Immutability:** `request_status_history` and `audit_logs` are append-only ledgers (no `UPDATE` or `DELETE` via application services).
- **Atomic Backups:** Performed online using `sqlite3.Connection.backup()` paired with a verified snapshot of `data/vault/` and recorded in `backup_records`.

---

## 2. Entity-Relationship Overview

```mermaid
erDiagram
    ROLES ||--o{ ROLE_PERMISSIONS : grants
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : assigned_via
    ROLES ||--o{ USERS : categorizes
    FACULTIES ||--o{ DEPARTMENTS : contains
    DEPARTMENTS ||--o{ ACADEMIC_PROGRAMS : offers
    DEPARTMENTS ||--o{ COURSES : hosts
    ACADEMIC_TERMS ||--o{ COURSES : schedules
    USERS ||--o| STUDENT_PROFILES : extends
    ACADEMIC_PROGRAMS ||--o{ STUDENT_PROFILES : enrolls
    USERS ||--o| TEACHER_PROFILES : extends
    DEPARTMENTS ||--o{ TEACHER_PROFILES : staffs
    USERS ||--o{ ENROLLMENTS : takes
    COURSES ||--o{ ENROLLMENTS : includes
    USERS ||--o{ TEACHER_ASSIGNMENTS : teaches
    COURSES ||--o{ TEACHER_ASSIGNMENTS : assigned_to
    USERS ||--o{ REFRESH_TOKENS : owns
    USERS ||--o{ CLIENT_SESSIONS : connects
    ADMINISTRATIVE_SERVICES ||--o{ DOCUMENT_TEMPLATES : uses
    ADMINISTRATIVE_SERVICES ||--o{ ADMINISTRATIVE_REQUESTS : fulfills
    USERS ||--o{ ADMINISTRATIVE_REQUESTS : submits
    ADMINISTRATIVE_REQUESTS ||--o{ REQUEST_STATUS_HISTORY : logs
    ADMINISTRATIVE_REQUESTS ||--o{ DOCUMENTS : attaches_or_issues
    USERS ||--o{ ANNOUNCEMENTS : publishes
    USERS ||--o{ MESSAGES : sends
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ AUDIT_LOGS : triggers
    USERS ||--o{ BACKUP_RECORDS : initiates
```

---

## 3. Core Tables Specification (Mapped to `M01`–`M20`)

### 3.1 Configuration, Identity, RBAC & Connected Sessions (`M01`, `M02`, `M03`, `M17`, `M19`)

| Table | Key Columns | Module | Purpose |
| --- | --- | --- | --- |
| `system_settings` | `key` (PK), `scope` (`operational \| institutional`), `value_json`, `description`, `updated_by_id` (FK), `updated_at` | `M19` | Persisted operational & institutional configuration. |
| `roles` | `id` (PK), `slug` (UNIQUE: `student \| teacher \| admin \| super_admin`), `display_name`, `is_system` | `M03` | Canonical system roles. |
| `permissions` | `id` (PK), `code` (UNIQUE, e.g., `requests.approve`), `module_id`, `description` | `M03` | Fine-grained permission registry. |
| `role_permissions` | `role_id` (FK), `permission_id` (FK) (`PRIMARY KEY(role_id, permission_id)`) | `M03` | Server-side RBAC mapping table. |
| `users` | `id` (PK), `institutional_id` (UNIQUE), `email` (UNIQUE), `full_name`, `role_id` (FK -> `roles.id`), `status` (`active \| suspended \| locked \| pending_reset`), `password_hash` (Argon2id), `must_change_password`, `token_version`, `phone`, `preferred_theme`, `created_at`, `updated_at` | `M01`, `M02` | Canonical identity table for all 4 roles (`token_version` enables immediate JWT revocation). |
| `refresh_tokens` | `id` (PK), `user_id` (FK), `family_id`, `token_hash` (SHA-256 UNIQUE), `expires_at`, `revoked_at`, `replaced_by_id`, `created_at` | `M01` | Rotating refresh token family ledger with reuse revocation. |
| `revoked_access_tokens` | `jti` (PK), `user_id` (FK), `expires_at`, `revoked_at` | `M01` | Explicit JWT JTI denylist populated on logout until token expiration. |
| `client_sessions` | `id` (PK), `user_id` (FK), `device_id`, `platform` (`desktop-windows \| android`), `app_version`, `ip_address`, `last_seen_at`, `is_online` | `M01`, `M17` | Active LAN client telemetry for Server Control Center. |
| `idempotency_records` | `id` (PK), `idempotency_key`, `user_id` (FK), `method`, `path`, `request_hash`, `status_code`, `response_json`, `created_at` (`UNIQUE(idempotency_key, user_id, method, path)`) | `M08`, `M17` | Persistent deduplication + payload-hash verification for retried or offline-queued writes. |

### 3.2 Student, Teacher & Academic Records (`M04`, `M05`, `M06`)

| Table | Key Columns | Module | Purpose |
| --- | --- | --- | --- |
| `faculties` | `id` (PK), `code` (UNIQUE), `name`, `created_at` | `M06` | Top-level university faculties. |
| `departments` | `id` (PK), `faculty_id` (FK), `code` (UNIQUE), `name` | `M06` | Academic departments under faculties. |
| `academic_programs` | `id` (PK), `department_id` (FK), `code` (UNIQUE), `name`, `degree_level` | `M06` | Degree programs offered by departments. |
| `academic_terms` | `id` (PK), `code` (UNIQUE), `name`, `start_date`, `end_date`, `is_active` | `M06` | Academic semesters/years. |
| `student_profiles` | `user_id` (PK/FK -> `users.id`), `student_number` (UNIQUE), `program_id` (FK), `admission_year`, `academic_standing`, `advisor_id` (FK nullable) | `M04` | Student-specific academic record & standing. |
| `teacher_profiles` | `user_id` (PK/FK -> `users.id`), `employee_number` (UNIQUE), `department_id` (FK), `academic_rank`, `office_location` | `M05` | Teacher-specific institutional profile. |
| `courses` | `id` (PK), `department_id` (FK), `term_id` (FK), `code`, `title`, `credits`, `schedule_json` | `M06` | Course catalog offerings per term. |
| `enrollments` | `id` (PK), `student_id` (FK -> `users.id`), `course_id` (FK), `status`, `enrolled_at` (`UNIQUE(student_id, course_id)`) | `M04`, `M06` | Student course enrollment & schedule source. |
| `teacher_assignments` | `id` (PK), `teacher_id` (FK -> `users.id`), `course_id` (FK), `assignment_role` (`lead \| assistant`) (`UNIQUE(teacher_id, course_id)`) | `M05`, `M06` | Authoritative teacher course scope. |

### 3.3 Administrative Services, Requests & Documents (`M07`, `M08`, `M09`, `M10`, `M11`)

| Table | Key Columns | Module | Purpose |
| --- | --- | --- | --- |
| `document_templates` | `id` (PK), `slug` (UNIQUE), `title`, `form_schema_json`, `pdf_layout_config_json`, `version`, `is_active`, `updated_at` | `M07`, `M09` | Reusable form schemas & ReportLab PDF layouts. |
| `administrative_services` | `id` (PK), `code` (UNIQUE), `title`, `category`, `description`, `template_id` (FK), `requires_teacher_endorsement`, `sla_hours`, `is_active` | `M07` | Student-selectable institutional paperwork services. |
| `administrative_requests` | `id` (PK), `reference_code` (UNIQUE), `service_id` (FK), `student_id` (FK), `course_id` (FK nullable), `assigned_teacher_id` (FK nullable), `assigned_admin_id` (FK nullable), `status`, `priority`, `payload_json`, `submitted_at`, `updated_at` | `M08`, `M11` | Core digitized paperwork requests. |
| `request_status_history` | `id` (PK), `request_id` (FK), `from_status`, `to_status`, `actor_id` (FK), `rationale`, `created_at` | `M11` | Immutable transition timeline. |
| `documents` | `id` (PK), `request_id` (FK nullable), `owner_id` (FK), `kind` (`attachment \| official_pdf`), `original_filename`, `mime_type`, `size_bytes`, `sha256_hex`, `storage_key` (UUID), `verification_code` (UNIQUE nullable), `issued_by_id` (FK nullable), `created_at` | `M08`, `M09`, `M10` | Vault-stored uploads and QR-verified official PDFs. |

### 3.4 Notifications, Local AI, Audit & Backups (`M12`, `M13`, `M16`, `M20`)

| Table | Key Columns | Module | Purpose |
| --- | --- | --- | --- |
| `announcements` & `announcement_reads` | `id` (PK), `author_id` (FK), `scope_type` (`campus \| faculty \| department \| course \| role`), `scope_target_id`, `title`, `body`, `is_pinned`, `published_at` | `M12` | Targeted notices + per-user read tracking. |
| `messages` & `notifications` | `messages`: `id`, `thread_id`, `request_id`, `sender_id`, `recipient_id`, `body`, `created_at`, `read_at`; `notifications`: `id`, `user_id`, `kind`, `title`, `body`, `entity_type`, `entity_id`, `is_read`, `created_at` | `M12` | Scoped institutional messaging & alert inbox. |
| `policy_documents` | `id` (PK), `title`, `category`, `content_text`, `updated_at` | `M13` | Local policy/FAQ corpus for offline TF-IDF retrieval. |
| `ai_model_runs` & `ai_predictions` | `ai_model_runs`: `id`, `model_name`, `version`, `algorithm`, `sample_count`, `metrics_json`, `artifact_path`, `is_active`, `trained_by_id`, `created_at`; `ai_predictions`: `id`, `request_id`, `model_run_id`, `predicted_category`, `confidence`, `similar_request_ids_json`, `created_at` | `M13` | Local CPU `scikit-learn` runs, metrics & advisory triage logs. |
| `audit_logs` | `id` (PK), `actor_id` (FK nullable), `action`, `resource_type`, `resource_id`, `ip_address`, `metadata_json`, `created_at` | `M16` | Immutable security, admin & server lifecycle ledger. |
| `backup_records` | `id` (PK), `filename`, `storage_path`, `size_bytes`, `sha256_hex`, `includes_vault`, `status`, `created_by_id` (FK), `created_at`, `verified_at` | `M20` | Backup history, integrity verification & restore audit. |

---

## 4. SQLite FTS5 Search Virtual Tables (`M14`)

Because SQLite `3.45.1` in this environment is verified compiled with `ENABLE_FTS5`, offline search uses synchronized FTS5 virtual tables (always filtered post-match by server-side RBAC scope):
- `fts_users` (`user_id UNINDEXED`, `institutional_id`, `full_name`, `email`)
- `fts_requests` (`request_id UNINDEXED`, `reference_code`, `service_title`, `payload_text`)
- `fts_documents` (`document_id UNINDEXED`, `original_filename`, `verification_code`)
- `fts_announcements` (`announcement_id UNINDEXED`, `title`, `body`)
