"""Tests for immutable audit logging, CSV export, SQLite integrity checks, and online backups."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from tests.conftest import bearer, bootstrap_super_admin


def test_audit_trail_export_integrity_and_online_backup(client: TestClient) -> None:
    sup_headers = bearer(bootstrap_super_admin(client)["access_token"])

    # Create an admin and operational setting change to populate audit trail
    adm = client.post(
        "/api/v1/users",
        json={
            "institutional_id": "ADM-AUD",
            "email": "admaud@univ.edu",
            "full_name": "Audit Admin",
            "role": "admin",
            "password": "UserPass123!",
            "must_change_password": False,
        },
        headers=sup_headers,
    )
    assert adm.status_code == 201
    adm_headers = bearer(
        client.post("/api/v1/auth/login", json={"identifier": "ADM-AUD", "password": "UserPass123!"}).json()["access_token"]
    )

    assert (
        client.put(
            "/api/v1/settings/institution.contact_email",
            json={"value": "help@univ.edu", "scope": "operational"},
            headers=adm_headers,
        ).status_code
        == 200
    )

    # Audit logs list works for Super Admin; Admin cannot export
    logs = client.get("/api/v1/audit-logs?action=auth.bootstrap_super_admin", headers=sup_headers)
    assert logs.status_code == 200
    assert logs.json()["total"] == 1

    assert client.get("/api/v1/audit-logs/export", headers=adm_headers).status_code == 403
    export = client.get("/api/v1/audit-logs/export", headers=sup_headers)
    assert export.status_code == 200
    assert "auth.bootstrap_super_admin" in export.text
    assert "user.created" in export.text

    # Database integrity & WAL checkpoint
    chk = client.post("/api/v1/system/database/integrity-check", headers=sup_headers)
    assert chk.status_code == 200
    assert chk.json()["ok"] is True
    assert chk.json()["foreign_key_violations"] == 0

    cp = client.post("/api/v1/system/database/checkpoint", headers=sup_headers)
    assert cp.status_code == 200
    assert cp.json()["busy"] == 0

    # Online backup creation & verification
    bkp = client.post("/api/v1/system/backups", headers=sup_headers)
    assert bkp.status_code == 201
    bkp_data = bkp.json()
    assert bkp_data["size_bytes"] > 0

    backup_file = Path(client.app.state.settings.resolved_data_dir) / "backups" / bkp_data["filename"]
    assert backup_file.exists()
    actual_sha = hashlib.sha256(backup_file.read_bytes()).hexdigest()
    assert actual_sha == bkp_data["sha256_hex"]

    with sqlite3.connect(str(backup_file)) as bconn:
        user_cnt = bconn.execute("SELECT COUNT(*) FROM users;").fetchone()[0]
        assert user_cnt == 2

    listing = client.get("/api/v1/system/backups", headers=sup_headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 1
