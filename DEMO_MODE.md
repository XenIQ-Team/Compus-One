# CAMPUS ONE — Demo Mode & Isolated Showcase Environment Guide

> [!IMPORTANT]
> **Production Data Isolation Guarantee:** CAMPUS ONE Demo Mode runs exclusively against `data_demo/campus_one_demo.db` and `data_demo/`. Normal production deployments (`CAMPUSONE_ENV=production`, `data/campus_one.db`, or `C:\CampusOneData`) are **never** modified, touched, or auto-seeded by Demo Mode.

---

## 1. Purpose

CAMPUS ONE provides a dedicated, reproducible, idempotent **Demo Mode** (`CAMPUSONE_ENV=demo`) for:
- Physical Android device LAN walkthroughs (student, teacher, and registrar flows).
- Windows Desktop administrative and academic demonstrations.
- University evaluation and live end-to-end showcase walkthroughs without manually entering baseline records.

---

## 2. How Demo Isolation Works

| Aspect | Production Mode (`production`) | Demo Mode (`demo`) |
| --- | --- | --- |
| Environment Setting | `CAMPUSONE_ENV=production` | `CAMPUSONE_ENV=demo` |
| SQLite Database Path | `data/campus_one.db` (or configured `--data-dir`) | `data_demo/campus_one_demo.db` (isolated `data_demo/`) |
| Document Vault / Backups / Logs | `data/vault/`, `data/backups/`, `data/logs/` | `data_demo/vault/`, `data_demo/backups/`, `data_demo/logs/` |
| Automatic Startup Seeding | **Never** (starts clean; requires Super Admin setup) | **Never auto-seeded on web startup** (explicit `--init-demo` / `init_demo.ps1` required) |
| Production Safety Guards | Refuses `seed_demo_environment()` & `reset_demo_environment()` (`RuntimeError`) | Explicit `assert_demo_environment(settings)` checks `env == "demo"` before writing or wiping |
| Backend Lifecycle Warning | Standard startup log | Logs explicit `WARNING: DEMO MODE ACTIVE — serving isolated showcase database ...` |
| Desktop & Android UI Indicators | Standard `Connected` / `Online` badges | Desktop: **`Demo Backend Online`** (`info` badge) + Server Control `Demo (Isolated Showcase)` selector<br>Android: **`Online · DEMO`** (`INFO` pill) in Login & Settings |
| Security & RBAC | Full Argon2id, JWT/refresh rotation, server RBAC, QR non-PII verification | **Identical** full Argon2id, JWT/refresh rotation, server RBAC, and privacy-preserving QR verification |

---

## 3. Quick Start Commands (Windows PowerShell)

All commands assume the repository root (`c:\Projects\CAMPUS ONE`) with `.venv` initialized (`.venv\Scripts\python.exe`).

### A. Initialize the Demo Environment (Idempotent)

```powershell
.\scripts\init_demo.ps1
```

Or with custom network / LAN HTTPS TLS options (creates an isolated Demo CA + server certificate inside `data_demo\tls\`):

```powershell
.\scripts\init_demo.ps1 -DataDir "C:\Projects\CAMPUS ONE\data_demo" -EnableLanTls -SanIp 192.168.1.50
```

Running `.\scripts\init_demo.ps1` multiple times is **idempotent**: if `system.demo_mode = true` is already seeded, it preserves existing data and returns `"already_seeded": true` with summary counts instead of duplicating records or failing.

### B. Start the Demo LAN Server

Start in HTTP LAN mode (default `0.0.0.0:8000`, LAN UDP discovery enabled — or automatically serves HTTPS if `init_demo.ps1 -EnableLanTls` was run):

```powershell
.\scripts\run_demo_backend.ps1
```

Start as a detached background service on a chosen port (logs to `data_demo\logs\demo_host.log` and stores PID in `data_demo\backend_demo.pid`):

```powershell
.\scripts\run_demo_backend.ps1 -Foreground:$false -BindHost 0.0.0.0 -Port 8000
```

> [!TIP]
> You can also use a local unversioned configuration file by copying [deploy/demo.env.example](file:///c:/Projects/CAMPUS%20ONE/deploy/demo.env.example) to `data_demo\demo.env` (gitignored) and adjusting `CAMPUSONE_JWT_SECRET`, `CAMPUSONE_PORT`, or `CAMPUSONE_LAN_DISCOVERY_ENABLED`.

### C. Reset the Demo Environment

To cleanly wipe `data_demo/` (SQLite database, WAL/SHM files, demo vault PDFs, and demo backups) and rebuild the showcase dataset from scratch:

```powershell
.\scripts\reset_demo.ps1
```

This command strictly validates `env == "demo"` and refuses to operate on `production` or `development` directories.

### D. Direct Python CLI Equivalent

```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m app.server --env demo --init-demo
..\.venv\Scripts\python.exe -m app.server --env demo --host 0.0.0.0 --port 8000
..\.venv\Scripts\python.exe -m app.server --env demo --reset-demo
Pop-Location
```

---

## 4. Connecting Clients

### Windows Desktop Client

1. Launch the Desktop client (`desktop\main.py` or packaged `dist\CampusOneDesktop\CampusOneDesktop.exe`).
2. Either:
   - Leave `http://127.0.0.1:8000` (if `run_demo_backend.ps1` is already running) and verify the top connection badge reads **`Demo Backend Online`**, OR
   - Open **Server Control** -> select Environment **`Demo (Isolated Showcase)`** (`demo`) -> click **Initialize / Migrate DB** -> click **Start Server**. (Note: Desktop Server Control creates/migrates an empty demo schema unless `init_demo.ps1` / `--init-demo` was run beforehand.)
3. Sign in using any account in [DEMO_ACCOUNTS.md](file:///c:/Projects/CAMPUS%20ONE/DEMO_ACCOUNTS.md).

### Android Client (Physical Device or Emulator over University LAN)

1. Connect the Android phone and the Windows host running `.\scripts\run_demo_backend.ps1` to the **same Wi-Fi / LAN subnet** (allow TCP `8000` & optional UDP `37020` in Windows Firewall).
2. Find the Windows LAN IPv4 address (`ipconfig`), e.g. `http://192.168.1.50:8000` (or `https://192.168.1.50:8443` with TLS). **Never use `127.0.0.1` or `localhost` on a physical Android device.**
3. In Android **Login** or **Settings -> LAN Server Configuration**, enter the LAN URL (or tap **Discover on LAN**) and click **Test Connection**.
4. Verify the status badge updates to **`Online · DEMO`**, then sign in using any account from [DEMO_ACCOUNTS.md](file:///c:/Projects/CAMPUS%20ONE/DEMO_ACCOUNTS.md).

---

## 5. Related Documentation

- Demo credentials & walkthrough scripts: [DEMO_ACCOUNTS.md](file:///c:/Projects/CAMPUS%20ONE/DEMO_ACCOUNTS.md)
- Complete seeded dataset inventory: [DEMO_DATA_CATALOG.md](file:///c:/Projects/CAMPUS%20ONE/DEMO_DATA_CATALOG.md)
- System deployment guide: [BUILD_AND_DEPLOYMENT.md](file:///c:/Projects/CAMPUS%20ONE/BUILD_AND_DEPLOYMENT.md)
