# BUILD_AND_DEPLOYMENT.md — Toolchains, Standalone Packaging & LAN Deployment

> **Status:** `v1.0.0 Production Build Pipelines Implemented` (`PyInstaller Windows Server & Desktop`, `Signed R8 Android Release APK`, `University LAN Operational Scripts`).

---

## 1. Verified Host Toolchain Inventory

| Component | Verified Value / Path | Status |
| --- | --- | --- |
| **OS & CPU** | Windows `10.0.26200` (AMD64), `12` logical CPU cores | `Completed` |
| **Python `.venv` & SQLite** | Isolated Python `3.11.9` `.venv` (`FastAPI`, `Uvicorn`, `SQLAlchemy 2.0`, `Alembic`, `argon2-cffi`, `PyJWT`, `ReportLab`, `PyMuPDF`, `scikit-learn`, `joblib`, `PySide6 6.12.0`, `PyInstaller 6.22.3`, `Pillow 13.0.0`, `pytest`, `pytest-qt`, `ruff`, `mypy`); SQLite `3.45.1` (`WAL`, `THREADSAFE=1`, `FTS5`) | `Completed` / `Tested` |
| **Java JDK & Android SDK** | Microsoft OpenJDK `17.0.20.101`, Android SDK `C:\Android\Sdk` (`platforms/android-35`, `build-tools 35.0.0`, `aapt2.exe`, `apksigner.bat`, `dexdump.exe`) | `Completed` |
| **Android / Gradle Build Stack** | Gradle `8.11.1` Wrapper, AGP `8.8.2`, Kotlin `2.1.0`, KSP `2.1.0-1.0.29`, Compose BOM `2025.05.00`, Material3 `1.3.2`, Retrofit `2.11.0`, OkHttp `4.12.0`, Hilt `2.55`, DataStore `1.1.3`, Navigation `2.8.9`, MockWebServer `4.12.0` | `Completed` / `Tested` |

---

## 2. Production Build Pipelines (Prompt 12)

### 2.1 Windows Standalone Distributions (`scripts/build_windows_dist.ps1`)
1. Ensures monochrome application icon (`desktop/assets/campusone.ico` & `campusone.png`) via `scripts/generate_app_icon.py`.
2. Builds `packaging/campusone_server.spec` (`console=True`, `--onedir`) -> headless `campusone-server.exe` bundling Alembic (`alembic.ini`, `alembic/`), SQLAlchemy, FastAPI, Uvicorn, Argon2id, ReportLab, PyMuPDF, and `scikit-learn` (explicitly excluding `PySide6`, `PyQt*`, `QtWebEngine*`).
3. Builds `packaging/campusone_desktop.spec` (`console=False`, `--onedir`) -> native GUI `CampusOneDesktop.exe` bundling PySide6, `shared/design-tokens.json`, `shared/icons/*.svg`, and `desktop/assets/campusone.ico` (explicitly excluding `PySide6.QtWebEngine*`, `PyQt6`, `PyQt5`).
4. Verifies zero `*WebEngine*` or `PyQt*` files exist in PyInstaller output directories.
5. Assembles two clean redistributables + archives + `dist/SHA256SUMS.txt`:
   - `dist/CAMPUS-ONE-Server-Windows-x64/` (+ `.zip`)
   - `dist/CAMPUS-ONE-Desktop-Windows-x64/` (+ `.zip`, includes embedded `server\campusone-server.exe`)

### 2.2 Android Signed Release APK (`scripts/build_android_release.ps1`)
- Configuration in `android/app/build.gradle.kts` (`applicationId = "com.campusone.android"`, `versionCode = 1`, `versionName = "1.0.0"`, `minSdk = 26`, `targetSdk = 35`, `isMinifyEnabled = true`, `isShrinkResources = true`, `proguard-rules.pro`).
- Signing credentials are supplied **strictly outside version control** via `-PcampusoneSigningProperties=<path>`, gitignored `android/signing.properties`, or `CAMPUSONE_ANDROID_KEYSTORE_*` environment variables (never hardcoded or committed; `.gitignore` blocks `*.jks`, `*.keystore`, `*.p12`, `signing.properties`).
- For reproducible verification without committing keys, pass `-UseLocalVerificationKey` to `scripts/build_android_release.ps1` (stores local verification keystore under `%LOCALAPPDATA%\CampusOneBuild\`).
- Runs `:app:testDebugUnitTest :app:lintRelease :app:assembleRelease --no-daemon`, outputs `dist/CAMPUS-ONE-Android-v1.0.0-release.apk`, and verifies `aapt2 dump badging`, `aapt2 dump xmltree`, `apksigner verify`, and `dexdump` (`0` WebView classes).
- Validate signature continuity & zero committed keystores via `.\scripts\verify_android_signing.ps1 [-ExpectedCertSha256 <hex>] [-PreviousApkPath <apk>]`, and run physical device installation/launch verification via `.\scripts\verify_android_adb.ps1`.

---

## 3. Standalone Backend CLI & Operational Scripts (`deploy/`)

- **Configuration Templates:** `deploy/server.env.example` (production `.env` template incl. native TLS vars) & `deploy/desktop_config.template.json` (incl. optional `ca_cert_path`).
- **Server CLI Flags (`campusone-server.exe`):** `--version`, `--env-file`, `--host`, `--port`, `--data-dir`, `--env`, `--pid-file`, `--ssl-certfile`, `--ssl-keyfile`, `--ca-cert`, `--init-db`, `--init-lan-tls [--tls-dir] [--san-ip] [--san-dns] [--org-name] [--overwrite]`, `--check-health [--url] [--ca-cert]`, `--backup [--output]`, `--restore <path> [--expected-sha256]`, plus graceful shutdown on `SIGINT`/`SIGTERM`/`SIGBREAK`.
- **Windows Server Scripts (`deploy/scripts/`):** `init_server_env.ps1`, `init_lan_tls.ps1`, `init_database.ps1`, `configure_firewall.ps1`, `start_server.ps1`, `stop_server.ps1`, `health_check.ps1`, `backup_database.ps1`, `restore_database.ps1`, `install_windows_service.ps1`, `uninstall_windows_service.ps1`.

---

## 4. Operational Guides

- [Installation Guide](docs/INSTALLATION_GUIDE.md)
- [University LAN Deployment Guide](docs/LAN_DEPLOYMENT_GUIDE.md)
- [Administrator Guide](docs/ADMINISTRATOR_GUIDE.md)
- [User Guide](docs/USER_GUIDE.md)
- [Troubleshooting Guide](docs/TROUBLESHOOTING_GUIDE.md)
