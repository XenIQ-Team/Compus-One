"""Tests for student dashboard, service schemas, resubmission, attachments, and official PDFs."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import bearer, bootstrap_super_admin
from tests.test_requests_comms_reports_search import _login, _seed_academic_and_users


def test_student_dashboard_attachments_resubmit_and_official_pdf(client: TestClient) -> None:
    sup = bootstrap_super_admin(client)
    super_token = str(sup["access_token"])
    ids = _seed_academic_and_users(client, super_token)

    stu1_token = _login(client, "STU-101", "Password123!")
    stu2_token = _login(client, "STU-102", "Password123!")

    tpl = client.post(
        "/api/v1/templates",
        headers=bearer(super_token),
        json={"slug": "transcript-req", "title": "Official Transcript", "form_schema": {"fields": ["reason", "delivery"]}},
    )
    assert tpl.status_code == 201
    svc = client.post(
        "/api/v1/services",
        headers=bearer(super_token),
        json={
            "code": "TRANSCRIPT",
            "title": "Academic Transcript",
            "category": "Academic Records",
            "template_id": tpl.json()["id"],
            "requires_teacher_endorsement": False,
            "sla_hours": 24,
        },
    )
    assert svc.status_code == 201
    assert svc.json()["form_schema"]["fields"] == ["reason", "delivery"]

    # Create request as student 1
    req = client.post(
        "/api/v1/requests",
        headers=bearer(stu1_token),
        json={
            "service_id": svc.json()["id"],
            "course_id": ids["course1_id"],
            "priority": "high",
            "payload": {"reason": "Graduate admission", "delivery": "pdf"},
        },
    )
    assert req.status_code == 201
    req_id = str(req.json()["id"])

    # Invalid magic bytes rejected
    bad_up = client.post(
        f"/api/v1/requests/{req_id}/attachments",
        headers=bearer(stu1_token),
        files={"file": ("fake.pdf", b"NOT_A_PDF", "application/pdf")},
    )
    assert bad_up.status_code == 422

    # Valid PDF attachment succeeds for owner, fails 403 for other student
    import pymupdf

    _tmp_doc = pymupdf.open()
    _page = _tmp_doc.new_page()
    _page.insert_text((72, 72), "Supporting Enrollment Attachment")
    good_pdf = _tmp_doc.tobytes()
    _tmp_doc.close()
    up_ok = client.post(
        f"/api/v1/requests/{req_id}/attachments",
        headers=bearer(stu1_token),
        files={"file": ("support.pdf", good_pdf, "application/pdf")},
    )
    assert up_ok.status_code == 201
    att_id = str(up_ok.json()["id"])

    assert (
        client.post(
            f"/api/v1/requests/{req_id}/attachments",
            headers=bearer(stu2_token),
            files={"file": ("hack.pdf", good_pdf, "application/pdf")},
        ).status_code
        == 403
    )
    assert client.get(f"/api/v1/documents/{att_id}/download", headers=bearer(stu2_token)).status_code == 403

    # Admin returns request for action -> student resubmits -> Admin issues PDF automatically
    assert (
        client.post(
            f"/api/v1/requests/{req_id}/transition",
            headers=bearer(super_token),
            json={"to_status": "action_required", "rationale": "Clarify destination"},
        ).status_code
        == 200
    )
    resub = client.post(
        f"/api/v1/requests/{req_id}/resubmit",
        headers=bearer(stu1_token),
        json={"payload": {"delivery": "certified_pdf"}, "rationale": "Updated delivery mode"},
    )
    assert resub.status_code == 200
    assert resub.json()["status"] == "in_review"

    assert (
        client.post(
            f"/api/v1/requests/{req_id}/transition",
            headers=bearer(super_token),
            json={"to_status": "approved", "rationale": "Approved"},
        ).status_code
        == 200
    )
    issued = client.post(
        f"/api/v1/requests/{req_id}/transition",
        headers=bearer(super_token),
        json={"to_status": "issued", "rationale": "Issued to student"},
    )
    assert issued.status_code == 200
    docs = issued.json()["documents"]
    official_docs = [d for d in docs if d["kind"] == "official_pdf"]
    assert len(official_docs) == 1
    ver_code = official_docs[0]["verification_code"]
    assert ver_code and ver_code.startswith("VER-")

    # Student downloads real ReportLab PDF and verifies offline code
    dl = client.get(f"/api/v1/documents/{official_docs[0]['id']}/download", headers=bearer(stu1_token))
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF-")

    ver = client.get(f"/api/v1/documents/verify/{ver_code}", headers=bearer(stu1_token))
    assert ver.status_code == 200
    assert ver.json()["valid"] is True

    # Student dashboard reflects real SQLite counts
    dash = client.get("/api/v1/reports/dashboard", headers=bearer(stu1_token))
    assert dash.status_code == 200
    assert dash.json()["role"] == "student"
    assert dash.json()["courses_total"] == 1
    assert dash.json()["processed_requests"] == 1
