"""Tests for enrollments/assignments read, requests workflow, notifications, reports, and search."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import bearer, bootstrap_super_admin


def _login(client: TestClient, identifier: str, password: str) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password, "platform": "desktop-windows"},
    )
    assert resp.status_code == 200, resp.text
    return str(resp.json()["access_token"])


def _seed_academic_and_users(client: TestClient, super_token: str) -> dict[str, str]:
    headers = bearer(super_token)
    fac = client.post("/api/v1/academics/faculties", headers=headers, json={"code": "ENG", "name": "Engineering"})
    assert fac.status_code == 201, fac.text
    dept = client.post(
        "/api/v1/academics/departments",
        headers=headers,
        json={"faculty_id": fac.json()["id"], "code": "CS", "name": "Computer Science"},
    )
    assert dept.status_code == 201, dept.text
    prog = client.post(
        "/api/v1/academics/programs",
        headers=headers,
        json={"department_id": dept.json()["id"], "code": "BSCS", "name": "B.Sc. Computer Science", "degree_level": "Bachelor"},
    )
    assert prog.status_code == 201, prog.text
    term = client.post(
        "/api/v1/academics/terms",
        headers=headers,
        json={"code": "2026F", "name": "Fall 2026", "start_date": "2026-09-01", "end_date": "2027-01-15", "is_active": True},
    )
    assert term.status_code == 201, term.text
    course1 = client.post(
        "/api/v1/academics/courses",
        headers=headers,
        json={
            "department_id": dept.json()["id"],
            "term_id": term.json()["id"],
            "code": "CS101",
            "title": "Algorithms",
            "credits": 4,
        },
    )
    assert course1.status_code == 201, course1.text
    course2 = client.post(
        "/api/v1/academics/courses",
        headers=headers,
        json={
            "department_id": dept.json()["id"],
            "term_id": term.json()["id"],
            "code": "CS202",
            "title": "Operating Systems",
            "credits": 4,
        },
    )
    assert course2.status_code == 201, course2.text

    stu1 = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "institutional_id": "STU-101",
            "email": "s1@campusone.local",
            "full_name": "Alice Student",
            "role": "student",
            "password": "Password123!",
            "must_change_password": False,
        },
    )
    assert stu1.status_code == 201, stu1.text
    stu2 = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "institutional_id": "STU-102",
            "email": "s2@campusone.local",
            "full_name": "Bob Unrelated",
            "role": "student",
            "password": "Password123!",
            "must_change_password": False,
        },
    )
    assert stu2.status_code == 201, stu2.text

    tch1 = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "institutional_id": "TCH-101",
            "email": "t1@campusone.local",
            "full_name": "Prof. Ada",
            "role": "teacher",
            "password": "Password123!",
            "must_change_password": False,
        },
    )
    assert tch1.status_code == 201, tch1.text

    assert (
        client.post(
            "/api/v1/academics/enrollments",
            headers=headers,
            json={"student_id": stu1.json()["id"], "course_id": course1.json()["id"], "status": "enrolled"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/academics/enrollments",
            headers=headers,
            json={"student_id": stu2.json()["id"], "course_id": course2.json()["id"], "status": "enrolled"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/academics/teacher-assignments",
            headers=headers,
            json={"teacher_id": tch1.json()["id"], "course_id": course1.json()["id"], "assignment_role": "lead"},
        ).status_code
        == 201
    )

    return {
        "dept_id": str(dept.json()["id"]),
        "prog_id": str(prog.json()["id"]),
        "course1_id": str(course1.json()["id"]),
        "course2_id": str(course2.json()["id"]),
        "stu1_id": str(stu1.json()["id"]),
        "stu2_id": str(stu2.json()["id"]),
        "tch1_id": str(tch1.json()["id"]),
    }


def test_setup_completed_flag_and_academic_read_scoping(client: TestClient) -> None:
    info_before = client.get("/api/v1/system/info")
    assert info_before.status_code == 200
    assert info_before.json()["setup_completed"] is False

    sup = bootstrap_super_admin(client)
    super_token = str(sup["access_token"])

    info_after = client.get("/api/v1/system/info")
    assert info_after.status_code == 200
    assert info_after.json()["setup_completed"] is True

    ids = _seed_academic_and_users(client, super_token)
    tch_token = _login(client, "TCH-101", "Password123!")
    stu_token = _login(client, "STU-101", "Password123!")

    # Teacher sees only CS101 enrollments and own assignments
    t_enr = client.get("/api/v1/academics/enrollments", headers=bearer(tch_token))
    assert t_enr.status_code == 200
    assert len(t_enr.json()) == 1
    assert t_enr.json()[0]["course_id"] == ids["course1_id"]

    t_assign = client.get("/api/v1/academics/teacher-assignments", headers=bearer(tch_token))
    assert t_assign.status_code == 200
    assert len(t_assign.json()) == 1

    # Student cannot list teacher assignments, sees only own enrollments
    assert client.get("/api/v1/academics/teacher-assignments", headers=bearer(stu_token)).status_code == 403
    s_enr = client.get("/api/v1/academics/enrollments", headers=bearer(stu_token))
    assert s_enr.status_code == 200
    assert [e["student_id"] for e in s_enr.json()] == [ids["stu1_id"]]


def test_requests_workflow_notifications_reports_and_search(client: TestClient) -> None:
    sup = bootstrap_super_admin(client)
    super_token = str(sup["access_token"])
    ids = _seed_academic_and_users(client, super_token)

    tch_token = _login(client, "TCH-101", "Password123!")
    stu1_token = _login(client, "STU-101", "Password123!")
    stu2_token = _login(client, "STU-102", "Password123!")

    # Create Template + Service
    tpl = client.post(
        "/api/v1/templates",
        headers=bearer(super_token),
        json={"slug": "enrollment-cert", "title": "Enrollment Certificate", "form_schema": {"fields": ["reason"]}},
    )
    assert tpl.status_code == 201, tpl.text
    svc = client.post(
        "/api/v1/services",
        headers=bearer(super_token),
        json={
            "code": "CERT-ENR",
            "title": "Certificate of Enrollment",
            "category": "Certificates",
            "template_id": tpl.json()["id"],
            "requires_teacher_endorsement": True,
            "sla_hours": 48,
        },
    )
    assert svc.status_code == 201, svc.text

    # Student 1 creates a request linked to CS101; Student 2 creates unrelated request on CS202
    r1 = client.post(
        "/api/v1/requests",
        headers=bearer(stu1_token),
        json={
            "service_id": svc.json()["id"],
            "course_id": ids["course1_id"],
            "assigned_teacher_id": ids["tch1_id"],
            "priority": "high",
            "payload": {"reason": "Visa renewal"},
        },
    )
    assert r1.status_code == 201, r1.text
    req1_id = str(r1.json()["id"])

    r2 = client.post(
        "/api/v1/requests",
        headers=bearer(stu2_token),
        json={
            "service_id": svc.json()["id"],
            "course_id": ids["course2_id"],
            "priority": "normal",
            "payload": {"reason": "Scholarship"},
        },
    )
    assert r2.status_code == 201, r2.text
    req2_id = str(r2.json()["id"])

    # Teacher received assignment notification and cannot see Student 2's unrelated request
    t_notifs = client.get("/api/v1/notifications", headers=bearer(tch_token))
    assert t_notifs.status_code == 200
    assert t_notifs.json()["unread_count"] >= 1
    assert client.get(f"/api/v1/requests/{req2_id}", headers=bearer(tch_token)).status_code == 403

    # Teacher cannot directly approve, must only endorse -> in_review
    bad_t = client.post(
        f"/api/v1/requests/{req1_id}/transition",
        headers=bearer(tch_token),
        json={"to_status": "approved", "rationale": "trying"},
    )
    assert bad_t.status_code == 403

    ok_t = client.post(
        f"/api/v1/requests/{req1_id}/transition",
        headers=bearer(tch_token),
        json={"to_status": "in_review", "rationale": "Course attendance verified"},
    )
    assert ok_t.status_code == 200
    assert ok_t.json()["status"] == "in_review"

    # Rejecting requires rationale; approving then issuing succeeds for Super Admin
    no_rat = client.post(
        f"/api/v1/requests/{req2_id}/transition",
        headers=bearer(super_token),
        json={"to_status": "rejected", "rationale": ""},
    )
    assert no_rat.status_code == 422

    assert (
        client.post(
            f"/api/v1/requests/{req1_id}/transition",
            headers=bearer(super_token),
            json={"to_status": "approved", "rationale": "Verified"},
        ).status_code
        == 200
    )
    issued = client.post(
        f"/api/v1/requests/{req1_id}/transition",
        headers=bearer(super_token),
        json={"to_status": "issued", "rationale": "Issued"},
    )
    assert issued.status_code == 200
    assert len(issued.json()["history"]) == 4

    # Student 1 notifications populated by transitions (3) + official PDF issued (1) -> mark all read
    s1_notifs = client.get("/api/v1/notifications", headers=bearer(stu1_token))
    assert s1_notifs.status_code == 200
    assert s1_notifs.json()["unread_count"] == 4
    assert client.post("/api/v1/notifications/read-all", headers=bearer(stu1_token)).status_code == 200
    assert client.get("/api/v1/notifications", headers=bearer(stu1_token)).json()["unread_count"] == 0

    # Teacher course broadcast succeeds; campus broadcast forbidden
    assert (
        client.post(
            "/api/v1/notifications/broadcast",
            headers=bearer(tch_token),
            json={"target_scope": "all", "title": "Campus", "body": "Forbidden"},
        ).status_code
        == 403
    )
    b_ok = client.post(
        "/api/v1/notifications/broadcast",
        headers=bearer(tch_token),
        json={"target_scope": "course", "target_course_id": ids["course1_id"], "title": "Lab Tomorrow", "body": "Bring ID"},
    )
    assert b_ok.status_code == 201
    assert b_ok.json()["recipients_count"] == 1

    # Announcements
    ann = client.post(
        "/api/v1/announcements",
        headers=bearer(super_token),
        json={"scope_type": "campus", "title": "Semester Schedule", "body": "Updated calendar.", "is_pinned": True},
    )
    assert ann.status_code == 201
    assert client.post(f"/api/v1/announcements/{ann.json()['id']}/read", headers=bearer(stu1_token)).status_code == 200

    # Live dashboard & reports match real DB counts
    dash = client.get("/api/v1/reports/dashboard", headers=bearer(super_token))
    assert dash.status_code == 200
    assert dash.json()["students_total"] == 2
    assert dash.json()["teachers_total"] == 1
    assert dash.json()["courses_total"] == 2
    assert dash.json()["pending_requests"] == 1
    assert dash.json()["processed_requests"] == 1

    rep = client.get("/api/v1/reports/requests", headers=bearer(super_token))
    assert rep.status_code == 200
    assert rep.json()["total_requests"] == 2

    csv_resp = client.get("/api/v1/reports/export?kind=requests", headers=bearer(super_token))
    assert csv_resp.status_code == 200
    assert "CERT-ENR" in csv_resp.text

    # Search isolation: Teacher searching "Bob" sees 0 unrelated students
    t_search = client.get("/api/v1/search?q=Bob", headers=bearer(tch_token))
    assert t_search.status_code == 200
    assert len(t_search.json()["users"]) == 0

    sup_search = client.get("/api/v1/search?q=Alice", headers=bearer(super_token))
    assert sup_search.status_code == 200
    assert len(sup_search.json()["users"]) == 1
