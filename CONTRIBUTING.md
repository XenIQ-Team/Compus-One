# Contributing to CAMPUS ONE

Thank you for helping improve **CAMPUS ONE**. All contributors must adhere to the repository's native architectural boundaries, UI design authority, and security standards detailed in [AGENTS.md](AGENTS.md) and [SECURITY.md](SECURITY.md).

---

## 1. Architectural Rules

- **Native Clients Only:** Desktop changes must use **Python + PySide6** (`desktop/`); Android changes must use **Kotlin + Jetpack Compose** (`android/`); backend logic lives in **FastAPI + SQLAlchemy 2.0 + SQLite** (`backend/`).
- **Forbidden Technologies:** Do **not** introduce React, Next.js, Electron, WebViews (`QWebEngineView`, `PySide6_WebEngine`, `android.webkit.WebView`), PWAs, cloud-only backend dependencies, or external paid AI APIs.
- **Single Source of Truth:** Business rules, workflow transitions, validation, and RBAC checks belong in the FastAPI backend (`backend/app/services/`), never solely in client UI code.
- **Design System:** Follow [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md), [docs/design/DESIGN_TOKENS.md](docs/design/DESIGN_TOKENS.md), and [docs/design/COMPONENT_MAPPING.md](docs/design/COMPONENT_MAPPING.md).

---

## 2. Local Development Workflow

1. Provision `.venv` and run migrations:
   ```powershell
   .\scripts\dev_setup.ps1
   ```
2. Work against the isolated demo or test environment—never seed or modify production databases.
3. Run quality checks before opening a pull request:
   ```powershell
   .\.venv\Scripts\python.exe -m ruff check backend desktop
   Push-Location backend; ..\.venv\Scripts\python.exe -m mypy app; ..\.venv\Scripts\python.exe -m pytest -v; Pop-Location
   $env:QT_QPA_PLATFORM = 'offscreen'; Push-Location desktop; ..\.venv\Scripts\python.exe -m pytest -v; Pop-Location
   Push-Location android; .\gradlew.bat :app:testDebugUnitTest :app:lintRelease --no-daemon; Pop-Location
   ```

---

## 3. Security & Pull Request Checklist

- **Never commit secrets or local artifacts:** `.env`, `demo.env`, `server.env`, `signing.properties`, `.key`, `.pem`, `.crt`, `.jks`, `.keystore`, `.db`/`.db-wal`/`.db-shm`, `data/`, `data_demo/`, `dist/`, `build/`, `.venv/`.
- Do not weaken authentication, password hashing, TLS verification, file-upload magic-byte validation, or server-side RBAC.
- Update relevant documentation (`API_DOCUMENTATION.md`, `DATABASE_SCHEMA.md`, `IMPLEMENTATION_STATUS.md`, `CHANGELOG.md`) when contracts or schemas change, and report only directly observed test/build results.
