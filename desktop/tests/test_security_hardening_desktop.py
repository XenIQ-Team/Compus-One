"""Desktop client security hardening regression tests (URL safety, log redaction, sign-out & URL-switch clearing)."""

from __future__ import annotations

import logging
import socket
from pathlib import Path

import pytest

from app.api_client.client import ApiError, BackendApiClient
from app.config import DesktopConfig, validate_backend_url
from app.logging_setup import SensitiveDataFilter
from app.main_window import CampusMainWindow
from app.server_host.manager import ServerHostManager


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_desktop_url_validation_and_log_redaction() -> None:
    assert validate_backend_url("http://192.168.1.10:8000/") == "http://192.168.1.10:8000"
    assert validate_backend_url("https://campus.local:8443") == "https://campus.local:8443"

    for bad in (
        "",
        "ftp://192.168.1.10:8000",
        "http://user:pass@192.168.1.10:8000",
        "http://192.168.1.10:8000?leak=1",
        "http://192.168.1.10:8000\r\nInjected: 1",
    ):
        with pytest.raises(ValueError):
            validate_backend_url(bad)

    rec = logging.LogRecord(
        "campusone.desktop",
        logging.INFO,
        __file__,
        1,
        "Headers Authorization=Bearer jwt.secret.val refresh_token=tok123 password=hunter",
        (),
        None,
    )
    assert SensitiveDataFilter().filter(rec) is True
    msg = rec.getMessage()
    assert "jwt.secret.val" not in msg
    assert "tok123" not in msg
    assert "hunter" not in msg


def test_desktop_sign_out_revokes_server_session_and_url_change_logs_out(qtbot, tmp_path: Path, monkeypatch) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    data_dir = tmp_path / "sec_desktop_data"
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
        assert manager.start(bind_host="127.0.0.1", port=port, env_name="test", wait_healthy_seconds=15.0) > 0
        seed_client = BackendApiClient(base_url, "seed-admin")
        boot = seed_client.bootstrap_super_admin(
            {
                "institutional_id": "SUP-001",
                "email": "sup@campusone.local",
                "full_name": "Sec Admin",
                "password": "SuperPassword123!",
                "staff_number": "STF-1",
                "office_unit": "Security",
            }
        )
        old_access = str(boot["access_token"])

        win = CampusMainWindow(config=cfg)
        qtbot.addWidget(win)
        win.apply_authenticated_session(boot)
        qtbot.waitUntil(lambda: win.session.is_authenticated, timeout=4000)

        # Sign out -> snapshot tokens MUST actually hit /api/v1/auth/logout and revoke JWT JTI on backend!
        win.sign_out()
        qtbot.waitUntil(lambda: not win.session.is_authenticated, timeout=4000)

        probe = BackendApiClient(base_url, "revoked-probe")
        probe.set_tokens(old_access, None)
        qtbot.waitUntil(
            lambda: _check_token_revoked(probe),
            timeout=6000,
        )

        # Log back in, change backend_url in SettingsView -> must force sign-out before using new URL
        fresh = seed_client.login("SUP-001", "SuperPassword123!")
        win.apply_authenticated_session(fresh)
        qtbot.waitUntil(lambda: win.session.is_authenticated, timeout=4000)

        win.settings_view.url_input.setText(f"http://localhost:{port}")
        win.settings_view._on_save()
        qtbot.waitUntil(lambda: not win.session.is_authenticated, timeout=4000)
        assert win.api_client.access_token is None
    finally:
        manager.stop()


def _check_token_revoked(client: BackendApiClient) -> bool:
    try:
        client.get_me()
    except ApiError as exc:
        return exc.status_code == 401
    return False
