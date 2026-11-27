"""Comprehensive Prompt 9 security hardening & 4-role RBAC regression tests (SEC-01 through SEC-15)."""

from __future__ import annotations

import contextlib
import logging
import sqlite3
from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings
from app.core.logging import SensitiveDataFilter
from app.db.models.system import AuditLog
from app.main import create_app
from app.security.file_permissions import assert_path_within, harden_private_path
from tests.conftest import bearer, bootstrap_super_admin
from tests.test_requests_comms_reports_search import _login, _seed_academic_and_users


def _create_admin(client: TestClient, sup_token: str, inst_id: str = "ADM-900", email: str = "adm900@campusone.local") -> dict:
    r = client.post(
        "/api/v1/users",
        headers=bearer(sup_token),
        json={
            "institutional_id": inst_id,
            "email": email,
            "full_name": "Campus Admin 900",
            "role": "admin",
            "password": "Password123!",
            "must_change_password": False,
        },
    )
    assert r.status_code == 201, r.text
    return dict(r.json())


def test_sec01_sec02_sec03_auth_revocation_lockout_and_status_anti_enumeration(client: TestClient) -> None:
    sup = bootstrap_super_admin(client)
    sup_tok = str(sup["access_token"])
    ids = _seed_academic_and_users(client, sup_tok)

    # Login student A -> token works
    login_a = client.post(
        "/api/v1/auth/login",
        json={"identifier": "STU-101", "password": "Password123!", "device_id": "stu-dev-1", "platform": "android"},
    )
    assert login_a.status_code == 200
    tok_a = login_a.json()["access_token"]
    ref_a = login_a.json()["refresh_token"]
    assert client.get("/api/v1/auth/me", headers=bearer(tok_a)).status_code == 200

    # SEC-01a: Explicit logout immediately denylists active JWT JTI (not only refresh token)
    out = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": ref_a, "device_id": "stu-dev-1"},
        headers=bearer(tok_a),
    )
    assert out.status_code == 200
    me_after_logout = client.get("/api/v1/auth/me", headers=bearer(tok_a))
    assert me_after_logout.status_code == 401
    assert me_after_logout.json()["error"]["code"] == "TOKEN_REVOKED"

    # SEC-01b: Password change bumps token_version -> previous JWTs immediately invalid
    login_b = client.post("/api/v1/auth/login", json={"identifier": "STU-101", "password": "Password123!"})
    tok_b1 = login_b.json()["access_token"]
    tok_b2 = _login(client, "STU-101", "Password123!")
    chg = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "Password123!", "new_password": "NewPassword456!"},
        headers=bearer(tok_b1),
    )
    assert chg.status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(tok_b1)).status_code == 401
    assert client.get("/api/v1/auth/me", headers=bearer(tok_b2)).status_code == 401

    # Wrong current password creates audit event auth.password_change_failed
    login_b3 = _login(client, "STU-101", "NewPassword456!")
    bad_pw = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "WrongPassword9!", "new_password": "AnotherPass789!"},
        headers=bearer(login_b3),
    )
    assert bad_pw.status_code == 401
    with client.app.state.db_session_factory() as db:
        ev = db.scalars(select(AuditLog).where(AuditLog.action == "auth.password_change_failed")).first()
        assert ev is not None

    # SEC-01c: Admin revoke-sessions bumps token_version -> active JWT immediately revoked
    assert client.post(f"/api/v1/users/{ids['stu1_id']}/revoke-sessions", headers=bearer(sup_tok)).status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(login_b3)).status_code == 401

    # SEC-01d: PATCH /users/{id} suspension blocks existing JWT (403 while suspended, 401 TOKEN_REVOKED after reactivation)
    tok_b4 = _login(client, "STU-101", "NewPassword456!")
    susp = client.patch(
        f"/api/v1/users/{ids['stu1_id']}",
        json={"status": "suspended"},
        headers=bearer(sup_tok),
    )
    assert susp.status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(tok_b4)).status_code == 403

    # SEC-03: Inactive account with wrong password returns 401 (no account status enumeration), valid password returns 403
    wrong_inactive = client.post("/api/v1/auth/login", json={"identifier": "STU-101", "password": "NotThePassword1!"})
    assert wrong_inactive.status_code == 401
    right_inactive = client.post("/api/v1/auth/login", json={"identifier": "STU-101", "password": "NewPassword456!"})
    assert right_inactive.status_code == 403

    # SEC-01e: Reactivating user keeps prior pre-suspension JWT revoked; role change revokes prior role-scoped JWT immediately
    react = client.patch(
        f"/api/v1/users/{ids['stu1_id']}",
        json={"status": "active"},
        headers=bearer(sup_tok),
    )
    assert react.status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(tok_b4)).status_code == 401
    tok_tch = _login(client, "TCH-101", "Password123!")
    demote = client.patch(
        f"/api/v1/users/{ids['tch1_id']}",
        json={"role": "student"},
        headers=bearer(sup_tok),
    )
    assert demote.status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(tok_tch)).status_code == 401

    # SEC-02: Locked-out user blocked on /auth/refresh (423 ACCOUNT_LOCKED)
    stu2_login = client.post("/api/v1/auth/login", json={"identifier": "STU-102", "password": "Password123!"}).json()
    stu2_ref = stu2_login["refresh_token"]
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"identifier": "STU-102", "password": "WrongPassword1!"})
    ref_locked = client.post("/api/v1/auth/refresh", json={"refresh_token": stu2_ref})
    assert ref_locked.status_code == 423
    assert ref_locked.json()["error"]["code"] == "ACCOUNT_LOCKED"


def test_sec04_sec05_sec11_rate_limiting_proxy_trust_headers_and_prod_docs(tmp_path: Path) -> None:
    prod_settings = Settings(
        env="production",
        data_dir=tmp_path / "prod_sec",
        jwt_secret="prod-secret-key-with-more-than-thirty-two-bytes",
        log_level="WARNING",
        lan_discovery_enabled=False,
        auth_rate_limit_per_minute=3,
        verify_rate_limit_per_minute=2,
    )
    prod_app = create_app(prod_settings)
    with TestClient(prod_app) as prod_client:
        # SEC-11: OpenAPI/Swagger/ReDoc disabled in production
        assert prod_client.get("/docs").status_code == 404
        assert prod_client.get("/redoc").status_code == 404
        assert prod_client.get("/openapi.json").status_code == 404

        # Security headers + sanitized X-Request-Id + Cache-Control: no-store on auth routes
        sup = bootstrap_super_admin(prod_client)
        me = prod_client.get(
            "/api/v1/auth/me",
            headers={**bearer(sup["access_token"]), "X-Request-Id": "bad\r\nid with spaces"},
        )
        assert me.status_code == 200
        assert me.headers["X-Content-Type-Options"] == "nosniff"
        assert me.headers["X-Frame-Options"] == "DENY"
        assert me.headers["Cache-Control"] == "no-store"
        assert "\r" not in me.headers["X-Request-Id"]
        assert " " not in me.headers["X-Request-Id"]

        # SEC-11: 422 Validation errors strip raw password 'input' field
        bad_val = prod_client.post(
            "/api/v1/auth/login",
            json={"identifier": "x", "password": "TopSecretPassword123!"},
        )
        assert bad_val.status_code == 422
        assert "TopSecretPassword123!" not in bad_val.text

        # SEC-04a: Spoofed X-Forwarded-For ignored by default
        assert (
            prod_client.post(
                "/api/v1/auth/login",
                json={"identifier": "nobody", "password": "BadPassword1!"},
                headers={"X-Forwarded-For": "203.0.113.77"},
            ).status_code
            == 401
        )
        with prod_app.state.db_session_factory() as db:
            failed_ev = db.scalars(select(AuditLog).where(AuditLog.action == "auth.login_failed")).first()
            assert failed_ev is not None
            assert failed_ev.ip_address != "203.0.113.77"

        # SEC-04b: Sliding-window rate limit triggers 429 on /auth/login (limit=3) and /documents/verify (limit=2)
        for _ in range(2):
            prod_client.post("/api/v1/auth/login", json={"identifier": "nobody", "password": "BadPassword1!"})
        rl_auth = prod_client.post("/api/v1/auth/login", json={"identifier": "nobody", "password": "BadPassword1!"})
        assert rl_auth.status_code == 429
        assert rl_auth.json()["error"]["code"] == "RATE_LIMITED"
        assert int(rl_auth.headers["Retry-After"]) >= 1

        assert prod_client.get("/api/v1/documents/verify/VER-1").status_code == 200
        assert prod_client.get("/api/v1/documents/verify/VER-2").status_code == 200
        rl_ver = prod_client.get("/api/v1/documents/verify/VER-3")
        assert rl_ver.status_code == 429

    # SensitiveDataFilter redacts secrets from logs
    rec = logging.LogRecord(
        "campusone",
        logging.INFO,
        __file__,
        1,
        'Authorization: Bearer eyJhbGci.abc.def password="secret1"',
        (),
        None,
    )
    assert SensitiveDataFilter().filter(rec) is True
    assert "eyJhbGci" not in rec.getMessage()
    assert "secret1" not in rec.getMessage()


def test_sec05_sec06_full_4_role_rbac_and_admin_boundaries(client: TestClient) -> None:
    sup = bootstrap_super_admin(client)
    sup_tok = str(sup["access_token"])
    ids = _seed_academic_and_users(client, sup_tok)
    adm_user = _create_admin(client, sup_tok)

    adm_h = bearer(_login(client, "ADM-900", "Password123!"))
    tch_h = bearer(_login(client, "TCH-101", "Password123!"))
    stu_h = bearer(_login(client, "STU-101", "Password123!"))
    sup_h = bearer(sup_tok)

    # Super-admin-only endpoints across all non-super-admin roles
    super_only_gets = [
        "/api/v1/admins",
        "/api/v1/permissions",
        "/api/v1/audit-logs/export",
        "/api/v1/system/database/status",
        "/api/v1/system/backups",
        "/api/v1/system/clients",
    ]
    for path in super_only_gets:
        assert client.get(path).status_code == 401, path
        assert client.get(path, headers=stu_h).status_code == 403, path
        assert client.get(path, headers=tch_h).status_code == 403, path
        assert client.get(path, headers=adm_h).status_code == 403, path
        assert client.get(path, headers=sup_h).status_code == 200, path

    super_only_posts = [
        ("/api/v1/system/backups", None),
        ("/api/v1/system/database/integrity-check", None),
        ("/api/v1/system/database/checkpoint", None),
        ("/api/v1/ai/models/retrain", {"models": ["request_categorizer"]}),
        ("/api/v1/academics/faculties", {"code": "SCI", "name": "Science"}),
    ]
    for path, body in super_only_posts:
        assert client.post(path, json=body, headers=stu_h).status_code == 403, path
        assert client.post(path, json=body, headers=tch_h).status_code == 403, path
        assert client.post(path, json=body, headers=adm_h).status_code == 403, path

    # Admin-accessible endpoints rejected for Student & Teacher
    admin_only_gets = [
        "/api/v1/users",
        "/api/v1/roles",
        "/api/v1/audit-logs",
        "/api/v1/settings",
        "/api/v1/reports/requests",
        "/api/v1/reports/export?kind=requests",
        "/api/v1/ai/status",
    ]
    for path in admin_only_gets:
        assert client.get(path, headers=stu_h).status_code == 403, path
        assert client.get(path, headers=tch_h).status_code == 403, path
        assert client.get(path, headers=adm_h).status_code == 200, path

    # Admin cannot create arbitrary new setting, modify security/auth prefixes, or disable ai.auto_decision_prohibited
    assert client.put("/api/v1/settings/custom.key", json={"value": True}, headers=adm_h).status_code == 403
    assert client.put("/api/v1/settings/auth.self_registration_enabled", json={"value": True}, headers=adm_h).status_code == 403
    assert client.put("/api/v1/settings/ai.auto_decision_prohibited", json={"value": False}, headers=adm_h).status_code == 403
    assert client.put("/api/v1/settings/ai.auto_decision_prohibited", json={"value": False}, headers=sup_h).status_code == 422

    # Admin CSV users export & search omit Admin/Super Admin accounts
    csv_users = client.get("/api/v1/reports/export?kind=users", headers=adm_h)
    assert csv_users.status_code == 200
    assert "SUP-001" not in csv_users.text
    assert "ADM-900" not in csv_users.text
    assert "STU-101" in csv_users.text

    adm_search = client.get("/api/v1/search?q=SUP-001", headers=adm_h)
    assert adm_search.status_code == 200
    assert len(adm_search.json()["users"]) == 0

    # Admin cannot inspect Admin or Super Admin via GET /users/{id}
    assert client.get(f"/api/v1/users/{adm_user['id']}", headers=adm_h).status_code == 403
    assert ids["stu1_id"]


def test_sec07_sec08_sec09_sec10_sec12_sec15_isolation_files_pdf_csv_and_backup(client: TestClient) -> None:
    sup = bootstrap_super_admin(client)
    sup_tok = str(sup["access_token"])
    sup_h = bearer(sup_tok)
    ids = _seed_academic_and_users(client, sup_tok)

    tch_h = bearer(_login(client, "TCH-101", "Password123!"))
    stu1_h = bearer(_login(client, "STU-101", "Password123!"))
    stu2_h = bearer(_login(client, "STU-102", "Password123!"))

    # Create a second course + teacher to test cross-course isolation on Student A
    # Enroll Student A in CS202 too, while Teacher 1 is ONLY assigned to CS101
    assert (
        client.post(
            "/api/v1/academics/enrollments",
            headers=sup_h,
            json={"student_id": ids["stu1_id"], "course_id": ids["course2_id"], "status": "enrolled"},
        ).status_code
        == 201
    )
    stu1_rec_for_teacher = client.get(f"/api/v1/students/{ids['stu1_id']}", headers=tch_h)
    assert stu1_rec_for_teacher.status_code == 200
    assert [e["course_code"] for e in stu1_rec_for_teacher.json()["enrollments"]] == ["CS101"]

    # Student 1 cannot query Student 2's enrollments via student_id param
    assert client.get(f"/api/v1/academics/enrollments?student_id={ids['stu2_id']}", headers=stu1_h).status_code == 403
    # Teacher cannot query enrollments of unassigned CS202
    assert client.get(f"/api/v1/academics/enrollments?course_id={ids['course2_id']}", headers=tch_h).status_code == 403

    # SEC-08: PDF template with format-string traversal syntax renders harmlessly without leaking internals
    tpl = client.post(
        "/api/v1/templates",
        headers=sup_h,
        json={
            "slug": "sec-cert",
            "title": "Security Cert",
            "form_schema": {"fields": ["reason"]},
            "pdf_layout_config": {
                "clauses": ["Issued to {owner_name} — probe {owner_name.__class__.__init__.__globals__}"]
            },
        },
    )
    assert tpl.status_code == 201
    svc = client.post(
        "/api/v1/services",
        headers=sup_h,
        json={"code": "SEC-1", "title": "Security Certificate", "category": "Certificates", "template_id": tpl.json()["id"]},
    )
    assert svc.status_code == 201
    svc_id = svc.json()["id"]

    # SEC-07: Student 2 (not enrolled in CS101) cannot bind request to CS101 or Teacher 1
    assert (
        client.post(
            "/api/v1/requests",
            headers=stu2_h,
            json={"service_id": svc_id, "course_id": ids["course1_id"], "payload": {"reason": "Probe"}},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/requests",
            headers=stu2_h,
            json={"service_id": svc_id, "assigned_teacher_id": ids["tch1_id"], "payload": {"reason": "Probe"}},
        ).status_code
        == 403
    )

    # SEC-10: Idempotency-Key reused with DIFFERENT payload must raise 409 CONFLICT
    req1 = client.post(
        "/api/v1/requests",
        headers={**stu1_h, "Idempotency-Key": "sec-idem-key"},
        json={
            "service_id": svc_id,
            "course_id": ids["course1_id"],
            "assigned_teacher_id": ids["tch1_id"],
            "payload": {"reason": "=CMD|calc"},
        },
    )
    assert req1.status_code == 201
    req1_id = req1.json()["id"]
    mismatch = client.post(
        "/api/v1/requests",
        headers={**stu1_h, "Idempotency-Key": "sec-idem-key"},
        json={
            "service_id": svc_id,
            "course_id": ids["course1_id"],
            "assigned_teacher_id": ids["tch1_id"],
            "payload": {"reason": "Different"},
        },
    )
    assert mismatch.status_code == 409

    # SEC-09: PDF with /Launch action rejected; traversal filename sanitized; oversized upload rejected
    launch_pdf = (
        b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R /OpenAction << /S /Launch /F (cmd.exe) >> >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>\nendobj\n"
        b"trailer\n<< /Root 1 0 R >>\n%%EOF"
    )
    assert (
        client.post(
            f"/api/v1/requests/{req1_id}/attachments",
            headers=stu1_h,
            files={"file": ("evil.pdf", launch_pdf, "application/pdf")},
        ).status_code
        == 422
    )

    # Shrink upload limit to 1 MB and verify streaming reject at > 1 MB
    assert client.put("/api/v1/settings/documents.max_upload_mb", json={"value": 1}, headers=sup_h).status_code == 200
    too_big = b"%PDF-1.4\n" + (b"A" * (1024 * 1024 + 128))
    assert (
        client.post(
            f"/api/v1/requests/{req1_id}/attachments",
            headers=stu1_h,
            files={"file": ("big.pdf", too_big, "application/pdf")},
        ).status_code
        == 422
    )

    # Valid attachment with traversal name gets sanitized cleanly
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Safe Attachment")
    valid_pdf = doc.tobytes()
    doc.close()
    up = client.post(
        f"/api/v1/requests/{req1_id}/attachments",
        headers=stu1_h,
        files={"file": ("../../etc/passwd.pdf", valid_pdf, "application/pdf")},
    )
    assert up.status_code == 201
    assert up.json()["original_filename"] == "passwd.pdf"
    att_id = up.json()["id"]

    # Approve & generate official PDF -> Teacher CANNOT download/list official_pdf (403) while allowed on attachment (200)
    assert (
        client.post(
            f"/api/v1/requests/{req1_id}/transition",
            headers=sup_h,
            json={"to_status": "approved", "rationale": "Approved"},
        ).status_code
        == 200
    )
    # Student cannot attach new file once approved
    assert (
        client.post(
            f"/api/v1/requests/{req1_id}/attachments",
            headers=stu1_h,
            files={"file": ("late.pdf", valid_pdf, "application/pdf")},
        ).status_code
        == 422
    )
    gen = client.post(f"/api/v1/requests/{req1_id}/generate-pdf", headers=sup_h)
    assert gen.status_code == 201
    off_id = gen.json()["id"]

    assert client.get(f"/api/v1/documents/{att_id}/download", headers=tch_h).status_code == 200
    assert client.get(f"/api/v1/documents/{off_id}/download", headers=tch_h).status_code == 403
    assert client.get(f"/api/v1/documents/{off_id}/inspect", headers=tch_h).status_code == 403
    tch_docs = client.get(f"/api/v1/documents?request_id={req1_id}", headers=tch_h).json()
    assert all(d["kind"] != "official_pdf" for d in tch_docs)

    # Download triggers document.downloaded audit record
    assert client.get(f"/api/v1/documents/{off_id}/download", headers=stu1_h).status_code == 200

    # Announcement isolation & sync cursor scoping
    hidden_ann = client.post(
        "/api/v1/announcements",
        headers=sup_h,
        json={"scope_type": "role", "scope_target_id": "teacher", "title": "Faculty Only Memo", "body": "Internal"},
    )
    assert hidden_ann.status_code == 201
    assert client.post(f"/api/v1/announcements/{hidden_ann.json()['id']}/read", headers=stu1_h).status_code == 403
    stu_sync = client.get("/api/v1/sync/status", headers=stu1_h).json()
    assert stu_sync["latest_announcement_at"] is None

    # CSV formula injection neutralization in audit export
    # Student payload had "=CMD|calc" -> also check user full_name "=SUM(1,1)" in CSV report
    client.post(
        "/api/v1/users",
        headers=sup_h,
        json={
            "institutional_id": "STU-CSV",
            "email": "csv@campusone.local",
            "full_name": "=CMD|' /C calc'!A0",
            "role": "student",
            "password": "Password123!",
        },
    )
    users_csv = client.get("/api/v1/reports/export?kind=users", headers=sup_h).text
    assert "'=CMD|' /C calc'!A0" in users_csv

    # LIKE wildcard escaping: search for literal "%_none" should not match all users
    like_res = client.get("/api/v1/users?q=%", headers=sup_h).json()
    assert like_res["total"] == 0

    # SEC-12: Online backup verify endpoint detects valid & tampered backups and logs audit events
    bk = client.post("/api/v1/system/backups", headers=sup_h)
    assert bk.status_code == 201
    bk_id = bk.json()["id"]
    ver_ok = client.post(f"/api/v1/system/backups/{bk_id}/verify", headers=sup_h)
    assert ver_ok.status_code == 200
    assert ver_ok.json()["status"] == "verified"

    # Tamper with backup file on disk -> verify fails cleanly with 422
    bk_path = client.app.state.settings.resolved_data_dir / "backups" / bk.json()["filename"]
    assert bk_path.exists()
    with contextlib.closing(sqlite3.connect(str(bk_path))) as conn:
        conn.execute("DELETE FROM roles;")
        conn.commit()
    ver_bad = client.post(f"/api/v1/system/backups/{bk_id}/verify", headers=sup_h)
    assert ver_bad.status_code == 422

    # Verify audit records exist for document.downloaded and backup.verified
    with client.app.state.db_session_factory() as db:
        actions = set(db.scalars(select(AuditLog.action)).all())
        assert "document.downloaded" in actions
        assert "backup.verified" in actions

    # Path containment & permission helper smoke verification
    harden_private_path(bk_path)
    assert assert_path_within(bk_path.parent, bk_path) == bk_path.resolve()


def test_audit01_must_change_password_enforced_server_side(client: TestClient) -> None:
    """AUDIT-01: Accounts flagged must_change_password=True cannot bypass forced password rotation."""
    sup = bootstrap_super_admin(client)
    sup_h = bearer(sup["access_token"])

    created = client.post(
        "/api/v1/users",
        headers=sup_h,
        json={
            "institutional_id": "STU-FORCE-PW",
            "email": "forcepw@campusone.local",
            "full_name": "Force Rotate Student",
            "role": "student",
            "password": "TempPassword123!",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["must_change_password"] is True

    login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "STU-FORCE-PW", "password": "TempPassword123!", "platform": "android"},
    )
    assert login.status_code == 200
    tok_h = bearer(login.json()["access_token"])

    # /auth/me remains accessible, while domain endpoints are blocked server-side with PASSWORD_CHANGE_REQUIRED
    assert client.get("/api/v1/auth/me", headers=tok_h).status_code == 200
    blocked_req = client.get("/api/v1/requests", headers=tok_h)
    assert blocked_req.status_code == 403
    assert blocked_req.json()["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"
    assert client.get("/api/v1/messages/threads", headers=tok_h).status_code == 403

    # Changing password clears flag; re-login restores normal service access
    changed = client.post(
        "/api/v1/auth/change-password",
        headers=tok_h,
        json={"current_password": "TempPassword123!", "new_password": "RotatedPassword123!"},
    )
    assert changed.status_code == 200
    relogin = client.post(
        "/api/v1/auth/login",
        json={"identifier": "STU-FORCE-PW", "password": "RotatedPassword123!", "platform": "android"},
    )
    assert relogin.status_code == 200
    new_h = bearer(relogin.json()["access_token"])
    assert relogin.json()["user"]["must_change_password"] is False
    assert client.get("/api/v1/requests", headers=new_h).status_code == 200
    assert client.get("/api/v1/messages/threads", headers=new_h).status_code == 200
