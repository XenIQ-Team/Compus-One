"""Full System Integration & Functional Completion Tests: Scenarios A-F, Messaging, and Backup Restore."""

from __future__ import annotations

import hashlib

import pymupdf
from fastapi.testclient import TestClient

from tests.conftest import bearer, bootstrap_super_admin


def _login(client: TestClient, identifier: str, password: str, *, platform: str = "desktop-windows") -> dict:
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "identifier": identifier,
            "password": password,
            "device_id": f"dev-{identifier}-{platform}",
            "platform": platform,
            "app_version": "0.9.0",
        },
    )
    assert resp.status_code == 200, resp.text
    return dict(resp.json())


def test_scenarios_a_through_f_end_to_end(client: TestClient) -> None:
    """Exercise Scenarios A-F cleanly against shared FastAPI + SQLite backend."""
    # Setup: Super Admin provisions institutional hierarchy, courses, student, unassigned student, teacher, service
    sup = bootstrap_super_admin(client)
    sup_hdr = bearer(sup["access_token"])

    fac = client.post("/api/v1/academics/faculties", headers=sup_hdr, json={"code": "SCI", "name": "Science"}).json()
    dept = client.post(
        "/api/v1/academics/departments",
        headers=sup_hdr,
        json={"faculty_id": fac["id"], "code": "CS", "name": "Computer Science"},
    ).json()
    prog = client.post(
        "/api/v1/academics/programs",
        headers=sup_hdr,
        json={"department_id": dept["id"], "code": "BSCS", "name": "B.Sc. CS", "degree_level": "Bachelor"},
    ).json()
    term = client.post(
        "/api/v1/academics/terms",
        headers=sup_hdr,
        json={"code": "2026F", "name": "Fall 2026", "start_date": "2026-09-01", "end_date": "2027-01-15", "is_active": True},
    ).json()
    course_a = client.post(
        "/api/v1/academics/courses",
        headers=sup_hdr,
        json={"department_id": dept["id"], "term_id": term["id"], "code": "CS101", "title": "Algorithms", "credits": 4},
    ).json()
    course_b = client.post(
        "/api/v1/academics/courses",
        headers=sup_hdr,
        json={"department_id": dept["id"], "term_id": term["id"], "code": "CS202", "title": "Databases", "credits": 3},
    ).json()

    stu_a = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "STU-A",
            "email": "stua@campusone.local",
            "full_name": "Alice Student",
            "role": "student",
            "password": "Password123!",
            "status": "active",
            "must_change_password": False,
            "student_profile": {"student_number": "S-A", "program_id": prog["id"], "admission_year": 2026},
        },
    ).json()
    stu_b = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "STU-B",
            "email": "stub@campusone.local",
            "full_name": "Bob Unassigned",
            "role": "student",
            "password": "Password123!",
            "status": "active",
            "must_change_password": False,
            "student_profile": {"student_number": "S-B", "program_id": prog["id"], "admission_year": 2026},
        },
    ).json()
    tch = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "TCH-A",
            "email": "tcha@campusone.local",
            "full_name": "Prof. Ada",
            "role": "teacher",
            "password": "Password123!",
            "status": "active",
            "must_change_password": False,
            "teacher_profile": {"employee_number": "E-A", "department_id": dept["id"], "academic_rank": "Professor"},
        },
    ).json()
    client.post(
        "/api/v1/academics/enrollments",
        headers=sup_hdr,
        json={"student_id": stu_a["id"], "course_id": course_a["id"], "status": "enrolled"},
    )
    client.post(
        "/api/v1/academics/enrollments",
        headers=sup_hdr,
        json={"student_id": stu_b["id"], "course_id": course_b["id"], "status": "enrolled"},
    )
    client.post(
        "/api/v1/academics/teacher-assignments",
        headers=sup_hdr,
        json={"teacher_id": tch["id"], "course_id": course_a["id"], "assignment_role": "lead"},
    )

    tpl = client.post(
        "/api/v1/templates",
        headers=sup_hdr,
        json={
            "slug": "enr-cert",
            "title": "Enrollment Certificate",
            "form_schema": {"fields": ["reason"]},
            "pdf_layout_config": {"document_heading": "Certificate of Active Enrollment", "include_courses_table": True},
        },
    ).json()
    svc = client.post(
        "/api/v1/services",
        headers=sup_hdr,
        json={
            "code": "CERT-ENR",
            "title": "Certificate of Enrollment",
            "category": "Certificates",
            "template_id": tpl["id"],
            "requires_teacher_endorsement": True,
            "sla_hours": 48,
        },
    ).json()

    # Scenario F: Super Administrator creates an administrative account and assigns permissions
    new_admin = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "ADM-002",
            "email": "admin2@campusone.local",
            "full_name": "Clara Registrar",
            "role": "admin",
            "password": "AdminPassword123!",
            "status": "active",
            "must_change_password": False,
            "admin_profile": {"staff_number": "STF-002", "office_unit": "Registrar Office"},
        },
    )
    assert new_admin.status_code == 201, new_admin.text
    _ = new_admin.json()

    roles = client.get("/api/v1/roles", headers=sup_hdr).json()
    admin_role = next(r for r in roles if r["slug"] == "admin")
    perms_update = client.put(
        f"/api/v1/roles/{admin_role['id']}/permissions",
        headers=sup_hdr,
        json={"permission_codes": sorted(set(admin_role["permissions"]))},
    )
    assert perms_update.status_code == 200, perms_update.text

    adm_login = _login(client, "ADM-002", "AdminPassword123!")
    adm_hdr = bearer(adm_login["access_token"])
    # Admin cannot access Super Admin-only controls
    assert client.get("/api/v1/permissions", headers=adm_hdr).status_code == 403
    assert (
        client.put(
            f"/api/v1/roles/{admin_role['id']}/permissions",
            headers=adm_hdr,
            json={"permission_codes": []},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/admins", headers=adm_hdr).status_code == 403
    assert client.get("/api/v1/system/backups", headers=adm_hdr).status_code == 403
    assert client.get("/api/v1/system/database/status", headers=adm_hdr).status_code == 403

    # Scenario A: Student logs in (Android platform), lists services, submits requests, receives confirmation
    stu_login = _login(client, "STU-A", "Password123!", platform="android")
    stu_hdr = bearer(stu_login["access_token"])
    svcs = client.get("/api/v1/services", headers=stu_hdr, params={"active_only": True}).json()
    assert any(s["id"] == svc["id"] for s in svcs)

    req_res = client.post(
        "/api/v1/requests",
        headers={**stu_hdr, "Idempotency-Key": "scen-a-req-1"},
        json={
            "service_id": svc["id"],
            "course_id": course_a["id"],
            "assigned_teacher_id": tch["id"],
            "priority": "high",
            "payload": {"reason": "Embassy Visa Filing"},
        },
    )
    assert req_res.status_code == 201, req_res.text
    req_a = req_res.json()
    assert req_a["status"] == "submitted"

    # Attach real 1-page supporting PDF (passes PyMuPDF validation)
    tmp_pdf = pymupdf.open()
    page = tmp_pdf.new_page()
    page.insert_text((72, 72), "Student Identity Verification Document")
    valid_pdf_bytes = tmp_pdf.tobytes()
    tmp_pdf.close()
    att = client.post(
        f"/api/v1/requests/{req_a['id']}/attachments",
        headers=stu_hdr,
        files={"file": ("passport_id.pdf", valid_pdf_bytes, "application/pdf")},
    )
    assert att.status_code == 201, att.text

    # Also submit a second request from STU-B for rejection branch & unassigned teacher scope verification
    stu_b_login = _login(client, "STU-B", "Password123!", platform="android")
    stu_b_hdr = bearer(stu_b_login["access_token"])
    req_b = client.post(
        "/api/v1/requests",
        headers=stu_b_hdr,
        json={"service_id": svc["id"], "course_id": course_b["id"], "priority": "normal", "payload": {"reason": "Duplicate"}},
    ).json()

    # Scenario E: Teacher accesses ONLY authorized academic information & scoped requests
    tch_login = _login(client, "TCH-A", "Password123!")
    tch_hdr = bearer(tch_login["access_token"])
    tch_students = client.get("/api/v1/students", headers=tch_hdr).json()
    assert [s["user"]["id"] for s in tch_students] == [stu_a["id"]]
    tch_courses = client.get("/api/v1/academics/courses", headers=tch_hdr).json()
    assert [c["id"] for c in tch_courses] == [course_a["id"]]
    tch_reqs = client.get("/api/v1/requests", headers=tch_hdr).json()["items"]
    assert [r["id"] for r in tch_reqs] == [req_a["id"]]

    # Teacher blocked from unassigned student, unassigned course request, and admin controls
    assert client.get(f"/api/v1/requests/{req_b['id']}", headers=tch_hdr).status_code == 403
    assert client.get("/api/v1/users", headers=tch_hdr).status_code == 403
    assert client.get("/api/v1/audit-logs", headers=tch_hdr).status_code == 403

    # Teacher endorses scoped request
    endorsed = client.post(
        f"/api/v1/requests/{req_a['id']}/transition",
        headers=tch_hdr,
        json={"to_status": "in_review", "rationale": "Active attendance confirmed."},
    )
    assert endorsed.status_code == 200 and endorsed.json()["status"] == "in_review"

    # Scenario B: Administrator receives requests, runs advisory AI triage, approves req_a and rejects req_b
    triage = client.post(f"/api/v1/ai/triage/{req_a['id']}", headers=adm_hdr).json()
    assert triage["advisory_only"] is True
    assert client.get(f"/api/v1/requests/{req_a['id']}", headers=adm_hdr).json()["status"] == "in_review"

    approved = client.post(
        f"/api/v1/requests/{req_a['id']}/transition",
        headers=adm_hdr,
        json={
            "to_status": "approved",
            "rationale": "Verified by Registrar.",
            "expected_updated_at": endorsed.json()["updated_at"],
        },
    )
    assert approved.status_code == 200 and approved.json()["status"] == "approved"

    rejected = client.post(
        f"/api/v1/requests/{req_b['id']}/transition",
        headers=adm_hdr,
        json={"to_status": "rejected", "rationale": "Duplicate submission for current term."},
    )
    assert rejected.status_code == 200 and rejected.json()["status"] == "rejected"

    # Scenario C: Approved document is generated and stored in vault
    gen = client.post(f"/api/v1/requests/{req_a['id']}/generate-pdf", headers=adm_hdr)
    assert gen.status_code == 201, gen.text
    doc = gen.json()
    assert doc["kind"] == "official_pdf"
    assert doc["verification_code"].startswith("VER-")

    insp = client.get(f"/api/v1/documents/{doc['id']}/inspect", headers=adm_hdr).json()
    assert insp["integrity_verified"] is True and insp["pdf_valid"] is True
    ver = client.get(f"/api/v1/documents/verify/{doc['verification_code']}").json()
    assert ver["valid"] is True and ver["document_status"] == "authentic"

    # Teacher cannot download official_pdf (Scenario E confidentiality rule)
    assert client.get(f"/api/v1/documents/{doc['id']}/download", headers=tch_hdr).status_code == 403

    # Scenario D: Student receives notification and retrieves authorized PDF
    sync = client.get("/api/v1/sync/status", headers=stu_hdr).json()
    assert sync["unread_notifications"] >= 2
    notifs = client.get("/api/v1/notifications", headers=stu_hdr).json()["items"]
    assert any("document" in n["kind"] or "approved" in n["body"].lower() or "issued" in n["title"].lower() for n in notifs)

    stu_docs = client.get("/api/v1/documents", headers=stu_hdr, params={"kind": "official_pdf"}).json()
    assert any(d["id"] == doc["id"] for d in stu_docs)
    dl = client.get(f"/api/v1/documents/{doc['id']}/download", headers=stu_hdr)
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF-")
    assert hashlib.sha256(dl.content).hexdigest() == doc["sha256_hex"]

    # Admin marks request completed -> verify report counts completed as processed/issued
    comp = client.post(
        f"/api/v1/requests/{req_a['id']}/transition",
        headers=adm_hdr,
        json={"to_status": "completed", "rationale": "Retrieved by student."},
    )
    assert comp.status_code == 200
    rep = client.get("/api/v1/reports/requests", headers=adm_hdr).json()
    svc_row = next(s for s in rep["by_service"] if s["service_id"] == svc["id"])
    assert svc_row["approved_or_issued"] == 1
    assert svc_row["rejected"] == 1


def test_scoped_threaded_messaging_and_rbac(client: TestClient) -> None:
    """Verify M12 threaded messaging, notifications, sync cursor, and strict RBAC scope checks."""
    sup = bootstrap_super_admin(client)
    sup_hdr = bearer(sup["access_token"])

    fac = client.post("/api/v1/academics/faculties", headers=sup_hdr, json={"code": "ENG", "name": "Engineering"}).json()
    dept = client.post(
        "/api/v1/academics/departments",
        headers=sup_hdr,
        json={"faculty_id": fac["id"], "code": "EE", "name": "Electrical"},
    ).json()
    prog = client.post(
        "/api/v1/academics/programs",
        headers=sup_hdr,
        json={"department_id": dept["id"], "code": "BSEE", "name": "B.Sc. EE", "degree_level": "Bachelor"},
    ).json()
    term = client.post(
        "/api/v1/academics/terms",
        headers=sup_hdr,
        json={"code": "2026F", "name": "Fall 2026", "start_date": "2026-09-01", "end_date": "2027-01-15", "is_active": True},
    ).json()
    course = client.post(
        "/api/v1/academics/courses",
        headers=sup_hdr,
        json={"department_id": dept["id"], "term_id": term["id"], "code": "EE101", "title": "Circuits", "credits": 3},
    ).json()

    s1 = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "STU-1",
            "email": "s1@campusone.local",
            "full_name": "Student One",
            "role": "student",
            "password": "Password123!",
            "status": "active",
            "must_change_password": False,
            "student_profile": {"student_number": "S1", "program_id": prog["id"], "admission_year": 2026},
        },
    ).json()
    s2 = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "STU-2",
            "email": "s2@campusone.local",
            "full_name": "Student Two",
            "role": "student",
            "password": "Password123!",
            "status": "active",
            "must_change_password": False,
            "student_profile": {"student_number": "S2", "program_id": prog["id"], "admission_year": 2026},
        },
    ).json()
    t1 = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "TCH-1",
            "email": "t1@campusone.local",
            "full_name": "Assigned Prof",
            "role": "teacher",
            "password": "Password123!",
            "status": "active",
            "must_change_password": False,
        },
    ).json()
    t2 = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "TCH-2",
            "email": "t2@campusone.local",
            "full_name": "Unassigned Prof",
            "role": "teacher",
            "password": "Password123!",
            "status": "active",
            "must_change_password": False,
        },
    ).json()
    client.post(
        "/api/v1/academics/enrollments",
        headers=sup_hdr,
        json={"student_id": s1["id"], "course_id": course["id"]},
    )
    client.post(
        "/api/v1/academics/teacher-assignments",
        headers=sup_hdr,
        json={"teacher_id": t1["id"], "course_id": course["id"]},
    )

    s1_hdr = bearer(_login(client, "STU-1", "Password123!", platform="android")["access_token"])
    s2_hdr = bearer(_login(client, "STU-2", "Password123!", platform="android")["access_token"])
    t1_hdr = bearer(_login(client, "TCH-1", "Password123!")["access_token"])

    # Student 1 contacts: includes Super Admin and assigned Teacher t1, excludes s2 and unassigned t2
    contacts = client.get("/api/v1/messages/contacts", headers=s1_hdr).json()
    contact_ids = {c["id"] for c in contacts}
    assert sup["user"]["id"] in contact_ids
    assert t1["id"] in contact_ids
    assert s2["id"] not in contact_ids
    assert t2["id"] not in contact_ids

    # Student 1 cannot message Student 2 or unassigned Teacher 2
    assert (
        client.post("/api/v1/messages/threads", headers=s1_hdr, json={"recipient_id": s2["id"], "body": "Hi"}).status_code
        == 403
    )
    assert (
        client.post("/api/v1/messages/threads", headers=s1_hdr, json={"recipient_id": t2["id"], "body": "Hi"}).status_code
        == 403
    )

    # Student 1 starts thread with Assigned Teacher t1
    thr = client.post(
        "/api/v1/messages/threads",
        headers=s1_hdr,
        json={"recipient_id": t1["id"], "body": "Can you advise on EE101 lab clearance?"},
    )
    assert thr.status_code == 201, thr.text
    tid = thr.json()["thread_id"]

    # Teacher sees unread message count in /sync/status and replies
    t1_sync = client.get("/api/v1/sync/status", headers=t1_hdr).json()
    assert t1_sync["unread_messages"] == 1

    # Uninvolved student 2 cannot inspect or reply to thread
    assert client.get(f"/api/v1/messages/threads/{tid}", headers=s2_hdr).status_code == 403
    assert client.post(f"/api/v1/messages/threads/{tid}/reply", headers=s2_hdr, json={"body": "Sneak"}).status_code == 403

    # Teacher marks read & replies -> Student 1 sees reply
    assert client.post(f"/api/v1/messages/threads/{tid}/read", headers=t1_hdr).json()["marked_count"] == 1
    assert client.get("/api/v1/sync/status", headers=t1_hdr).json()["unread_messages"] == 0

    rep = client.post(f"/api/v1/messages/threads/{tid}/reply", headers=t1_hdr, json={"body": "Cleared for Thursday lab."})
    assert rep.status_code == 201
    s1_threads = client.get("/api/v1/messages/threads", headers=s1_hdr).json()
    assert len(s1_threads) == 1 and s1_threads[0]["unread_count"] == 1 and s1_threads[0]["message_count"] == 2


def test_guarded_backup_verify_and_restore(client: TestClient) -> None:
    """Super Admin backup -> mutate state -> verify -> restore reverts state cleanly with safety snapshot."""
    sup = bootstrap_super_admin(client)
    sup_hdr = bearer(sup["access_token"])

    # Create pre-mutation backup
    b_res = client.post("/api/v1/system/backups", headers=sup_hdr)
    assert b_res.status_code == 201, b_res.text
    backup_id = b_res.json()["id"]

    ver_res = client.post(f"/api/v1/system/backups/{backup_id}/verify", headers=sup_hdr)
    assert ver_res.status_code == 200 and ver_res.json()["status"] == "verified"

    # Mutate live database after backup
    client.post(
        "/api/v1/academics/faculties",
        headers=sup_hdr,
        json={"code": "TEMP", "name": "Transient Post-Backup Faculty"},
    )
    assert len(client.get("/api/v1/academics/faculties", headers=sup_hdr).json()) == 1

    # Restore backup -> creates pre-restore snapshot, restores pre-mutation DB, records audit event
    rest = client.post(f"/api/v1/system/backups/{backup_id}/restore", headers=sup_hdr)
    assert rest.status_code == 200, rest.text
    rdata = rest.json()
    assert rdata["restored_backup_id"] == backup_id
    assert rdata["pre_restore_backup_id"] != backup_id

    # Post-backup mutation reverted, integrity OK, both backup records tracked, audit logged
    assert client.get("/api/v1/academics/faculties", headers=sup_hdr).json() == []
    assert client.post("/api/v1/system/database/integrity-check", headers=sup_hdr).json()["ok"] is True
    backups = client.get("/api/v1/system/backups", headers=sup_hdr).json()
    assert {b["id"] for b in backups} >= {backup_id, rdata["pre_restore_backup_id"]}
    audits = client.get("/api/v1/audit-logs", headers=sup_hdr, params={"action": "backup.restored"}).json()["items"]
    assert len(audits) == 1
