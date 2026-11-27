"""Tests for institutional hierarchy, enrollments, and strict student/teacher ownership isolation."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import bearer, bootstrap_super_admin


def test_academic_hierarchy_and_strict_record_isolation(client: TestClient) -> None:
    sup_headers = bearer(bootstrap_super_admin(client)["access_token"])

    # Super Admin creates Faculty -> Department -> Program -> Term
    fac = client.post(
        "/api/v1/academics/faculties",
        json={"code": "ENG", "name": "Engineering"},
        headers=sup_headers,
    )
    assert fac.status_code == 201
    fac_id = fac.json()["id"]

    dept = client.post(
        "/api/v1/academics/departments",
        json={"faculty_id": fac_id, "code": "CS", "name": "Computer Science"},
        headers=sup_headers,
    )
    assert dept.status_code == 201
    dept_id = dept.json()["id"]

    prog = client.post(
        "/api/v1/academics/programs",
        json={"department_id": dept_id, "code": "BSCS", "name": "BSc CS", "degree_level": "Bachelor"},
        headers=sup_headers,
    )
    assert prog.status_code == 201
    prog_id = prog.json()["id"]

    term = client.post(
        "/api/v1/academics/terms",
        json={
            "code": "2026-FALL",
            "name": "Fall 2026",
            "start_date": "2026-09-01",
            "end_date": "2027-01-20",
            "is_active": True,
        },
        headers=sup_headers,
    )
    assert term.status_code == 201
    term_id = term.json()["id"]

    # Create Admin, Teacher, Student A, Student B
    def mk_user(inst_id: str, email: str, role: str, extra: dict | None = None) -> dict:
        body = {
            "institutional_id": inst_id,
            "email": email,
            "full_name": f"Name {inst_id}",
            "role": role,
            "password": "UserPass123!",
            "must_change_password": False,
        }
        if extra:
            body.update(extra)
        r = client.post("/api/v1/users", json=body, headers=sup_headers)
        assert r.status_code == 201, r.text
        return dict(r.json())

    mk_user("ADM-1", "adm1@univ.edu", "admin")
    tch = mk_user(
        "TCH-1",
        "tch1@univ.edu",
        "teacher",
        {"teacher_profile": {"employee_number": "EMP-1", "department_id": dept_id}},
    )
    stu_a = mk_user(
        "STU-A",
        "stua@univ.edu",
        "student",
        {"student_profile": {"student_number": "S-001", "program_id": prog_id, "admission_year": 2026}},
    )
    stu_b = mk_user(
        "STU-B",
        "stub@univ.edu",
        "student",
        {"student_profile": {"student_number": "S-002", "program_id": prog_id, "admission_year": 2026}},
    )

    adm_h = bearer(
        client.post("/api/v1/auth/login", json={"identifier": "ADM-1", "password": "UserPass123!"}).json()["access_token"]
    )
    tch_h = bearer(
        client.post("/api/v1/auth/login", json={"identifier": "TCH-1", "password": "UserPass123!"}).json()["access_token"]
    )
    stua_h = bearer(
        client.post("/api/v1/auth/login", json={"identifier": "STU-A", "password": "UserPass123!"}).json()["access_token"]
    )

    # Admin CANNOT mutate Faculties or Institutional Settings
    assert client.post("/api/v1/academics/faculties", json={"code": "LAW", "name": "Law"}, headers=adm_h).status_code == 403
    assert client.put("/api/v1/settings/institution.name", json={"value": "Hacked"}, headers=adm_h).status_code == 403

    # Admin CAN create courses, enroll Student A, and assign Teacher 1
    c1 = client.post(
        "/api/v1/academics/courses",
        json={"department_id": dept_id, "term_id": term_id, "code": "CS101", "title": "Intro CS", "credits": 4},
        headers=adm_h,
    )
    assert c1.status_code == 201
    c1_id = c1.json()["id"]

    c2 = client.post(
        "/api/v1/academics/courses",
        json={"department_id": dept_id, "term_id": term_id, "code": "CS202", "title": "Compilers", "credits": 4},
        headers=adm_h,
    )
    assert c2.status_code == 201
    c2_id = c2.json()["id"]

    assert (
        client.post(
            "/api/v1/academics/enrollments", json={"student_id": stu_a["id"], "course_id": c1_id}, headers=adm_h
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/academics/enrollments", json={"student_id": stu_b["id"], "course_id": c2_id}, headers=adm_h
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/academics/teacher-assignments", json={"teacher_id": tch["id"], "course_id": c1_id}, headers=adm_h
        ).status_code
        == 201
    )

    # Isolation checks:
    # Student A reads own record & courses, but gets 403 on Student B and /students list
    assert client.get("/api/v1/students/me", headers=stua_h).status_code == 200
    assert client.get(f"/api/v1/students/{stu_b['id']}", headers=stua_h).status_code == 403
    assert client.get("/api/v1/students", headers=stua_h).status_code == 403
    stua_courses = client.get("/api/v1/academics/courses", headers=stua_h).json()
    assert [c["code"] for c in stua_courses] == ["CS101"]

    # Teacher 1 can read Student A (in assigned CS101) but gets 403 on Student B (only in CS202)
    assert client.get(f"/api/v1/students/{stu_a['id']}", headers=tch_h).status_code == 200
    assert client.get(f"/api/v1/students/{stu_b['id']}", headers=tch_h).status_code == 403
    tch_students = client.get("/api/v1/students", headers=tch_h).json()
    assert [s["user"]["institutional_id"] for s in tch_students] == ["STU-A"]
