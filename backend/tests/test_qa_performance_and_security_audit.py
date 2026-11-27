"""Prompt 11 QA Audit: Security Headers, Backup Tamper Defense & Real Performance Benchmarks."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import psutil
from fastapi.testclient import TestClient

from app.core.config import Settings
from tests.conftest import bearer, bootstrap_super_admin


def test_security_audit_headers_messaging_backup_and_tokens(client: TestClient, isolated_settings: Settings) -> None:
    """Verify Prompt 11 security audit assertions: no-store headers, invalid tokens, messaging scope, backup tamper defense."""
    sup = bootstrap_super_admin(client)
    sup_hdr = bearer(sup["access_token"])

    # 1. Invalid / tampered / wrong-type tokens rejected with 401 and zero internal trace exposure
    for bad_token in ("not-a-jwt", f"{sup['access_token']}tampered", sup["refresh_token"]):
        r = client.get("/api/v1/profile", headers=bearer(bad_token))
        assert r.status_code == 401
        body = r.json()
        assert "error" in body and body["error"]["code"]
        assert "Traceback" not in r.text

    # 2. Prompt 11 security fix: /api/v1/messages/* and /api/v1/system/* return Cache-Control: no-store + Pragma: no-cache
    for path in ("/api/v1/messages/threads", "/api/v1/messages/contacts", "/api/v1/system/database/status"):
        resp = client.get(path, headers=sup_hdr)
        assert resp.status_code == 200
        assert resp.headers.get("Cache-Control") == "no-store"
        assert resp.headers.get("Pragma") == "no-cache"
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"

    # 3. Provision two students + suspended admin + service + request to test messaging boundary cases
    fac = client.post("/api/v1/academics/faculties", headers=sup_hdr, json={"code": "SEC", "name": "Security Test"}).json()
    dept = client.post(
        "/api/v1/academics/departments",
        headers=sup_hdr,
        json={"faculty_id": fac["id"], "code": "SC", "name": "SecDept"},
    ).json()
    prog = client.post(
        "/api/v1/academics/programs",
        headers=sup_hdr,
        json={"department_id": dept["id"], "code": "BSS", "name": "B.Sc. Sec", "degree_level": "Bachelor"},
    ).json()
    s1 = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "STU-S1",
            "email": "stus1@campusone.local",
            "full_name": "Student Sec 1",
            "role": "student",
            "password": "Password123!",
            "status": "active",
            "must_change_password": False,
            "student_profile": {"student_number": "SS1", "program_id": prog["id"], "admission_year": 2026},
        },
    ).json()
    s2 = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "STU-S2",
            "email": "stus2@campusone.local",
            "full_name": "Student Sec 2",
            "role": "student",
            "password": "Password123!",
            "status": "active",
            "must_change_password": False,
            "student_profile": {"student_number": "SS2", "program_id": prog["id"], "admission_year": 2026},
        },
    ).json()
    susp_adm = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "ADM-SUSP",
            "email": "admsusp@campusone.local",
            "full_name": "Suspended Admin",
            "role": "admin",
            "password": "Password123!",
            "status": "suspended",
            "must_change_password": False,
        },
    ).json()
    tpl = client.post("/api/v1/templates", headers=sup_hdr, json={"slug": "sec-tpl", "title": "Sec Cert"}).json()
    svc = client.post(
        "/api/v1/services",
        headers=sup_hdr,
        json={"code": "SEC-SVC", "title": "Sec Service", "category": "General", "template_id": tpl["id"]},
    ).json()

    s1_hdr = bearer(
        client.post(
            "/api/v1/auth/login",
            json={"identifier": "STU-S1", "password": "Password123!", "device_id": "d-s1", "platform": "android"},
        ).json()["access_token"]
    )
    s2_hdr = bearer(
        client.post(
            "/api/v1/auth/login",
            json={"identifier": "STU-S2", "password": "Password123!", "device_id": "d-s2", "platform": "android"},
        ).json()["access_token"]
    )
    req_s2 = client.post(
        "/api/v1/requests",
        headers=s2_hdr,
        json={"service_id": svc["id"], "priority": "normal", "payload": {"reason": "S2 Private"}},
    ).json()

    # Student 1 cannot attach Student 2's request_id to a message thread nor message a suspended admin
    assert (
        client.post(
            "/api/v1/messages/threads",
            headers=s1_hdr,
            json={"recipient_id": sup["user"]["id"], "request_id": req_s2["id"], "body": "Probe"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/messages/threads",
            headers=s1_hdr,
            json={"recipient_id": susp_adm["id"], "body": "Hi"},
        ).status_code
        == 422
    )
    assert s1["id"] != s2["id"]

    # Non-Super Admin cannot call backup restore
    backup = client.post("/api/v1/system/backups", headers=sup_hdr).json()
    assert client.post(f"/api/v1/system/backups/{backup['id']}/restore", headers=s1_hdr).status_code == 403

    # 4. Tamper backup file on disk -> guarded restore MUST fail checksum validation (422) without touching live DB
    backup_path = isolated_settings.resolved_data_dir / "backups" / backup["filename"]
    raw = bytearray(backup_path.read_bytes())
    raw[-1] = raw[-1] ^ 0xFF
    backup_path.write_bytes(bytes(raw))

    tamper_restore = client.post(f"/api/v1/system/backups/{backup['id']}/restore", headers=sup_hdr)
    assert tamper_restore.status_code == 422
    assert "checksum mismatch" in tamper_restore.json()["error"]["message"].lower()
    assert client.post("/api/v1/system/database/integrity-check", headers=sup_hdr).json()["ok"] is True


def test_performance_and_resource_benchmarks(client: TestClient) -> None:
    """Measure real execution latency & RSS footprint across API, SQLite, ReportLab/PyMuPDF, and CPU AI."""
    sup = bootstrap_super_admin(client)
    sup_hdr = bearer(sup["access_token"])

    fac = client.post("/api/v1/academics/faculties", headers=sup_hdr, json={"code": "PERF", "name": "Engineering"}).json()
    dept = client.post(
        "/api/v1/academics/departments",
        headers=sup_hdr,
        json={"faculty_id": fac["id"], "code": "CS", "name": "CS"},
    ).json()
    prog = client.post(
        "/api/v1/academics/programs",
        headers=sup_hdr,
        json={"department_id": dept["id"], "code": "BS", "name": "BSc", "degree_level": "Bachelor"},
    ).json()
    stu = client.post(
        "/api/v1/users",
        headers=sup_hdr,
        json={
            "institutional_id": "STU-PERF",
            "email": "stuperf@campusone.local",
            "full_name": "Perf Student",
            "role": "student",
            "password": "Password123!",
            "status": "active",
            "must_change_password": False,
            "student_profile": {"student_number": "SP1", "program_id": prog["id"], "admission_year": 2026},
        },
    ).json()
    tpl = client.post(
        "/api/v1/templates",
        headers=sup_hdr,
        json={"slug": "perf-cert", "title": "Enrollment Certificate", "form_schema": {"fields": ["reason"]}},
    ).json()
    svc = client.post(
        "/api/v1/services",
        headers=sup_hdr,
        json={"code": "PERF-ENR", "title": "Certificate of Enrollment", "category": "Certificates", "template_id": tpl["id"]},
    ).json()

    for idx in range(5):
        client.post(
            "/api/v1/ai/policies",
            headers=sup_hdr,
            json={
                "title": f"Academic Policy {idx}",
                "category": "Policies",
                "content_text": f"Official university transcript and enrollment rule section {idx} with SLA 48 hours.",
            },
        )
    req_ids: list[str] = []
    for idx in range(25):
        r = client.post(
            "/api/v1/requests",
            headers=sup_hdr,
            json={"service_id": svc["id"], "student_id": stu["id"], "priority": "normal", "payload": {"reason": f"Visa {idx}"}},
        ).json()
        req_ids.append(r["id"])
    target_req_id = req_ids[0]
    client.post(f"/api/v1/requests/{target_req_id}/transition", headers=sup_hdr, json={"to_status": "approved"})

    # Measure /health (25 requests)
    health_ms: list[float] = []
    for _ in range(25):
        t0 = time.perf_counter()
        assert client.get("/api/v1/system/health").status_code == 200
        health_ms.append((time.perf_counter() - t0) * 1000.0)
    health_ms.sort()

    # Measure Argon2id login
    t0 = time.perf_counter()
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"identifier": "STU-PERF", "password": "Password123!", "device_id": "perf-dev", "platform": "android"},
        ).status_code
        == 200
    )
    login_ms = (time.perf_counter() - t0) * 1000.0

    # Measure SQLite paginated requests + unified FTS/SQL search
    t0 = time.perf_counter()
    assert client.get("/api/v1/requests", headers=sup_hdr, params={"page": 1, "page_size": 25}).status_code == 200
    list_req_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    assert client.get("/api/v1/search", headers=sup_hdr, params={"q": "Perf"}).status_code == 200
    search_ms = (time.perf_counter() - t0) * 1000.0

    # Measure ReportLab PDF generation, PyMuPDF inspect & PNG preview
    t0 = time.perf_counter()
    gen = client.post(f"/api/v1/requests/{target_req_id}/generate-pdf", headers=sup_hdr)
    assert gen.status_code == 201
    pdf_gen_ms = (time.perf_counter() - t0) * 1000.0
    doc_id = gen.json()["id"]

    t0 = time.perf_counter()
    assert client.get(f"/api/v1/documents/{doc_id}/inspect", headers=sup_hdr).status_code == 200
    pdf_inspect_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    assert client.get(f"/api/v1/documents/{doc_id}/preview-pages/1", headers=sup_hdr).status_code == 200
    pdf_preview_ms = (time.perf_counter() - t0) * 1000.0

    # Measure CPU AI search, triage & completeness
    t0 = time.perf_counter()
    assert client.get("/api/v1/ai/search", headers=sup_hdr, params={"q": "transcript SLA"}).status_code == 200
    ai_search_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    assert client.post(f"/api/v1/ai/triage/{target_req_id}", headers=sup_hdr).status_code == 200
    ai_triage_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    assert client.post(f"/api/v1/ai/requests/{target_req_id}/completeness", headers=sup_hdr).status_code == 200
    ai_comp_ms = (time.perf_counter() - t0) * 1000.0

    rss_mb = psutil.Process().memory_info().rss / (1024.0 * 1024.0)
    p95_idx = min(len(health_ms) - 1, max(0, math.ceil(0.95 * len(health_ms)) - 1))
    metrics = {
        "health_p50_ms": round(health_ms[len(health_ms) // 2], 2),
        "health_p95_ms": round(health_ms[p95_idx], 2),
        "login_argon2_ms": round(login_ms, 2),
        "sqlite_list_requests_ms": round(list_req_ms, 2),
        "unified_search_ms": round(search_ms, 2),
        "pdf_generate_reportlab_ms": round(pdf_gen_ms, 2),
        "pdf_inspect_pymupdf_ms": round(pdf_inspect_ms, 2),
        "pdf_render_png_ms": round(pdf_preview_ms, 2),
        "ai_tfidf_search_ms": round(ai_search_ms, 2),
        "ai_triage_ms": round(ai_triage_ms, 2),
        "ai_completeness_ms": round(ai_comp_ms, 2),
        "process_rss_mb": round(rss_mb, 2),
    }
    print(f"PERF_METRICS={json.dumps(metrics)}")
    Path("perf_metrics.json").unlink(missing_ok=True)
    assert metrics["health_p95_ms"] < 250.0
    assert metrics["pdf_generate_reportlab_ms"] < 5000.0
    assert metrics["ai_tfidf_search_ms"] < 2000.0
    assert metrics["process_rss_mb"] < 768.0
