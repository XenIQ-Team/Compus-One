# CAMPUS ONE — Student & Teacher User Guide

This guide covers daily usage of the **CAMPUS ONE Android app** (and teacher/student workflows on **CAMPUS ONE Desktop** where applicable).

---

## 1. Connecting to Your University LAN Server (Android)

1. Connect your Android phone or tablet to your university's Wi-Fi network.
2. Launch **CAMPUS ONE**. On first use, you will see the **Server Configuration** screen.
3. Tap **Scan University LAN** to automatically find your campus server, OR type the server address given by your IT office (for example `http://192.168.10.50:8000` or `https://campusone.univ.lan`).
4. Tap **Verify & Save Server URL**. Once the connectivity check shows **Connected**, tap **Continue to Sign In**.
   > **Note:** Changing the Server URL later in Settings clears your current signed-in session and pending offline drafts so data from different servers never mixes.

---

## 2. Student Workflows

### Signing In & Dashboard
- Sign in with your institutional ID or university email and password.
- If your administrator flagged your account for password change, set a new personal password before accessing services.
- Your **Dashboard** displays active request counts, unread alerts/messages quick actions, and shortcuts to Document Services.

### Checking Courses & Academic Profile
- Open **Academics** to inspect your current program, enrolled courses, credits, and term details (scoped strictly to your own record).

### Requesting Official Documents
1. Open **Services** -> select an available service (for example *Enrollment Certificate* or *Academic Transcript*).
2. Optionally search policies/FAQs via the local AI **Ask / Search Policies & Services** bar at the top.
3. Complete the service's required fields, enter optional notes, and attach supporting PDF/image scans (`Attachments`).
4. Submit your request:
   - **Online:** Immediately submits with duplicate protection (`Idempotency-Key`) and shows confirmation.
   - **Offline (No University Wi-Fi):** CAMPUS ONE honestly warns you and offers **Save to Offline Outbox (Not Yet Submitted)**. Queued drafts do **not** count as submitted until you return to campus Wi-Fi and tap **Sync / Flush Outbox** inside **Requests**.

### Tracking Requests, Responding to Info Requests & Cancelling
- Open **Requests** to track live status:
  `Submitted` -> `Under Review` -> `Additional Info Required` (if staff need clarifications) -> `Approved` / `Rejected` -> `Generated` -> `Completed`.
- If staff request **Additional Information**, open the request, review the reviewer note, upload corrected files or comments, and tap **Resubmit**.
- Where institutional policy allows (`allow_student_cancel`), you may cancel pending requests cleanly.

### Downloading & Verifying Official PDFs
1. Open **Documents** once your request reaches `Generated` / `Completed` (or tap from Request Detail).
2. Tap **Download PDF** -> preview/open securely using Android's PDF viewer (`FileProvider`).
3. To verify any printed or digital CAMPUS ONE certificate, enter its verification code in **Verify Official Document** (confirms document authenticity and issue date).

### Notifications, Announcements & Messages
- Open **Notifications** (`Alerts` badge in bottom bar):
  - **Alerts tab:** Submission, status change, approval/rejection, additional-info, and PDF-ready notifications.
  - **Announcements tab:** University-wide and course announcements.
  - **Messages tab:** Private threaded conversations with campus administration or your enrolled course teachers.

---

## 3. Teacher Workflows

When signed in with a **Teacher** account on Android or Desktop:
- **My Courses & Rosters (`Academics`):** View only the courses assigned to you and enrolled students in those sections.
- **Scoped Academic Approvals (`Requests`):** For document services requiring teacher endorsement (`requires_teacher_endorsement`), review assigned students' requests and either **Endorse (Approve)** or **Return for Info**, or view status—without access to unrelated students or administrative controls.
- **Course Announcements & Student Messaging:** Publish course-scoped announcements and answer student questions inside **Messages**.
- **Privacy Boundary:** Teachers cannot access institutional user management, official student PDF downloads (`official_pdf`), database controls, or system settings.

---

## 4. Security & Account Settings

- Under **Profile / Settings**: switch **Light / Dark** theme, update phone contact info, **Change Password** (automatically signs out other active sessions cleanly), or **Sign Out** (wipes cached tokens, outbox items, and temporary downloaded PDF previews from the device).

