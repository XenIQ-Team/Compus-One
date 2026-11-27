# DEVELOPMENT_PLAN.md — CAMPUS ONE Prioritized Implementation Roadmap
> **Governance:** Work MUST proceed strictly in dependency order across Phases 0–8 following the acyclic 6-tier module DAG (`M01`–`M20`) defined in [ARCHITECTURE.md](ARCHITECTURE.md). Never skip verification gates or generate the entire system in one pass.
---
## 1. Phase Overview & Module Dependency Order
| Phase | Title | Modules Built | Prerequisite Modules | Status |
| --- | --- | --- | --- | --- |
| **Phase 0** | Constitution, Environment Audit, Vercel `ui-sdk` Authority & Initial Docs | Governance / Docs | None | `Completed` |
| **Prompt 1** | Repository Audit, 20-Module Inventory, Dependency DAG & Feasibility Plan | Refined Docs | Phase 0 | `Completed` |
| **Phase 1** | Repo Init, Isolated `.venv`, Missing Dependencies, Shared Tokens & Skeletons | `M19` (base), `M18` (base), `M16` (base) | Prompt 1 | `Not Implemented` |
| **Phase 2** | Identity, RBAC, Users, Academic Hierarchy & Records | `M03`, `M01`, `M02`, `M06`, `M04`, `M05`, `M19` (DB) | Phase 1 (`M18`, `M16`, `M19`) | `Not Implemented` |
| **Phase 3** | Administrative Services, Paperwork Workflows & Official PDF Engine | `M07`, `M08`, `M11`, `M09`, `M10` | Phase 2 (`M02`, `M04`, `M05`, `M06`) | `Not Implemented` |
| **Phase 4** | Native PySide6 Design System, Server Management, Backup & Admin Desktop | `M17`, `M18` (UI), `M20` + Desktop UI (`M01`–`M11`, `M16`, `M19`) | Phase 3 | `Not Implemented` |
| **Phase 5** | Native Android Compose Design System, LAN Setup, Retrofit & Mobile Flows | Android `core/*` + Mobile UI (`M01`, `M02`, `M04`–`M08`, `M10`, `M11`, `M17`, `M19`) | Phase 3 (API stable) | `Not Implemented` |
| **Phase 6** | Notifications, Announcements, Messaging, FTS5 Search & Reporting | `M12`, `M14`, `M15` (Backend + Desktop + Android) | Phases 4 & 5 | `Not Implemented` |
| **Phase 7** | Local CPU-Only AI Services (`scikit-learn` Triage, Duplicates & Policy Retrieval) | `M13` (Backend + Desktop + Android) | Phase 6 | `Not Implemented` |
| **Phase 8** | E2E LAN Integration, `break-ui` Audit, Security Hardening & Packaging | All (`M01`–`M20`) | Phase 7 | `Not Implemented` |
---
## 2. Technical Feasibility & Environment Pins (Verified)
- **Host Capacity:** Windows `10.0.26200` AMD64, 12 logical CPU cores, 15.7 GB RAM (`4.0 GB` currently available → pin `org.gradle.jvmargs=-Xmx2048m`), 52.0 GB free disk space.
- **Python 3.11.9 Runtime Coexistence:** Verified importing all 17 core modules (`sqlite3`, `PySide6`, `PySide6.QtWidgets`, `PySide6.QtSvg`, `fastapi`, `uvicorn`, `pydantic`, `pydantic_settings`, `sqlalchemy`, `jwt`, `cryptography`, `httpx`, `numpy`, `scipy`, `PIL`, `multipart`, `aiofiles`) together with zero conflicts.
- **SQLite `3.45.1`:** Verified compiled with `THREADSAFE=1` and `ENABLE_FTS5`, enabling concurrent LAN WAL reads and native FTS5 offline search (`M14`).
- **PDF & QR:** ReportLab includes built-in pure-Python QR code widgets (`QrCodeWidget`), so `M09`/`M10` need only `reportlab` + `PyMuPDF` (`fitz`).
- **Android JDK 17 Pin:** Installed `JAVA_HOME` is Microsoft OpenJDK `17.0.20.1`. Because AGP `9.x` / Gradle `9.x` require JDK 21, Phase 1 MUST pin **Gradle `8.11.1`/`8.13` + AGP `8.7.3`/`8.8.2` + Kotlin `2.1.0` + Compose BOM `2025.05.00` + Material3 `1.3.2` + Retrofit `2.11.0` + OkHttp `4.12.0` + Room `2.6.1`** (all verified cached in `C:\Users\djali\.gradle\caches`).
---
## 3. Detailed Phase Deliverables & Exit Gates
### Phase 1 — Foundation, Environment Provisioning & Scaffolding (`M19`, `M18`, `M16` Base)
- Initialize Git (`git init`, `.gitignore`) and create isolated Python 3.11 `.venv` with pinned core deps + the 12 missing packages (`alembic`, `argon2-cffi`, `reportlab`, `PyMuPDF`, `scikit-learn`, `joblib`, `pyinstaller`, `pytest`, `pytest-asyncio`, `pytest-qt`, `ruff`, `mypy`).
- Generate `shared/design-tokens.json` and the 10 canonical SVG icons from [docs/design/DESIGN_TOKENS.md](docs/design/DESIGN_TOKENS.md).
- Create minimal runnable skeletons for `backend/` (`M19` base config, `M18` SQLite WAL connection + Alembic env, `M16` scalar audit interface, `/api/v1/system/health`), `desktop/` (PySide6 smoke window), and `android/` (Gradle `8.11.1`/`8.13` + AGP `8.7.3`/`8.8.2` + `Xmx2048m`).
- **Gate:** `pytest` passes `/health`; PySide6 smoke window instantiates offscreen; `.\gradlew.bat assembleDebug` succeeds.
### Phase 2 — Identity, RBAC & Institutional Core (`M03`, `M01`, `M02`, `M06`, `M04`, `M05`, `M19`)
- Implement `roles`, `permissions`, `role_permissions` (`M03`); Argon2id + JWT + rotating refresh tokens + `client_sessions` (`M01`); user CRUD, CSV batch import & self-service profile (`M02`); `faculties`, `departments`, `academic_programs`, `academic_terms`, `courses` (`M06`); `student_profiles` + `enrollments` (`M04`); `teacher_profiles` + `teacher_assignments` (`M05`); `system_settings` (`M19`); and dev-only deterministic seed CLI.
- **Gate:** `pytest` verifies auth, refresh token reuse revocation, student/teacher record isolation, and RBAC rejection (`403`).
### Phase 3 — Administrative Services, Workflows & Official PDF Engine (`M07`, `M08`, `M11`, `M09`, `M10`)
- Implement `administrative_services` & `document_templates` (`M07`); `administrative_requests` & safe multipart magic-byte attachments (`M08`); server-enforced workflow state machine & `request_status_history` (`M11`); ReportLab PDF + built-in QR generation & PyMuPDF validation/bitmap rendering (`M09`); and offline QR/code verification (`M10`).
- **Gate:** `pytest` integration tests validate state transitions, generate real PDFs, verify QR payloads via PyMuPDF, and enforce attachment security.
### Phase 4 — Native PySide6 Desktop, Server Control & Backup/Recovery (`M17`, `M18`, `M20` + Desktop UI)
- Build `desktop/app/theme/` & `components/` implementing `ui-sdk` Light/Dark tokens and keyboard interactions.
- Build **Server Control Center (`M17`)** launching `campusone-server` as a detached process with NIC/port binding, `/health`, connected LAN clients telemetry, DB WAL/integrity diagnostics (`M18`), and atomic online backup/checksum/restore (`M20`).
- Build Admin & Super Admin workspaces for `M01`–`M11`, `M16`, `M19`.
- **Gate:** `pytest-qt` tests verify theme contrast, widgets, detached server lifecycle, backup/verify/restore, and live API flows.
### Phase 5 — Native Android Compose App & Mobile Workflows (`M01`, `M02`, `M04`–`M08`, `M10`, `M11`, `M17`, `M19`)
- Implement `core/designsystem/` (`CampusOneTheme`, `>= 48dp` touch targets), `core/network/` (Retrofit + dynamic LAN `BaseUrlInterceptor` + JWT refresh `Authenticator`), and `core/storage/` (DataStore + Keystore + Room offline cache).
- Build Server Setup/Health Probe screen (never assuming `localhost`), Login, Student Dashboard, Profile, Courses/Schedule, Submit & Track Paperwork (with file picker), Native PDF Viewer & Verification, and Teacher Roster/Scoped Endorsement flows.
- **Gate:** JUnit + MockWebServer + Compose UI tests pass and `.\gradlew.bat assembleDebug` succeeds.
### Phase 6 — Notifications, Announcements, Messaging, Search & Reporting (`M12`, `M14`, `M15`)
- Wire post-commit workflow notification hooks (`M12`), targeted announcements & threaded messaging, SQLite FTS5 unified RBAC-scoped search (`M14`), and operational reporting/exports (`M15`) across Backend, Desktop, and Android.
- **Gate:** Backend RBAC isolation & FTS5 tests + Desktop `pytest-qt` + Android unit/UI tests pass.
### Phase 7 — Local CPU-Only AI Services (`M13`)
- Implement `scikit-learn` TF-IDF + linear/logistic category/priority triage, cosine-similarity duplicate detection, and local `policy_documents` retrieval; add `ai_model_runs` retraining & evaluation UI for Super Admin.
- **Gate:** Deterministic `pytest` CPU benchmarks confirm `< 100ms` inference, zero external network calls, and accurate precision/recall/F1 metrics.
### Phase 8 — E2E LAN Integration, Stress Audit, Security & Packaging
- Execute real LAN multi-client test (Desktop GUI closed while detached backend serves Android over LAN), `break-ui` worst-case data audit, security checklist audit, PyInstaller Windows `.exe` packaging (excluding `QtWebEngine`), and signed Android `.apk` release build.
- **Gate:** Clean packaged builds, E2E LAN verification log, and final `IMPLEMENTATION_STATUS.md` sign-off.
