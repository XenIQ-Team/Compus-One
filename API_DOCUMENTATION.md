# API_DOCUMENTATION.md — CAMPUS ONE REST API Contract Specification

> **Status:** `All Core, Document Engine, Local CPU AI, LAN Sync, Messaging, Security Hardening & Recovery APIs Implemented & Tested` (`/api/v1/system/*`, `/auth/*`, `/profile`, `/roles`, `/permissions`, `/users/*`, `/students/*`, `/teachers/*`, `/admins/*`, `/academics/*`, `/templates`, `/services`, `/requests/*`, `/documents/*`, `/notifications/*`, `/announcements/*`, `/messages/*`, `/sync/status`, `/ai/*`, `/reports/*`, `/search`, `/settings/*`, `/audit-logs/*`). Sliding-window per-IP rate limiting (`429 RATE_LIMITED`), HTTP security headers, `POST /api/v1/system/backups/{id}/verify`, and guarded `POST /api/v1/system/backups/{id}/restore` enforced.  
> **Transport:** FastAPI over HTTP/HTTPS on University LAN (`/api/v1/...`), paired with UDP LAN server discovery responder (`port 41234` default), consumed identically by Desktop (`httpx`) and Android (`Retrofit` + `kotlinx.serialization`).

---

## 1. Conventions, Headers & Envelopes

### Base Path & Standard Headers

- Prefix: `/api/v1`
- Public health probe: `GET /api/v1/system/health`
- UDP LAN Discovery (unauthenticated beacon): UDP broadcast/direct JSON probe `"CAMPUS_ONE_DISCOVER"` on configurable `CAMPUSONE_LAN_DISCOVERY_PORT` (`41234` default) returning `{product, version, api_port, institution_name, lan_urls}`.
- Headers: `Authorization: Bearer <jwt>`, `X-Client-Platform` (`desktop-windows | android`), `X-Client-Version`, `X-Device-Id`, `X-Request-Id`, `Idempotency-Key` (optional client UUID for duplicate-safe request submission retries).

### Standard Paginated Envelope & Error Envelope

```json
{
  "items": [],
  "page": 1,
  "page_size": 25,
  "total": 0,
  "total_pages": 0
}
```

```json
{
  "error": {
    "code": "FORBIDDEN_SCOPE",
    "message": "Teachers may only review requests for their assigned courses.",
    "details": {},
    "request_id": "01936b8c-..."
  }
}
```

---

## 2. Endpoint Inventory by Module (`M01`–`M20`)

### 2.1 Authentication & Sessions (`M01`)

- `POST /api/v1/auth/login` — Argon2id credential verification, JWT + rotating refresh token issuance, `client_sessions` registration.
- `POST /api/v1/auth/refresh` — Rotate refresh token family; revokes entire family on reuse detection.
- `POST /api/v1/auth/logout` — Revoke token family & mark session offline.
- `POST /api/v1/auth/heartbeat` — Update connected LAN client `last_seen_at`.
- `POST /api/v1/auth/change-password` — Update own password and invalidate prior refresh tokens.
- `GET /api/v1/auth/me` — Return authenticated user, role, and resolved permission codes.

### 2.2 User Management & Self-Service Profile (`M02`)

- `GET /api/v1/users` — (`Admin`, `Super Admin`) Search/filter users.
- `POST /api/v1/users` — (`Admin`: Student/Teacher; `Super Admin`: any role) Create account.
- `POST /api/v1/users/import-csv` — (`Admin`, `Super Admin`) Batch import with row-level validation report.
- `PATCH /api/v1/users/{user_id}` — Update user metadata/status (`Admin` barred from modifying `Admin`/`Super Admin`).
- `POST /api/v1/users/{user_id}/revoke-sessions` — (`Super Admin` / scoped `Admin`) Force-revoke active sessions.
- `GET/PATCH /api/v1/profile` — (`All Roles`) View and update own editable contact/theme preferences.

### 2.3 Role & Permission Management (`M03`)

- `GET /api/v1/roles` — (`Admin`, `Super Admin`) List roles and assigned permission codes.
- `GET /api/v1/permissions` — (`Super Admin`) List canonical permission catalog.
- `PUT /api/v1/roles/{role_id}/permissions` — (`Super Admin`) Update role permission bindings (audited).

### 2.4 Student, Teacher & Academic Records (`M04`, `M05`, `M06`)

- `GET/POST/PATCH /api/v1/students` & `GET /api/v1/students/{student_id}/records` — (`Student`: own only; `Teacher`: assigned courses; `Admin`/`Super Admin`: full).
- `GET/POST/PATCH /api/v1/teachers` & `GET /api/v1/teachers/{teacher_id}/assignments` — (`Teacher`: own; `Admin`/`Super Admin`: full).
- `GET/POST/PATCH /api/v1/academics/faculties` · `/departments` · `/programs` · `/terms` — (`Super Admin` write; authenticated read).
- `GET/POST/PATCH /api/v1/academics/courses` — (`Admin`/`Super Admin` write; scoped read).
- `GET/POST/DELETE /api/v1/academics/enrollments` & `/teacher-assignments` — (`Admin`/`Super Admin` write; scoped read).

### 2.5 Administrative Services, Requests & Workflows (`M07`, `M08`, `M11`)

- `GET/POST/PATCH /api/v1/services` — Administrative services catalog (`Admin`/`Super Admin` write; active read for all).
- `GET/POST /api/v1/templates` & `PATCH /api/v1/templates/{template_id}` — Dynamic form schemas & PDF templates (`Admin`/`Super Admin` write; versioned on update).
- `GET/POST /api/v1/requests` — Scoped request listing & new request submission (supports `Idempotency-Key` header deduplication backed by `idempotency_records`; triggers persistent `request_submitted` notifications to active Admins and assigned Teacher).
- `GET /api/v1/requests/{request_id}` — Request detail, `request_status_history`, and linked documents (strict ownership/scope check).
- `POST /api/v1/requests/{request_id}/attachments` — Multipart upload (PDF/PNG/JPEG, magic-byte validated + PyMuPDF encryption/page/JS scan, governed by `documents.max_upload_mb`).
- `POST /api/v1/requests/{request_id}/transition` — Server-enforced workflow state transitions (`in_review`, `action_required`, `approved`, `rejected`, `issued`, `completed`, `cancelled`), optional `expected_updated_at` optimistic concurrency check (`409 CONFLICT` on stale client state), and persistent notifications on status updates/endorsements.
- `POST /api/v1/requests/{request_id}/resubmit` — (`Student` owner when `action_required`) Resubmit updated payload/attachments.
- `POST /api/v1/requests/{request_id}/cancel` — Policy-controlled pre-issued request cancellation (`requests.student_cancellation_allowed` for students; admin override always permitted; supports `expected_updated_at` -> `409 CONFLICT`).

### 2.6 Document Generation, Inspection & Verification (`M09`, `M10`)

- `POST /api/v1/requests/{request_id}/generate-pdf` — (`Admin`/`Super Admin`) Generate official ReportLab PDF with template clauses, academic enrollments, signature block, metadata & QR code + PyMuPDF validation (auto-advances `approved -> issued`).
- `GET /api/v1/documents` — RBAC-scoped list of vault documents (`request_id`, `kind` filters).
- `GET /api/v1/documents/storage-policy` — Active vault limits (`documents.max_upload_mb`, `documents.retention_days`, `requests.student_cancellation_allowed`) and disk footprint.
- `POST /api/v1/documents/verify-vault-integrity` — (`Admin`/`Super Admin`) Full vault audit checking file presence, live SHA-256 hashes, and PyMuPDF PDF safety.
- `GET /api/v1/documents/verify/{verification_code}` — Unauthenticated LAN offline authenticity check validating disk SHA-256 and revocation status without exposing private student PII.
- `GET /api/v1/documents/{document_id}/inspect` — RBAC-guarded inspection returning live SHA-256 match, retention window, page count, and PyMuPDF metadata.
- `GET /api/v1/documents/{document_id}/preview-pages/{page_num}` — RBAC-guarded PyMuPDF PNG page bitmap (`dpi`, `X-Document-Total-Pages` header) for native Desktop preview.
- `GET /api/v1/documents/{document_id}/download` — RBAC-guarded streaming download.

### 2.7 Notifications, Announcements, Synchronization & Messaging (`M12`)

- `GET/POST /api/v1/announcements` & `POST /api/v1/announcements/{id}/read` — Scoped institutional/course announcements (publishes persistent notifications to matching target audiences).
- `GET /api/v1/messages/contacts` — (`All Roles`) Lists active users the caller is RBAC-authorized to message (`Admin`/`Super Admin` <-> all; `Student` <-> admins + assigned course teachers; `Teacher` <-> admins + enrolled course students).
- `GET/POST /api/v1/messages/threads`, `GET /api/v1/messages/threads/{thread_id}`, `POST /api/v1/messages/threads/{thread_id}/reply`, `POST /api/v1/messages/threads/{thread_id}/read` — Scoped threaded messaging persisted in SQLite `messages`, creating `message_received` persistent notifications and audit logs (`message.sent`, `message.replied`).
- `GET /api/v1/notifications` & `POST /api/v1/notifications/{id}/read` & `POST /api/v1/notifications/read-all` — Persistent user notification inbox & read tracking across request submission, status changes, action required, approval, rejection, official document availability, messages, and announcements.
- `GET /api/v1/sync/status` — (`All Roles`, `Cache-Control: no-store`) Lightweight server cursor & badge summary (`server_time`, `unread_notifications`, `unread_messages`, `pending_requests_count`, `latest_notification_at`, `latest_message_at`, `latest_announcement_at`, `latest_request_updated_at`) for cross-client LAN consistency.

### 2.8 Local CPU AI, Search, Reporting & Audit (`M13`, `M14`, `M15`, `M16`)

- `GET /api/v1/ai/status` & `GET /api/v1/ai/models/runs` — (`Admin`/`Super Admin`) AI enablement, active models, CPU/RAM telemetry (`psutil`), and known limitations.
- `POST /api/v1/ai/models/retrain` & `POST /api/v1/ai/models/runs/{run_id}/activate` — (`Super Admin`) CPU `scikit-learn` training (`request_categorizer`, `document_classifier`), honest CV metrics, SHA-256 verified artifact activation & audit logging.
- `POST /api/v1/ai/triage/{request_id}` — (`Teacher`/`Admin`/`Super Admin`) Advisory category, priority hint, and duplicate similarity detection (never mutates request status).
- `POST /api/v1/ai/requests/{request_id}/completeness` — (`Student` owner, `Teacher` scoped, `Admin`/`Super Admin`) Template schema, endorsement linkage & PDF attachment check.
- `POST /api/v1/ai/documents/{document_id}/analyze` — (`Student` owner, `Teacher` scoped, `Admin`/`Super Admin`) PyMuPDF text/metadata extraction, `needs_ocr` detection & advisory document classification.
- `GET /api/v1/ai/search?q=...&limit=...` — RBAC-scoped TF-IDF cosine ranking across `policy_documents`, `administrative_services`, visible announcements, and authorized requests.
- `GET /api/v1/ai/policies` & `POST/PATCH/DELETE /api/v1/ai/policies` — Policy corpus read (all roles) & management (`Admin`/`Super Admin`).
- `GET /api/v1/search?q=...&types=...` — Unified SQLite FTS5 search strictly filtered by caller RBAC scope.
- `GET /api/v1/reports/overview` · `/requests` · `/documents` · `/export` — (`Admin`, `Super Admin`; `Teacher` course summary) Operational metrics & CSV/PDF exports.
- `GET /api/v1/audit-logs` & `GET /api/v1/audit-logs/export` — (`Admin`: scoped read; `Super Admin`: full read + CSV/JSON export).

### 2.9 Server, Database, Configuration & Backup/Recovery (`M17`, `M18`, `M19`, `M20`)

- `GET /api/v1/system/health` — Public lightweight health probe.
- `GET /api/v1/system/clients` & `GET /api/v1/system/metrics` — (`Super Admin`) Live connected Desktop/Android clients & host telemetry.
- `GET /api/v1/system/database/status` · `POST .../checkpoint` · `POST .../integrity-check` — (`Super Admin`) SQLite WAL & integrity operations.
- `GET/PATCH/PUT /api/v1/settings` — (`Admin`: existing `operational` keys only; `Super Admin`: all keys including `institutional`, `system.*`, `auth.*`, `security.*`).
- `POST /api/v1/system/backups` · `GET /api/v1/system/backups` · `POST /api/v1/system/backups/{id}/verify` · `POST /api/v1/system/backups/{id}/restore` — (`Super Admin`) Atomic single-file SQLite online backup, SHA-256 + `PRAGMA integrity_check` verification, and guarded restore (auto-creates a pre-restore safety snapshot before overwriting via `sqlite3.Connection.backup()` and records `backup.restored`).
