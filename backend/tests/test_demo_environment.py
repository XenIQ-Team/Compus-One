"""Automated tests for CAMPUS ONE isolated demo environment, idempotent seeding, RBAC, PDFs, and reset."""

from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import Settings
from app.db.models.academics import (
    AcademicProgram,
    AcademicTerm,
    Course,
    Department,
    Enrollment,
    Faculty,
    StudentProfile,
    TeacherAssignment,
)
from app.db.models.ai import AiModelRun
from app.db.models.comms import Announcement, Message, Notification
from app.db.models.identity import User
from app.db.models.paperwork import AdministrativeRequest, AdministrativeService, Document, DocumentTemplate
from app.db.session import create_db_engine, create_session_factory
from app.demo.dataset import DEMO_USERS
from app.demo.seeder import reset_demo_environment, seed_demo_environment
from app.main import create_app
from tests.conftest import bearer


def _demo_settings(base_dir: Path) -> Settings:
    return Settings(
        env="demo",
        data_dir=base_dir,
        jwt_secret="demo-test-jwt-secret-key-with-more-than-32-chars",
        lan_discovery_enabled=False,
    )


def test_demo_init_idempotency_referential_integrity_and_vault(tmp_path: Path) -> None:
    settings = _demo_settings(tmp_path / "demo_data")

    first = seed_demo_environment(settings)
    assert first["ok"] is True
    assert first["environment"] == "demo"
    assert first["already_seeded"] is False
    assert Path(first["db_path"]).name == "campus_one_demo.db"

    counts = first["counts"]
    assert counts["faculties"] == 3
    assert counts["departments"] == 5
    assert counts["programs"] == 5
    assert counts["terms"] == 2
    assert counts["courses"] == 8
    assert counts["users"] == 17
    assert counts["student_profiles"] == 10
    assert counts["teacher_profiles"] == 4
    assert counts["admin_profiles"] == 3
    assert counts["enrollments"] == 28
    assert counts["teacher_assignments"] == 9
    assert counts["templates"] == 5
    assert counts["services"] == 6
    assert counts["requests"] == 14
    assert counts["documents"] == 9  # 4 official PDFs + 5 attachment PDFs
    assert counts["announcements"] == 6
    assert counts["messages"] == 7
    assert counts["policy_documents"] == 6
    assert counts["ai_model_runs"] == 2
    assert counts["ai_predictions"] >= 1
    assert counts["backup_records"] == 1

    # Running seed_demo_environment a second time MUST be strictly idempotent (zero duplicates)
    second = seed_demo_environment(settings)
    assert second["ok"] is True
    assert second["already_seeded"] is True
    assert second["counts"] == counts

    # SQLite PRAGMA integrity & foreign key checks
    with contextlib.closing(sqlite3.connect(str(settings.resolved_db_path))) as conn:
        assert conn.execute("PRAGMA integrity_check;").fetchone()[0].lower() == "ok"
        assert conn.execute("PRAGMA foreign_key_check;").fetchall() == []

    # Verify every relational pointer and notification reference points to a real record
    engine = create_db_engine(settings.resolved_database_url)
    try:
        sf = create_session_factory(engine)
        with sf() as db:
            fac_ids = set(db.scalars(select(Faculty.id)).all())
            dept_rows = db.scalars(select(Department)).all()
            assert all(d.faculty_id in fac_ids for d in dept_rows)
            dept_ids = {d.id for d in dept_rows}

            prog_rows = db.scalars(select(AcademicProgram)).all()
            assert all(p.department_id in dept_ids for p in prog_rows)
            prog_ids = {p.id for p in prog_rows}

            term_ids = set(db.scalars(select(AcademicTerm.id)).all())
            course_rows = db.scalars(select(Course)).all()
            assert all(c.department_id in dept_ids and c.term_id in term_ids for c in course_rows)
            course_ids = {c.id for c in course_rows}

            user_ids = set(db.scalars(select(User.id)).all())
            assert all(sp.user_id in user_ids and sp.program_id in prog_ids for sp in db.scalars(select(StudentProfile)).all())
            assert all(e.student_id in user_ids and e.course_id in course_ids for e in db.scalars(select(Enrollment)).all())
            assert all(
                ta.teacher_id in user_ids and ta.course_id in course_ids
                for ta in db.scalars(select(TeacherAssignment)).all()
            )

            tpl_ids = set(db.scalars(select(DocumentTemplate.id)).all())
            svc_rows = db.scalars(select(AdministrativeService)).all()
            assert all(s.template_id in tpl_ids for s in svc_rows)
            svc_ids = {s.id for s in svc_rows}

            req_rows = db.scalars(select(AdministrativeRequest)).all()
            assert all(r.service_id in svc_ids and r.student_id in user_ids for r in req_rows)
            req_ids = {r.id for r in req_rows}

            doc_rows = db.scalars(select(Document)).all()
            doc_ids = {d.id for d in doc_rows}
            for doc in doc_rows:
                assert doc.owner_id in user_ids
                p = (settings.resolved_vault_dir / doc.storage_key).resolve()
                assert p.exists()
                pdf = pymupdf.open(str(p))
                try:
                    assert pdf.page_count >= 1
                finally:
                    pdf.close()

            ann_ids = set(db.scalars(select(Announcement.id)).all())
            msg_tids = set(db.scalars(select(Message.thread_id)).all())
            for n in db.scalars(select(Notification)).all():
                assert n.user_id in user_ids
                if n.entity_type == "request":
                    assert n.entity_id in req_ids
                elif n.entity_type == "document":
                    assert n.entity_id in doc_ids
                elif n.entity_type == "announcement":
                    assert n.entity_id in ann_ids
                elif n.entity_type == "message_thread":
                    assert n.entity_id in msg_tids

            # Local CPU AI trained models must both be active & ready
            runs = db.scalars(select(AiModelRun).where(AiModelRun.is_active.is_(True))).all()
            assert {r.model_name for r in runs} == {"request_categorizer", "document_classifier"}
            assert all(r.status == "ready" for r in runs)
    finally:
        engine.dispose()


def test_demo_auth_api_retrieval_and_rbac(tmp_path: Path) -> None:
    settings = _demo_settings(tmp_path / "demo_api")
    seed_demo_environment(settings)

    creds = {str(u["institutional_id"]): str(u["password"]) for u in DEMO_USERS}
    app = create_app(settings)
    with TestClient(app) as client:
        health = client.get("/api/v1/system/health")
        assert health.status_code == 200
        assert health.json()["environment"] == "demo"

        info = client.get("/api/v1/system/info")
        assert info.status_code == 200
        assert info.json()["environment"] == "demo"
        assert info.json()["setup_completed"] is True

        def _login(inst_id: str) -> dict:
            resp = client.post(
                "/api/v1/auth/login",
                json={
                    "identifier": inst_id,
                    "password": creds[inst_id],
                    "device_id": f"test-{inst_id}",
                    "platform": "api-client",
                },
            )
            assert resp.status_code == 200, resp.text
            return dict(resp.json())

        sup_tok = _login("SUP-DEMO-01")["access_token"]
        adm_tok = _login("ADM-DEMO-01")["access_token"]
        tch_tok = _login("TCH-DEMO-01")["access_token"]
        stu1_tok = _login("STU-DEMO-01")["access_token"]
        stu2_tok = _login("STU-DEMO-02")["access_token"]

        # Student sees own academics, courses w/ timetable, requests, official PDF download, AI search & messages
        stu_dash = client.get("/api/v1/reports/dashboard", headers=bearer(stu1_tok)).json()
        assert stu_dash["courses_total"] >= 4
        assert stu_dash["total_requests"] >= 3

        stu_rec = client.get("/api/v1/students/me", headers=bearer(stu1_tok)).json()
        assert stu_rec["program_name"] == "B.Sc. in Computer Science"
        stu_courses = client.get("/api/v1/academics/courses", headers=bearer(stu1_tok)).json()
        assert len(stu_courses) >= 4
        assert any("days" in c["schedule"] for c in stu_courses)

        stu_reqs = client.get("/api/v1/requests", headers=bearer(stu1_tok)).json()["items"]
        assert len(stu_reqs) == 3
        issued_req = next(r for r in stu_reqs if r["reference_code"] == "REQ-DEMO-2026-001")
        detail = client.get(f"/api/v1/requests/{issued_req['id']}", headers=bearer(stu1_tok)).json()
        official_doc = next(d for d in detail["documents"] if d["kind"] == "official_pdf")

        pdf_dl = client.get(f"/api/v1/documents/{official_doc['id']}/download", headers=bearer(stu1_tok))
        assert pdf_dl.status_code == 200
        assert pdf_dl.content.startswith(b"%PDF-")

        # Non-PII QR verification for seeded VER-DEMO-0001
        ver = client.get("/api/v1/documents/verify/VER-DEMO-0001")
        assert ver.status_code == 200 and ver.json()["valid"] is True
        assert "amina" not in ver.text.lower()

        # Student cannot view another student's request (RBAC preserved in demo mode!)
        stu2_reqs = client.get("/api/v1/requests", headers=bearer(stu2_tok)).json()["items"]
        assert client.get(f"/api/v1/requests/{stu2_reqs[0]['id']}", headers=bearer(stu1_tok)).status_code == 403

        # Teacher sees only assigned courses/students and cannot call admin endpoints
        tch_rec = client.get("/api/v1/teachers/me", headers=bearer(tch_tok)).json()
        assert tch_rec["department_name"] == "Computer Science & Software Engineering"
        tch_courses = client.get("/api/v1/academics/courses", headers=bearer(tch_tok)).json()
        assert any(c["code"] == "CS-301" for c in tch_courses)
        tch_students = client.get("/api/v1/students", headers=bearer(tch_tok)).json()
        assert 1 <= len(tch_students) < 10
        assert client.get("/api/v1/audit-logs", headers=bearer(tch_tok)).status_code == 403

        # Admin sees vault integrity cleanly (0 issues), requests across statuses, and Local AI triage
        vault = client.post("/api/v1/documents/verify-vault-integrity", headers=bearer(adm_tok)).json()
        assert vault["checked_count"] == 9 and vault["valid_count"] == 9 and vault["issue_count"] == 0

        ai_search = client.get("/api/v1/ai/search?q=internship+endorsement", headers=bearer(stu1_tok)).json()
        assert ai_search["total"] >= 1

        # Super Admin sees system settings & demo backup
        assert client.get("/api/v1/system/backups", headers=bearer(sup_tok)).status_code == 200
        assert len(client.get("/api/v1/system/backups", headers=bearer(sup_tok)).json()) == 1
        assert client.get("/api/v1/system/database/status", headers=bearer(adm_tok)).status_code == 403


def test_demo_reset_and_production_isolation(tmp_path: Path) -> None:
    prod_dir = tmp_path / "prod_data"
    demo_dir = tmp_path / "demo_data"

    prod_settings = Settings(
        env="production",
        data_dir=prod_dir,
        jwt_secret="prod-only-secret-key-more-than-thirty-two-chars",
        lan_discovery_enabled=False,
    )
    demo_settings = _demo_settings(demo_dir)

    # 1. Production mode must NEVER accept demo seeding or reset
    with pytest.raises(RuntimeError):
        seed_demo_environment(prod_settings)
    with pytest.raises(RuntimeError):
        reset_demo_environment(prod_settings)
    with pytest.raises(RuntimeError):
        seed_demo_environment(Settings(env="development", data_dir=demo_dir))

    # 2. Starting FastAPI in production leaves production DB completely empty of demo records
    with TestClient(create_app(prod_settings)) as prod_cli:
        assert prod_cli.get("/api/v1/system/info").json()["setup_completed"] is False
    assert prod_settings.resolved_db_path.exists()
    assert not (prod_dir / "campus_one_demo.db").exists()

    # 3. Seed demo cleanly while confirming production DB still has 0 users
    seeded = seed_demo_environment(demo_settings)
    assert seeded["counts"]["users"] == 17

    prod_engine = create_db_engine(prod_settings.resolved_database_url)
    try:
        with create_session_factory(prod_engine)() as pdb:
            assert int(pdb.scalar(select(func.count()).select_from(User)) or 0) == 0
    finally:
        prod_engine.dispose()

    # 4. Mutate demo DB + add extra file, then reset_demo_environment and confirm clean regeneration
    with TestClient(create_app(demo_settings)) as dcli:
        reg = dcli.post(
            "/api/v1/auth/register",
            json={
                "institutional_id": "STU-TEMP-999",
                "email": "temp.extra@northbridge-demo.edu",
                "full_name": "Temporary Showcase Registrant",
                "password": "TempPass123!",
            },
        )
        assert reg.status_code == 201

    reset_res = reset_demo_environment(demo_settings)
    assert reset_res["ok"] is True
    assert reset_res["reset_performed"] is True
    assert reset_res["counts"]["users"] == 17
    assert reset_res["counts"]["documents"] == 9
