"""End-to-end Desktop test: Login/Bootstrap UI -> Real Detached FastAPI -> All Views -> Detached Survival."""

from __future__ import annotations

import socket
from pathlib import Path

from app.api_client.client import BackendApiClient
from app.components import CampusSearchDialog
from app.config import DesktopConfig
from app.main_window import CampusMainWindow
from app.server_host.manager import ServerHostManager


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_desktop_full_workflows_and_detached_survival(qtbot, tmp_path: Path, monkeypatch) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    data_dir = tmp_path / "e2e_data"
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    cfg_path = tmp_path / "desktop_config.json"
    monkeypatch.setenv("CAMPUSONE_DESKTOP_CONFIG", str(cfg_path))
    cfg = DesktopConfig.load(cfg_path)
    cfg.backend_url = base_url
    cfg.server_data_dir = str(data_dir)
    cfg.server_port = port
    cfg.save(cfg_path)

    manager = ServerHostManager(repo_root=repo_root, data_dir=data_dir)
    try:
        pid = manager.start(bind_host="127.0.0.1", port=port, env_name="test", wait_healthy_seconds=15.0)
        assert pid > 0

        win = CampusMainWindow(config=cfg)
        qtbot.addWidget(win)
        win.show()

        # 1. Fresh DB triggers Setup Required on LoginView
        qtbot.waitUntil(lambda: win.login_view.conn_badge.text() == "Setup Required", timeout=8000)
        assert win.login_view.tabs.currentIndex() == 1

        # 2. Bootstrap Super Admin through LoginView UI
        win.login_view.boot_inst_name.setText("CAMPUS ONE E2E University")
        win.login_view.boot_full_name.setText("Dr. Root Admin")
        win.login_view.boot_inst_id.setText("SUP-001")
        win.login_view.boot_email.setText("super@campusone.local")
        win.login_view.boot_staff_no.setText("STAFF-001")
        win.login_view.boot_office.setText("IT Directorate")
        win.login_view.boot_pw.setText("SuperSecret123!")
        win.login_view.boot_pw2.setText("SuperSecret123!")
        win.login_view.bootstrap_btn.click()

        qtbot.waitUntil(lambda: win.session.is_authenticated and win.session.is_super_admin, timeout=8000)
        assert set(win.sidebar._buttons.keys()) >= {
            "dashboard",
            "students",
            "teachers",
            "users",
            "admins_roles",
            "academics",
            "requests",
            "ai_assistant",
            "notifications",
            "reports",
            "audit",
            "server",
            "settings",
        }

        # 3. Populate real persisted records via win.api_client
        c = win.api_client
        fac = c.create_faculty({"code": "ENG", "name": "Engineering"})
        dept = c.create_department({"faculty_id": fac["id"], "code": "CS", "name": "Computer Science"})
        prog = c.create_program({"department_id": dept["id"], "code": "BSCS", "name": "B.Sc. CS", "degree_level": "Bachelor"})
        term = c.create_term(
            {"code": "2026F", "name": "Fall 2026", "start_date": "2026-09-01", "end_date": "2027-01-15", "is_active": True}
        )
        course = c.create_course(
            {"department_id": dept["id"], "term_id": term["id"], "code": "CS101", "title": "Algorithms", "credits": 4}
        )
        stu = c.create_user(
            {
                "institutional_id": "STU-101",
                "email": "stu101@campusone.local",
                "full_name": "Alice Student",
                "role": "student",
                "password": "Password123!",
                "status": "active",
                "must_change_password": False,
                "student_profile": {"student_number": "S-101", "program_id": prog["id"], "admission_year": 2026},
            }
        )
        tch = c.create_user(
            {
                "institutional_id": "TCH-101",
                "email": "tch101@campusone.local",
                "full_name": "Prof. Ada",
                "role": "teacher",
                "password": "Password123!",
                "status": "active",
                "must_change_password": False,
                "teacher_profile": {"employee_number": "E-101", "department_id": dept["id"], "academic_rank": "Professor"},
            }
        )
        c.enroll_student({"student_id": stu["id"], "course_id": course["id"], "status": "enrolled"})
        c.assign_teacher({"teacher_id": tch["id"], "course_id": course["id"], "assignment_role": "lead"})
        tpl = c.create_template({"slug": "enr-cert", "title": "Enrollment Certificate", "form_schema": {"fields": ["reason"]}})
        svc = c.create_service(
            {
                "code": "CERT-ENR",
                "title": "Certificate of Enrollment",
                "category": "Certificates",
                "template_id": tpl["id"],
                "requires_teacher_endorsement": True,
                "sla_hours": 48,
            }
        )
        req = c.create_request(
            {
                "service_id": svc["id"],
                "student_id": stu["id"],
                "course_id": course["id"],
                "assigned_teacher_id": tch["id"],
                "priority": "high",
                "payload": {"reason": "Visa"},
            }
        )
        c.transition_request(req["id"], {"to_status": "approved", "rationale": "Verified"})

        # Prompt 6 Document Engine E2E: update template, generate ReportLab PDF, inspect, PNG preview, verify
        updated_tpl = c.update_template(
            tpl["id"],
            {
                "title": "Official Enrollment Certificate",
                "pdf_layout_config": {
                    "document_heading": "Certificate of Active Enrollment",
                    "signatory_title": "Office of the Registrar",
                    "include_courses_table": True,
                },
            },
        )
        assert updated_tpl["version"] == 2

        issued_doc = c.generate_official_pdf(req["id"])
        assert issued_doc["kind"] == "official_pdf"
        assert issued_doc["verification_code"].startswith("VER-")

        insp = c.inspect_document(issued_doc["id"])
        assert insp["integrity_verified"] is True
        assert insp["pdf_valid"] is True
        assert insp["page_count"] >= 1

        png_bytes, total_pages = c.preview_document_page(issued_doc["id"], page_number=1)
        assert total_pages >= 1
        assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
        from PySide6.QtGui import QPixmap

        pix = QPixmap()
        assert pix.loadFromData(png_bytes) and not pix.isNull()

        ver = c.verify_document_code(issued_doc["verification_code"])
        assert ver["valid"] is True
        assert ver["document_status"] == "authentic"
        assert "owner_name" not in ver

        pol = c.get_storage_policy()
        assert pol["vault_document_count"] >= 1
        scan = c.verify_vault_integrity()
        assert scan["issue_count"] == 0

        completed_req = c.transition_request(req["id"], {"to_status": "completed", "rationale": "Delivered"})
        assert completed_req["status"] == "completed"

        # Prompt 7 Local CPU AI E2E: policy corpus, TF-IDF search, advisory triage, completeness & PDF analysis
        pol_doc = c.create_policy_document(
            {
                "title": "Visa Enrollment Certificate SLA",
                "category": "Enrollment",
                "content_text": "Enrollment certificates for student visas are processed within 48 hours.",
            }
        )
        assert pol_doc["title"] == "Visa Enrollment Certificate SLA"
        ai_hits = c.ai_intelligent_search("student visa")
        assert ai_hits["advisory_only"] is True
        assert ai_hits["total"] >= 1
        triage = c.triage_request(req["id"])
        assert triage["advisory_only"] is True
        comp = c.check_request_completeness(req["id"])
        assert comp["advisory_only"] is True
        doc_ai = c.analyze_document(issued_doc["id"])
        assert doc_ai["advisory_only"] is True and doc_ai["needs_ocr"] is False
        ai_stat = c.get_ai_status()
        assert ai_stat["enabled"] is True and ai_stat["auto_decision_prohibited"] is True

        c.create_announcement(
            {"scope_type": "campus", "title": "Term Calendar Published", "body": "Welcome to Fall 2026.", "is_pinned": True}
        )

        # 4. Verify Dashboard KPIs reflect real SQLite rows
        win.navigate_to("dashboard")
        qtbot.waitUntil(
            lambda: (
                win.dashboard_view.kpi_students.value_lbl.text() == "1"
                and win.dashboard_view.kpi_teachers.value_lbl.text() == "1"
                and win.dashboard_view.kpi_processed.value_lbl.text() == "1"
            ),
            timeout=8000,
        )

        # 5. Navigate across all Super Admin modules and verify real data loads
        win.navigate_to("students")
        qtbot.waitUntil(lambda: win.students_view.table.rowCount() == 1, timeout=8000)

        win.navigate_to("teachers")
        qtbot.waitUntil(lambda: win.teachers_view.table.rowCount() == 1, timeout=8000)

        win.navigate_to("users")
        qtbot.waitUntil(lambda: win.users_view.table.rowCount() == 3, timeout=8000)

        win.navigate_to("admins_roles")
        qtbot.waitUntil(lambda: win.admins_roles_view.admins_table.rowCount() == 1, timeout=8000)

        win.navigate_to("academics")
        qtbot.waitUntil(lambda: win.academics_view.courses_table.rowCount() == 1, timeout=8000)
        assert win.academics_view.enrollments_table.rowCount() == 1
        assert win.academics_view.assign_table.rowCount() == 1

        win.navigate_to("requests")
        qtbot.waitUntil(lambda: win.requests_view.req_table.rowCount() == 1, timeout=8000)
        assert win.requests_view.svc_table.rowCount() == 1
        assert win.requests_view.vault_table.rowCount() >= 1

        win.navigate_to("ai_assistant")
        qtbot.waitUntil(lambda: win.ai_assistant_view.policies_table.rowCount() >= 1, timeout=8000)
        assert win.ai_assistant_view.runs_table.rowCount() >= 0

        win.navigate_to("notifications")
        qtbot.waitUntil(lambda: win.notifications_view.ann_table.rowCount() == 1, timeout=8000)

        win.navigate_to("reports")
        qtbot.waitUntil(lambda: win.reports_view.svc_table.rowCount() == 1, timeout=8000)

        win.navigate_to("audit")
        qtbot.waitUntil(lambda: win.audit_logs_view.table.rowCount() >= 1, timeout=8000)

        win.navigate_to("server")
        qtbot.waitUntil(lambda: "Running (PID" in win.server_view.status_badge.text(), timeout=8000)
        assert len(manager.read_recent_logs()) > 0
        win.server_view.backup_btn.click()
        qtbot.waitUntil(lambda: win.server_view.backups_table.rowCount() >= 1, timeout=8000)

        win.navigate_to("settings")
        qtbot.waitUntil(lambda: win.settings_view.sys_table.rowCount() >= 1, timeout=8000)

        # 6. Search dialog
        search_dlg = CampusSearchDialog(win.api_client, win.runner, parent=win)
        search_dlg.query_input.setText("CS101")
        search_dlg._run_search()
        qtbot.waitUntil(lambda: search_dlg.results_table.rowCount() >= 1, timeout=8000)
        search_dlg.close()

        # 7. Switch to Teacher role -> verify restricted navigation & scoped data
        tch_client = BackendApiClient(base_url, "desktop-teacher-test")
        tch_tokens = tch_client.login("TCH-101", "Password123!")
        win.apply_authenticated_session(tch_tokens)
        assert "users" not in win.sidebar._buttons
        assert "admins_roles" not in win.sidebar._buttons
        assert "audit" not in win.sidebar._buttons
        assert "server" not in win.sidebar._buttons
        assert {"dashboard", "students", "academics", "requests", "notifications", "teachers", "settings"}.issubset(
            set(win.sidebar._buttons.keys())
        )
        win.navigate_to("teachers")
        qtbot.waitUntil(lambda: win.teachers_view.table.rowCount() == 1, timeout=8000)

        # 8. Closing main window leaves detached server running!
        win.close()
        assert manager.is_running() is True
        probe = BackendApiClient(base_url, "post-close-probe")
        assert probe.get_health()["status"] == "ok"
    finally:
        manager.stop()

    assert manager.is_running() is False
