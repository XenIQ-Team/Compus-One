"""End-to-end integration test: Desktop ServerHostManager -> Detached FastAPI -> BackendApiClient."""

from __future__ import annotations

import socket
from pathlib import Path

import pytest

from app.api_client.client import ApiError, BackendApiClient
from app.server_host.manager import ServerHostManager


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_detached_server_lifecycle_and_api_probe(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    data_dir = tmp_path / "server_data"
    port = _find_free_port()

    manager = ServerHostManager(repo_root=repo_root, data_dir=data_dir)
    try:
        pid = manager.start(bind_host="127.0.0.1", port=port, env_name="test", wait_healthy_seconds=25.0)
        assert pid > 0
        assert manager.is_running() is True

        client = BackendApiClient(base_url=f"http://127.0.0.1:{port}", device_id="test-desktop-1")
        health = client.get_health()
        assert health["status"] == "ok"
        assert health["database"]["journal_mode"] == "wal"
        assert health["database"]["foreign_keys"] is True

        # /system/database/status is restricted to Super Admin
        with pytest.raises(ApiError) as exc_info:
            client.get_database_status()
        assert exc_info.value.status_code == 401

        boot = client.bootstrap_super_admin(
            {
                "institutional_id": "SUP-001",
                "email": "sup@campusone.local",
                "full_name": "Super Admin",
                "password": "SuperPassword123!",
                "staff_number": "STF-01",
                "office_unit": "IT",
            }
        )
        client.set_tokens(boot["access_token"], boot["refresh_token"])

        db_status = client.get_database_status()
        assert db_status["ok"] is True
        assert db_status["schema_revision"] == "0005_security_hardening"
    finally:
        manager.stop()

    assert manager.is_running() is False
