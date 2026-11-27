"""Tests for LAN discovery responder, sync cursors, idempotency, concurrency conflicts, and 7-event notifications."""

from __future__ import annotations

import json
import socket

from fastapi.testclient import TestClient

from app.core.lan_discovery import LanDiscoveryResponder
from tests.conftest import bearer, bootstrap_super_admin
from tests.test_requests_comms_reports_search import _login, _seed_academic_and_users


def test_udp_lan_discovery_responder_loopback() -> None:
    responder = LanDiscoveryResponder(
        api_port=8443,
        discovery_port=0,
        app_version="0.7.0",
        institution_name_provider=lambda: "CAMPUS ONE Test University",
        bind_host="127.0.0.1",
    )
    assert responder.start() is True
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(2.0)
        try:
            sock.sendto(
                json.dumps({"campusone_discover": 1}).encode("utf-8"),
                ("127.0.0.1", responder.actual_port),
            )
            raw, _addr = sock.recvfrom(4096)
            payload = json.loads(raw.decode("utf-8"))
            assert payload["product"] == "CAMPUS ONE"
            assert payload["api_port"] == 8443
            assert payload["institution_name"] == "CAMPUS ONE Test University"
            assert any(":8443" in u for u in payload["lan_urls"])
        finally:
            sock.close()
    finally:
        responder.stop()


def test_notifications_lifecycle_idempotency_concurrency_and_sync_status(client: TestClient) -> None:
    sup = bootstrap_super_admin(client)
    super_token = str(sup["access_token"])
    ids = _seed_academic_and_users(client, super_token)

    stu1_token = _login(client, "STU-101", "Password123!")
    stu2_token = _login(client, "STU-102", "Password123!")
    tch_token = _login(client, "TCH-101", "Password123!")

    tpl_id = client.post(
        "/api/v1/templates",
        headers=bearer(super_token),
        json={"slug": "lan-cert", "title": "LAN Certificate", "form_schema": {"fields": ["reason"]}},
    ).json()["id"]
    svc_id = client.post(
        "/api/v1/services",
        headers=bearer(super_token),
        json={
            "code": "LAN-CERT",
            "title": "Enrollment Confirmation",
            "category": "Certificates",
            "template_id": tpl_id,
            "requires_teacher_endorsement": True,
        },
    ).json()["id"]

    # 1. Idempotent request submission from student prevents duplicates across retries
    idem_headers = {**bearer(stu1_token), "Idempotency-Key": "outbox-key-001"}
    r_first = client.post(
        "/api/v1/requests",
        headers=idem_headers,
        json={
            "service_id": svc_id,
            "course_id": ids["course1_id"],
            "assigned_teacher_id": ids["tch1_id"],
            "priority": "high",
            "payload": {"reason": "Visa application"},
        },
    )
    assert r_first.status_code == 201, r_first.text
    r_retry = client.post(
        "/api/v1/requests",
        headers=idem_headers,
        json={
            "service_id": svc_id,
            "course_id": ids["course1_id"],
            "assigned_teacher_id": ids["tch1_id"],
            "priority": "high",
            "payload": {"reason": "Visa application"},
        },
    )
    assert r_retry.status_code == 201
    assert r_retry.json()["id"] == r_first.json()["id"]
    assert r_retry.json()["reference_code"] == r_first.json()["reference_code"]
    req_id = str(r_first.json()["id"])

    # Admin and assigned Teacher both received persistent notifications on submission
    adm_notifs = client.get("/api/v1/notifications", headers=bearer(super_token)).json()
    assert any(n["kind"] == "request_submitted" and n["entity_id"] == req_id for n in adm_notifs["items"])
    tch_notifs = client.get("/api/v1/notifications", headers=bearer(tch_token)).json()
    assert any(n["kind"] == "request_assigned" and n["entity_id"] == req_id for n in tch_notifs["items"])

    # Sync cursor reflects pending counts & Cache-Control: no-store
    sync_stu1 = client.get("/api/v1/sync/status", headers=bearer(stu1_token))
    assert sync_stu1.status_code == 200
    assert sync_stu1.headers["Cache-Control"] == "no-store"
    assert sync_stu1.json()["pending_requests_count"] == 1
    assert client.get("/api/v1/sync/status", headers=bearer(stu2_token)).json()["pending_requests_count"] == 0

    # 2. Teacher transitions to action_required -> notifies student & admin; stale expected_updated_at -> 409 CONFLICT
    stale_ts = r_first.json()["updated_at"]
    t_ret = client.post(
        f"/api/v1/requests/{req_id}/transition",
        headers=bearer(tch_token),
        json={"to_status": "action_required", "rationale": "Attach passport page", "expected_updated_at": stale_ts},
    )
    assert t_ret.status_code == 200, t_ret.text

    # Concurrent transition using the now-stale timestamp triggers 409 CONFLICT cleanly
    conflict = client.post(
        f"/api/v1/requests/{req_id}/transition",
        headers=bearer(super_token),
        json={"to_status": "approved", "rationale": "Concurrent edit", "expected_updated_at": stale_ts},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "CONFLICT"

    # Teacher transition notified admin too
    adm_after_t = client.get("/api/v1/notifications", headers=bearer(super_token)).json()
    assert any(n["kind"] == "request_teacher_action_required" for n in adm_after_t["items"])

    # Student resubmits -> Admin approves & generates PDF -> Student gets approval + document_issued alerts
    client.post(
        f"/api/v1/requests/{req_id}/resubmit",
        headers=bearer(stu1_token),
        json={"payload": {"reason": "Visa + passport attached"}, "rationale": "Updated"},
    )
    assert (
        client.post(
            f"/api/v1/requests/{req_id}/transition",
            headers=bearer(super_token),
            json={"to_status": "approved", "rationale": "Verified"},
        ).status_code
        == 200
    )
    assert client.post(f"/api/v1/requests/{req_id}/generate-pdf", headers=bearer(super_token)).status_code == 201

    # Second request for explicit rejection notification coverage
    r_rej = client.post(
        "/api/v1/requests",
        headers=bearer(stu1_token),
        json={"service_id": svc_id, "course_id": ids["course1_id"], "payload": {"reason": "Duplicate test"}},
    ).json()
    assert (
        client.post(
            f"/api/v1/requests/{r_rej['id']}/transition",
            headers=bearer(super_token),
            json={"to_status": "rejected", "rationale": "Duplicate submission"},
        ).status_code
        == 200
    )

    # Campus announcement notification
    client.post(
        "/api/v1/announcements",
        headers=bearer(super_token),
        json={
            "scope_type": "campus",
            "title": "LAN Maintenance Window",
            "body": "Brief Sunday reboot.",
            "notify_audience": True,
        },
    )

    stu_notifs = client.get("/api/v1/notifications", headers=bearer(stu1_token)).json()
    kinds = {n["kind"] for n in stu_notifs["items"]}
    assert "request_status_updated" in kinds
    assert "document_issued" in kinds
    assert "announcement" in kinds

    # Unread count in /sync/status matches notification list
    assert (
        client.get("/api/v1/sync/status", headers=bearer(stu1_token)).json()["unread_notifications"]
        == stu_notifs["unread_count"]
    )
