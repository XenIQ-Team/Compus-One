"""End-to-end LAN communication tests: simultaneous Desktop + Android clients, interruption, restart, expiry, discovery."""

from __future__ import annotations

import importlib.util
import socket
from pathlib import Path

import pytest

from app.api_client.client import ApiError, BackendApiClient
from app.server_host.discovery import discover_lan_servers
from app.server_host.manager import ServerHostManager


def _load_lan_discovery_responder():
    path = Path(__file__).resolve().parents[2] / "backend" / "app" / "core" / "lan_discovery.py"
    spec = importlib.util.spec_from_file_location("_backend_lan_discovery", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.LanDiscoveryResponder


LanDiscoveryResponder = _load_lan_discovery_responder()


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_simultaneous_clients_interruption_restart_auth_expiry_and_discovery(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    data_dir = tmp_path / "lan_e2e_data"
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    # 1. Verify Desktop UDP LAN discovery against live LanDiscoveryResponder
    responder = LanDiscoveryResponder(
        api_port=port,
        discovery_port=0,
        app_version="0.7.0",
        institution_name_provider=lambda: "CAMPUS ONE LAN Test",
        bind_host="127.0.0.1",
    )
    assert responder.start() is True
    try:
        found = discover_lan_servers(port=responder.actual_port, timeout_seconds=1.5, target_host="127.0.0.1")
        assert len(found) == 1
        assert found[0]["api_port"] == port
        assert found[0]["institution_name"] == "CAMPUS ONE LAN Test"
    finally:
        responder.stop()

    manager = ServerHostManager(repo_root=repo_root, data_dir=data_dir)
    try:
        # 2. Boot backend & bootstrap Super Admin via Desktop client
        assert manager.start(bind_host="127.0.0.1", port=port, env_name="test", wait_healthy_seconds=15.0) > 0
        desktop_admin = BackendApiClient(base_url, "desktop-host-01")
        boot = desktop_admin.bootstrap_super_admin(
            {
                "institutional_id": "SUP-001",
                "email": "admin@campusone.local",
                "full_name": "Campus Admin",
                "password": "AdminPassword123!",
                "institution_name": "CAMPUS ONE LAN University",
                "staff_number": "STF-01",
                "office_unit": "Registrar",
            }
        )
        desktop_admin.set_tokens(boot["access_token"], boot["refresh_token"])

        stu = desktop_admin.create_user(
            {
                "institutional_id": "STU-501",
                "email": "stu501@campusone.local",
                "full_name": "Mobile Student",
                "role": "student",
                "password": "Password123!",
                "status": "active",
                "must_change_password": False,
            }
        )
        _ = stu
        tpl = desktop_admin.create_template(
            {"slug": "lan-att", "title": "Attendance Cert", "form_schema": {"fields": ["reason"]}}
        )
        svc = desktop_admin.create_service(
            {"code": "ATT-01", "title": "Attendance Certificate", "category": "Certificates", "template_id": tpl["id"]}
        )

        # 3. Simultaneous Android-platform client authenticates & sends heartbeat
        android_student = BackendApiClient(base_url, "android-pixel-9")
        s_tok = android_student.login("STU-501", "Password123!")
        android_student.set_tokens(s_tok["access_token"], s_tok["refresh_token"])
        android_student.heartbeat()
        desktop_admin.heartbeat()

        sessions = desktop_admin.list_connected_clients()
        device_ids = {s["device_id"] for s in sessions}
        assert {"desktop-host-01", "android-pixel-9"}.issubset(device_ids)

        # 4. Student submits via idempotency key -> Admin sees request + notification immediately via sync/status
        req = android_student.create_request(
            {"service_id": svc["id"], "priority": "normal", "payload": {"reason": "Lab attendance"}},
            idempotency_key="android-outbox-sync-01",
        )
        admin_sync = desktop_admin.get_sync_status()
        assert admin_sync["pending_requests_count"] == 1
        assert admin_sync["unread_notifications"] >= 1

        # Desktop transitions to approved -> Android sync/status reflects unread notification
        desktop_admin.transition_request(
            req["id"],
            {"to_status": "approved", "rationale": "Verified by Registrar", "expected_updated_at": req["updated_at"]},
        )
        stu_sync = android_student.get_sync_status()
        assert stu_sync["unread_notifications"] >= 1

        # 5. Network interruption (backend stops): client reports CONNECTION_FAILED cleanly (never claims success)
        manager.stop()
        assert manager.is_running() is False
        with pytest.raises(ApiError) as exc_info:
            android_student.get_sync_status()
        assert exc_info.value.code == "CONNECTION_FAILED"

        # 6. Server restart on same data_dir & port: data persists & Idempotency-Key deduplicates across restart!
        assert manager.start(bind_host="127.0.0.1", port=port, env_name="test", wait_healthy_seconds=15.0) > 0
        s_tok_2 = android_student.login("STU-501", "Password123!")
        android_student.set_tokens(s_tok_2["access_token"], s_tok_2["refresh_token"])
        retried_after_restart = android_student.create_request(
            {"service_id": svc["id"], "priority": "normal", "payload": {"reason": "Lab attendance"}},
            idempotency_key="android-outbox-sync-01",
        )
        assert retried_after_restart["id"] == req["id"]

        # 7. Authentication expiration / revocation triggers on_session_expired callback cleanly!
        expired_calls: list[bool] = []
        probe_client = BackendApiClient(base_url, "expiry-test-client")
        exp_tok = probe_client.login("STU-501", "Password123!")
        probe_client.set_tokens(exp_tok["access_token"], exp_tok["refresh_token"])
        probe_client.logout()
        probe_client.set_tokens("invalid.expired.jwt", exp_tok["refresh_token"])
        probe_client.on_session_expired = lambda: expired_calls.append(True)
        with pytest.raises(ApiError):
            probe_client.get_sync_status()
        assert expired_calls == [True]
    finally:
        manager.stop()
