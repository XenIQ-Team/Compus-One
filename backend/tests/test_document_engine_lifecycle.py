"""End-to-end tests for Prompt 6 Document Management, ReportLab/PyMuPDF Engine, and Storage Governance."""

from __future__ import annotations

import json

import pymupdf
from fastapi.testclient import TestClient

from app.core.config import Settings
from tests.conftest import bearer, bootstrap_super_admin
from tests.test_requests_comms_reports_search import _login, _seed_academic_and_users


def _make_valid_pdf(text: str = "Sample PDF Attachment", *, javascript: bool = False) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    if javascript:
        # Inject an explicit /OpenAction JavaScript dictionary entry into catalog xref
        cat_xref = doc.pdf_catalog()
        js_xref = doc.get_new_xref()
        doc.update_object(js_xref, "<</S /JavaScript /JS (app.alert('xss'))>>")
        cat_obj = doc.xref_object(cat_xref)
        if cat_obj.endswith(">>"):
            doc.update_object(cat_xref, cat_obj[:-2] + f" /OpenAction {js_xref} 0 R>>")
    raw = doc.tobytes()
    doc.close()
    return raw


def test_document_engine_lifecycle_pdf_validation_preview_and_privacy_verify(
    client: TestClient,
    isolated_settings: Settings,
) -> None:
    sup = bootstrap_super_admin(client)
    super_token = str(sup["access_token"])
    ids = _seed_academic_and_users(client, super_token)

    stu1_token = _login(client, "STU-101", "Password123!")
    stu2_token = _login(client, "STU-102", "Password123!")

    # 1. Create and PATCH template with dynamic ReportLab pdf_layout_config
    tpl_resp = client.post(
        "/api/v1/templates",
        headers=bearer(super_token),
        json={
            "slug": "attestation-enr",
            "title": "Enrollment Attestation Draft",
            "form_schema": {"fields": ["reason", "recipient"]},
        },
    )
    assert tpl_resp.status_code == 201, tpl_resp.text
    tpl_id = str(tpl_resp.json()["id"])

    patch_resp = client.patch(
        f"/api/v1/templates/{tpl_id}",
        headers=bearer(super_token),
        json={
            "title": "Official Enrollment Attestation",
            "pdf_layout_config": {
                "document_heading": "Certificate of Active Enrollment",
                "signatory_title": "University Registrar Seal",
                "clauses": [
                    "It is hereby attested that {owner_name} ({institutional_id}) is actively enrolled at {institution_name}."
                ],
                "include_courses_table": True,
            },
        },
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["version"] == 2
    assert patch_resp.json()["pdf_layout_config"]["signatory_title"] == "University Registrar Seal"

    svc_resp = client.post(
        "/api/v1/services",
        headers=bearer(super_token),
        json={
            "code": "ATT-ENR",
            "title": "Enrollment Attestation",
            "category": "Enrollment",
            "template_id": tpl_id,
            "requires_teacher_endorsement": False,
            "sla_hours": 48,
        },
    )
    assert svc_resp.status_code == 201, svc_resp.text
    svc_id = str(svc_resp.json()["id"])

    # 2. Student submits request & exercises PyMuPDF validation rules on attachments
    req_resp = client.post(
        "/api/v1/requests",
        headers=bearer(stu1_token),
        json={
            "service_id": svc_id,
            "course_id": ids["course1_id"],
            "priority": "normal",
            "payload": {"reason": "Embassy visa renewal", "recipient": "Consulate General"},
        },
    )
    assert req_resp.status_code == 201, req_resp.text
    req_id = str(req_resp.json()["id"])

    # Reject 0-page / corrupt stub PDF
    corrupt_up = client.post(
        f"/api/v1/requests/{req_id}/attachments",
        headers=bearer(stu1_token),
        files={"file": ("corrupt.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n", "application/pdf")},
    )
    assert corrupt_up.status_code == 422

    # Reject PDF containing active /JavaScript actions
    js_pdf = _make_valid_pdf("Malicious payload", javascript=True)
    js_up = client.post(
        f"/api/v1/requests/{req_id}/attachments",
        headers=bearer(stu1_token),
        files={"file": ("evil_js.pdf", js_pdf, "application/pdf")},
    )
    assert js_up.status_code == 422
    assert "JavaScript" in js_up.json()["error"]["message"]

    # Accept genuine 1-page PDF attachment
    clean_pdf = _make_valid_pdf("Valid Passport Scan")
    clean_up = client.post(
        f"/api/v1/requests/{req_id}/attachments",
        headers=bearer(stu1_token),
        files={"file": ("passport.pdf", clean_pdf, "application/pdf")},
    )
    assert clean_up.status_code == 201, clean_up.text
    att_id = str(clean_up.json()["id"])

    # 3. Full request lifecycle up to approved -> generate-pdf -> completed
    assert (
        client.post(
            f"/api/v1/requests/{req_id}/transition",
            headers=bearer(super_token),
            json={"to_status": "in_review", "rationale": "Assigned to registrar"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/requests/{req_id}/transition",
            headers=bearer(super_token),
            json={"to_status": "action_required", "rationale": "Verify destination spelling"},
        ).status_code
        == 200
    )
    resub = client.post(
        f"/api/v1/requests/{req_id}/resubmit",
        headers=bearer(stu1_token),
        json={"payload": {"recipient": "Consulate General — Paris"}, "rationale": "Confirmed spelling"},
    )
    assert resub.status_code == 200
    assert resub.json()["status"] == "in_review"

    # Official PDF cannot be generated while still in_review
    premature_pdf = client.post(f"/api/v1/requests/{req_id}/generate-pdf", headers=bearer(super_token))
    assert premature_pdf.status_code == 422

    assert (
        client.post(
            f"/api/v1/requests/{req_id}/transition",
            headers=bearer(super_token),
            json={"to_status": "approved", "rationale": "Academic standing verified"},
        ).status_code
        == 200
    )

    # Generate official PDF explicitly while approved -> automatically transitions to issued!
    gen_resp = client.post(f"/api/v1/requests/{req_id}/generate-pdf", headers=bearer(super_token))
    assert gen_resp.status_code == 201, gen_resp.text
    official_doc = gen_resp.json()
    doc_id = str(official_doc["id"])
    ver_code = str(official_doc["verification_code"])
    assert ver_code.startswith("VER-")

    detail_after_gen = client.get(f"/api/v1/requests/{req_id}", headers=bearer(super_token))
    assert detail_after_gen.status_code == 200
    assert detail_after_gen.json()["status"] == "issued"

    # Student cannot cancel once official document has been issued
    cancel_after_issue = client.post(
        f"/api/v1/requests/{req_id}/cancel",
        headers=bearer(stu1_token),
        json={"reason": "No longer needed"},
    )
    assert cancel_after_issue.status_code == 422

    # Transition issued -> completed
    complete_resp = client.post(
        f"/api/v1/requests/{req_id}/transition",
        headers=bearer(super_token),
        json={"to_status": "completed", "rationale": "Student downloaded certified PDF"},
    )
    assert complete_resp.status_code == 200
    assert complete_resp.json()["status"] == "completed"

    # 4. Download generated PDF and verify dynamic content + metadata with PyMuPDF
    dl = client.get(f"/api/v1/documents/{doc_id}/download", headers=bearer(stu1_token))
    assert dl.status_code == 200
    parsed = pymupdf.open(stream=dl.content, filetype="pdf")
    try:
        assert parsed.page_count >= 1
        page_text = parsed.load_page(0).get_text()
        assert "Certificate of Active Enrollment" in page_text
        assert "Alice Student" in page_text
        assert "CS101" in page_text
        assert "University Registrar Seal" in page_text
        assert "ReportLab" in (parsed.metadata or {}).get("creator", "")
    finally:
        parsed.close()

    # Unauthorized student gets 403 on inspect, preview-pages, and download
    assert client.get(f"/api/v1/documents/{doc_id}/inspect", headers=bearer(stu2_token)).status_code == 403
    assert client.get(f"/api/v1/documents/{doc_id}/preview-pages/1", headers=bearer(stu2_token)).status_code == 403
    assert client.get(f"/api/v1/documents/{att_id}/inspect", headers=bearer(stu2_token)).status_code == 403

    # Authorized inspect & PNG preview rendering
    insp = client.get(f"/api/v1/documents/{doc_id}/inspect", headers=bearer(stu1_token))
    assert insp.status_code == 200, insp.text
    insp_data = insp.json()
    assert insp_data["integrity_verified"] is True
    assert insp_data["pdf_valid"] is True
    assert insp_data["page_count"] >= 1
    assert insp_data["has_javascript"] is False

    prev = client.get(f"/api/v1/documents/{doc_id}/preview-pages/1", headers=bearer(stu1_token))
    assert prev.status_code == 200
    assert prev.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert int(prev.headers["X-Document-Total-Pages"]) >= 1

    # 5. Public UNAUTHENTICATED verification omits all private student PII
    pub_ver = client.get(f"/api/v1/documents/verify/{ver_code}")
    assert pub_ver.status_code == 200, pub_ver.text
    pub_body = pub_ver.json()
    assert pub_body["valid"] is True
    assert pub_body["document_status"] == "authentic"
    assert pub_body["integrity_verified"] is True
    assert pub_body["service_title"] == "Enrollment Attestation"
    assert pub_body["sha256_prefix"] == official_doc["sha256_hex"][:12]
    dumped = json.dumps(pub_body)
    for sensitive in ("Alice Student", "STU-101", "s1@campusone.local", "owner_name"):
        assert sensitive not in dumped

    missing_ver = client.get("/api/v1/documents/verify/VER-DOESNOTEXIST")
    assert missing_ver.status_code == 200
    assert missing_ver.json()["valid"] is False
    assert missing_ver.json()["document_status"] == "not_found"

    # 6. Storage policy & Vault integrity tamper detection
    policy = client.get("/api/v1/documents/storage-policy", headers=bearer(super_token))
    assert policy.status_code == 200
    assert policy.json()["vault_document_count"] == 2

    clean_scan = client.post("/api/v1/documents/verify-vault-integrity", headers=bearer(super_token))
    assert clean_scan.status_code == 200
    assert clean_scan.json()["issue_count"] == 0
    assert clean_scan.json()["valid_count"] == 2

    # Simulate vault file tampering on disk and verify both public verify & vault scan catch it
    vault_files = list(isolated_settings.resolved_vault_dir.glob("official_*.pdf"))
    assert len(vault_files) == 1
    vault_files[0].write_bytes(b"%PDF-1.4\n%%tampered")

    tampered_ver = client.get(f"/api/v1/documents/verify/{ver_code}")
    assert tampered_ver.status_code == 200
    assert tampered_ver.json()["valid"] is False
    assert tampered_ver.json()["document_status"] == "tampered"
    assert tampered_ver.json()["integrity_verified"] is False

    tampered_scan = client.post("/api/v1/documents/verify-vault-integrity", headers=bearer(super_token))
    assert tampered_scan.status_code == 200
    assert tampered_scan.json()["issue_count"] == 1


def test_student_request_cancellation_policy_and_upload_limit(client: TestClient) -> None:
    sup = bootstrap_super_admin(client)
    super_token = str(sup["access_token"])
    ids = _seed_academic_and_users(client, super_token)
    stu1_token = _login(client, "STU-101", "Password123!")
    stu2_token = _login(client, "STU-102", "Password123!")

    tpl_id = client.post(
        "/api/v1/templates",
        headers=bearer(super_token),
        json={"slug": "policy-tpl", "title": "Policy Template"},
    ).json()["id"]
    svc_id = client.post(
        "/api/v1/services",
        headers=bearer(super_token),
        json={"code": "POL-SVC", "title": "General Attestation", "category": "General", "template_id": tpl_id},
    ).json()["id"]

    req1_id = client.post(
        "/api/v1/requests",
        headers=bearer(stu1_token),
        json={"service_id": svc_id, "course_id": ids["course1_id"], "payload": {"reason": "Test 1"}},
    ).json()["id"]
    req2_id = client.post(
        "/api/v1/requests",
        headers=bearer(stu1_token),
        json={"service_id": svc_id, "course_id": ids["course1_id"], "payload": {"reason": "Test 2"}},
    ).json()["id"]

    # Another student cannot cancel req1
    assert (
        client.post(
            f"/api/v1/requests/{req1_id}/cancel",
            headers=bearer(stu2_token),
            json={"reason": "Not mine"},
        ).status_code
        == 403
    )

    # Owner student cancels req1 while policy allows it (default True)
    c1 = client.post(
        f"/api/v1/requests/{req1_id}/cancel",
        headers=bearer(stu1_token),
        json={"reason": "Submitted wrong term"},
    )
    assert c1.status_code == 200
    assert c1.json()["status"] == "cancelled"

    # Disable student cancellation via System Settings -> student gets 403 on req2
    set_resp = client.put(
        "/api/v1/settings/requests.student_cancellation_allowed",
        headers=bearer(super_token),
        json={"value": False},
    )
    assert set_resp.status_code == 200
    c2_blocked = client.post(
        f"/api/v1/requests/{req2_id}/cancel",
        headers=bearer(stu1_token),
        json={"reason": "Want to cancel"},
    )
    assert c2_blocked.status_code == 403

    # Tighten upload limit setting to 1 MB and verify 1.2 MB upload is rejected dynamically
    client.put(
        "/api/v1/settings/documents.max_upload_mb",
        headers=bearer(super_token),
        json={"value": 1},
    )
    oversized = b"%PDF-1.4\n" + (b"0" * (1_200_000))
    up_over = client.post(
        f"/api/v1/requests/{req2_id}/attachments",
        headers=bearer(stu1_token),
        files={"file": ("big.pdf", oversized, "application/pdf")},
    )
    assert up_over.status_code == 422
    assert "1 MB" in up_over.json()["error"]["message"]
