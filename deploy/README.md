# CAMPUS ONE Deployment & LAN Operations Guide

## 1. University LAN Host Setup (Windows)

1. Copy [backend.env.example](backend.env.example) to `.env` if running standalone, or configure host/port inside the Desktop **Server Control Center**.
2. Open the Windows Firewall inbound TCP port (default `8000`) on the Private/Domain university LAN profile:
   ```powershell
   New-NetFirewallRule -DisplayName "CAMPUS ONE LAN API" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Domain,Private
   ```
3. Start the independent backend server via `scripts/run_backend.ps1` or the Desktop **Server Control Center** (`Start Detached Server`).
4. Android devices on the same LAN connect to `http://<HOST-LAN-IP>:8000` (never `localhost` or `127.0.0.1`).

## 2. Decoupled Service Invariant

Closing the Desktop PySide6 GUI window does **not** terminate a running detached backend process; Android mobile clients remain operational until an administrator explicitly stops the server or shuts down the host service.
