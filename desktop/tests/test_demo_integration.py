"""Desktop integration test against a live isolated CAMPUS ONE Demo Backend."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
from pathlib import Path

from app.config import DesktopConfig
from app.main_window import CampusMainWindow
from app.server_host.manager import ServerHostManager


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_desktop_displays_populated_demo_dataset_and_teacher_scope(qtbot, tmp_path: Path, monkeypatch) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    demo_dir = tmp_path / "desktop_demo_data"
    demo_secret = "desktop-demo-test-jwt-secret-key-min-32-chars"

    env = os.environ.copy()
    env["CAMPUSONE_JWT_SECRET"] = demo_secret
    init_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "app.server",
            "--env",
            "demo",
            "--data-dir",
            str(demo_dir),
            "--init-demo",
        ],
        cwd=str(repo_root / "backend"),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert '"ok": true' in init_proc.stdout.lower()

    port = _find_free_port()
    cfg_path = tmp_path / "desktop_demo_cfg.json"
    monkeypatch.setenv("CAMPUSONE_DESKTOP_CONFIG", str(cfg_path))
    monkeypatch.setenv("CAMPUSONE_JWT_SECRET", demo_secret)

    cfg = DesktopConfig.load(cfg_path)
    cfg.backend_url = f"http://127.0.0.1:{port}"
    cfg.server_data_dir = str(demo_dir)
    cfg.server_port = port
    cfg.server_env = "demo"
    cfg.save(cfg_path)

    manager = ServerHostManager(repo_root=repo_root, data_dir=demo_dir)
    try:
        pid = manager.start(bind_host="127.0.0.1", port=port, env_name="demo", wait_healthy_seconds=25.0)
        assert pid > 0

        win = CampusMainWindow(config=cfg)
        qtbot.addWidget(win)
        win.show()

        # LoginView detects isolated demo environment banner explicitly
        qtbot.waitUntil(lambda: win.login_view.conn_badge.text() == "Demo Backend Online", timeout=8000)

        # Sign in as seeded Demo Registrar Admin (ADM-DEMO-01)
        win.login_view.login_ident.setText("ADM-DEMO-01")
        win.login_view.login_pw.setText("DemoRegistrar!2026")
        win.login_view.signin_btn.click()
        qtbot.waitUntil(lambda: win.session.is_authenticated and win.session.role == "admin", timeout=8000)

        win.navigate_to("students")
        qtbot.waitUntil(lambda: win.students_view.table.rowCount() == 10, timeout=8000)

        win.navigate_to("academics")
        qtbot.waitUntil(lambda: win.academics_view.courses_table.rowCount() == 8, timeout=8000)
        assert win.academics_view.faculties_table.rowCount() == 3
        assert win.academics_view.depts_table.rowCount() == 5

        win.navigate_to("requests")
        qtbot.waitUntil(lambda: win.requests_view.req_table.rowCount() == 14, timeout=8000)

        win.navigate_to("notifications")
        qtbot.waitUntil(lambda: win.notifications_view.ann_table.rowCount() == 6, timeout=8000)

        win.navigate_to("ai_assistant")
        qtbot.waitUntil(lambda: win.ai_assistant_view.policies_table.rowCount() == 6, timeout=8000)
        assert win.ai_assistant_view.runs_table.rowCount() == 2

        # Switch to Demo Teacher (TCH-DEMO-01) and verify scoped records appear
        win.sign_out()
        qtbot.waitUntil(lambda: not win.session.is_authenticated, timeout=5000)
        win.login_view.login_ident.setText("TCH-DEMO-01")
        win.login_view.login_pw.setText("DemoTeacher!2026")
        win.login_view.signin_btn.click()
        qtbot.waitUntil(lambda: win.session.is_authenticated and win.session.role == "teacher", timeout=8000)

        win.navigate_to("academics")
        qtbot.waitUntil(lambda: win.academics_view.courses_table.rowCount() == 3, timeout=8000)
        win.close()
    finally:
        manager.stop()
