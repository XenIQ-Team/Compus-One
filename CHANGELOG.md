# CHANGELOG.md — CAMPUS ONE Changelog

All notable changes to CAMPUS ONE are documented in this file following [Keep a Changelog](https://keepachangelog.com/) conventions.

---

## [Unreleased]

- Optional live on-device Android smoke testing on physical university phones/AVD when hardware becomes available.

---

## [1.0.0] — 2026-11-27

### Isolated Demo Mode & Reproducible Showcase Dataset (`CAMPUSONE_ENV=demo`)

- **Strict Demo Environment Isolation & CLI Tooling:**
  - Extended `Settings` (`backend/app/core/config.py`), `app.main`, `app.server` (`--env demo`, `--init-demo`, `--reset-demo`), `DesktopConfig`, and `packaging/campusone_server.spec` to isolate showcase operations into `data_demo/campus_one_demo.db` and `data_demo/`, never touching or auto-seeding production databases (`RuntimeError` guard on `production`/`development`).
  - Added [`scripts/init_demo.ps1`](scripts/init_demo.ps1), [`scripts/run_demo_backend.ps1`](scripts/run_demo_backend.ps1), [`scripts/reset_demo.ps1`](scripts/reset_demo.ps1), and [`deploy/demo.env.example`](deploy/demo.env.example) supporting HTTP LAN and `-EnableLanTls` offline HTTPS showcase startup.
  - Added explicit Demo Mode indicators (`"Demo Backend Online"` and `Demo (Isolated Showcase)` in Desktop `LoginView`/`ServerControlView`; `"Online · DEMO"` in Android `LoginScreen.kt`/`SettingsScreen.kt`).
- **Coherent Showcase Dataset (`backend/app/demo/dataset.py`, `seeder.py`):**
  - Idempotent, relationally valid `Northbridge Institute of Technology (DEMO)` seed: `3` faculties, `5` departments, `5` programs, `2` terms, `8` scheduled courses, `17` users across all `4` roles, `9` teacher assignments, `28` enrollments, `5` PDF templates, `6` services, `14` requests across all `8` statuses (`36` history entries), `9` vault PDFs (`4` official ReportLab QR PDFs `VER-DEMO-0001`..`0004` + `5` PyMuPDF-valid attachments), `6` announcements, `4` message threads (`7` messages), `17` notifications, `6` AI policy docs, `2` trained CPU `scikit-learn` models, `1` triage prediction, and `1` verified online SQLite backup.
- **Verification & Documentation:**
  - Added [`backend/tests/test_demo_environment.py`](backend/tests/test_demo_environment.py), [`desktop/tests/test_demo_integration.py`](desktop/tests/test_demo_integration.py), and [`android/app/src/test/java/com/campusone/android/DemoDatasetCompatibilityTest.kt`](android/app/src/test/java/com/campusone/android/DemoDatasetCompatibilityTest.kt); verified `ruff`, `mypy` (`0`/`89`), Backend `37/37`, Desktop `15/15`, Android `21/21` + `:app:lintRelease` (`0` errors), and live `init_demo.ps1`/`reset_demo.ps1`/detached LAN probe.
  - Published [`DEMO_MODE.md`](DEMO_MODE.md), [`DEMO_ACCOUNTS.md`](DEMO_ACCOUNTS.md), and [`DEMO_DATA_CATALOG.md`](DEMO_DATA_CATALOG.md).

### Blocker Closure & Real-World LAN Verification (`Prompt 14`, `CONDITIONALLY READY`)

- **Offline University LAN HTTPS & Institutional CA Subsystem:**
  - Created [`backend/app/security/lan_tls.py`](backend/app/security/lan_tls.py) generating offline RSA-2048 Institutional Root CA (`campus_root_ca.crt`/`.key`) and SAN-enabled server certificates (`server.crt`/`.key`) via bundled `cryptography`.
  - Added `--init-lan-tls`, `--ssl-certfile`, `--ssl-keyfile`, and `--ca-cert` CLI flags plus Uvicorn TLS binding (`backend/app/server.py`, `backend/app/core/config.py`), TLS-aware `https://` UDP discovery (`backend/app/core/lan_discovery.py`), HSTS header (`backend/app/main.py`), `packaging/campusone_server.spec` `cryptography` collection, `deploy/scripts/init_lan_tls.ps1`, `deploy/server.env.example`, and TLS-compatible health probes in `deploy/scripts/start_server.ps1`.
  - Added strict `ssl.create_default_context(cafile=...)` verification and optional `ca_cert_path` UI field in Desktop (`desktop/app/config.py`, `client.py`, `manager.py`, `main_window.py`, `settings_view.py`, `server_control_view.py`, `deploy/desktop_config.template.json`).
  - Hardened Android release `network_security_config.xml` to `cleartextTrafficPermitted="false"` trusting `system` + `user` CAs (eliminating `InsecureBaseConfiguration`) while scoping `cleartextTrafficPermitted="true"` strictly to `android/app/src/debug/res/xml/network_security_config.xml`; added `isHttps` to `ServerUrlValidator.kt`.
- **Android Lint Cleanup, Signing Audit & Physical ADB Tooling:**
  - Reordered `modifier: Modifier = Modifier` first on `CampusBadge`, `CampusErrorCard`, and `CampusEmptyState` (`Components.kt`) and updated call sites across `8` screens (eliminating all `3` `ModifierParameter` lint warnings; `:app:lintRelease` now reports `0` errors and `25` documented warnings).
  - Added [`scripts/verify_android_signing.ps1`](scripts/verify_android_signing.ps1) (v2/v3 verification, SHA-256 upgrade-compatibility checks, repo key scan) and [`scripts/verify_android_adb.ps1`](scripts/verify_android_adb.ps1) (real ADB probe + 11-gate device QA checklist; hardware status preserved as `NOT_VERIFIED_NO_DEVICE`).
- **Automated TLS & 14-Client LAN HTTPS Concurrency Verification:**
  - Added [`backend/tests/test_lan_tls_and_security.py`](backend/tests/test_lan_tls_and_security.py), [`desktop/tests/test_tls_client.py`](desktop/tests/test_tls_client.py), and [`scripts/run_lan_concurrency_test.py`](scripts/run_lan_concurrency_test.py) (`14` concurrent clients over `https://192.168.1.12`, `104` calls, `0` errors/locks/isolation violations/duplicates).
  - Documented LAN HTTPS readiness, AI readiness & OCR evaluation, measured concurrency output, and external hardware/IT gates (`RELEASE_BLOCKER_CLOSURE_REPORT.md`, later consolidated).

### Audited (`Prompt 13`), Packaged & Verified for University LAN Deployment (`CONDITIONALLY READY`)

- **Independent Master Audit Fixes (`AUDIT-01`–`AUDIT-06`):**
  - `AUDIT-01`: Enforced `user.must_change_password` server-side in `backend/app/security/dependencies.py` (`403 PASSWORD_CHANGE_REQUIRED` on institutional endpoints until password rotation), with `test_audit01_must_change_password_enforced_server_side`.
  - `AUDIT-02`: Broadened Android R8 ProGuard keep rule to `com.campusone.android.**$$serializer` in `android/app/proguard-rules.pro` protecting `OfflineOutboxStore` serialization.
  - `AUDIT-03`: Implemented `CampusDialog` in `Components.kt` and replaced all `3` raw Material3 `AlertDialog` usages in `TeacherCoursesScreen.kt`, `NotificationsScreen.kt`, and `ProfileScreen.kt`.
  - `AUDIT-04`: Added Sonner-aligned `enterEvent`/`leaveEvent` hover-pause and canonical `x.svg` close icon to Desktop `CampusToastHost` (`toast.py`), verified by `test_toast_pauses_auto_dismiss_on_hover`.
  - `AUDIT-05`: Updated `M14` search specification in `ARCHITECTURE.md` and extended `scripts/verify_packaged_release.ps1` with post-restore server restart persistence checks (`BACKEND_RESTART_PERSISTENCE_OK`).
  - `AUDIT-06`: Eliminated an atomic check-then-act race in Android `ServerConfigViewModel.init` (`@Volatile private var userEditedUrl` + atomic `_uiState.update`).
  - Recorded `CONDITIONALLY READY` release classification (`MASTER_AUDIT_REPORT.md`, later consolidated).

- **Frozen Runtimes, Versioning & CLI Operations (`backend/`, `desktop/`, `scripts/`):**
  - Bumped default release version consistently to `1.0.0` across Backend, Desktop, and Android (`versionCode = 1`, `versionName = "1.0.0"`).
  - Generated monochrome Vercel `ui-sdk` campus application icons (`desktop/assets/campusone.ico` multi-resolution + `campusone.png`) via `scripts/generate_app_icon.py`.
  - Updated `backend/app/core/config.py`, `backend/app/db/migrations.py`, and `backend/app/server.py` for PyInstaller frozen paths (`sys.frozen`, `sys._MEIPASS`), `--env-file`, `--version`, `--init-db`, `--check-health`, `--backup`, `--restore`, and graceful `uvicorn.Server` shutdown (`SIGINT`/`SIGTERM`/`SIGBREAK`).
  - Created `desktop/app/resources.py` and updated Desktop config, tokens/SVG icons, `main.py` (`--version` + icon), `ServerHostManager` (bundled `server/campusone-server.exe` resolution, automatic production `server.env` generation, `init_database`), and `ServerControlView` (`Runtime Mode` selector + `Initialize / Migrate DB`).
- **Deployment Templates, PyInstaller Distributions & Clean-Install Verification (`deploy/`, `packaging/`, `scripts/`):**
  - Added `deploy/server.env.example`, `deploy/desktop_config.template.json`, and 10 Windows PowerShell operations scripts (`init_server_env.ps1`, `init_database.ps1`, `start_server.ps1`, `stop_server.ps1`, `health_check.ps1`, `backup_database.ps1`, `restore_database.ps1`, `configure_firewall.ps1`, `install_windows_service.ps1`, `uninstall_windows_service.ps1`).
  - Added `packaging/campusone_server.spec`, `packaging/campusone_desktop.spec`, `scripts/build_windows_dist.ps1`, and `scripts/verify_packaged_release.ps1`; rebuilt `CAMPUS-ONE-Server-Windows-x64.zip` (`153,644,692` bytes) and `CAMPUS-ONE-Desktop-Windows-x64.zip` (`212,479,382` bytes) with zero WebEngine/PyQt binaries.
- **Android Signed R8 Release APK (`android/`, `scripts/build_android_release.ps1`):**
  - Configured R8 minification & resource shrinking (`proguard-rules.pro`) and external keystore signing injection (`build.gradle.kts`, `signing.properties.example`, `.gitignore`); verified `CAMPUS-ONE-Android-v1.0.0-release.apk` (`1,666,078` bytes) via `aapt2`, `apksigner verify`, and `dexdump` (`0` WebView classes).
- **Documentation & Verification:**
  - Authored [docs/INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md), [docs/LAN_DEPLOYMENT_GUIDE.md](docs/LAN_DEPLOYMENT_GUIDE.md), [docs/ADMINISTRATOR_GUIDE.md](docs/ADMINISTRATOR_GUIDE.md), [docs/USER_GUIDE.md](docs/USER_GUIDE.md), and [docs/TROUBLESHOOTING_GUIDE.md](docs/TROUBLESHOOTING_GUIDE.md); updated [ARCHITECTURE.md](ARCHITECTURE.md), [BUILD_AND_DEPLOYMENT.md](BUILD_AND_DEPLOYMENT.md), [README.md](README.md), and [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).
  - Verified `ruff`, `mypy` (`85` files), Backend `32/32`, Desktop `13/13`, Android `20/20` + `:app:lintRelease` (`0` errors), clean standalone Windows install E2E + post-restart persistence (`verify_packaged_release.ps1`), and `REPO_SECRET_KEY_HITS=0`.

---

## [0.10.0-prompt11] — 2026-11-27

### Audited, Hardened & Verified

- **Security & Backend Fixes (`backend/`):**
  - Added `/api/v1/messages/` and `/api/v1/system/` to `_NO_STORE_PREFIXES` (`Cache-Control: no-store`, `Pragma: no-cache`) in `backend/app/main.py`.
  - Applied `harden_private_path(...)` to live SQLite DB files immediately after guarded restore in `backend/app/services/db_ops_service.py`.
- **Desktop `ui-sdk` Parity & Theme Fixes (`desktop/`):**
  - Completed `build_qss()` rules for `QLabel[role="subtitle"]`, button `:pressed` / `:focus` / `[variant="solid"]:disabled` / `[variant="destructive"]:disabled`, `CampusCheckbox` `3px` radius + `:focus`, and `[tone="success|warning|info"]` toasts in `desktop/app/theme/stylesheet.py`.
  - Updated `CampusTextarea` minimum height from `76` to `80` (`shared/design-tokens.json` parity) and replaced hardcoded `#71717A` in `LoginView` with theme-driven `apply_theme_colors(c.muted_foreground)`.
- **Android Design Parity, Manifest & State Race Fixes (`android/`):**
  - Added monochrome launcher icon (`ic_launcher_campus.xml`), `data_extraction_rules.xml`, `backup_rules.xml`, and `AndroidManifest.xml` attributes resolving `MissingApplicationIcon` and `DataExtractionRules` lint warnings.
  - Standardized `CampusShapes` (`3.dp`, `6.dp`, `9.dp`) in `Theme.kt`, `CampusCard` (`9.dp`) and `CampusFilterChip` (`48.dp` min height) in `Components.kt`.
  - Fixed an async DataStore `init` race in `ServerConfigViewModel.kt` so loaded config never overwrites a newer `onUrlChanged()` edit, and replaced blocking `Thread.sleep` inside `TestDispatcher` in `AndroidSecurityHardeningTest.kt`.
- **QA Suites, Benchmarks & Documentation:**
  - Added `backend/tests/test_qa_performance_and_security_audit.py`, `desktop/tests/test_qa_ui_parity_and_forms.py`, and `android/app/src/test/java/com/campusone/android/DesignSystemAndManifestAuditTest.kt`.
  - Updated [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [README.md](README.md), and [CHANGELOG.md](CHANGELOG.md).
  - Verified `ruff check backend desktop` (`All checks passed!`), `mypy app` (`0` issues / `85` files), `31/31` Backend `pytest`, `12/12` Desktop `pytest-qt` (`DESKTOP_STARTUP_MS=8393.78`), `.\scripts\build_android.ps1` (`20/20` JUnit, `app-debug.apk` `12,138,387` bytes), `:app:lintDebug` (`0` errors, `40` warnings), and `FORBIDDEN_HITS=0`.

---

## [0.9.0-prompt10] — 2026-11-27

### Added & Completed

- **Backend Completion (`backend/`):**
  - Implemented `M12` Scoped Threaded Messaging (`backend/app/schemas/messages.py`, `backend/app/services/message_service.py`, `backend/app/api/v1/messages.py`) backed by SQLite `messages` with strict role-scoped contact rules (`GET /contacts`, `GET/POST /threads`, `GET /threads/{id}`, `POST /threads/{id}/reply`, `POST /threads/{id}/read`), `message_received` persistent notifications, and `message.sent`/`message.replied` audit logs.
  - Implemented `M20` Guarded SQLite Backup Restore (`db_ops_service.restore_backup` + `POST /api/v1/system/backups/{backup_id}/restore`) verifying SHA-256 + `PRAGMA integrity_check`, taking an automatic pre-restore safety snapshot, disposing pooled handles cleanly, restoring via `sqlite3.Connection.backup()`, and recording `backup.restored`.
  - Extended `/api/v1/sync/status` with `unread_messages` and `latest_message_at`, and updated `report_service.get_requests_report()` so `completed` requests remain counted in `approved_or_issued`.
- **Desktop Integration & UI Completeness (`desktop/`):**
  - Implemented `CampusConfirmDialog.ask(...)`, fixing policy-deletion confirmation crashes, and hardened `CampusToastHost` with parented `QTimer(item)` + `shiboken6.isValid` checks to prevent late timer dereferences after window teardown.
  - Wired `M12` Messaging Tab 4 and full notification/announcement detail dialogs in `NotificationsView`, `verify_backup` / `restore_backup` + error banner + empty/loading states in `ServerControlView`, `completed`/`cancelled` request breakdown badges in `DashboardView`, empty states and dialog submit/validation guards across `AcademicsView`, `RequestsView`, `AiAssistantView`, and `SettingsView`, plus route-level sidebar authorization guard and password-change sign-out hygiene in `CampusMainWindow`.
- **Android Integration & UI Completeness (`android/`):**
  - Wired `/api/v1/messages/*` DTOs and Retrofit calls, `NotificationsScreen` Tab 3 ("Messages") with scoped contact picker, conversation viewer, and replies, `DashboardScreen` "Alerts & Messages" quick actions, visible error handling on notification/announcement read failures, `SyncStateHolder` + `RequestsViewModel` auto-refresh on `latestRequestUpdatedAt`, and clean session invalidation on password change in `ProfileViewModel`.
- **End-to-End Integration Suites & Documentation:**
  - Added `backend/tests/test_full_integration_scenarios.py`, `desktop/tests/test_full_system_integration_e2e.py`, and `android/app/src/test/java/com/campusone/android/FullIntegrationWorkflowTest.kt` covering Scenarios A–F and bidirectional cross-client data consistency.
  - Updated [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [API_DOCUMENTATION.md](API_DOCUMENTATION.md), [README.md](README.md), and [CHANGELOG.md](CHANGELOG.md).

---

## [0.8.0-prompt9] — 2026-11-27

### Added & Hardened

- **Authentication & Session Invalidation (`backend/`):**
  - Added Alembic migration `0005_security_hardening` (`users.token_version`, `revoked_access_tokens` JTI denylist, `idempotency_records.request_hash`).
  - Added `verify_dummy_password`, reordered password check prior to inactive-account status check on login, enforced lockout checks in `/auth/refresh`, bumped `token_version` on password change, `revoke-sessions`, suspension, role changes, and refresh reuse, and persisted JWT `jti` on `/auth/logout`.
- **Rate Limiting, Proxy Trust & API Hardening (`backend/`):**
  - Created `backend/app/security/sanitization.py`, `backend/app/security/rate_limit.py` (`InMemorySlidingWindowRateLimiter`), and `backend/app/security/file_permissions.py` (`assert_path_within`, `harden_private_path`).
  - Restricted `X-Forwarded-For` to explicit `trust_proxy_headers` + `trusted_proxies`, disabled OpenAPI/Swagger in `production`, stripped `"input"`/`"ctx"` from 422 responses, added HTTP security & `Cache-Control: no-store` headers, added `SensitiveDataFilter` log redaction, enforced streaming attachment upload caps + `/Launch` PDF blocking, replaced PDF `format_map` with regex `_render_safe_clause`, neutralized CSV formulas, escaped SQL `LIKE` wildcards, guarded `GET /api/v1/system/database/status` for Super Admin, and added `POST /api/v1/system/backups/{id}/verify`.
- **RBAC & Record Isolation Tightening (`backend/`):**
  - Blocked Teacher access to `official_pdf` documents, scoped teacher views of student enrollments, enforced student enrollment/teacher binding on request creation, gated student attachment upload states, guarded Admin visibility in user CSV export/search/audit categories/settings, and locked `ai.auto_decision_prohibited=true`.
- **Desktop & Android Security (`desktop/`, `android/`):**
  - Desktop: added `validate_backend_url`, `SensitiveDataFilter`, `logout_with_tokens` snapshot fix, forced sign-out on `server_url_changed`, `get_database_status()` Bearer auth fix, and `ServerControlView` role-aware probing.
  - Android: encrypted `OfflineOutboxStore` via `AndroidKeystoreTokenCipher`, added `redactHeader` on `HttpLoggingInterceptor`, added `DocumentViewerHelper` path/MIME checks + logout cache wipe, cleared auth/outbox/cache on server URL switch, and tightened `ServerUrlValidator`.
- **Documentation & Verification:** Rewrote [SECURITY.md](SECURITY.md) with `SEC-01`–`SEC-15` Audit Registry; verified `ruff check backend desktop` (`All checks passed!`), `mypy app` (`0` errors / `82` files), `26/26` Backend `pytest`, `8/8` Desktop `pytest-qt`, and `.\scripts\build_android.ps1` (`17/17` Android JUnit + `app-debug.apk` `12,044,905` bytes).

---

## [0.7.0-prompt8] — 2026-11-27

### Added

- **Backend LAN Discovery, Synchronization & Concurrency (`backend/`):**
  - Added Alembic migration `0004_sync_idempotency` and SQLAlchemy model `IdempotencyRecord` (`idempotency_records` with `UniqueConstraint("idempotency_key", "user_id", "method", "path", name="uq_idempotency_scope")`), plus `lan_discovery_enabled` / `lan_discovery_port` (`41234` default) in `Settings`.
  - Implemented `LanDiscoveryResponder` (`backend/app/core/lan_discovery.py`) wired into FastAPI lifespan for unauthenticated UDP LAN discovery probes.
  - Added `GET /api/v1/sync/status` (`backend/app/api/v1/sync.py`) returning `Cache-Control: no-store` sync cursors and RBAC-scoped `pending_requests_count` / `unread_notifications` / `latest_request_updated_at`.
  - Upgraded `request_service.py` and `api/v1/requests.py` with `Idempotency-Key` deduplication on `create_request`, `expected_updated_at` optimistic concurrency (`409 CONFLICT`) on `transition_request` and `cancel_request`, and persistent 7-event notifications (including `request_submitted` alerts to Admins/assigned Teacher and `request_teacher_{to_status}` alerts to Admins).
- **Desktop LAN Discovery, Live Sync & Session Expiry (`desktop/`):**
  - Added `discover_lan_servers` (`desktop/app/server_host/discovery.py`) and `"Discover on LAN"` probe in `SettingsView`.
  - Upgraded `BackendApiClient` with bounded backoff retries (`0.25s`, `0.6s`) strictly for `GET`/`HEAD` or `Idempotency-Key` calls on network error/`502`/`503`/`504`, `idempotency_key` support on `create_request`, and `get_sync_status()`.
  - Added `lan_status_badge`, upgraded 20s heartbeat + sync polling, and wired thread-safe `_session_expired_signal` in `CampusMainWindow`; passed `expected_updated_at` in `RequestsView`.
- **Android LAN Discovery, Safe Retries, Outbox & Ephemeral Cache (`android/`):**
  - Added `LanDiscoveryClient`, `TransientRetryInterceptor` (`300ms`, `700ms` for `GET`/`HEAD` or `Idempotency-Key`), `OfflineOutboxStore` (DataStore user-scoped queued submissions with `Idempotency-Key`), `SyncStateHolder` (ephemeral non-authoritative read cache), and `MainSyncViewModel`.
  - Updated `ServerConfigScreen` ("Scan University LAN"), `SubmitRequestScreen` (stable `Idempotency-Key` + honest "Save to Offline Outbox (Not Yet Submitted)"), `RequestsScreen` (outbox flush & read-only cached fallback banner), `RequestDetailViewModel` (`expectedUpdatedAt`), `ProfileViewModel` (logout outbox/cache cleanup), and `MainShell` (`CampusOfflineBanner` & Alerts unread badge).
- **Verification:** `ruff check backend desktop` (`All checks passed!`), `mypy app` (`0` errors / `79` files), `22/22` Backend `pytest`, `6/6` Desktop `pytest-qt` (including `test_lan_integration_e2e.py`), and `.\scripts\build_android.ps1` (`13/13` JUnit + `app-debug.apk` `12,044,825` bytes).

---

## [0.6.0-prompt7] — 2026-11-27

### Added

- **Local CPU AI Database & Migration (`backend/`):**
  - Added Alembic migration `0003_ai_models_and_policies` and SQLAlchemy models (`PolicyDocument`, `AiModelRun`, `AiPrediction`), AI RBAC permissions (`ai.assist`, `ai.manage_policies`, `ai.manage_models`), and settings (`ai.enabled`, `ai.min_confidence_threshold`, `ai.max_memory_mb`, `ai.auto_decision_prohibited`).
- **Isolated Local CPU AI Engine (`backend/app/ai/`, `ai_service.py`, `api/v1/ai.py`):**
  - Implemented PyMuPDF text/metadata extraction (`extract_pdf_text`, `extract_document_metadata`, scanned-PDF `needs_ocr` detection, `redact_pii_for_logs`), `psutil` CPU/memory telemetry (`AiResourceMonitor`), CPU `scikit-learn` `TfidfVectorizer + LogisticRegression` training (`train_text_classifier`) with honest CV/insufficient-data handling and `.joblib` SHA-256 verification, TF-IDF cosine duplicate & policy search, rule-based completeness checks, and strict `advisory_only=True` enforcement (never auto-approves or mutates request status).
- **Desktop & Android Local AI Integration (`desktop/`, `android/`):**
  - Added Desktop `AiAssistantView` (Intelligent TF-IDF Search, Policy Corpus CRUD, Local Models & CPU Monitor tabs) plus advisory AI tabs/actions inside `RequestsView`.
  - Added read-only "Ask / Search Policies & Services (Local AI)" card to Android `ServicesScreen` / `ServicesViewModel` (`GET /api/v1/ai/search`).
- **Benchmarks & Documentation:** Created `docs/AI_ENGINE_REPORT.md`; verified `ruff` (`0` errors), `mypy` (`0` errors / 77 files), `20/20` backend `pytest`, `5/5` desktop `pytest-qt`, and `scripts/build_android.ps1` (`10/10` JUnit + `app-debug.apk`).

---

## [0.5.0-prompt6] — 2026-11-27

### Added

- **PyMuPDF Security Validation, PNG Rendering & Dynamic ReportLab PDF Engine (`backend/`):**
  - Added `backend/app/documents/pdf_processor.py` (`import pymupdf`) rejecting malformed/0-page, encrypted, oversized (`> 100` pages), and `/JavaScript`/`/JS`-bearing PDFs while rendering paginated PNG previews with guaranteed `doc.close()` handle release.
  - Upgraded `backend/app/documents/pdf_generator.py` to compile dynamic template `pdf_layout_config` clauses (`_SafeFormatDict`), student academic profile details, `Enrollment` course tables, authorized signatory blocks, QR codes, and real PDF canvas metadata (`Title`, `Author`, `Subject`, `Creator`).
- **Complete Lifecycle, Storage Governance & Privacy-Preserving Verification (`backend/`):**
  - Expanded `RequestStatus` and `ALLOWED_TRANSITIONS` to support `completed` and `cancelled`; added `PATCH /api/v1/templates/{template_id}` (versioned) and policy-checked `POST /api/v1/requests/{request_id}/cancel`.
  - Updated `POST /api/v1/requests/{request_id}/generate-pdf` to auto-advance `approved -> issued`, made `GET /api/v1/documents/verify/{code}` unauthenticated on LAN and stripped all private PII (`owner_name`, `document_id`), and added `GET /api/v1/documents/storage-policy`, `POST /api/v1/documents/verify-vault-integrity`, `GET /api/v1/documents/{id}/inspect`, and `GET /api/v1/documents/{id}/preview-pages/{page_num}` (governed by `documents.max_upload_mb`, `documents.retention_days`, and `requests.student_cancellation_allowed`).
- **Desktop & Android Document Engine Integration (`desktop/`, `android/`):**
  - Desktop (`RequestsView` & `BackendApiClient`): added native `_PdfPreviewDialog` (`QPixmap` + Prev/Next + SHA-256 integrity/retention badge), 2-tab Inspect & Documents dialog with file upload/download, `Generate Official PDF` button, Template JSON Editor (`Edit Template`), `Completed`/`Cancelled` workflow filters/transitions, and Tab 4 `Document Vault & Verification` (offline verify lookup, storage policy summary, vault integrity scan) with zero `QtWebEngine`.
  - Android (`CampusApiService`, `RequestsScreen`, `RequestDetailScreen`, `DocumentsScreen`): added `Completed`/`Cancelled` status filters, policy-aware `Cancel Request` flow, and `Verify Official Document` non-PII verification card.
- **Verification & Build:** `ruff check backend desktop` (`All checks passed!`), `mypy app` (`0` errors across `69` files), `18/18` backend `pytest`, `5/5` desktop `pytest-qt` (including E2E PDF generation + `QPixmap` PNG load + vault integrity scan), and `scripts/build_android.ps1` (`10/10` JUnit + `app-debug.apk` built).

---

## [0.4.0-prompt5] — 2026-11-27

### Added

- **Backend Document Vault, ReportLab QR PDFs & Student Endpoints (`backend/`):**
  - Enabled student-scoped `GET /api/v1/reports/dashboard` (`courses_total`, pending/processed counts, recent status history).
  - Exposed template `form_schema` on `AdministrativeServiceOut` and linked `documents` on `RequestDetailOut`; added student `POST /api/v1/requests/{id}/resubmit`.
  - Implemented `backend/app/documents/pdf_generator.py` (ReportLab monochrome university PDF + embedded `QrCodeWidget`) and `document_service.py` + `api/v1/documents.py`: multipart uploads (`<= 10 MB`, magic-byte validated PDF/PNG/JPEG), automatic official PDF issuance on `"issued"` transition + `POST /requests/{id}/generate-pdf`, `GET /documents`, RBAC-checked streaming `GET /documents/{id}/download`, and `GET /documents/verify/{code}`.
- **Complete Native Android Application (`android/`):**
  - Implemented Android Keystore AES-256-GCM encryption (`AndroidKeystoreTokenCipher`) and `AuthSessionStore`, `AuthTokenInterceptor`, automatic single-retry `TokenRefreshAuthenticator` (`401` refresh + expiration event handling), `NetworkConnectivityMonitor`, `CampusApiService`, and `FileProvider` configuration.
  - Extended `CampusTheme` (`ui-sdk`) icons and native Compose components (`CampusPasswordField`, `CampusTextArea`, `CampusEmptyState`, `CampusOfflineBanner`, `CampusTopBar`, `CampusMetricCard`, `CampusFilterChip`).
  - Replaced Phase 1 placeholders with complete role-aware Compose workflows: `LoginScreen` (barring Admin/Super Admin roles from mobile), `RegisterScreen`, `MainShell` (`Student` vs `Teacher` bottom navigation), `DashboardScreen`, `StudentAcademicsScreen`, `TeacherCoursesScreen` (with course announcement composer), `ServicesScreen`, `SubmitRequestScreen` (requirements, `OpenDocument` file attachments, confirmation), `RequestsScreen`, `RequestDetailScreen` (timeline, document open, student resubmit/attach, teacher endorse/return), `DocumentsScreen`, `NotificationsScreen`, `ProfileScreen` (phone update, change password modal, logout), and enhanced `SettingsScreen`.
- **Verification & Build:** `scripts/build_android.ps1` (`testDebugUnitTest` `10/10` passing + `assembleDebug` APK built cleanly), `ruff` (`0` errors), `mypy` (`0` errors across `68` backend files), `16/16` backend `pytest`, and `5/5` desktop `pytest-qt`.

---

## [0.3.0-prompt4] — 2026-11-27

### Added

- **Persisted Paperwork, Notifications, Search & Reporting Backend APIs (`backend/`):**
  - Updated `GET /api/v1/system/info` with `setup_completed` flag for automatic first-time Desktop bootstrap detection.
  - Added RBAC-scoped `GET /api/v1/academics/enrollments` and `GET /api/v1/academics/teacher-assignments`.
  - Implemented `templates`, `services`, and `requests` services & routers (`/api/v1/templates`, `/api/v1/services`, `/api/v1/requests`, `/api/v1/requests/{id}/transition`) with server state-machine enforcement, rationale validation, audit entries, and student notifications.
  - Implemented `notifications` & `announcements` endpoints (`/api/v1/notifications/*`, `/api/v1/announcements/*`, `/api/v1/notifications/broadcast`).
  - Implemented live SQLite dashboard & reporting endpoints (`/api/v1/reports/dashboard`, `/api/v1/reports/requests`, `/api/v1/reports/export`) and RBAC-scoped `GET /api/v1/search`.
- **Complete Native PySide6 Desktop Application (`desktop/`):**
  - Added `SessionState`, full Bearer JWT + auto-refresh `BackendApiClient`, and `ServerHostManager` log tailing (`read_recent_logs`).
  - Extended Vercel `ui-sdk` QSS stylesheet and added native `CampusTable`, `CampusPaginationBar`, `CampusDialog`, `CampusConfirmDialog`, `CampusSelect`, `CampusTextarea`, `CampusCheckbox`, and `CampusSearchDialog` (`Ctrl+K`).
  - Replaced foundation placeholders with complete real API-backed views: `LoginView` (Sign In + Initial Super Admin Bootstrap), `ProfileDialog` / `ChangePasswordDialog`, `DashboardView`, `UsersView`, `StudentsView`, `TeachersView`, `AdminsRolesView`, `AcademicsView` (7 tabs), `RequestsView`, `NotificationsView`, `ReportsView`, `AuditLogsView`, enhanced `ServerControlView` (DB path browser, health, clients, backups, integrity check, WAL checkpoint, live logs), enhanced `SettingsView` (client prefs + backend policies), and role-scoped `CampusMainWindow`.
- **Verification:** `ruff check backend desktop` (`0` errors), `mypy` (`0` errors across `64` backend files), `15/15` backend `pytest` tests, `5/5` desktop `pytest-qt` tests (including E2E live detached server workflow & detached-window survival + zero `QtWebEngine` imports), and Desktop smoke exit (`0`).

---

## [0.2.0-phase2] — 2026-11-27

### Added

- **Migration `0002_auth_lockout_and_permissions`:** Added `failed_login_attempts`, `locked_until`, and `last_login_at` to `users`, seeded granular RBAC permissions across all 4 roles, and added default auth policy settings.
- **Security Layer (`backend/app/security/`):** Implemented Argon2id hashing + complexity checks (`passwords.py`), JWT access + SHA-256 rotating refresh tokens (`tokens.py`), tier-0 scalar `record_audit_event` (`audit.py`), live-DB `get_current_auth`/`require_roles`/`require_permissions` (`dependencies.py`), and `assert_student_record_access`/`assert_teacher_record_access`/`assert_user_management_scope` (`ownership.py`).
- **Domain Services & REST Routers:** Implemented `auth_service`, `role_service`, `user_service`, `academic_service`, `settings_service`, `audit_service`, and `db_ops_service` exposed via `/api/v1/{auth,profile,roles,permissions,users,students,teachers,admins,academics,settings,audit-logs,system}`.
- **Dev Seed & Tests:** Added dev-only `backend/scripts/seed_dev.py` and 9 new comprehensive pytest suites covering auth, token reuse revocation, lockout, RBAC isolation, academic records, audit export, integrity checks, and online backups (13/13 backend tests passing, `mypy` 0 errors across 54 files).

---

## [0.1.0-phase1] — 2026-11-27

### Added

- **Repository & Tooling:** Initialized Git repository, `.gitignore`, `requirements.txt`, `requirements-dev.txt`, `backend/pyproject.toml`, `desktop/pyproject.toml`, isolated Python `3.11.9` `.venv`, `scripts/*.ps1`, and `deploy/` templates.
- **Shared Design System:** Created `shared/design-tokens.json` and the 10 canonical `ui-sdk` SVG icons (`shared/icons/*.svg`).
- **Backend Foundation (`backend/`):** Implemented Pydantic Settings (`CAMPUSONE_*`), rotating structured logging, standardized JSON error envelopes, domain `EventBus`, SQLite WAL + `foreign_keys=ON` engine, Alembic `0001_initial_schema` (all 26 relational tables + 4 FTS5 virtual tables + canonical roles/permissions/settings), `/api/v1/system/{health,info,database/status}`, standalone `app.server`, and 4 `pytest` tests.
- **Desktop Foundation (`desktop/`):** Implemented native PySide6 `ui-sdk` Light/Dark theme engine (`QPalette`, QSS, SVG renderer), reusable native components (`CampusButton`, `CampusInput`, `CampusField`, `CampusSwitch`, `CampusCard`, `CampusBadge`, `CampusErrorBanner`, `CampusToastHost`, `CampusSidebar`), async `httpx` + `QThreadPool` client, detached `ServerHostManager`, `CampusMainWindow`, and 4 `pytest-qt` + live detached-server integration tests.
- **Android Foundation (`android/`):** Implemented Gradle `8.11.1` / AGP `8.8.2` / Kotlin `2.1.0` / Compose BOM `2025.05.00` / Hilt `2.55` / Retrofit `2.11.0` project, `CampusOneTheme` (`ui-sdk` Light/Dark + `>= 48.dp` touch targets), DataStore `ServerConfigRepository` + `ServerUrlValidator` (never assuming `localhost`), `DynamicBaseUrlInterceptor`, `ClientHeadersInterceptor`, `ServerConfigScreen`, `HomeScreen`, `SettingsScreen`, and unit/MockWebServer tests.

---

## [0.0.2-prompt1] — 2026-11-27

### Added & Refined

- **20-Module Functional Inventory & Acyclic DAG:** Added canonical `M01`–`M20` inventory (users, dependencies, APIs, entities, client interfaces) and 6-tier acyclic dependency rules in [ARCHITECTURE.md](ARCHITECTURE.md).
- **Refined Role Requirements:** Expanded [REQUIREMENTS.md](REQUIREMENTS.md) with explicit Student profile management & notifications, Teacher workflow/institutional access, Admin monitoring/reporting/operational settings, Super Admin role/permission/backup/recovery governance, and a full `Role × M01–M20` matrix.
- **Database & API Alignment:** Updated [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) (`roles`, `permissions`, `role_permissions`, `student_profiles`, `teacher_profiles`, `administrative_services`, `system_settings`, `backup_records`, `policy_documents`, `ai_predictions`, and SQLite `FTS5` virtual tables) and [API_DOCUMENTATION.md](API_DOCUMENTATION.md) across all 20 modules.
- **Prioritized Dependency Roadmap & Feasibility Pins:** Updated [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md), [BUILD_AND_DEPLOYMENT.md](BUILD_AND_DEPLOYMENT.md), and [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) with verified 17-module Python coexistence checks, SQLite `3.45.1` `THREADSAFE=1` / `ENABLE_FTS5` verification, ReportLab built-in QR support, JDK 17 → Gradle `8.11.1`/`8.13` + AGP `8.7.3`/`8.8.2` pin, `-Xmx2048m` memory pin, and the exact minimal 12 missing Python packages.

---

## [0.0.1-phase0] — 2026-11-27

### Added

- **Project Constitution & Governance:** Created [AGENTS.md](AGENTS.md), [README.md](README.md), [REQUIREMENTS.md](REQUIREMENTS.md), and [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) enforcing native PySide6, Jetpack Compose, FastAPI, SQLite, ReportLab/PyMuPDF, and CPU-only `scikit-learn` constraints.
- **Architecture & Contracts:** Created [ARCHITECTURE.md](ARCHITECTURE.md), [API_DOCUMENTATION.md](API_DOCUMENTATION.md), [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md), [SECURITY.md](SECURITY.md), and [BUILD_AND_DEPLOYMENT.md](BUILD_AND_DEPLOYMENT.md).
- **Vercel `ui-sdk` Design Authority:** Inspected installed Vercel `ui-sdk` skill, companion Vercel design skills (`emil-design-eng`, `ask-sonner`, `break-ui`), and `https://ui-sdk.dev/web.css`; created [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md), [docs/design/DESIGN_TOKENS.md](docs/design/DESIGN_TOKENS.md), [docs/design/COMPONENT_MAPPING.md](docs/design/COMPONENT_MAPPING.md), and [docs/design/VERCEL_RESOURCES_AUDIT.md](docs/design/VERCEL_RESOURCES_AUDIT.md).
- **Status Tracking:** Created [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) and this changelog.
