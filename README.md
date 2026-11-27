# CAMPUS ONE

**CAMPUS ONE** is a standalone, offline-capable, LAN-first **University Management & Paperwork Digitization System** built as **two independent native client applications** backed by a shared local FastAPI + SQLite server.

> **Native Architecture Notice:** CAMPUS ONE is a **native Windows Desktop (`Python` + `PySide6`)** and **native Android (`Kotlin` + `Jetpack Compose`)** platform. It is **not** a web application, PWA, Electron app, or WebView wrapper (`PySide6_WebEngine`, `QWebEngineView`, and `android.webkit.WebView` are strictly forbidden).

> **Project Classification:** **`DEMO READY FOR PHYSICAL VALIDATION`** (`v1.0.0`) — Backend, Desktop, Android unit/lint/R8 builds, isolated Showcase Demo Mode, One-Click Demo Login, and LAN HTTPS with custom Institutional CA are implemented and verified in automated suites and clean-install checks. Live execution on physical Android hardware awaits an attached ADB device, and release APKs currently use a local build-machine verification keystore outside the repository until an institutional university keystore is supplied.

---

## Problem Solved

University administrative offices and campuses operating in bandwidth-constrained or air-gapped local networks often rely on fragmented spreadsheets, paper forms, and disconnected tools. CAMPUS ONE unifies academic records, student paperwork requests, teacher endorsements, official QR-verifiable PDF issuance, announcements/messaging, and offline local AI triage over a standard university Wi-Fi/LAN without requiring internet access or cloud services.

---

## Main Features & User Roles

1. **Student** *(Android)* — View enrolled courses and weekly schedules, submit paperwork requests with attachments (`Idempotency-Key` + encrypted offline outbox), receive notifications, download official PDFs, verify QR codes, search campus policies via offline TF-IDF AI, and message faculty/administration. Includes gated **`Continue as Demo Student`** access (`STU-DEMO-01`) when connected to an isolated demo backend.
2. **Teacher** *(Android & Desktop)* — Access strictly assigned courses and enrolled rosters, endorse or return course-linked requests, publish course announcements, and communicate with students and staff.
3. **Administrator** *(Desktop)* — Process paperwork intake/review queues, approve/reject requests with rationale and optimistic concurrency checks, issue ReportLab official QR-stamped PDFs validated with PyMuPDF, inspect document vault integrity, and run advisory-only local CPU AI triage. Includes gated **`Continue as Demo Administrator`** access (`ADM-DEMO-01`) in Demo Mode.
4. **Super Administrator** *(Desktop)* — Manage faculties, departments, programs, academic terms, RBAC permissions, online SQLite backups/verification/restore, immutable audit logs, local CPU AI model training, and the detached LAN Server Control Center.

---

## Native Architecture & Technology Stack

| Layer | Mandatory Technology | Role |
| --- | --- | --- |
| **Windows Desktop** | Python `3.11+` · PySide6 (Native Qt Widgets) · PyInstaller | Administrative console, PDF preview, and Server Control Center hosting the decoupled backend |
| **Android Client** | Kotlin · Jetpack Compose · Retrofit · Hilt · Gradle (minSdk `26`, targetSdk `35`) | Mobile workflows with AndroidKeyStore AES-GCM token encryption and offline outbox |
| **Backend Server** | Python `3.11+` · FastAPI · Uvicorn · Pydantic v2 · SQLAlchemy 2.0 | Authoritative business logic, Argon2id auth, JWT/refresh rotation, and server-side RBAC |
| **Database** | SQLite 3 (WAL mode + foreign keys + FTS5) · Alembic | Single local institutional database with online backup, verification, and guarded restore |
| **Document Engine** | ReportLab · PyMuPDF (`fitz`) | Official QR-stamped PDF generation, security scanning, and PNG page rendering |
| **Local CPU AI** | `scikit-learn` · `numpy` · `scipy` *(advisory only, zero cloud APIs)* | Request categorization, document classification, completeness checks, and TF-IDF policy search |
| **Design Authority** | Vercel `ui-sdk` + `emil-design-eng` tokens mapped natively | Monochrome high-contrast institutional design tokens in [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) |

---

## Repository Structure

```text
CAMPUS ONE/
├── AGENTS.md                   # Engineering rules, forbidden stacks & architecture invariants
├── README.md                   # Project overview, setup, builds, testing & security guide
├── CONTRIBUTING.md             # Contributor workflow, style checks & PR security hygiene
├── ARCHITECTURE.md             # System layers, detached hosting & LAN topology
├── REQUIREMENTS.md             # Role-based functional & non-functional requirements
├── DEVELOPMENT_PLAN.md         # Phased implementation milestones
├── DESIGN_SYSTEM.md            # Native PySide6 & Jetpack Compose Vercel-token design spec
├── API_DOCUMENTATION.md        # FastAPI v1 endpoint contracts & error envelopes
├── DATABASE_SCHEMA.md          # SQLite WAL schema, PRAGMAs & table relationships
├── SECURITY.md                 # Argon2id, JWT rotation, RBAC isolation & file/TLS controls
├── BUILD_AND_DEPLOYMENT.md     # Packaging, LAN HTTPS & production deployment details
├── DEMO_MODE.md                # Isolated Demo Mode setup, TLS showcase & client connection
├── DEMO_ACCOUNTS.md            # Fictional Northbridge (DEMO) showcase credentials
├── DEMO_DATA_CATALOG.md        # Seeded showcase entity inventory
├── CHANGELOG.md                # Release history
├── IMPLEMENTATION_STATUS.md    # Feature & verification status matrix
├── requirements.txt            # Production Python dependencies
├── requirements-dev.txt        # Development & test dependencies (pytest, ruff, mypy, PyInstaller)
├── android/                    # Native Kotlin + Jetpack Compose Android project (Gradle)
├── backend/                    # FastAPI server, Alembic migrations, services, PDF/AI/demo modules
├── desktop/                    # Native PySide6 Desktop app & detached ServerHostManager
├── deploy/                     # Safe config templates (*.example, *.json) & server PowerShell scripts
├── docs/                       # Operations guides & docs/design/ token/component specs
├── packaging/                  # PyInstaller .spec files for standalone Windows distributions
├── scripts/                    # Dev setup, demo init/run/reset, Windows/Android build & ADB scripts
└── shared/                     # Shared design tokens and SVG iconography
```

---

## Prerequisites

- **OS:** Windows 10/11 x64 (for Desktop builds and local hosting scripts) + PowerShell 5.1+
- **Python:** Python `3.11+` (for virtual environment, backend, and Desktop development)
- **Java / Android:** JDK `17`, Android SDK Platform `35`, Android Build-Tools, and `adb` (via Android SDK `platform-tools`)

---

## Setup, Run & Build Instructions

### 1. Environment & Backend Setup

```powershell
# Provision isolated .venv, run Alembic migrations, and verify environment
.\scripts\dev_setup.ps1

# Start the independent FastAPI backend on localhost / LAN
.\scripts\run_backend.ps1
```

For Windows Desktop development launch:

```powershell
.\scripts\run_desktop.ps1
```

### 2. Isolated Demo Environment (Recommended for Showcases)

Demo Mode operates strictly inside gitignored `data_demo/` (`campus_one_demo.db`) and never modifies production data:

```powershell
# 1. Idempotent demo DB + PDF vault + AI models + optional Demo LAN HTTPS certificates
.\scripts\init_demo.ps1 -Port 8019 -EnableLanTls -SanIp <YOUR-LAN-IPV4>

# 2. Launch isolated Demo HTTPS backend (keeps port 8000 free for production)
.\scripts\run_demo_backend.ps1 -BindHost 0.0.0.0 -Port 8019

# 3. Clean wipe & rebuild demo dataset when needed
.\scripts\reset_demo.ps1
```

Once connected to a verified `environment == "demo"` server, both Android (`Continue as Demo Student` / `STU-DEMO-01`) and Desktop (`Continue as Demo Administrator` / `ADM-DEMO-01`) offer one-click demo access. See [DEMO_MODE.md](DEMO_MODE.md) and [DEMO_ACCOUNTS.md](DEMO_ACCOUNTS.md).

### 3. LAN & Offline HTTPS Configuration

- Configure host binding (`0.0.0.0` or LAN NIC IP) and open the backend TCP port (e.g., `8000` or `8019`) and optional UDP discovery (`41234`) in Windows Firewall (`.\deploy\scripts\configure_firewall.ps1`).
- Generate an offline Institutional Root CA and SAN server certificate via `--init-lan-tls` (documented in [docs/LAN_DEPLOYMENT_GUIDE.md](docs/LAN_DEPLOYMENT_GUIDE.md) and [BUILD_AND_DEPLOYMENT.md](BUILD_AND_DEPLOYMENT.md)).
- On Desktop, configure `ca_cert_path` in Connection Settings. On Android physical devices, never use `localhost`—enter `https://<server-lan-ip>:<port>` and install the Institutional Root CA as a trusted User CA.

### 4. Standalone Windows Desktop Build (PyInstaller)

Produces standalone distributions under `dist/` (`CAMPUS-ONE-Server-Windows-x64` & `CAMPUS-ONE-Desktop-Windows-x64`) requiring no preinstalled Python on target machines:

```powershell
.\scripts\build_windows_dist.ps1
```

### 5. Android Build & Release APK (Gradle)

```powershell
# Debug unit tests + Debug APK
.\scripts\build_android.ps1

# Signed R8 Release APK (supply -SigningPropertiesPath <path> for institutional signing,
# or -UseLocalVerificationKey to generate an external verification keystore in %LOCALAPPDATA%)
.\scripts\build_android_release.ps1 -UseLocalVerificationKey
```

---

## Testing & Quality Checks

```powershell
# Lint Python source
.\.venv\Scripts\python.exe -m ruff check backend desktop

# Type-check backend
Push-Location backend; ..\.venv\Scripts\python.exe -m mypy app; Pop-Location

# Backend test suite
Push-Location backend; ..\.venv\Scripts\python.exe -m pytest -v; Pop-Location

# Desktop UI/integration test suite (headless offscreen)
$env:QT_QPA_PLATFORM = 'offscreen'
Push-Location desktop; ..\.venv\Scripts\python.exe -m pytest -v; Pop-Location

# Android JVM unit tests & release lint
Push-Location android; .\gradlew.bat :app:testDebugUnitTest :app:lintRelease --no-daemon; Pop-Location
```

---

## Security Considerations

- Passwords use **Argon2id**; access tokens are short-lived JWTs with JTI revocation denylisting (`token_version`) and rotating opaque refresh tokens hashed in SQLite.
- RBAC isolation is enforced server-side on every endpoint (UI role controls are convenience only).
- Android release builds enforce `cleartextTrafficPermitted="false"`, `allowBackup="false"`, and AndroidKeyStore AES-256-GCM encryption for persisted sessions and the offline outbox.
- One-Click Demo Login requires a live `/api/v1/system/health` (`environment == "demo"`) verification immediately before authentication and is disabled on `production` servers.
- **Never commit** `.env`, `demo.env`, `server.env`, private TLS `.key`/`.pem` files, Android `.jks`/`.keystore` / `signing.properties`, SQLite `.db` files, or generated distributions. See [SECURITY.md](SECURITY.md).

---

## Known Limitations

- **Physical Android Hardware Verification:** End-to-end execution on a physical Android phone (`adb` install, User CA import, Keystore persistence across reboot, real Wi-Fi workflow) remains **`NOT VERIFIED`** until tested on a connected device (`.\scripts\verify_android_adb.ps1`).
- **Release Signing Key:** Automated release verification builds use an external build-machine verification keystore; universities must inject an institutionally controlled keystore before MDM/APK rollout.
- **License:** No open-source `LICENSE` file has been selected or committed to the repository yet.

---

## Documentation Index

- **Guides:** [Installation](docs/INSTALLATION_GUIDE.md) · [Administrator Guide](docs/ADMINISTRATOR_GUIDE.md) · [User Guide](docs/USER_GUIDE.md) · [LAN Deployment](docs/LAN_DEPLOYMENT_GUIDE.md) · [Troubleshooting](docs/TROUBLESHOOTING_GUIDE.md)
- **Specs & Architecture:** [ARCHITECTURE.md](ARCHITECTURE.md) · [REQUIREMENTS.md](REQUIREMENTS.md) · [API_DOCUMENTATION.md](API_DOCUMENTATION.md) · [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) · [SECURITY.md](SECURITY.md) · [BUILD_AND_DEPLOYMENT.md](BUILD_AND_DEPLOYMENT.md)
- **Design System:** [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) · [DESIGN_TOKENS.md](docs/design/DESIGN_TOKENS.md) · [COMPONENT_MAPPING.md](docs/design/COMPONENT_MAPPING.md) · [VERCEL_RESOURCES_AUDIT.md](docs/design/VERCEL_RESOURCES_AUDIT.md)
- **Demo Showcase:** [DEMO_MODE.md](DEMO_MODE.md) · [DEMO_ACCOUNTS.md](DEMO_ACCOUNTS.md) · [DEMO_DATA_CATALOG.md](DEMO_DATA_CATALOG.md)
- **Status & Contributing:** [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) · [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [AGENTS.md](AGENTS.md)
