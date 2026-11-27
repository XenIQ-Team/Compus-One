# ARCHITECTURE.md — CAMPUS ONE System Architecture & Module Inventory

> **Status:** `1.0.0 Production Release (Implemented, Audited, and Packaged for Windows LAN & Android)`. Governed by [AGENTS.md](AGENTS.md).

---

## 1. High-Level System Architecture

CAMPUS ONE is a **three-component native client–server system** designed to operate autonomously on a university Local Area Network (LAN) with zero internet or cloud dependencies:

1. **FastAPI + SQLite Backend (`backend/`):** Independent Python service owning all domain logic, RBAC enforcement, SQLite persistence, ReportLab/PyMuPDF document processing, and local CPU-compatible `scikit-learn` AI inference.
2. **Windows Native Desktop App (`desktop/`):** Python + PySide6 (native Qt Widgets) administrative client that ALSO embeds a **Server Control Center** able to initialize the database and manage the lifecycle of the independent FastAPI backend process over LAN.
3. **Android Native Mobile App (`android/`):** Kotlin + Jetpack Compose + Retrofit client communicating directly with the FastAPI backend over the university LAN.

```mermaid
flowchart LR
    subgraph LAN["University Local Area Network (LAN - Offline Capable)"]
        direction TB
        subgraph ANDROID["Android App (Kotlin + Jetpack Compose)"]
            A_UI["Compose UI<br/>(ui-sdk Native Theme)"]
            A_VM["ViewModels / StateFlow<br/>(Clean Architecture)"]
            A_NET["Retrofit + OkHttp<br/>(Dynamic BaseUrl + Auth Interceptor)"]
            A_STORE["DataStore + Keystore + Room<br/>(Server URL, Tokens, Offline Cache)"]
            A_UI --> A_VM --> A_NET
            A_VM --> A_STORE
        end

        subgraph HOST["Institutional Host / Admin Workstation (Windows)"]
            subgraph DESKTOP["Desktop App (Python + PySide6)"]
                D_UI["Native Qt Widgets<br/>(ui-sdk Theme + QSS)"]
                D_HOST["Server Control Center<br/>(Detached Process / Service Manager)"]
                D_API["Async HTTP Client<br/>(httpx + QThreadPool)"]
                D_UI --> D_API
                D_UI --> D_HOST
            end

            subgraph BACKEND["Independent Backend Process (Python + FastAPI + Uvicorn)"]
                B_API["REST API Routers (/api/v1)"]
                B_AUTH["Argon2id + JWT + RBAC"]
                B_SVC["Domain Services (M01–M20)"]
                B_PDF["PDF Engine<br/>(ReportLab + PyMuPDF)"]
                B_AI["Local CPU AI<br/>(scikit-learn + TF-IDF)"]
                B_DB["SQLAlchemy 2.0 + Alembic"]
                B_SQL[("SQLite 3.45 (WAL + FTS5)<br/>+ Local File Vault")]
                B_API --> B_AUTH --> B_SVC
                B_SVC --> B_PDF
                B_SVC --> B_AI
                B_SVC --> B_DB --> B_SQL
            end

            D_API -- "HTTP(S) /api/v1" --> B_API
            D_HOST -. "Start / Stop / Health / Client Telemetry" .-> BACKEND
        end

        A_NET -- "HTTP(S) LAN IP:Port /api/v1" --> B_API
    end
```

---

## 2. Critical Decoupling Invariant: Backend vs. Desktop GUI

**Android MUST NOT depend on the Desktop GUI remaining open.**

- The FastAPI backend runs as an **independent headless entry point** (`campusone-server` / `uvicorn app.main:app`).
- When launched from the PySide6 **Server Control Center**, it spawns as a **detached background process** (Windows `CREATE_NEW_PROCESS_GROUP` / `DETACHED_PROCESS` or Windows Service), completely decoupled from the Qt GUI event loop.
- Closing the Desktop window disconnects the Desktop HTTP client while leaving the LAN server running for Android clients unless an administrator explicitly stops the server.
- Desktop administrative modules communicate with the backend exclusively via the same `/api/v1/*` REST API used by Android.

---

## 3. Complete 20-Module Functional Inventory (`M01`–`M20`)

| ID | Module | Users (Roles) | Upstream Dependencies | Primary APIs (`/api/v1/...`) | Data Entities | Client Interfaces |
| --- | --- | --- | --- | --- | --- | --- |
| `M01` | **Authentication** | All 4 Roles | `M18`, `M19`, `M03`, `M16` | `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/heartbeat`, `/auth/change-password`, `/auth/me` | `users`, `refresh_tokens`, `client_sessions` | **Desktop:** Login dialog, session lock, PW change · **Android:** Server-first Login, biometric/Keystore token store |
| `M02` | **User Management** | Student/Teacher (self), Admin, Super Admin | `M01`, `M03`, `M16` | `/users`, `/users/import-csv`, `/users/{id}`, `/users/{id}/revoke-sessions`, `/profile` | `users` | **Desktop:** User directory, CSV batch importer, role/status modal · **Android:** Self-service profile & preferences screen |
| `M03` | **Role & Permission Management** | Super Admin (write), All (resolved claims) | `M18`, `M16` | `/roles`, `/permissions`, `/roles/{id}/permissions` | `roles`, `permissions`, `role_permissions` | **Desktop:** Super Admin RBAC matrix editor · **Android:** Permission-gated navigation only |
| `M04` | **Student Records** | Student (own), Teacher (course-scoped), Admin, Super Admin | `M02`, `M06`, `M16` | `/students`, `/students/{id}/records`, `/academics/enrollments` | `student_profiles`, `enrollments` | **Desktop:** Student registry, enrollment manager · **Android:** Student academic overview, courses & schedule |
| `M05` | **Teacher Records** | Teacher (own), Admin, Super Admin | `M02`, `M06`, `M16` | `/teachers`, `/teachers/{id}/assignments`, `/academics/teacher-assignments` | `teacher_profiles`, `teacher_assignments` | **Desktop:** Faculty/teacher assignment panel · **Android:** Assigned courses & student roster view |
| `M06` | **Academic Information** | All 4 Roles (scoped) | `M18`, `M03`, `M16` | `/academics/faculties`, `/departments`, `/programs`, `/terms`, `/courses` | `faculties`, `departments`, `academic_programs`, `academic_terms`, `courses` | **Desktop:** Institutional hierarchy tree & course catalog · **Android:** Read-only term/course/department views |
| `M07` | **Administrative Services** | All 4 Roles (read active), Admin, Super Admin (write) | `M06`, `M03`, `M19`, `M16` | `/services`, `/templates` | `administrative_services`, `document_templates` | **Desktop:** Service catalog & dynamic form/PDF template builder · **Android:** Service catalog picker |
| `M08` | **Document Requests** | Student (own), Teacher (scoped), Admin, Super Admin | `M04`, `M07`, `M16` | `/requests`, `/requests/{id}`, `/requests/{id}/attachments` | `administrative_requests`, `documents` (`kind=attachment`) | **Desktop:** Request intake queue & attachment inspector · **Android:** Multi-step request form + file picker + tracker |
| `M09` | **Document Generation** | Admin, Super Admin | `M07`, `M08`, `M11`, `M19`, `M16` | `/requests/{id}/generate-pdf`, `/documents/{id}/download`, `/documents/{id}/preview-pages/{n}` | `documents` (`kind=official_pdf`), `document_templates` | **Desktop:** One-click official PDF issuance + PyMuPDF `QPixmap` preview · **Android:** Official PDF download & native `PdfRenderer` view |
| `M10` | **Document Verification** | All 4 Roles | `M09`, `M16` | `/documents/verify/{verification_code}` | `documents` | **Desktop:** Verification code lookup & validity panel · **Android:** Verification code / QR token checker |
| `M11` | **Request Workflows** | Student (submit/resubmit), Teacher (endorse/return), Admin, Super Admin | `M08`, `M05`, `M02`, `M16` | `/requests/{id}/transition`, `/requests/{id}/resubmit` | `administrative_requests`, `request_status_history` | **Desktop:** State transition drawer with rationale & timeline · **Android:** Live status stepper + Teacher endorse/return sheet |
| `M12` | **Notifications** | All 4 Roles | `M02`, `M04`, `M05`, `M06`, `M11` (post-commit hook) | `/announcements`, `/announcements/{id}/read`, `/messages/threads`, `/notifications` | `announcements`, `announcement_reads`, `messages`, `notifications` | **Desktop:** Announcement composer, inbox & alert badge · **Android:** Notification feed, announcements & message threads |
| `M13` | **Local AI Services** | Student/Teacher (policy search), Admin (triage), Super Admin (retrain) | `M07`, `M08`, `M11`, `M16` | `/ai/triage/{request_id}`, `/ai/policy-search`, `/ai/models/retrain`, `/ai/models/runs` | `ai_model_runs`, `ai_predictions`, `policy_documents` | **Desktop:** AI triage badge in review drawer + Super Admin training/metrics console · **Android:** Local policy/FAQ search |
| `M14` | **Search** | All 4 Roles (RBAC-scoped) | `M03` + read-only repos (`M18` FTS5 tables provisioned; `unified_search` executes RBAC-scoped `ILIKE`) | `/search?q=...&types=...` | `users`, `courses`, `administrative_requests`, `announcements` (+ provisioned `fts_*` tables) | **Desktop:** `Ctrl+K` Command Palette · **Android:** Unified & local AI search |
| `M15` | **Reporting** | Teacher (course summary), Admin, Super Admin | `M09` + read-only repos | `/reports/overview`, `/reports/requests`, `/reports/documents`, `/reports/export` | Read-only SQL aggregations | **Desktop:** Operational KPIs, turnaround tables & CSV/PDF exports · **Android:** Compact role summary cards |
| `M16` | **Audit Logs** | Admin (scoped read), Super Admin (full + export) | `M18` | `/audit-logs`, `/audit-logs/export` | `audit_logs` | **Desktop:** Filterable immutable log viewer & CSV/JSON export · **Android:** None (Desktop admin only) |
| `M17` | **Server Management** | Super Admin (full), Admin (status), All (`/health`) | `M19`, `M18`, `M01`, `M16` | `/system/health`, `/system/clients`, `/system/metrics` | `client_sessions` | **Desktop:** Server Control Center (NIC/port, start/stop detached process, connected clients) · **Android:** LAN Server URL setup & `/health` probe |
| `M18` | **Database Management** | Super Admin | `M19` | `/system/database/status`, `/checkpoint`, `/integrity-check` | SQLite WAL + `alembic_version` | **Desktop:** Super Admin DB diagnostics, WAL size & integrity panel · **Android:** None |
| `M19` | **Configuration** | Admin (operational), Super Admin (institutional), All (client prefs) | None (env + DB settings) | `/settings/operational`, `/settings/institutional` | `system_settings` | **Desktop:** Settings workspace (Theme, LAN, Letterhead, Operational defaults) · **Android:** Theme & LAN server URL preferences |
| `M20` | **Backup & Recovery** | Super Admin | `M18`, `M19`, `M17`, `M16` | `/system/backups`, `/system/backups/{id}/verify`, `/system/backups/{id}/restore` | `backup_records` | **Desktop:** Super Admin backup list, SHA-256 verify & guarded restore dialog · **Android:** None |

---

## 4. Acyclic 6-Tier Module Dependency Map

```mermaid
flowchart TD
    subgraph T0["Tier 0: Foundation"]
        M19["M19 Configuration"]
        M18["M18 Database Management (WAL + FTS5)"]
        M16["M16 Audit Logs (Scalar Writer)"]
        M19 --> M18 --> M16
    end

    subgraph T1["Tier 1: Identity, Security & Host Ops"]
        M03["M03 Roles & Permissions"]
        M01["M01 Authentication"]
        M02["M02 User Management"]
        M17["M17 Server Management"]
        M20["M20 Backup & Recovery"]
        M03 --> M01 --> M02
        M01 --> M17 --> M20
    end

    subgraph T2["Tier 2: Academic Core"]
        M06["M06 Academic Information"]
        M04["M04 Student Records"]
        M05["M05 Teacher Records"]
        M06 --> M04
        M06 --> M05
    end

    subgraph T3["Tier 3: Paperwork & Official PDFs"]
        M07["M07 Administrative Services"]
        M08["M08 Document Requests"]
        M11["M11 Request Workflows"]
        M09["M09 Document Generation"]
        M10["M10 Document Verification"]
        M07 --> M08 --> M11 --> M09 --> M10
    end

    subgraph T4["Tier 4: Cross-Cutting Intelligence & Ops"]
        M12["M12 Notifications & Messaging"]
        M14["M14 Search (FTS5)"]
        M15["M15 Reporting"]
        M13["M13 Local AI (Advisory CPU)"]
    end

    T0 --> T1
    M03 --> M06
    M02 --> M04
    M02 --> M05
    M06 --> M07
    M04 --> M08
    M05 --> M11
    T3 --> T4
    T2 --> M12
```

### Anti-Circularity Rules
1. **Scalar Audit Interface:** `M16` accepts primitive `(actor_id, action, resource_type, resource_id, metadata)` parameters only and never imports domain services.
2. **Post-Commit Event Hook:** `M11` emits workflow transition events through an injected dispatcher interface; `M12` (Notifications) subscribes without `M11` importing `M12`.
3. **Read-Only Query Isolation:** `M14` (Search) and `M15` (Reporting) query SQLite FTS5 / read-only SQL views; transactional modules never depend on `M14` or `M15`.
4. **Advisory AI Boundary:** `M13` never gates state transitions; `M08`/`M11` operate identically if no `scikit-learn` artifact is trained or active.

---

## 5. Client & Backend Layer Specifications

- **Desktop (`desktop/`):** Python `3.11.9` + `PySide6 6.12.0` (`QtWidgets`, `QtSvg`, `QtNetwork` — strictly **no** `QtWebEngine`). Uses `desktop/app/theme/`, `components/` (1:1 `ui-sdk`), `api_client/` (`httpx` + `QThreadPool`), `server_host/` (detached process + LAN telemetry), and `features/`.
- **Android (`android/`):** Native Kotlin `2.1.0` + Jetpack Compose (BOM `2025.05.00`) + Material3 (`1.3.2` overridden by `CampusOneTheme`) + Retrofit `2.11.0` + OkHttp `4.12.0` + Room `2.6.1` offline cache + DataStore + EncryptedSharedPreferences (`compileSdk 35`, `minSdk 26`, JDK 17). Zero `WebView`, zero `localhost` defaults.
- **Backend (`backend/`):** Python `3.11.9` + `FastAPI 0.142.2` + `Uvicorn 0.54.0` + `Pydantic 2.13.4` + `SQLAlchemy 2.0.53` + `Alembic` + `ReportLab` + `PyMuPDF` + `scikit-learn` + `SQLite 3.45.1` (`WAL`, `THREADSAFE=1`, `FTS5`).

---

## 6. Target Monorepo Layout (Phase 1+)

```text
CAMPUS ONE/
├── shared/
│   ├── design-tokens.json        # Canonical tokens synchronized with docs/design/DESIGN_TOKENS.md
│   └── icons/                    # Canonical 10 SVG icons from ui-sdk web.css
├── backend/
│   ├── pyproject.toml
│   ├── alembic/                  # Database migrations
│   ├── app/
│   │   ├── api/v1/               # FastAPI routers (auth, academics, requests, documents, sync, notifications, ai, system)
│   │   ├── core/                 # M19 config, structured logging, error handlers, event bus, UDP LAN discovery
│   │   ├── db/                   # M18 SQLite WAL + FTS5 engine, ORM models, idempotency_records
│   │   ├── security/             # M01 Argon2id/JWT, M03 RBAC guards, M16 audit writer
│   │   ├── schemas/              # Pydantic v2 DTOs
│   │   ├── services/             # Domain services (M02, M04–M08, M11–M12, M14–M15, M17, M20)
│   │   ├── documents/            # M09 ReportLab + PyMuPDF, M10 QR/code verification
│   │   └── ai/                   # M13 Local CPU scikit-learn pipelines
│   └── tests/                    # pytest unit & integration tests
├── desktop/
│   ├── app/
│   │   ├── theme/                # ui-sdk QPalette + QSS + QPainter helpers
│   │   ├── components/           # Native PySide6 ui-sdk components
│   │   ├── api_client/           # httpx client (token refresh, bounded retries, Idempotency-Key, sync)
│   │   ├── server_host/          # M17 detached backend manager, UDP LAN discovery & telemetry
│   │   └── views/                # Role-scoped PySide6 native workspaces & dialogs
│   ├── packaging/                # PyInstaller .spec (excludes QtWebEngine)
│   └── tests/                    # pytest-qt widget, LAN sync & workflow tests
└── android/
    ├── gradle/wrapper/           # Pinned Gradle 8.11.1 / 8.13 (JDK 17 compatible)
    ├── app/src/main/java/com/campusone/android/
    │   ├── core/
    │   │   ├── designsystem/     # ui-sdk Compose theme, tokens & components
    │   │   ├── network/          # Retrofit, OkHttp, dynamic BaseUrl, UDP discovery, retry & refresh
    │   │   ├── storage/          # DataStore, Keystore AES-GCM tokens
    │   │   └── sync/             # OfflineOutboxStore, ephemeral SyncStateHolder, MainSyncViewModel
    │   └── feature/              # Role-facing feature screens/ViewModels & JUnit/MockWebServer tests
```

---

## 7. Standalone Production Packaging & University LAN Distribution (v1.0.0)

- **Headless Windows Server Bundle (`CAMPUS-ONE-Server-Windows-x64`):** PyInstaller `--onedir` compilation of `backend/app/server.py` (`campusone-server.exe`) bundling Python `3.11.9`, FastAPI, Uvicorn, SQLAlchemy, Alembic migrations (`alembic.ini` + `alembic/`), ReportLab, PyMuPDF, and `scikit-learn` with operational CLI commands (`--init-db`, `--check-health`, `--backup`, `--restore`, `--env-file`), graceful shutdown (`SIGINT`/`SIGTERM`/`SIGBREAK`), and Windows Firewall / boot-task scripts (`deploy/scripts/`). Zero Qt or browser packages are included.
- **Desktop + Embedded Server Bundle (`CAMPUS-ONE-Desktop-Windows-x64`):** PyInstaller `--onedir` compilation of `desktop/app/main.py` (`CampusOneDesktop.exe`) bundling PySide6 widgets/SVG, `shared/design-tokens.json`, `shared/icons/*.svg`, `desktop/assets/campusone.ico`, default config template, and a self-contained copy of `campusone-server.exe` inside `server/` so administrators can launch/manage the detached LAN backend without Python installed. Strictly excludes `QtWebEngine` and `PyQt6`.
- **Native Android Release APK (`CAMPUS-ONE-Android-v1.0.0-release.apk`):** Signed Gradle release build (`applicationId = "com.campusone.android"`, `versionName = "1.0.0"`, `minSdk = 26`, `targetSdk = 35`) with R8 minification & resource shrinking (`proguard-rules.pro`), Keystore AES-GCM credential encryption, and external keystore injection outside Git.
