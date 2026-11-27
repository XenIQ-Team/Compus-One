"""Desktop strict TLS certificate verification & CA configuration tests."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from app.api_client.client import ApiError, BackendApiClient
from app.config import DesktopConfig
from app.main_window import CampusMainWindow
from app.server_host.manager import ServerHostManager


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_desktop_client_enforces_tls_and_trusts_campus_ca(qtbot, tmp_path: Path, monkeypatch) -> None:
    """Verify Desktop rejects untrusted HTTPS certs, trusts configured CA, and validates CA field."""
    repo_root = Path(__file__).resolve().parents[2]
    data_dir = tmp_path / "srv_data"
    tls_dir = data_dir / "tls"

    tls_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "app.server",
            "--init-lan-tls",
            "--data-dir",
            str(data_dir),
            "--tls-dir",
            str(tls_dir),
            "--san-ip",
            "127.0.0.1",
        ],
        cwd=str(repo_root / "backend"),
        capture_output=True,
        text=True,
        check=True,
    )
    bundle = json.loads(tls_proc.stdout)

    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "server.env").write_text(
        "\n".join(
            [
                "CAMPUSONE_ENV=test",
                f"CAMPUSONE_DATA_DIR={data_dir}",
                f"CAMPUSONE_SSL_CERTFILE={bundle['server_cert_path']}",
                f"CAMPUSONE_SSL_KEYFILE={bundle['server_key_path']}",
                f"CAMPUSONE_SSL_CA_CERTFILE={bundle['ca_cert_path']}",
                "CAMPUSONE_LAN_DISCOVERY_ENABLED=false",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    port = _free_port()
    mgr = ServerHostManager(repo_root=repo_root, data_dir=data_dir)
    mgr.start(bind_host="127.0.0.1", port=port, env_name="test")
    https_url = f"https://127.0.0.1:{port}"
    try:
        trusted_client = BackendApiClient(https_url, "dev-tls-test", ca_cert_path=bundle["ca_cert_path"])
        health = trusted_client.get_health()
        assert health["status"] == "ok"

        probe = mgr.probe_health(https_url, ca_cert_path=bundle["ca_cert_path"])
        assert probe["status"] == "ok"

        # Without institutional CA cert, strict TLS MUST fail (no insecure verify=False fallback)
        untrusted_client = BackendApiClient(https_url, "dev-tls-untrusted", ca_cert_path=None)
        with pytest.raises(ApiError) as exc_info:
            untrusted_client.get_health()
        assert exc_info.value.code == "CONNECTION_FAILED"

        # Config persistence + SettingsView validation
        cfg_path = tmp_path / "desktop_tls_cfg.json"
        monkeypatch.setenv("CAMPUSONE_DESKTOP_CONFIG", str(cfg_path))
        cfg = DesktopConfig.load(cfg_path)
        cfg.backend_url = https_url
        cfg.ca_cert_path = bundle["ca_cert_path"]
        cfg.save(cfg_path)
        reloaded = DesktopConfig.load(cfg_path)
        assert reloaded.ca_cert_path == bundle["ca_cert_path"]

        win = CampusMainWindow(config=reloaded)
        qtbot.addWidget(win)
        win.show()
        win.navigate_to("settings")
        assert win.settings_view.ca_input.text() == bundle["ca_cert_path"]
        win.settings_view.ca_input.setText(str(tmp_path / "nonexistent_ca.crt"))
        win.settings_view.save_btn.click()
        assert win.settings_view.ca_field.error_label.isVisible()
        assert win.config.ca_cert_path == bundle["ca_cert_path"]
        win.close()
    finally:
        mgr.stop()
