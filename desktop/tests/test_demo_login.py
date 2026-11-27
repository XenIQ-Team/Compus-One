"""Focused tests for Desktop One-Click Demo Administrator Login and production gating."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from app.config import DesktopConfig
from app.main_window import CampusMainWindow
from app.server_host.manager import ServerHostManager


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_desktop_one_click_demo_admin_login_logout_and_normal_login(qtbot, tmp_path: Path, monkeypatch) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    demo_dir = tmp_path / "demo_login_data"
    demo_secret = "desktop-demo-login-test-secret-min-32-chars"

    env = os.environ.copy()
    env["CAMPUSONE_JWT_SECRET"] = demo_secret
    init_proc = subprocess.run(
        [sys.executable, "-m", "app.server", "--env", "demo", "--data-dir", str(demo_dir), "--init-demo"],
        cwd=str(repo_root / "backend"),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert '"ok": true' in init_proc.stdout.lower()

    port = _find_free_port()
    cfg_path = tmp_path / "desktop_demo_login_cfg.json"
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

        # Verify demo backend detected and One-Click Demo Admin button visible/enabled
        qtbot.waitUntil(lambda: win.login_view.conn_badge.text() == "Demo Backend Online", timeout=8000)
        assert win.login_view.demo_section.isVisibleTo(win.login_view)
        assert win.login_view.demo_admin_btn.isEnabled()

        # One-click Demo Administrator sign-in authenticates through real backend -> opens Admin interface
        win.login_view.demo_admin_btn.click()
        qtbot.waitUntil(lambda: win.session.is_authenticated and win.session.role == "admin", timeout=8000)
        assert win.session.user["institutional_id"] == "ADM-DEMO-01"

        win.navigate_to("requests")
        qtbot.waitUntil(lambda: win.requests_view.req_table.rowCount() == 14, timeout=8000)

        # Logout works cleanly
        win.sign_out()
        qtbot.waitUntil(lambda: not win.session.is_authenticated, timeout=5000)
        qtbot.waitUntil(lambda: win.login_view.demo_admin_btn.isEnabled(), timeout=5000)

        # Regular username/password login remains functional
        win.login_view.login_ident.setText("TCH-DEMO-01")
        win.login_view.login_pw.setText("DemoTeacher!2026")
        win.login_view.signin_btn.click()
        qtbot.waitUntil(lambda: win.session.is_authenticated and win.session.role == "teacher", timeout=8000)

        win.close()
    finally:
        manager.stop()


def test_desktop_demo_login_blocked_on_production_and_offline(qtbot, tmp_path: Path, monkeypatch) -> None:
    login_calls: list[str] = []

    class _ProdStubHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_GET(self):
            if self.path == "/api/v1/system/health":
                body = json.dumps(
                    {
                        "status": "ok",
                        "service": "campus-one-backend",
                        "version": "1.0.0",
                        "environment": "production",
                        "uptime_seconds": 1.0,
                        "database": {"ok": True, "journal_mode": "wal", "foreign_keys": True, "sqlite_version": "3.45.1"},
                    }
                ).encode()
            elif self.path == "/api/v1/system/info":
                body = json.dumps(
                    {
                        "product": "CAMPUS ONE",
                        "api_version": "v1",
                        "version": "1.0.0",
                        "environment": "production",
                        "setup_completed": True,
                        "capabilities": {"pdf_engine": True, "local_ai_cpu": True, "fts5_search": True},
                    }
                ).encode()
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            login_calls.append(self.path)
            self.send_response(403)
            self.end_headers()

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _ProdStubHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    try:
        cfg_path = tmp_path / "prod_gate_cfg.json"
        monkeypatch.setenv("CAMPUSONE_DESKTOP_CONFIG", str(cfg_path))
        cfg = DesktopConfig.load(cfg_path)
        cfg.backend_url = f"http://127.0.0.1:{port}"
        cfg.save(cfg_path)

        win = CampusMainWindow(config=cfg)
        qtbot.addWidget(win)
        win.show()

        # Production server hides Demo Login and explains why
        qtbot.waitUntil(lambda: win.login_view.conn_badge.text() == "Backend Online", timeout=6000)
        assert not win.login_view.demo_section.isVisibleTo(win.login_view)
        assert not win.login_view.demo_admin_btn.isEnabled()
        assert "production" in win.login_view.demo_status_lbl.text().lower()

        # Even invoking the handler directly refuses without calling /api/v1/auth/login
        win.login_view._on_demo_admin_login()
        qtbot.waitUntil(lambda: win.login_view.error_banner.isVisibleTo(win.login_view), timeout=6000)
        assert "production" in win.login_view.error_banner.message_label.text().lower()
        assert not win.session.is_authenticated
        assert login_calls == []

        win.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    # Now probe the stopped port (offline): Demo Login unavailable with useful error
    cfg_offline = DesktopConfig.load(tmp_path / "offline_cfg.json")
    cfg_offline.backend_url = f"http://127.0.0.1:{port}"
    cfg_offline.save(tmp_path / "offline_cfg.json")

    win_off = CampusMainWindow(config=cfg_offline)
    qtbot.addWidget(win_off)
    win_off.show()
    qtbot.waitUntil(lambda: win_off.login_view.conn_badge.text() == "Backend Offline", timeout=15000)
    assert not win_off.login_view.demo_section.isVisibleTo(win_off.login_view)
    win_off.login_view._on_demo_admin_login()
    qtbot.waitUntil(
        lambda: "demo login unavailable" in win_off.login_view.error_banner.message_label.text().lower(),
        timeout=15000,
    )
    assert not win_off.session.is_authenticated
    win_off.close()
