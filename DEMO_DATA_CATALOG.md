# CAMPUS ONE — Demo Dataset Catalog (`Northbridge Institute of Technology (DEMO)`)

- **Institution Name:** `Northbridge Institute of Technology (DEMO)`
- **Contact Email:** `registrar@northbridge-demo.edu`
- **Dataset Version:** `1.0.0`
- **Source Definition:** [backend/app/demo/dataset.py](file:///c:/Projects/CAMPUS%20ONE/backend/app/demo/dataset.py) & [backend/app/demo/seeder.py](file:///c:/Projects/CAMPUS%20ONE/backend/app/demo/seeder.py)

---

## 1. Seeded Record Inventory

| Entity | Count | Details |
| --- | --- | --- |
| System Demo Marker Settings | `5` | `institution.name`, `institution.contact_email`, `system.demo_mode`, `system.demo_dataset_version`, `auth.self_registration_enabled` |
| Faculties | `3` | `FENG`, `FSCI`, `FBUS` |
| Departments | `5` | `CS`, `EE`, `MATH`, `BIO`, `MGT` |
| Academic Programs | `5` | `BS-CS`, `MS-SE`, `BS-EE`, `BS-DS`, `BA-FIN` |
| Academic Terms | `2` | `2025-2026-S2` (inactive), `2026-2027-S1` (active Fall 2026) |
| Courses (with JSON Schedules) | `8` | `CS-301`, `CS-210`, `CS-412`, `EE-205`, `EE-310`, `MATH-204`, `MGT-220`, `CS-190` |
| Demo Users (with Role Profiles) | `17` | `1` `super_admin`, `2` `admin`, `4` `teacher`, `10` `student` |
| Teacher Course Assignments | `9` | Covers lead & assistant roles across all 8 courses |
| Student Course Enrollments | `28` | `27` `enrolled` + `1` `completed` (`STU-DEMO-01` / `CS-190`) |
| Document PDF Templates | `5` | Enrollment Certificate, Attendance Attestation, Transcript Extract, Internship Endorsement, Scholarship Standing |
| Administrative Services | `6` | `CERT-ENROLL`, `ATT-CLASS`, `REC-TRANSCRIPT`, `REC-STANDING`, `INT-ENDORSE`, `FIN-SCHOLAR` |
| Paperwork Requests | `14` | `REQ-DEMO-2026-001` through `REQ-DEMO-2026-014`, covering **all 8 workflow statuses** (`36` status history rows) |
| Stored Vault PDFs | `9` | `4` ReportLab Official QR PDFs (`VER-DEMO-0001`..`0004`) + `5` PyMuPDF-valid PDF attachments |
| Announcements | `6` | `2` `campus`, `2` `role` (`student`, `teacher`), `2` `course` (`CS-301`, `EE-205`) |
| Message Threads / Messages | `4` / `7` | Contextual threads linked to `REQ-DEMO-2026-005`, `006`, `009` plus Faculty–Admin coordination |
| Notifications | `17` | Persistent unread request-state, endorsement, announcement, and message alerts across active demo actors |
| AI Policy Corpus Documents | `6` | Institutional regulations indexed for offline TF-IDF search |
| Local CPU AI Model Runs | `2` | `request_categorizer` (`status="ready"`) & `document_classifier` (`status="ready"`) |
| Sample AI Triage Predictions | `1` | Pre-computed advisory triage prediction on `REQ-DEMO-2026-012` |
| Audit Log Events | `4` | Includes `demo.dataset.initialized` (`3` initial role/demo seed & `1` backup verify audit records) |
| Verified Online SQLite Backups | `1` | Pre-created backup inside `data_demo/backups/`, verified via `verify_backup` |

---

## 2. Courses & Weekly Timetables

| Code | Title | Dept | Term | Credits | Schedule (`days` / `time` / `room` / `type`) |
| --- | --- | --- | --- | --- | --- |
| `CS-301` | Distributed Systems & LAN Architecture | `CS` | `2026-2027-S1` | 4 | Mon, Wed · 09:00-10:30 · `ENG-204` (Lecture + Lab) |
| `CS-210` | Database Internals & Transaction Processing | `CS` | `2026-2027-S1` | 4 | Tue, Thu · 10:45-12:15 · `ENG-112` (Lecture) |
| `CS-412` | Applied Machine Learning on Edge CPUs | `CS` | `2026-2027-S1` | 3 | Wed, Fri · 14:00-15:30 · `LAB-301` (Seminar) |
| `EE-205` | Digital Logic & Embedded Microcontrollers | `EE` | `2026-2027-S1` | 4 | Mon, Thu · 13:30-15:00 · `ELEC-108` (Lecture + Lab) |
| `EE-310` | Campus Wireless & Industrial Telemetry | `EE` | `2026-2027-S1` | 3 | Tue · 15:30-17:30 · `ELEC-202` (Lab) |
| `MATH-204` | Linear Optimization & Statistical Inference | `MATH` | `2026-2027-S1` | 3 | Mon, Wed · 11:00-12:30 · `SCI-105` (Lecture) |
| `MGT-220` | Institutional Operations & Governance | `MGT` | `2026-2027-S1` | 3 | Fri · 09:30-12:00 · `BUS-301` (Workshop) |
| `CS-190` | Foundations of Operating Systems (Prior Term) | `CS` | `2025-2026-S2` | 4 | Tue, Thu · 08:30-10:00 · `ENG-101` (Completed) |

---

## 3. Administrative Services & Templates

| Service Code | Title | Category | Teacher Endorsement | SLA | Template Slug |
| --- | --- | --- | --- | --- | --- |
| `CERT-ENROLL` | Enrollment Verification Certificate | `enrollment` | No | 24h | `demo-enrollment-certificate` |
| `ATT-CLASS` | Course Attendance Attestation | `enrollment` | **Yes** | 48h | `demo-attendance-attestation` |
| `REC-TRANSCRIPT` | Interim Academic Transcript Extract | `academic_records` | No | 48h | `demo-official-transcript` |
| `REC-STANDING` | Academic Standing Verification | `academic_records` | No | 48h | `demo-scholarship-standing` |
| `INT-ENDORSE` | Industrial Internship Endorsement | `internship` | **Yes** | 72h | `demo-internship-endorsement` |
| `FIN-SCHOLAR` | Scholarship Renewal Attestation | `financial_aid` | No | 36h | `demo-scholarship-standing` |

---

## 4. Paperwork Requests (`14` Cases Across All `8` Statuses)

| Ref Code | Service | Student | Course | Priority | Status | Official PDF / Attachment |
| --- | --- | --- | --- | --- | --- | --- |
| `REQ-DEMO-2026-001` | `CERT-ENROLL` | `STU-DEMO-01` | `CS-301` | `high` | `issued` | `VER-DEMO-0001` + `housing_renewal_notice.pdf` |
| `REQ-DEMO-2026-002` | `CERT-ENROLL` | `STU-DEMO-02` | `CS-210` | `normal` | `completed` | `VER-DEMO-0002` |
| `REQ-DEMO-2026-003` | `ATT-CLASS` | `STU-DEMO-04` | `EE-205` | `normal` | `issued` | `VER-DEMO-0003` (Endorsed by `TCH-DEMO-03`) |
| `REQ-DEMO-2026-004` | `CERT-ENROLL` | `STU-DEMO-06` | `MATH-204` | `urgent` | `issued` | `VER-DEMO-0004` + `visa_appointment_slip.pdf` |
| `REQ-DEMO-2026-005` | `ATT-CLASS` | `STU-DEMO-01` | `CS-301` | `normal` | `submitted` | Pending `TCH-DEMO-01` endorsement |
| `REQ-DEMO-2026-006` | `REC-TRANSCRIPT` | `STU-DEMO-01` | `CS-210` | `high` | `action_required` | `exchange_nomination_draft.pdf` |
| `REQ-DEMO-2026-007` | `REC-TRANSCRIPT` | `STU-DEMO-03` | `CS-412` | `normal` | `approved` | `fellowship_checklist.pdf` (Ready for Registrar PDF issuance) |
| `REQ-DEMO-2026-008` | `REC-STANDING` | `STU-DEMO-07` | `CS-210` | `normal` | `in_review` | Under `ADM-DEMO-02` review |
| `REQ-DEMO-2026-009` | `INT-ENDORSE` | `STU-DEMO-02` | `CS-301` | `high` | `submitted` | `coop_offer_aether.pdf` (Pending `TCH-DEMO-01`) |
| `REQ-DEMO-2026-010` | `INT-ENDORSE` | `STU-DEMO-05` | `EE-310` | `normal` | `in_review` | Endorsed by `TCH-DEMO-03`, with `ADM-DEMO-02` |
| `REQ-DEMO-2026-011` | `INT-ENDORSE` | `STU-DEMO-10` | `CS-412` | `normal` | `action_required` | `TCH-DEMO-01` requested signed host letter |
| `REQ-DEMO-2026-012` | `FIN-SCHOLAR` | `STU-DEMO-09` | `MATH-204` | `urgent` | `submitted` | Pre-scored by Local AI triage |
| `REQ-DEMO-2026-013` | `FIN-SCHOLAR` | `STU-DEMO-08` | `MGT-220` | `normal` | `rejected` | Ineligible due to `probation` standing |
| `REQ-DEMO-2026-014` | `FIN-SCHOLAR` | `STU-DEMO-03` | `CS-412` | `low` | `cancelled` | Cancelled by requester |
