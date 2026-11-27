"""Prompt 10 End-to-End Integration Test: Scenarios A-F & Cross-Client Consistency."""

from __future__ import annotations

import hashlib
import socket
from pathlib import Path

from app.api_client.client import BackendApiClient
from app.components.dialogs import CampusConfirmDialog
from app.config import DesktopConfig
from app.main_window import CampusMainWindow
from app.server_host.manager import ServerHostManager


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_scenarios_a_through_f_and_cross_client_consistency(qtbot, tmp_path: Path, monkeypatch) -> None:
    """Exercise Scenarios A-F across Desktop PySide6 UI + Android client against real detached FastAPI + SQLite."""
    repo_root = Path(__file__).resolve().parents[2]
    data_dir = tmp_path / "prompt10_data"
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

        # Bootstrap Super Administrator via LoginView UI
        qtbot.waitUntil(lambda: win.login_view.conn_badge.text() == "Setup Required", timeout=8000)
        win.login_view.boot_inst_name.setText("CAMPUS ONE Prompt 10 Univ")
        win.login_view.boot_full_name.setText("Root Super Admin")
        win.login_view.boot_inst_id.setText("SUP-001")
        win.login_view.boot_email.setText("super@campusone.local")
        win.login_view.boot_staff_no.setText("STAFF-001")
        win.login_view.boot_office.setText("Rectorate")
        win.login_view.boot_pw.setText("SuperSecret123!")
        win.login_view.boot_pw2.setText("SuperSecret123!")
        win.login_view.bootstrap_btn.click()
        qtbot.waitUntil(lambda: win.session.is_authenticated and win.session.is_super_admin, timeout=8000)

        c = win.api_client
        fac = c.create_faculty({"code": "SCI", "name": "Science"})
        dept = c.create_department({"faculty_id": fac["id"], "code": "CS", "name": "Computer Science"})
        prog = c.create_program({"department_id": dept["id"], "code": "BSCS", "name": "B.Sc. CS", "degree_level": "Bachelor"})
        term = c.create_term(
            {"code": "2026F", "name": "Fall 2026", "start_date": "2026-09-01", "end_date": "2027-01-15", "is_active": True}
        )
        course = c.create_course(
            {"department_id": dept["id"], "term_id": term["id"], "code": "CS101", "title": "Algorithms", "credits": 4}
        )
        other_course = c.create_course(
            {"department_id": dept["id"], "term_id": term["id"], "code": "CS202", "title": "Compilers", "credits": 3}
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
        other_stu = c.create_user(
            {
                "institutional_id": "STU-202",
                "email": "stu202@campusone.local",
                "full_name": "Bob Unassigned",
                "role": "student",
                "password": "Password123!",
                "status": "active",
                "must_change_password": False,
                "student_profile": {"student_number": "S-202", "program_id": prog["id"], "admission_year": 2026},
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
        c.enroll_student({"student_id": other_stu["id"], "course_id": other_course["id"], "status": "enrolled"})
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

        # Scenario F: Super Admin creates an Administrator account & verifies Admins & Roles view
        _ = c.create_user(
            {
                "institutional_id": "ADM-002",
                "email": "admin2@campusone.local",
                "full_name": "Clara Registrar",
                "role": "admin",
                "password": "AdminPassword123!",
                "status": "active",
                "must_change_password": False,
                "admin_profile": {"staff_number": "STAFF-002", "office_unit": "Registrar"},
            }
        )
        roles = c.list_roles()
        admin_role = next(r for r in roles if r["slug"] == "admin")
        c.update_role_permissions(admin_role["id"], sorted(set(admin_role["permissions"])))
        win.navigate_to("admins_roles")
        qtbot.waitUntil(lambda: win.admins_roles_view.admins_table.rowCount() == 2, timeout=8000)

        # Scenario F check on Server Control Center: create & verify backup via UI
        win.navigate_to("server")
        win.server_view.backup_btn.click()
        qtbot.waitUntil(lambda: win.server_view.backups_table.rowCount() >= 1, timeout=8000)
        win.server_view.backups_table.selectRow(0)
        win.server_view.verify_backup_btn.click()
        qtbot.waitUntil(
            lambda: win.server_view.backups_table.item(0, 3) is not None
            and win.server_view.backups_table.item(0, 3).text() == "verified",
            timeout=8000,
        )

        # Verify CampusConfirmDialog.ask works cleanly on AiAssistantView policy deletion
        pol = c.create_policy_document(
            {
                "title": "Temporary Policy",
                "category": "Test",
                "content_text": "Temporary policy content used to verify confirmation dialog execution.",
            }
        )
        win.navigate_to("ai_assistant")
        qtbot.waitUntil(lambda: win.ai_assistant_view.policies_table.rowCount() >= 1, timeout=8000)
        for row_idx in range(win.ai_assistant_view.policies_table.rowCount()):
            win.ai_assistant_view.policies_table.selectRow(row_idx)
            data = win.ai_assistant_view.policies_table.selected_row_data()
            if data and data.get("id") == pol["id"]:
                break
        monkeypatch.setattr(CampusConfirmDialog, "ask", classmethod(lambda cls, *a, **k: True))
        win.ai_assistant_view._on_delete_policy()
        qtbot.waitUntil(lambda: win.ai_assistant_view.policies_table.rowCount() == 0, timeout=8000)

        # Switch Desktop session to newly provisioned Administrator (ADM-002)
        adm_desktop = BackendApiClient(base_url, "desktop-admin-002")
        adm_tokens = adm_desktop.login("ADM-002", "AdminPassword123!")
        win.apply_authenticated_session(adm_tokens)
        assert "admins_roles" not in win.sidebar._buttons
        assert "requests" in win.sidebar._buttons

        # Scenario A: Simulated Android Student logs in and submits document request + message thread
        android_student = BackendApiClient(base_url, "android-pixel-101")
        android_student.login("STU-101", "Password123!")
        req = android_student.create_request(
            {
                "service_id": svc["id"],
                "course_id": course["id"],
                "assigned_teacher_id": tch["id"],
                "priority": "high",
                "payload": {"reason": "Visa"},
            },
            idempotency_key="prompt10-e2e-req-1",
        )
        assert req["status"] == "submitted"

        stu_thread = android_student.create_message_thread(
            {
                "recipient_id": adm_tokens["user"]["id"],
                "request_id": req["id"],
                "body": "Hello Registrar, I need this certificate for my visa.",
            }
        )

        # Scenario B & C: Desktop Admin sees Android request in RequestsView, approves it & generates official PDF
        win.navigate_to("requests")
        qtbot.waitUntil(lambda: win.requests_view.req_table.rowCount() == 1, timeout=8000)
        assert win.requests_view.req_table.item(0, 0).text() == req["reference_code"]

        approved = adm_desktop.transition_request(req["id"], {"to_status": "approved", "rationale": "Verified"})
        assert approved["status"] == "approved"
        win.requests_view.refresh()
        qtbot.waitUntil(
            lambda: win.requests_view.req_table.item(0, 5) is not None
            and win.requests_view.req_table.item(0, 5).text() == "approved",
            timeout=8000,
        )
        win.requests_view.req_table.selectRow(0)
        win.requests_view.generate_pdf_btn.click()
        qtbot.waitUntil(
            lambda: win.requests_view.req_table.item(0, 5) is not None
            and win.requests_view.req_table.item(0, 5).text() == "issued",
            timeout=8000,
        )

        # Bidirectional messaging: Desktop Admin sees Android student's thread in NotificationsView Tab 4 and replies
        win.navigate_to("notifications")
        qtbot.waitUntil(lambda: win.notifications_view.threads_table.rowCount() == 1, timeout=8000)
        win.notifications_view.threads_table.selectRow(0)
        qtbot.waitUntil(lambda: "visa" in win.notifications_view.thread_transcript.toPlainText().lower(), timeout=8000)
        win.notifications_view.reply_input.setText("Your certificate is issued and ready in Documents.")
        win.notifications_view.send_reply_btn.click()
        qtbot.waitUntil(lambda: win.notifications_view.reply_input.text() == "", timeout=8000)

        # Scenario D: Android Student receives notifications, retrieves verified PDF & sees Admin message reply
        stu_sync = android_student.get_sync_status()
        assert stu_sync["unread_notifications"] >= 3
        assert stu_sync["unread_messages"] >= 1
        stu_docs = android_student.list_documents(kind="official_pdf")
        assert len(stu_docs) == 1
        pdf_bytes = android_student.download_document_bytes(stu_docs[0]["id"])
        assert pdf_bytes.startswith(b"%PDF-")
        assert hashlib.sha256(pdf_bytes).hexdigest() == stu_docs[0]["sha256_hex"]
        thr_after = android_student.get_message_thread(stu_thread["thread_id"])
        assert len(thr_after["messages"]) == 2
        assert "issued and ready" in thr_after["messages"][-1]["body"]

        # Verify Dashboard reflects updated real SQLite metrics
        win.navigate_to("dashboard")
        qtbot.waitUntil(
            lambda: win.dashboard_view.kpi_processed.value_lbl.text() == "1",
            timeout=8000,
        )

        # Scenario E: Teacher signs into Desktop -> verifies strictly scoped records
        tch_client = BackendApiClient(base_url, "desktop-teacher-101")
        tch_tokens = tch_client.login("TCH-101", "Password123!")
        win.apply_authenticated_session(tch_tokens)
        assert "users" not in win.sidebar._buttons
        assert "admins_roles" not in win.sidebar._buttons
        win.navigate_to("students")
        qtbot.waitUntil(lambda: win.students_view.table.rowCount() == 1, timeout=8000)
        assert win.students_view.table.item(0, 0).text() == "STU-101"
        win.navigate_to("academics")
        qtbot.waitUntil(lambda: win.academics_view.courses_table.rowCount() == 1, timeout=8000)
        assert win.academics_view.courses_table.item(0, 0).text() == "CS101"

        # Closing Desktop window leaves detached backend running & serving Android client
        win.close()
        assert manager.is_running() is True
        assert android_student.get_health()["status"] == "ok"
        assert len(android_student.list_documents(kind="official_pdf")) == 1
    finally:
        manager.stop()

    assert manager.is_running() is False
