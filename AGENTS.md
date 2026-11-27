# AGENTS.md — CAMPUS ONE IDE Constitution & Architectural Enforcement

> **Authority:** This document is the binding engineering constitution for **CAMPUS ONE**. Every development phase, agent session, code review, and build pipeline MUST obey these rules unless explicitly amended in writing by the project owner.

---

## 1. Product Identity & Scope

- **Product Name:** `CAMPUS ONE`
- **Mission:** Production-quality university management and paperwork digitization platform unifying administrative workflows, official document issuance, institutional communication, and local CPU-compatible intelligence over a university LAN.
- **Target Deliverable:** Two independent standalone native client applications communicating with a shared local FastAPI + SQLite backend.
- **Supported User Roles:**
  1. **Student** — Self-service requests, course/schedule views, official PDF retrieval, announcements, administrative messaging.
  2. **Teacher** — Assigned course/roster views, course announcements, scoped academic/paperwork approvals, student communication.
  3. **Administrator** — Student/teacher lifecycle management, paperwork intake/triage/approval/rejection, official PDF generation, institutional announcements, template management.
  4. **Super Administrator** — All Administrator privileges plus institutional hierarchy configuration, role/permission governance, LAN server & network administration, database backup/restore, audit log export, and local AI model management.

---

## 2. Mandatory Technology Stack & Forbidden Technologies

### Mandatory Stack (Non-Negotiable)

| Layer | Mandatory Technology | Verified Baseline |
| --- | --- | --- |
| **Desktop Client** | Python + PySide6 (Native Qt Widgets) + PyInstaller | Python 3.11.9, PySide6 6.12.0 |
| **Android Client** | Kotlin + Jetpack Compose + Retrofit + Gradle | JDK 17.0.20.1, Android SDK 35 (`minSdk 26`) |
| **Backend API** | Python + FastAPI + Uvicorn + Pydantic v2 + SQLAlchemy 2.0 | FastAPI 0.142.2, Uvicorn 0.54.0, SQLAlchemy 2.0.53 |
| **Database** | SQLite 3 (WAL mode) + Alembic migrations | Stdlib `sqlite3` 3.45.1 |
| **PDF Subsystem** | ReportLab (generation) + PyMuPDF / `fitz` (inspection/rendering/stamping) | To be installed in Phase 1 `.venv` |
| **Local AI** | Local CPU-compatible models + `scikit-learn` (`numpy`, `scipy`, `joblib`) | `numpy` 2.4.6, `scipy` 1.17.1 (`scikit-learn`/`joblib` Phase 1) |

### Strictly Forbidden Technologies & Patterns

- **NO** React, Next.js, Vue, Svelte, Angular, or Electron.
- **NO** web applications, Progressive Web Applications (PWAs), or browser-based desktop wrappers.
- **NO** WebView-based UI (`PySide6_WebEngine`, `QWebEngineView`, `PyQt6-WebEngine`, `android.webkit.WebView`, `Compose WebView`) — note that `PySide6_WebEngine` and `PyQt6-WebEngine` exist in the global Python environment and **MUST NEVER** be imported or bundled into PyInstaller builds.
- **NO** replacing native widgets/composables with HTML/CSS pages.
- **NO** importing `@ui-sdk/*` npm/JS/React packages into Desktop or Android applications.
- **NO** cloud-dependent core functionality or paid external AI APIs (`openai`, `litellm`, `google-genai`, etc. MUST NOT be used by CAMPUS ONE).
- **NO** mandatory GPU acceleration (all UI rendering and local AI inference must run reliably on standard university CPU hardware).

---

## 3. Mandatory Vercel UI/UX Library Authority

The installed Vercel `ui-sdk` skill and its companion Vercel design-engineering specifications are the **sole primary UI/UX design authority** for CAMPUS ONE:

- **Inspected Primary Authority:** `C:\Users\djali\.gemini\config\skills\ui-sdk\` (`SKILL.md` and all 7 `references/*.md` files) and its authoritative stylesheet `https://ui-sdk.dev/web.css` / `https://ui-sdk.dev/web.md`.
- **Inspected Companion Specifications:** `emil-design-eng`, `ask-sonner`, and `break-ui` under `C:\Users\djali\.gemini\config\skills\`.
- **Enforcement Rules:**
  1. Never invent an ad-hoc visual language or substitute Material/Qt default themes directly.
  2. Reuse exact `ui-sdk` design tokens (OKLCH-derived sRGB hex values, spacing scale, typography, radii, shadows, focus ring, and 10 SVG icon paths) as codified in [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) and [docs/design/DESIGN_TOKENS.md](docs/design/DESIGN_TOKENS.md).
  3. Translate every `ui-sdk` component and state attribute (`data-open`, `data-pressed`, `data-checked`, `data-disabled`, `data-invalid`) into visually and behaviorally equivalent native **PySide6** widgets and **Jetpack Compose** composables per [docs/design/COMPONENT_MAPPING.md](docs/design/COMPONENT_MAPPING.md).
  4. Preserve the provenance record in [docs/design/VERCEL_RESOURCES_AUDIT.md](docs/design/VERCEL_RESOURCES_AUDIT.md).

---

## 4. Architectural Separation & Service Availability Rules

1. **Strict Layer Boundaries:** Maintain clear module separation between:
   - Desktop presentation (`desktop/`)
   - Android presentation (`android/`)
   - Backend API & transport (`backend/app/api/`)
   - Business logic (`backend/app/services/`)
   - Database access (`backend/app/db/` & `repositories/`)
   - Authentication & authorization (`backend/app/security/`)
   - Document & PDF processing (`backend/app/documents/`)
   - Local CPU AI processing (`backend/app/ai/`)
   - Network communication (`desktop/app/api_client/`, `android/core/network/`)
2. **Single Source of Truth:** Business rules, state transitions, validation invariants, and RBAC checks live authoritatively in the Backend. Never duplicate institutional business rules solely on clients.
3. **Decoupled Service Availability (CRITICAL):**
   - The Desktop application includes a **Server Control Center** capable of initializing SQLite, starting/stopping the FastAPI backend on a configurable LAN interface/port, and monitoring health and connected clients.
   - However, the backend MUST run as an **independent, standalone process** (managed detached subprocess, background service, or Windows Service) — **NEVER** coupled to the lifetime of the PySide6 GUI window.
   - Closing the Desktop administrative GUI MUST NOT terminate the LAN backend if service mode/background hosting is active; Android availability depends solely on the FastAPI backend process over the university LAN.
4. **Independent Testability:** The Backend must start, migrate, seed (dev/test only), and pass its full `pytest` suite with zero Desktop or Android dependencies loaded.

---

## 5. Development Quality Gates

Every implemented feature MUST satisfy all of the following before being marked complete:

- **Real Functionality Only:** Never use hardcoded demonstration lists as live institutional data, fake authentication, no-op buttons, empty placeholder screens, or mock AI outputs.
- **Full Stack Completeness:** Input validation (Pydantic + UI feedback), business-rule enforcement, SQLite persistence, server-side RBAC, explicit error handling (never swallow exceptions silently), loading/empty/error UI states, user feedback (toast/inline error), structured logging, and automated tests.
- **No Unexplained `TODO`s:** Do not leave unexplained `TODO` or `FIXME` stubs in committed code.
- **Seed Data Isolation:** Realistic seed data is permitted strictly behind explicit development/test CLI commands or fixtures (`dev`/`test` environments), never mixed into production defaults.
- **Honest Verification:** Never claim tests or builds passed unless executed after the final edit with observed passing output.

---

## 6. Security & RBAC Rules

- **Server-Side Authority:** Client UI hiding is convenience only; every API endpoint enforces authentication and RBAC server-side.
- **Password & Token Hygiene:** Argon2id password hashing, short-lived JWT access tokens, rotating opaque refresh tokens hashed in SQLite, automatic token revocation on reuse detection.
- **Record Isolation:**
  - Students may access **only** their own profile, enrollments, paperwork requests, official PDFs, messages, and public/targeted announcements.
  - Teachers may access **only** courses/students within their explicit `teacher_assignments` and scoped approvals.
  - Administrators vs Super Administrators have strictly differentiated privileges (see [SECURITY.md](SECURITY.md)).
- **Safe File & PDF Processing:** Strict extension + magic-byte checks, size limits, UUID-based internal storage keys, path-traversal prevention, and authenticated streaming downloads.
- **Audit Trail:** All sensitive administrative, security, and server-control actions must append immutable records to `audit_logs`.

---

## 7. Offline & University LAN Operational Rules

- **Zero Internet Dependency:** All authentication, paperwork workflows, PDF generation/QR verification, messaging, and local AI features must work on an air-gapped university LAN.
- **Never Assume `localhost` on Android:** Android clients must NEVER hardcode `localhost` or `127.0.0.1` as the production server address. The Android app must provide a persisted, configurable LAN Server URL (`http(s)://<server-ip-or-host>:<port>`), live `/health` connectivity verification, and explicit network error states.
- **Configurable Desktop Host Binding:** The Desktop Server Control Center must allow binding to a specific LAN NIC IP or `0.0.0.0`, configurable port, health inspection, and live connected-client telemetry.

---

## 8. Mandatory Documentation & Post-Phase Protocol

### Required Maintained Documents

1. [README.md](README.md)
2. [AGENTS.md](AGENTS.md)
3. [ARCHITECTURE.md](ARCHITECTURE.md)
4. [REQUIREMENTS.md](REQUIREMENTS.md)
5. [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md)
6. [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md)
7. [API_DOCUMENTATION.md](API_DOCUMENTATION.md)
8. [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md)
9. [SECURITY.md](SECURITY.md)
10. [CHANGELOG.md](CHANGELOG.md)
11. [BUILD_AND_DEPLOYMENT.md](BUILD_AND_DEPLOYMENT.md)
12. [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md)

Plus the three design-system enforcement references under `docs/design/`:
- [docs/design/DESIGN_TOKENS.md](docs/design/DESIGN_TOKENS.md)
- [docs/design/COMPONENT_MAPPING.md](docs/design/COMPONENT_MAPPING.md)
- [docs/design/VERCEL_RESOURCES_AUDIT.md](docs/design/VERCEL_RESOURCES_AUDIT.md)

### Status Taxonomy

Every capability in [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) and phase reports MUST distinguish strictly between:
- `Completed`
- `Partially Completed`
- `Not Implemented`
- `Blocked`
- `Tested`
- `Not Yet Tested`

### Mandatory Post-Phase Reporting Checklist

After each development phase, the report MUST cover:
1. Summary of work performed.
2. Exact files created and modified.
3. Implemented functionality.
4. Remaining functionality.
5. Errors or blockers encountered.
6. Exact build and test commands run with observed results.
7. Documentation updates applied.
8. Exact next development phase.
