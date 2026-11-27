# CAMPUS ONE — Production Troubleshooting Guide

---

## 1. Android or Remote Desktop Cannot Connect to Server

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| **Connection timeout / Unreachable** | Wrong server IP, server stopped, Windows Firewall blocking port `8000`, or Wi-Fi Client Isolation. | 1. On the server host run `.\scripts\health_check.ps1`.<br>2. Verify `CAMPUSONE_HOST=0.0.0.0` (not `127.0.0.1`) in `server.env` / Server Control Center.<br>3. Run `.\scripts\configure_firewall.ps1` as Administrator and ensure the host NIC profile is **Private** or **Domain** (not Public).<br>4. Confirm campus Wi-Fi allows client-to-server routing on TCP `8000`. |
| **UDP "Scan University LAN" finds nothing** | Subnets block UDP broadcasts or firewall blocks UDP `41234`. | Enter the server URL manually (`http://<SERVER-IP>:8000`) in **Server Configuration** -> **Verify & Save**, or open UDP `41234` via `configure_firewall.ps1`. |
| **Android blocks HTTP URL validation** | Invalid URL syntax, missing port/scheme, or whitespace. | Enter `http://<IP>:<PORT>` or `https://<hostname>` with no trailing spaces, credentials, or query strings. Check `network_security_config.xml` allows LAN HTTP cleanly. |

---

## 2. Backend Refuses to Start (`campusone-server.exe`)

| Symptom / Log Message | Cause | Resolution |
| --- | --- | --- |
| `RuntimeError: CAMPUSONE_JWT_SECRET (>= 32 chars) must be set when CAMPUSONE_ENV=production` | Starting in production mode without `server.env` or with placeholder secret. | Run `.\scripts\init_server_env.ps1` (for server host) or use Desktop **Server Control Center -> Start Detached Server**, which auto-generates `<data_dir>\server.env`. |
| `OSError: [Errno 10048] only one usage of each socket address` | Port `8000` is already used by an existing `campusone-server.exe` or another service. | Check `.\scripts\stop_server.ps1` or choose a different port (e.g., `8080`) in `server.env` / Server Control Center and update firewall + client URLs. |
| `Alembic configuration file missing` | Custom unpacked build missing internal `_internal\alembic*` files. | Re-extract the complete zip bundle keeping `_internal\` intact next to `campusone-server.exe`. |

---

## 3. Authentication, Sessions & Access Issues

- **`401 Unauthorized` / Unexpected Sign-Out:**
  - Happens automatically after **Change Password**, **Revoke Sessions**, **Account Suspension**, **Role Update**, or switching the **Server URL**. Sign in again with current credentials.
- **`429 Too Many Requests` on Login:**
  - Auth brute-force sliding-window rate limit or failed-login lockout (`max_failed_login_attempts=5`, `15 min` lockout) triggered. Wait for lockout expiry or ask an Administrator to unlock/reset.
- **Bootstrap Option Missing on First Login:**
  - Only appears when `users` table count is `0`. If an account already exists, sign in with the existing Super Administrator account.

---

## 4. Database, WAL, Backup & Recovery Issues

- **Checking Database Health Offline:**
  ```powershell
  .\campusone-server.exe --env-file .\config\server.env --init-db
  ```
- **Restoring After Corruption or Accidental Changes:**
  1. Stop the server (`.\scripts\stop_server.ps1`).
  2. Restore your latest verified snapshot:
     ```powershell
     .\scripts\restore_database.ps1 -BackupPath "C:\CampusOneData\backups\<file>.db"
     ```
  3. Restart (`.\scripts\start_server.ps1`) and check `.\scripts\health_check.ps1`.
- **Tampered Backup Error (`Backup SHA-256 checksum mismatch`):**
  - Backup file was modified or truncated on disk; do **not** force-load it. Select the next most recent verified snapshot.

---

## 5. Desktop (`CampusOneDesktop.exe`) & Android (`Offline Outbox`) Issues

- **Closing Desktop Stops vs Keeps Server:**
  - If started from **Server Control Center -> Start Detached Server**, closing `CampusOneDesktop.exe` **preserves** `campusone-server.exe` in the background. Use **Stop Server** (or `scripts\stop_server.ps1`) to shut it down cleanly.
- **Desktop Configuration Corruption:**
  - Desktop settings live at `%LOCALAPPDATA%\CampusOne\desktop_config.json`. Invalid/corrupted JSON automatically resets safely to defaults on next launch.
- **Android "Pending Outbox" Requests Not Showing in Admin Queue:**
  - Drafts created offline appear under **Offline Outbox** with status *"Not Yet Submitted"*. Once back on university Wi-Fi, open **Requests** and tap **Flush Outbox** (duplicate `Idempotency-Key` protection ensures tapping twice never creates duplicate submissions).
- **Local AI Returns Advisory Warning / Insufficient Training Samples:**
  - Open Desktop **AI Assistant -> Policy Corpus & Local Models** to inspect class sample counts and click **Retrain Models** after adding real policy/request examples. Request workflows still function normally without trained AI models.

---

## 6. Inspecting Logs for Diagnostics

- **Backend Server Logs:** `<DATA_DIR>\logs\backend.log` and `<DATA_DIR>\logs\backend_host.log` (or **Server Control Center -> Server Logs** tab).
- **Desktop Client Logs:** `<DATA_DIR>\logs\desktop.log` (secrets, passwords, and Bearer tokens are automatically redacted by `SensitiveDataFilter`).
- **Android Logs (Debug builds only via `logcat`):** Release builds disable OkHttp body/header logging (`HttpLoggingInterceptor.Level.NONE`) and redact `Authorization` / `Cookie` headers.

