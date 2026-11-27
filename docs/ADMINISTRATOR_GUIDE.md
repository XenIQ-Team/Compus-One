# CAMPUS ONE — Institutional Administrator & Super Administrator Guide

---

## 1. Role Separation Overview

| Role | Scope of Authority |
| --- | --- |
| **Administrator** | Student & teacher directory + CSV user import, academic hierarchy/courses/enrollments, service catalog & PDF templates, paperwork queue review/approval/rejection/resubmit-requests, official PDF generation, announcements & scoped messaging, operational reporting. **Blocked** from editing Super Admin settings, role permissions, backups/restore, or server process control. |
| **Super Administrator** | Everything an Administrator can do **plus**: bootstrap account management, creating/suspending Administrators, editing RBAC role permissions (`Admins & Roles`), institutional settings, local CPU AI policy corpus & classifier retraining (`AI Assistant`), SQLite WAL diagnostics/checkpoint/integrity checks, online backup/verify/restore, and Server Control Center hosting (`Server Control`). |

---

## 2. Initial Super Administrator Setup

1. Ensure the backend server is initialized and running (`Server Control` or `scripts\start_server.ps1`).
2. Launch `CampusOneDesktop.exe` against the server URL.
3. Because the freshly migrated database contains no users, the login view prompts for **Bootstrap Super Administrator**:
   - Enter institutional ID (e.g., `SUP-001`), institutional email, full name, university display name, and a strong password (`>= 8` characters).
   - Store these credentials in your university's password vault immediately; public bootstrap closes permanently after the first Super Admin is created.

---

## 3. Setting Up the University Structure & Accounts

Configure records in order so foreign keys stay clean:
1. **Academics (`Academics` tab):**
   - Create **Faculties** -> **Departments** -> **Academic Programs** -> **Academic Terms** (set one active term) -> **Courses** -> **Teacher Assignments** -> **Student Enrollments**.
2. **Users, Students & Teachers (`Users`, `Students`, `Teachers` tabs):**
   - Create accounts individually OR batch-import users via **Import CSV**.
   - Use **Force Password Change** on provisional accounts and **Revoke Sessions** immediately if a staff device is lost or compromised.
   - Suspending an account (`status = suspended`) bumps `token_version` and invalidates all active Desktop & Android tokens immediately.

---

## 4. Configuring Document Services & Official PDF Templates

1. Open **Requests & Services -> Service Catalog**:
   - Define institutional document services (e.g., *Enrollment Certificate*, *School Attendance Attestation*, *Official Academic Transcript*, custom university certificates), SLA turnaround days, approval workflow requirements (`requires_teacher_endorsement`), cancellation permissions (`allow_student_cancel`), and dynamic intake form JSON fields.
2. **Official ReportLab PDF Templates:**
   - Associate or edit institutional letterhead header, signatory block, dynamic clause placeholders (strictly safe field whitelist—code execution in templates is blocked), and custom signature/stamp labels.
   - Every generated PDF embeds a unique document identifier, issue timestamp, SHA-256 vault checksum, and QR verification code verifiable at `/api/v1/documents/verify/{code}` (non-PII institutional confirmation only).

---

## 5. Processing Paperwork Requests

1. Open **Requests & Services -> Queue**:
   - Filter by status (`submitted`, `under_review`, `additional_info_required`, `approved`, `rejected`, `generated`, `completed`, `cancelled`).
   - Click a request to inspect applicant profile, dynamic form payload, uploaded attachments (scanned via PyMuPDF for safety), and full immutable timeline.
2. **Advisory Local CPU AI Triage (Optional):**
   - Click **Run AI Triage** or inspect confidence/completeness badges. **Reminder:** Local AI is strictly advisory (`advisory_only = true`); an administrator or teacher always decides approvals manually.
3. **Actions & Optimistic Concurrency:**
   - Move requests through `Under Review` -> `Additional Info Required` (adds note telling student what to fix) -> `Approve` or `Reject` (rationale required).
   - If another administrator modified the request concurrently, CAMPUS ONE detects the mismatch (`409 CONFLICT`) and asks you to refresh before applying changes.
   - On `Approved`, click **Generate Official PDF** -> **Preview PDF** (rendered natively via PyMuPDF bitmap into Qt without any web browser). Optionally mark `Completed` once delivered.

---

## 6. Institutional Announcements, Messaging & Unified Search

- **Announcements (`Notifications & Comms -> Announcements`):** Broadcast campus-wide, role-targeted, or course-targeted notices with optional pinning.
- **Scoped Messaging (`Notifications & Comms -> Messages`):** Exchange threaded messages with students and teachers regarding paperwork or course matters; unreadable threads trigger persistent alert counts on both Desktop and Android.
- **Global Search (`Ctrl+K`):** Searches users, requests, documents, and announcements filtered to your exact RBAC permissions.

---

## 7. Server Control, Backups, Audit Logs & Local AI Maintenance (Super Admin)

- **Server Control Center:**
  - Switch `Bind Interface` (`0.0.0.0` or LAN IP), `Port`, `Database & Storage Location`, and `Runtime Mode` (`Production (Recommended)`).
  - Use **Clients & Backups** tab to monitor active Desktop/Android devices (`IP`, platform, version, last seen), run `PRAGMA integrity_check` or `WAL Checkpoint`, **Create Online Backup**, **Verify Selected Backup** (recomputes SHA-256 + SQLite integrity check), and **Restore Selected Backup** (automatically takes a safety snapshot before restoring).
  - Inspect `backend.log` and `backend_host.log` live in **Server Logs**.
- **AI Assistant:** Manage institutional policy corpus entries (`policy_documents`), monitor CPU/RAM usage (`psutil`), and trigger local `scikit-learn` TF-IDF + LogisticRegression retraining cleanly on CPU.
- **Audit Logs:** Filter security, login, paperwork, document download, backup, and RBAC events by actor/action/date and export CSV for institutional compliance archives.

---

## Related Guides

- [Installation Guide](INSTALLATION_GUIDE.md)
- [LAN Deployment Guide](LAN_DEPLOYMENT_GUIDE.md)
- [Troubleshooting Guide](TROUBLESHOOTING_GUIDE.md)

