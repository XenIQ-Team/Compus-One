# REQUIREMENTS.md — CAMPUS ONE Functional & Non-Functional Requirements

> **Status:** `Prompt 1 Refined Specification (Not Implemented)`. Governed by [AGENTS.md](AGENTS.md). Every requirement listed below must be implemented with real persistence, validation, server-side RBAC, error handling, and automated tests—without inventing unsupported institutional policies.

---

## 1. Functional Requirements by Role

### 1.1 Authentication, Session & LAN Connectivity (All Roles)

| ID | Requirement | Modules | Target Clients |
| --- | --- | --- | --- |
| `FR-AUTH-01` | Authenticate users via institutional ID/email + password verified against Argon2id hashes; issue short-lived JWT access tokens and rotating opaque refresh tokens. | `M01`, `M03` | Backend, Desktop, Android |
| `FR-AUTH-02` | Enforce account lifecycle states (`active`, `suspended`, `locked`, `pending_reset`), login rate limiting, and explicit password change / forced initial password rotation. | `M01`, `M02` | Backend, Desktop, Android |
| `FR-AUTH-03` | Provide explicit LAN Server configuration on Android (host/IP, port, protocol, live `/health` probe, connection indicator) without ever assuming `localhost`. | `M17`, `M19` | Android |
| `FR-AUTH-04` | Record active client sessions (`desktop-windows`, `android`) with device ID, version, IP address, and last heartbeat for Server Control Center monitoring. | `M01`, `M17` | Backend, Desktop, Android |

### 1.2 Student Capabilities (Primary Android + Supported Flows)

| ID | Requirement | Modules | Target Clients |
| --- | --- | --- | --- |
| `FR-STU-01` | Access personal academic information: faculty, department, degree program, active academic term, enrolled courses, and course schedules. | `M04`, `M06` | Backend, Android |
| `FR-STU-02` | Submit administrative document requests selected from active `administrative_services` / `document_templates` with validated dynamic fields and optional attachments. | `M07`, `M08`, `M11` | Backend, Android |
| `FR-STU-03` | Track real-time request status lifecycle (`submitted`, `in_review`, `action_required`, `approved`, `rejected`, `issued`), view reviewer feedback, and resubmit corrections when `action_required`. | `M08`, `M11` | Backend, Android |
| `FR-STU-04` | Access and download authorized official PDFs generated for own approved/issued requests, preview them natively, and verify QR/code authenticity offline. | `M09`, `M10` | Backend, Android |
| `FR-STU-05` | Receive targeted notifications and institutional/course announcements with read/unread state tracking. | `M12` | Backend, Android |
| `FR-STU-06` | Manage personal profile (update editable contact preferences and password; institutional ID, role, and program enrollment remain read-only/admin-managed). | `M02`, `M04`, `M01` | Backend, Android |
| `FR-STU-07` | Search own requests, authorized documents, and local university policy guidance; message administration/assigned course staff within own scope. | `M12`, `M13`, `M14` | Backend, Android |

### 1.3 Teacher Capabilities (Android + Desktop Support)

| ID | Requirement | Modules | Target Clients |
| --- | --- | --- | --- |
| `FR-TCH-01` | Authenticate and access authorized academic information strictly scoped to `teacher_assignments` (assigned courses, schedules, and enrolled student rosters). | `M01`, `M05`, `M06`, `M04` | Backend, Android, Desktop |
| `FR-TCH-02` | Manage permitted student-related academic workflows within assigned courses (e.g., course-level academic notices and scoped student communication). | `M05`, `M06`, `M12` | Backend, Android, Desktop |
| `FR-TCH-03` | Review and process assigned student paperwork requests where teacher endorsement/review is authorized by the service definition (`endorse`, `return`, `reject` with rationale). | `M08`, `M11` | Backend, Android, Desktop |
| `FR-TCH-04` | Access relevant institutional information (academic calendar/terms, faculties, departments, official service definitions) and manage own teacher contact profile/password. | `M06`, `M07`, `M05`, `M01` | Backend, Android, Desktop |
| `FR-TCH-05` | Receive notifications on newly routed requests, messages, and institutional announcements. | `M12` | Backend, Android, Desktop |

### 1.4 Administrator Capabilities (Desktop Primary)

| ID | Requirement | Modules | Target Clients |
| --- | --- | --- | --- |
| `FR-ADM-01` | Manage students and teachers: create, search, filter, update, suspend accounts, and run validated CSV batch onboarding. | `M02`, `M04`, `M05`, `M14` | Backend, Desktop |
| `FR-ADM-02` | Manage academic and administrative records: courses, student enrollments, teacher assignments, and service definitions within active terms. | `M06`, `M04`, `M05`, `M07` | Backend, Desktop |
| `FR-ADM-03` | Manage administrative requests: triage, claim, review, return for action, approve, or reject with mandatory audit rationale and optional local AI triage guidance. | `M08`, `M11`, `M13` | Backend, Desktop |
| `FR-ADM-04` | Process institutional documents: configure document templates, generate official ReportLab PDFs with QR verification tokens, preview via PyMuPDF rendering, and verify codes. | `M07`, `M09`, `M10` | Backend, Desktop |
| `FR-ADM-05` | Monitor application activity and generate operational reports (request turnaround, volume by service/department, issuance counts, scoped audit log viewing, CSV/PDF report exports). | `M15`, `M16`, `M14` | Backend, Desktop |
| `FR-ADM-06` | Manage authorized operational system settings (document letterhead/footer metadata, active term defaults, notification/queue defaults—excluding RBAC, server binding, and backup/recovery). | `M19` | Backend, Desktop |
| `FR-ADM-07` | Publish campus/faculty/department/role-targeted announcements and manage institutional messaging threads. | `M12` | Backend, Desktop |

### 1.5 Super Administrator Capabilities (Desktop Exclusive Governance)

| ID | Requirement | Modules | Target Clients |
| --- | --- | --- | --- |
| `FR-SUP-01` | Manage administrative accounts (`admin` and `super_admin` user lifecycle, status changes, forced password resets). | `M02`, `M01` | Backend, Desktop |
| `FR-SUP-02` | Manage roles and permissions: inspect/configure granular role-permission mappings (`roles`, `permissions`, `role_permissions`) and enforce policy boundaries. | `M03`, `M16` | Backend, Desktop |
| `FR-SUP-03` | Configure institutional settings: faculties, departments, academic programs, academic terms, and global institutional/security settings. | `M06`, `M19` | Backend, Desktop |
| `FR-SUP-04` | Manage system-wide access: inspect active sessions across Desktop and Android, force-revoke refresh tokens/sessions, and lock compromised accounts. | `M01`, `M02`, `M17` | Backend, Desktop |
| `FR-SUP-05` | Monitor backend health and operate the **Server Control Center**: configure LAN NIC IP/port, start/stop detached FastAPI server, inspect CPU/memory/DB health and connected LAN clients. | `M17`, `M18` | Desktop, Backend |
| `FR-SUP-06` | Review, filter, and export immutable `audit_logs` (CSV/JSON) covering all security, administrative, and server lifecycle events. | `M16` | Backend, Desktop |
| `FR-SUP-07` | Manage database health (`WAL` checkpoint, integrity checks, migrations) and **backups & recovery** (create atomic SQLite + vault backups, verify checksums, execute guarded restore). | `M18`, `M20` | Backend, Desktop |
| `FR-SUP-08` | Manage local CPU `scikit-learn` AI models: trigger retraining, inspect offline precision/recall/F1 metrics, and activate/roll back model versions. | `M13` | Backend, Desktop |

---

## 2. Role × Module Functional Coverage Matrix (`M01`–`M20`)

| ID | Module | Student | Teacher | Administrator | Super Administrator |
| --- | --- | --- | --- | --- | --- |
| `M01` | Authentication | Login / Refresh / PW | Login / Refresh / PW | Login / Refresh / PW | Login / Session Revoke |
| `M02` | User Management | Own Profile (limited) | Own Profile (limited) | Students & Teachers | All Users incl. Admins |
| `M03` | Role & Permission Management | Read Own Role | Read Own Role | Read Roles | Full Role/Permission Config |
| `M04` | Student Records | Read Own Records | Read Course-Scoped | Full Student CRUD | Full Student CRUD |
| `M05` | Teacher Records | — | Read Own Assignments | Full Teacher CRUD | Full Teacher CRUD |
| `M06` | Academic Information | Read Own Courses/Terms | Read Assigned Courses | Courses & Enrollments | Hierarchy (Faculties/Terms) |
| `M07` | Administrative Services | Browse Active Services | Browse Active Services | Manage Services & Templates | Full Service Governance |
| `M08` | Document Requests | Create / Read Own | Read Assigned Scope | Read / Triage Queue | Full Queue Access |
| `M09` | Document Generation | — | — | Generate / Preview PDF | Generate / Preview PDF |
| `M10` | Document Verification | Verify Own / QR Lookup | Verify Lookup | Full Verification | Full Verification |
| `M11` | Request Workflows | Submit / Resubmit Own | Endorse / Return Scoped | Approve / Reject / Issue | Override / Full Lifecycle |
| `M12` | Notifications | Receive / Read / Msg | Receive / Course Notice / Msg | Broadcast / Respond | Broadcast / System Alerts |
| `M13` | Local AI Services | Policy Search | Policy Search | Triage & Duplicate Hints | Retrain / Evaluate / Activate |
| `M14` | Search | Scoped Own Search | Scoped Course Search | Operational Global Search | Full System & Audit Search |
| `M15` | Reporting | — | Course Roster Summary | Operational Reports & Export | Institutional Reports & Export |
| `M16` | Audit Logs | — | — | Scoped Activity View | Full Review & Export |
| `M17` | Server Management | Health Probe (Android) | Health Probe (Android) | View Status | Start/Stop/Bind/Monitor LAN |
| `M18` | Database Management | — | — | — | WAL / Integrity / Migrations |
| `M19` | Configuration | Client LAN URL / Theme | Client LAN URL / Theme | Operational Settings | Institutional & Security Config |
| `M20` | Backup & Recovery | — | — | — | Create / Verify / Restore |

---

## 3. Non-Functional Requirements

| ID | Category | Requirement |
| --- | --- | --- |
| `NFR-01` | **Offline & LAN Autonomy** | 100% of core institutional features MUST operate with zero internet access on a university LAN. |
| `NFR-02` | **Decoupled Availability** | Closing the Desktop GUI MUST NOT terminate an active background/service-mode FastAPI server serving Android LAN clients. |
| `NFR-03` | **Native Stack Purity** | Zero web apps, zero PWAs, zero WebViews (`QtWebEngine`/`WebView`), zero React/Electron/Next.js, zero external paid AI APIs. |
| `NFR-04` | **Design Fidelity** | Both Desktop and Android MUST faithfully implement the Vercel `ui-sdk` visual tokens, typography, spacing, states, and motion rules defined in [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md). |
| `NFR-05` | **Accessibility** | Meet WCAG 2.1 AA contrast (`>= 4.5:1` text, `>= 3:1` borders/focus/controls), full keyboard navigation on Desktop, `>= 48dp` touch targets on Android, and screen-reader semantics. |
| `NFR-06` | **Performance (CPU-Only)** | Standard API reads `< 150ms` p95 on LAN; PDF generation `< 1.5s`; local AI inference `< 100ms` per request on standard CPU without GPU. |
| `NFR-07` | **Data Integrity** | SQLite WAL mode (`THREADSAFE=1`) with foreign keys enforced, transactional state transitions, and verified atomic backups. |
| `NFR-08` | **Security & Privacy** | Strict server-side RBAC, student record isolation, magic-byte file validation, path-traversal protection, immutable audit logging. |
| `NFR-09` | **Maintainability & Testing** | Automated `pytest` backend tests, `pytest-qt` desktop widget/flow tests, and Kotlin/Compose unit/UI tests required for every phase. |
| `NFR-10` | **Packaging** | Standalone Windows `.exe` via PyInstaller (Desktop + Server) and installable signed `.apk` via Gradle (Android). |
