# CAMPUS ONE — University LAN Deployment & Operations Guide

---

## 1. Deployment Topologies

### Mode A — Workstation-Hosted Detached LAN Server (Small Campus / Department)
- An administrative Windows PC hosts both `CampusOneDesktop.exe` and the embedded detached `server\campusone-server.exe`.
- Must be assigned a **static LAN IPv4 address** (or DHCP reservation) so Android clients' persisted URL does not break after reboot.
- Closing `CampusOneDesktop.exe` leaves `campusone-server.exe` running continuously in the background.

### Mode B — Dedicated Rack / VM Campus Server (Recommended for Production)
- Dedicated Windows host runs `CAMPUS-ONE-Server-Windows-x64` as a `SYSTEM` startup task (`scripts\install_windows_service.ps1`).
- Desktop workstations run `CampusOneDesktop.exe` strictly as LAN clients pointing to `http://<SERVER-IP>:8000` (or `https://campusone.univ.lan`).
- Android phones on campus Wi-Fi connect directly to the dedicated server over LAN.

---

## 2. Network & IP Configuration

1. **Assign Static IPv4 or DHCP Reservation:** On the server host (`Ethernet` / `LAN` adapter), reserve e.g. `192.168.10.50` (subnet mask, gateway, and local DNS per university IT policy). Never rely on changing dynamic DHCP leases.
2. **Verify Local LAN IPs on Host:**
   ```powershell
   Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' }
   ```
3. **Bind Host Setting (`config\server.env`):**
   - Set `CAMPUSONE_HOST=0.0.0.0` (accepts connections on all NICs, including LAN Wi-Fi/Ethernet and local loopback `127.0.0.1`) OR bind explicitly to the server's LAN IPv4 (e.g., `192.168.10.50`).
4. **Campus Wi-Fi Client Isolation Check:**
   - Ensure the university Wi-Fi / VLAN ACLs allow **Wireless Clients -> Server VLAN IP** on TCP `8000` (API) and optionally UDP `41234` (auto-discovery broadcasts). Enterprise "AP Client Isolation" blocking server subnet traffic will prevent Android phones from reaching the backend.

---

## 3. Windows Defender Firewall Requirements

Run as Administrator on the host running `campusone-server.exe`:
```powershell
.\scripts\configure_firewall.ps1 -ApiPort 8000 -DiscoveryPort 41234
```
Manual equivalent ports:
- **TCP Port `8000` (Inbound):** FastAPI REST API + document downloads (`CAMPUSONE_PORT`).
- **UDP Port `41234` (Inbound, Optional):** Zero-configuration UDP LAN discovery probes (`CAMPUSONE_LAN_DISCOVERY_PORT`). Disable via `CAMPUSONE_LAN_DISCOVERY_ENABLED=false` if IT mandates manual URL entry only.
- Note: Set the Windows network adapter profile to **Private** or **Domain** (not *Public*), as rules are scoped to `Private,Domain` by default for safety.

---

## 4. University LAN HTTPS (Native Institutional CA or Reverse Proxy)

Release Android APKs enforce HTTPS (`cleartextTrafficPermitted="false"` in `main/res/xml/network_security_config.xml`). Only debug builds allow cleartext HTTP for lab/developer testing.

### Option A — Native Offline Institutional CA & Uvicorn TLS (Zero External Proxy Required)
1. Generate an offline Institutional Root CA and SAN-enabled server certificate in `C:\CampusOneData\tls\` and update `config\server.env` automatically:
   ```powershell
   .\scripts\init_lan_tls.ps1 -SanIp "<SERVER-LAN-IP>" -UpdateEnv
   ```
2. Restart the server (`.\scripts\stop_server.ps1` then `.\scripts\start_server.ps1`); Uvicorn serves TLS directly and UDP LAN discovery (`41234`) advertises `https://<SERVER-LAN-IP>:<PORT>` URLs.
3. Distribute **only** `campus_root_ca.crt` (never `.key` files!) to clients:
   - **Windows Desktop:** Open **Settings -> Institution Root CA Certificate** -> select `campus_root_ca.crt`, verify `https://<SERVER-LAN-IP>:8000` with **Test Connection**, and save.
   - **Android Devices:** Transfer `campus_root_ca.crt` via USB/ADB/intranet and install via **Settings -> Security -> Encryption & credentials -> Install a certificate -> CA certificate**.

### Option B — Optional Campus Reverse Proxy (Caddy / Nginx / IIS)
If your university already operates an internal reverse proxy:
1. Bind `CAMPUSONE_HOST=127.0.0.1` and `CAMPUSONE_PORT=8000`.
2. Terminate HTTPS (`443`) using your institutional CA certificate installed on Android/Windows devices.
3. Restrict reverse proxy trust in `config\server.env`:
   ```ini
   CAMPUSONE_TRUST_PROXY_HEADERS=true
   CAMPUSONE_TRUSTED_PROXIES=["127.0.0.1"]
   ```

---

## 5. Connecting Desktop & Android Clients

- **Desktop Client:** Open **Settings -> Server Connection** -> enter `http://<SERVER-IP>:8000` (or `Discover on LAN`) -> **Test Connection** -> **Save**. Changing the Server URL automatically clears any active session from the previous server.
- **Android Client:** Open **Server Configuration** -> tap **Scan University LAN** (uses UDP `41234`) OR type `http://<SERVER-IP>:8000` -> tap **Verify & Save**. Switching server URLs wipes local tokens, encrypted offline outbox, and cached PDF previews automatically.

---

## 6. Operational Backup & Disaster Recovery SOP

All institutional state resides in `CAMPUSONE_DATA_DIR` (`C:\CampusOneData` by default):
- `campus_one.db` (+ `-wal` / `-shm`): Authoritative SQLite WAL database.
- `vault\uploads\`, `vault\generated\`: Student attachments and official QR-stamped PDFs.
- `backups\`: Verified SQLite online/CLI snapshots.
- `models\`: Trained `scikit-learn` `.joblib` classifiers and SHA-256 checksums.
- `logs\`: `backend.log`, `backend_host.log`, `desktop.log`.

### Scheduled / Manual Backup Procedure
- **Live Server (UI or CLI):**
  - Via Desktop **Server Control Center -> Clients & Backups -> Create Online Backup** + **Verify Selected Backup**.
  - Via Server CLI while running or stopped:
    ```powershell
    .\scripts\backup_database.ps1
    ```
- **Off-Box Copy:** Copy both `C:\CampusOneData\backups\*.db` AND `C:\CampusOneData\vault\` daily to an institutional NAS or encrypted offline drive.

### Database Recovery Procedure
1. Using Desktop UI (**Server Control Center -> Clients & Backups**): Select a verified backup and click **Restore Selected Backup** (automatically snapshots current state first, validates SHA-256 + `PRAGMA integrity_check`, restores atomically, and logs audit event).
2. Or offline CLI recovery (safe even if DB cannot boot API):
   ```powershell
   .\scripts\restore_database.ps1 -BackupPath "C:\CampusOneData\backups\<backup>.db"
   .\scripts\start_server.ps1
   .\scripts\health_check.ps1
   ```
3. Restore `vault\` files from your off-box copy alongside the SQLite restore so document download pointers match disk artifacts.

---

## Related Guides

- [Installation Guide](INSTALLATION_GUIDE.md)
- [Administrator Guide](ADMINISTRATOR_GUIDE.md)
- [Troubleshooting Guide](TROUBLESHOOTING_GUIDE.md)

