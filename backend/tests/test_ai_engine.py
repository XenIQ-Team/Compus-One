"""Tests and CPU benchmarks for the local CAMPUS ONE AI engine (M13)."""

from __future__ import annotations

import pathlib
import time

import pymupdf
from fastapi.testclient import TestClient

from app.core.config import Settings
from tests.conftest import bearer, bootstrap_super_admin
from tests.test_requests_comms_reports_search import _login, _seed_academic_and_users


def _make_pdf(text: str | None) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    raw = doc.tobytes()
    doc.close()
    return raw


def test_ai_module_isolation_and_cold_start_honest_fallbacks(client: TestClient) -> None:
    # 1. Verify zero cloud/paid AI SDK imports in backend/app/ai or ai_service.py
    ai_dir = pathlib.Path(__file__).resolve().parents[1] / "app" / "ai"
    forbidden = ("openai", "anthropic", "litellm", "google.generativeai", "google.genai", "cohere", "boto3")
    for py_file in list(ai_dir.glob("*.py")) + [ai_dir.parent / "services" / "ai_service.py"]:
        src = py_file.read_text(encoding="utf-8").lower()
        for mod in forbidden:
            assert mod not in src, f"Forbidden cloud AI reference '{mod}' found in {py_file.name}"

    sup = bootstrap_super_admin(client)
    super_token = str(sup["access_token"])
    ids = _seed_academic_and_users(client, super_token)
    stu1_token = _login(client, "STU-101", "Password123!")

    # Create service with required fields
    tpl = client.post(
        "/api/v1/templates",
        headers=bearer(super_token),
        json={"slug": "ai-cold-tpl", "title": "Cold Template", "form_schema": {"fields": ["reason", "destination"]}},
    ).json()
    svc = client.post(
        "/api/v1/services",
        headers=bearer(super_token),
        json={
            "code": "AI-ENR",
            "title": "Enrollment Verification Letter",
            "category": "Enrollment",
            "description": "Official active enrollment letter for visa and scholarship purposes.",
            "template_id": tpl["id"],
            "requires_teacher_endorsement": True,
        },
    ).json()

    # Cold-start retrain cleanly reports insufficient_data with zero fabricated accuracy
    cold_retrain = client.post(
        "/api/v1/ai/models/retrain",
        headers=bearer(super_token),
        json={"models": None},
    )
    assert cold_retrain.status_code == 201, cold_retrain.text
    runs = cold_retrain.json()["runs"]
    assert len(runs) == 2
    for r in runs:
        assert r["status"] == "insufficient_data"
        assert r["is_active"] is False
        assert "accuracy" not in r["metrics"]
        assert len(r["limitations"]) >= 1

    # Incomplete request lacking destination & course link
    req = client.post(
        "/api/v1/requests",
        headers=bearer(stu1_token),
        json={"service_id": svc["id"], "priority": "normal", "payload": {"reason": "Embassy deadline urgent"}},
    ).json()
    req_id = str(req["id"])

    # Completeness check detects missing fields and missing course endorsement link
    comp = client.post(f"/api/v1/ai/requests/{req_id}/completeness", headers=bearer(super_token))
    assert comp.status_code == 200, comp.text
    comp_data = comp.json()
    assert comp_data["advisory_only"] is True
    assert comp_data["is_complete"] is False
    assert "destination" in comp_data["missing_fields"]
    assert any("course" in w.lower() for w in comp_data["warnings"])

    # Triage runs fallback cleanly and NEVER mutates request status
    triage = client.post(f"/api/v1/ai/triage/{req_id}", headers=bearer(super_token))
    assert triage.status_code == 200, triage.text
    t_data = triage.json()
    assert t_data["advisory_only"] is True
    assert t_data["human_authorization_required"] is True
    assert t_data["inference_mode"] in {"tfidf_similarity", "rule_fallback"}
    assert t_data["suggested_priority"] == "urgent"

    after_req = client.get(f"/api/v1/requests/{req_id}", headers=bearer(super_token)).json()
    assert after_req["status"] == "submitted"

    # Scanned/blank PDF upload -> PyMuPDF reports needs_ocr=True honestly
    blank_pdf = _make_pdf(None)
    up = client.post(
        f"/api/v1/requests/{req_id}/attachments",
        headers=bearer(stu1_token),
        files={"file": ("scanned_passport.pdf", blank_pdf, "application/pdf")},
    )
    assert up.status_code == 201
    doc_id = str(up.json()["id"])

    analysis = client.post(f"/api/v1/ai/documents/{doc_id}/analyze", headers=bearer(super_token))
    assert analysis.status_code == 200, analysis.text
    a_data = analysis.json()
    assert a_data["needs_ocr"] is True
    assert a_data["advisory_only"] is True
    assert any("OCR" in lim for lim in a_data["limitations"])

    # Disable AI policy -> clean 503 AI_DISABLED
    client.put("/api/v1/settings/ai.enabled", headers=bearer(super_token), json={"value": False})
    disabled_resp = client.post(f"/api/v1/ai/triage/{req_id}", headers=bearer(super_token))
    assert disabled_resp.status_code == 503
    assert disabled_resp.json()["error"]["code"] == "AI_DISABLED"
    _ = ids


def test_ai_training_benchmark_pdf_extraction_and_rbac_search(
    client: TestClient,
    isolated_settings: Settings,
) -> None:
    sup = bootstrap_super_admin(client)
    super_token = str(sup["access_token"])
    ids = _seed_academic_and_users(client, super_token)
    stu1_token = _login(client, "STU-101", "Password123!")
    stu2_token = _login(client, "STU-102", "Password123!")

    tpl_id = client.post(
        "/api/v1/templates",
        headers=bearer(super_token),
        json={"slug": "bench-tpl", "title": "Benchmark Template", "form_schema": {"fields": ["reason"]}},
    ).json()["id"]

    categories = [
        ("ENR-CERT", "Enrollment Certificate", "Enrollment", "Confirm active student enrollment for housing or visa"),
        ("TRN-REC", "Official Transcript", "Transcripts", "Academic grade transcript with courses and GPA credits"),
        ("ATT-SCH", "Attendance Letter", "Attendance", "Lecture and laboratory attendance verification"),
        ("ATH-GEN", "Good Standing Attestation", "Attestations", "Dean attestation for external scholarship board"),
    ]
    svc_ids: dict[str, str] = {}
    for code, title, cat, desc in categories:
        svc = client.post(
            "/api/v1/services",
            headers=bearer(super_token),
            json={"code": code, "title": title, "category": cat, "description": desc, "template_id": tpl_id},
        ).json()
        svc_ids[cat] = str(svc["id"])

    # Seed 24 diverse requests across 4 categories (6 per category) + attachments & issued PDFs
    sample_reasons = {
        "Enrollment": [
            "Need active enrollment certificate for student housing lease renewal 2026-2027",
            "Active enrollment letter required for embassy visa application renewal",
            "Enrollment confirmation requested by national health insurance fund",
            "Confirm current semester registration and full-time enrollment status",
            "Student enrollment verification needed for railway student pass",
            "Active university enrollment certificate for banking student account",
        ],
        "Transcripts": [
            "Official academic transcript showing CS101 CS202 grades and GPA credits",
            "Sealed transcript of completed coursework and cumulative grade average",
            "Academic record transcript needed for graduate fellowship application",
            "Certified semester grade transcript and credit hours summary",
            "Official transcript of records for exchange semester credit transfer",
            "Complete university transcript with course codes and grade standings",
        ],
        "Attendance": [
            "School attendance confirmation for CS101 morning lecture participation",
            "Laboratory attendance certificate required for employer training leave",
            "Verify weekly class attendance during Fall 2026 term",
            "Formal attendance attestation for scholarship stipend compliance",
            "Confirm regular classroom attendance across engineering modules",
            "Semester lecture attendance verification letter for sponsor",
        ],
        "Attestations": [
            "Good academic standing attestation for international mobility grant",
            "Administrative attestation confirming disciplinary clear record",
            "Formal dean attestation for national research council scholarship",
            "University standing attestation for doctoral pre-admission committee",
            "Official administrative attestation for ministry fellowship review",
            "Certificate of good standing and academic integrity attestation",
        ],
    }

    created_reqs: list[tuple[str, str]] = []
    for cat, reasons in sample_reasons.items():
        for idx, reason in enumerate(reasons):
            req = client.post(
                "/api/v1/requests",
                headers=bearer(stu1_token),
                json={
                    "service_id": svc_ids[cat],
                    "course_id": ids["course1_id"],
                    "priority": "normal",
                    "payload": {"reason": reason, "term": "Fall 2026"},
                },
            ).json()
            rid = str(req["id"])
            created_reqs.append((cat, rid))
            # Approve & generate official PDF for 3 requests per category (12 official PDFs)
            if idx < 3:
                client.post(
                    f"/api/v1/requests/{rid}/transition",
                    headers=bearer(super_token),
                    json={"to_status": "approved", "rationale": "Verified"},
                )
                client.post(f"/api/v1/requests/{rid}/generate-pdf", headers=bearer(super_token))
            elif idx == 3:
                # Attach 4 supporting PDFs for the supporting_attachment class
                att_pdf = _make_pdf(f"Supporting receipt and passport copy for {cat} CS101 2026-10-01")
                client.post(
                    f"/api/v1/requests/{rid}/attachments",
                    headers=bearer(stu1_token),
                    files={"file": (f"supporting_{cat.lower()}.pdf", att_pdf, "application/pdf")},
                )

    # Train both local CPU scikit-learn models
    retrain = client.post("/api/v1/ai/models/retrain", headers=bearer(super_token), json={})
    assert retrain.status_code == 201, retrain.text
    runs = {r["model_name"]: r for r in retrain.json()["runs"]}
    assert runs["request_categorizer"]["status"] == "ready"
    assert runs["request_categorizer"]["sample_count"] == 24
    assert runs["request_categorizer"]["metrics"]["accuracy"] >= 0.7
    assert runs["document_classifier"]["status"] == "ready"
    assert runs["document_classifier"]["sample_count"] == 16
    assert runs["document_classifier"]["is_active"] is True

    # Verify explicit activation endpoint & joblib files persisted
    cat_run_id = runs["request_categorizer"]["id"]
    act = client.post(f"/api/v1/ai/models/runs/{cat_run_id}/activate", headers=bearer(super_token))
    assert act.status_code == 200 and act.json()["is_active"] is True
    assert len(list(isolated_settings.resolved_models_dir.glob("*.joblib"))) == 2

    # Run ML-mode triage + duplicate similarity detection + benchmark timing
    sample_req_id = created_reqs[0][1]
    t0 = time.perf_counter()
    ml_triage = client.post(f"/api/v1/ai/triage/{sample_req_id}", headers=bearer(super_token))
    triage_wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    assert ml_triage.status_code == 200, ml_triage.text
    td = ml_triage.json()
    assert td["inference_mode"] == "ml_model"
    assert td["predicted_category"] == "Enrollment"
    assert td["model_version"] == 1
    assert len(td["similar_requests"]) >= 1

    # Analyze an official PDF generated by ReportLab using PyMuPDF + trained document_classifier
    docs = client.get("/api/v1/documents", headers=bearer(super_token), params={"kind": "official_pdf"}).json()
    target_doc_id = str(docs[0]["id"])
    t1 = time.perf_counter()
    doc_an = client.post(f"/api/v1/ai/documents/{target_doc_id}/analyze", headers=bearer(super_token))
    doc_wall_ms = round((time.perf_counter() - t1) * 1000.0, 2)
    assert doc_an.status_code == 200, doc_an.text
    ad = doc_an.json()
    assert ad["inference_mode"] == "ml_model"
    assert ad["needs_ocr"] is False
    assert ad["word_count"] >= 20
    assert len(ad["extracted_metadata"]["verification_codes"]) >= 1
    assert len(ad["extracted_metadata"]["reference_codes"]) >= 1

    # Policy corpus + RBAC-scoped intelligent search
    pol = client.post(
        "/api/v1/ai/policies",
        headers=bearer(super_token),
        json={
            "title": "Visa Enrollment Attestation SLA Policy",
            "category": "Registrar Rules",
            "content_text": "Enrollment letters for embassy visas are processed within 48 hours of course verification.",
        },
    )
    assert pol.status_code == 201

    # Student 1 sees policy + own requests; Student 2 sees policy/services ONLY, NEVER Student 1's private requests
    s1_search = client.get("/api/v1/ai/search", headers=bearer(stu1_token), params={"q": "embassy visa", "limit": 10})
    assert s1_search.status_code == 200
    assert any(h["entity_type"] == "policy" for h in s1_search.json()["hits"])
    assert any(h["entity_type"] == "request" for h in s1_search.json()["hits"])

    s2_search = client.get("/api/v1/ai/search", headers=bearer(stu2_token), params={"q": "embassy visa", "limit": 10})
    assert s2_search.status_code == 200
    assert any(h["entity_type"] == "policy" for h in s2_search.json()["hits"])
    assert not any(h["entity_type"] == "request" for h in s2_search.json()["hits"])

    # Verify resource telemetry & status endpoint
    ai_status = client.get("/api/v1/ai/status", headers=bearer(super_token))
    assert ai_status.status_code == 200
    st = ai_status.json()
    assert st["enabled"] is True
    assert st["auto_decision_prohibited"] is True
    assert st["resources"]["total_inferences"] >= 4
    print(
        f"\n[AI_BENCHMARK] req_cat={runs['request_categorizer']['metrics']} "
        f"| doc_clf={runs['document_classifier']['metrics']} "
        f"| triage_ms={triage_wall_ms} | doc_analyze_ms={doc_wall_ms} "
        f"| rss_mb={st['resources']['process_rss_mb']}"
    )
