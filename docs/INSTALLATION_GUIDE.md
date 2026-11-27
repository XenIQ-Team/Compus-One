# CAMPUS ONE — Installation Guide (v1.0.0)

CAMPUS ONE runs exclusively on your university's local network (LAN) as independent native Windows Desktop, Headless Windows Server, and Android APK software—with **no Python development environment**, **no public cloud**, and **no internet connection** required.

---

## 1. Prerequisites Overview

| Deployment Target | Requirements |
| --- | --- |
| **University Server Host (`CAMPUS-ONE-Server-Windows-x64`)** | Windows 10 / 11 or Windows Server 2019+ (x64), `>= 4 GB` RAM (8 GB recommended for local CPU AI + concurrent PDF jobs), static LAN IPv4 address or campus DNS hostname, TCP `8000` & UDP `41234` open on LAN. |
| **Desktop Console (`CAMPUS-ONE-Desktop-Windows-x64`)** | Windows 10 / 11 (x64). Includes native PySide6 desktop GUI (`CampusOneDesktop.exe`) **plus** an embedded standalone backend (`server\campusone-server.exe`) for single-box / small-campus hosting. No manual Python install needed. |
| **Android Mobile Client (`CAMPUS-ONE-Android-v1.0.0-release.apk`)** | Android 8.0 Oreo (`API 26`) or higher on campus Wi-Fi / LAN. Supports Android 8–15 (`targetSdk 35`). |

---

## 2. Dedicated University Server Host Installation

Use `CAMPUS-ONE-Server-Windows-x64.zip` when running a dedicated headless server for Desktop workstations and Android phones across the campus LAN.

1. **Extract Bundle:** Unzip `CAMPUS-ONE-Server-Windows-x64.zip` to a permanent directory, e.g. `C:\Program Files\CampusOneServer` (or `C:\CampusOneServer`).
2. **Generate Production Environment & Offline LAN TLS Config:** Open PowerShell in that directory and run:
   ```powershell
   .\scripts\init_server_env.ps1 -DataDir "C:\CampusOneData" -BindHost "0.0.0.0" -Port 8000
   .\scripts\init_lan_tls.ps1 -SanIp "<SERVER-LAN-IP>" -UpdateEnv
   ```
   This creates `config\server.env` with a random 64-character `CAMPUSONE_JWT_SECRET`, generates an offline Institutional Root CA (`campus_root_ca.crt`) + SAN TLS server certificate, tightens NTFS permissions, and configures native HTTPS.
3. **Initialize & Migrate SQLite Database:**
   ```powershell
   .\scripts\init_database.ps1
   ```
   Verifies `PRAGMA journal_mode=wal`, `PRAGMA foreign_keys=ON`, Alembic revision `head`, and SQLite integrity.
4. **Open University LAN Firewall Ports (Run PowerShell as Administrator):**
   ```powershell
   .\scripts\configure_firewall.ps1 -ApiPort 8000 -DiscoveryPort 41234
   ```
5. **Start the Server & Verify Health:**
   ```powershell
   .\scripts\start_server.ps1
   .\scripts\health_check.ps1
   ```
6. **Optional — Register Automatic Boot-Time Windows Startup Service (As Administrator):**
   ```powershell
   .\scripts\install_windows_service.ps1
   ```
   Runs `campusone-server.exe` under `SYSTEM` on OS startup with automatic restart recovery, completely independent of any logged-in user session.

---

## 3. Desktop Administrator Workstation Installation

Use `CAMPUS-ONE-Desktop-Windows-x64.zip` for institutional administrators, registrars, department staff, and Super Administrators.

1. **Extract Bundle:** Unzip `CAMPUS-ONE-Desktop-Windows-x64.zip` to e.g. `C:\CampusOneDesktop` (avoid temporary Downloads folders so config/logs stay persistent).
2. **Launch Application:** Double-click `CampusOneDesktop.exe` (or `Start-CampusOne-Desktop.bat`). Optionally create a Desktop shortcut pointing to `CampusOneDesktop.exe`.
3. **Connect to Server:**
   - **Topology B (Connecting to a Dedicated Campus Server):** On the Sign-In screen or **Settings -> Server Connection**, click **Discover on LAN** or enter `http://<SERVER-LAN-IP>:8000`, click **Test Connection**, and save.
   - **Topology A (Hosting Backend from This Workstation):** Open **Server Control Center** (accessible even before signing in, or under Super Admin after sign-in), choose `0.0.0.0` (All LAN Interfaces), set Port `8000` and `Runtime Mode = Production (Recommended)`, click **Initialize / Migrate DB**, and click **Start Detached Server**.
   - Closing `CampusOneDesktop.exe` will **never** stop the running detached backend server (`campusone-server.exe`); Android and other Desktop clients stay online until an administrator explicitly stops the server.
4. **First-Time Super Administrator Setup:**
   - If the database has zero users, Sign In / Sign-Up screen displays **Bootstrap Super Administrator**. Create the initial institutional Super Administrator account once; bootstrap permanently disables itself afterward.

---

## 4. Android User Installation (`CAMPUS-ONE-Android-v1.0.0-release.apk`)

1. Transfer `CAMPUS-ONE-Android-v1.0.0-release.apk` to the student or teacher device via campus intranet download portal, USB, or MDM software distribution.
2. On Android, approve **"Install unknown apps"** when prompted by your file manager or browser for sideloaded institutional APKs.
3. Launch **CAMPUS ONE**.
4. **Configure University Server (First Launch):**
   - Release Android APKs enforce HTTPS (`cleartextTrafficPermitted="false"`). If using the offline Institutional CA, install `campus_root_ca.crt` in Android **Settings -> Security -> Encryption & credentials -> Install a certificate -> CA certificate** first.
   - CAMPUS ONE Android never assumes `localhost`.
   - Tap **Scan University LAN** to auto-detect the campus backend over UDP `41234`, OR enter your university server URL (e.g., `https://192.168.10.50:8000` or `https://campusone.univ.lan`) manually.
   - Tap **Test & Save** until the green health indicator confirms connectivity.
5. Sign in with your institutional ID/email and password (or use **Register Student** if enabled by your university).

---

## Related Guides

- [LAN Deployment Guide](LAN_DEPLOYMENT_GUIDE.md)
- [Administrator Guide](ADMINISTRATOR_GUIDE.md)
- [User Guide](USER_GUIDE.md)
- [Troubleshooting Guide](TROUBLESHOOTING_GUIDE.md)

