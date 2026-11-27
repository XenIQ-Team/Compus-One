"""Tests for RBAC permission enforcement, Admin vs Super Admin boundaries, and User CRUD."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import bearer, bootstrap_super_admin


def _create_user(client: TestClient, headers: dict[str, str], inst_id: str, email: str, role: str) -> dict:
    resp = client.post(
        "/api/v1/users",
        json={
            "institutional_id": inst_id,
            "email": email,
            "full_name": f"User {inst_id}",
            "role": role,
            "password": "UserPass123!",
            "must_change_password": False,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return dict(resp.json())


def _login_token(client: TestClient, identifier: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": "UserPass123!"})
    assert resp.status_code == 200, resp.text
    return str(resp.json()["access_token"])


def test_user_crud_search_pagination_and_conflicts(client: TestClient) -> None:
    sup_headers = bearer(bootstrap_super_admin(client)["access_token"])

    u1 = _create_user(client, sup_headers, "STU-101", "alice@univ.edu", "student")
    _create_user(client, sup_headers, "STU-102", "bob@univ.edu", "student")
    _create_user(client, sup_headers, "TCH-101", "prof@univ.edu", "teacher")

    # Duplicate conflict
    dup = client.post(
        "/api/v1/users",
        json={
            "institutional_id": "STU-101",
            "email": "unique@univ.edu",
            "full_name": "Dup ID",
            "role": "student",
            "password": "UserPass123!",
        },
        headers=sup_headers,
    )
    assert dup.status_code == 409

    # Search + filter + pagination
    page1 = client.get("/api/v1/users?role=student&page=1&page_size=1", headers=sup_headers)
    assert page1.status_code == 200
    p1 = page1.json()
    assert p1["total"] == 2
    assert p1["total_pages"] == 2
    assert len(p1["items"]) == 1

    search = client.get("/api/v1/users?q=alice", headers=sup_headers)
    assert search.status_code == 200
    assert search.json()["total"] == 1

    # Update & deactivate & reactivate
    upd = client.patch(f"/api/v1/users/{u1['id']}", json={"full_name": "Alice Updated"}, headers=sup_headers)
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Alice Updated"

    stu_token = _login_token(client, "STU-101")
    deact = client.post(f"/api/v1/users/{u1['id']}/deactivate", headers=sup_headers)
    assert deact.status_code == 200
    assert deact.json()["status"] == "suspended"

    # Existing JWT must be rejected once suspended
    me_after = client.get("/api/v1/auth/me", headers=bearer(stu_token))
    assert me_after.status_code == 403

    react = client.post(f"/api/v1/users/{u1['id']}/activate", headers=sup_headers)
    assert react.status_code == 200
    assert react.json()["status"] == "active"


def test_admin_vs_super_admin_and_student_rbac_boundaries(client: TestClient) -> None:
    sup_headers = bearer(bootstrap_super_admin(client)["access_token"])

    admin = _create_user(client, sup_headers, "ADM-101", "admin1@univ.edu", "admin")
    stu = _create_user(client, sup_headers, "STU-201", "stu201@univ.edu", "student")
    tch = _create_user(client, sup_headers, "TCH-201", "tch201@univ.edu", "teacher")

    adm_headers = bearer(_login_token(client, "ADM-101"))
    stu_headers = bearer(_login_token(client, "STU-201"))
    tch_headers = bearer(_login_token(client, "TCH-201"))

    # Student and Teacher cannot access /users
    assert client.get("/api/v1/users", headers=stu_headers).status_code == 403
    assert client.get("/api/v1/users", headers=tch_headers).status_code == 403

    # Admin can create Students/Teachers but CANNOT create or modify Admin/Super Admin
    assert (
        client.post(
            "/api/v1/users",
            json={
                "institutional_id": "STU-202",
                "email": "stu202@univ.edu",
                "full_name": "Admin Created Student",
                "role": "student",
                "password": "UserPass123!",
            },
            headers=adm_headers,
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/users",
            json={
                "institutional_id": "ADM-999",
                "email": "rogueadmin@univ.edu",
                "full_name": "Rogue Admin",
                "role": "admin",
                "password": "UserPass123!",
            },
            headers=adm_headers,
        ).status_code
        == 403
    )
    assert client.post(f"/api/v1/users/{admin['id']}/deactivate", headers=adm_headers).status_code == 403
    assert client.get("/api/v1/admins", headers=adm_headers).status_code == 403

    # Self-profile update allows theme/phone but rejects escalation
    prof = client.patch(
        "/api/v1/profile",
        json={"phone": "+2135550101", "preferred_theme": "dark"},
        headers=stu_headers,
    )
    assert prof.status_code == 200
    assert prof.json()["preferred_theme"] == "dark"
    assert prof.json()["role"] == "student"

    # Role permission management reserved for Super Admin
    roles = client.get("/api/v1/roles", headers=sup_headers).json()
    student_role = next(r for r in roles if r["slug"] == "student")
    assert (
        client.put(
            f"/api/v1/roles/{student_role['id']}/permissions",
            json={"permission_codes": ["students.read_own"]},
            headers=adm_headers,
        ).status_code
        == 403
    )

    sup_role = next(r for r in roles if r["slug"] == "super_admin")
    # Super Admin cannot strip its own governance permissions
    assert (
        client.put(
            f"/api/v1/roles/{sup_role['id']}/permissions",
            json={"permission_codes": ["academics.read"]},
            headers=sup_headers,
        ).status_code
        == 422
    )
    assert stu["id"] and tch["id"]
