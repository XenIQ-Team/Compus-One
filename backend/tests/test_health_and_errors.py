"""Tests for FastAPI startup, health probes, request correlation, and error envelopes."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import bearer, bootstrap_super_admin


def test_system_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/system/health", headers={"X-Request-Id": "req-health-1"})
    assert response.status_code == 200
    assert response.headers["X-Request-Id"] == "req-health-1"

    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "campus-one-backend"
    assert body["environment"] == "test"
    assert body["database"]["ok"] is True
    assert body["database"]["journal_mode"] == "wal"
    assert body["database"]["foreign_keys"] is True
    assert body["database"]["schema_revision"] == "0005_security_hardening"
    assert body["database"]["tables_count"] >= 26


def test_system_info_and_database_status(client: TestClient) -> None:
    info_resp = client.get("/api/v1/system/info")
    assert info_resp.status_code == 200
    info = info_resp.json()
    assert info["product"] == "CAMPUS ONE"
    assert info["api_version"] == "v1"
    assert info["capabilities"]["pdf_engine"] is True
    assert info["capabilities"]["local_ai_cpu"] is True
    assert info["capabilities"]["fts5_search"] is True

    # /system/database/status now requires Super Administrator authorization
    unauth_db = client.get("/api/v1/system/database/status")
    assert unauth_db.status_code == 401

    boot = bootstrap_super_admin(client)
    db_resp = client.get("/api/v1/system/database/status", headers=bearer(boot["access_token"]))
    assert db_resp.status_code == 200
    db_data = db_resp.json()
    assert db_data["ok"] is True
    assert db_data["journal_mode"] == "wal"
    assert db_data["foreign_keys"] is True
    assert db_data["database_size_bytes"] > 0


def test_404_returns_standard_error_envelope(client: TestClient) -> None:
    resp = client.get("/api/v1/nonexistent-resource")
    assert resp.status_code == 404
    payload = resp.json()
    assert "error" in payload
    assert payload["error"]["code"] == "NOT_FOUND"
    assert payload["error"]["request_id"]
