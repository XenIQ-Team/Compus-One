"""Tests for bootstrap, Argon2id hashing, JWT expiration, refresh rotation/reuse, lockout & registration."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models.identity import User
from tests.conftest import bearer, bootstrap_super_admin


def test_bootstrap_once_and_password_never_plaintext(client: TestClient) -> None:
    boot = bootstrap_super_admin(client)
    assert boot["user"]["role"] == "super_admin"
    assert boot["access_token"]
    assert boot["refresh_token"]

    # Second bootstrap must be rejected
    retry = client.post(
        "/api/v1/auth/bootstrap",
        json={
            "institutional_id": "SUP-002",
            "email": "super2@campusone.local",
            "full_name": "Another Admin",
            "password": "SuperPassword123!",
        },
    )
    assert retry.status_code == 409

    # Verify Argon2id hash in SQLite (never plaintext)
    with client.app.state.db_session_factory() as db:
        u = db.scalars(select(User).where(User.institutional_id == "SUP-001")).one()
        assert u.password_hash.startswith("$argon2id$")
        assert "SuperPassword123!" not in u.password_hash


def test_login_by_id_or_email_heartbeat_and_logout(client: TestClient) -> None:
    bootstrap_super_admin(client)

    login_id = client.post(
        "/api/v1/auth/login",
        json={
            "identifier": "SUP-001",
            "password": "SuperPassword123!",
            "device_id": "desktop-test-01",
            "platform": "desktop-windows",
            "app_version": "0.1.0",
        },
    )
    assert login_id.status_code == 200
    tokens = login_id.json()

    me = client.get("/api/v1/auth/me", headers=bearer(tokens["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "superadmin@campusone.local"

    hb = client.post(
        "/api/v1/auth/heartbeat",
        json={"device_id": "desktop-test-01", "platform": "desktop-windows", "app_version": "0.1.0"},
        headers=bearer(tokens["access_token"]),
    )
    assert hb.status_code == 200

    clients_list = client.get("/api/v1/system/clients", headers=bearer(tokens["access_token"]))
    assert clients_list.status_code == 200
    assert len(clients_list.json()) == 1
    assert clients_list.json()[0]["is_online"] is True

    out = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": tokens["refresh_token"], "device_id": "desktop-test-01"},
        headers=bearer(tokens["access_token"]),
    )
    assert out.status_code == 200

    # Refresh token must no longer work after logout
    refresh_after = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refresh_after.status_code == 401


def test_refresh_rotation_and_reuse_detection_revokes_family(client: TestClient) -> None:
    boot = bootstrap_super_admin(client)
    rt1 = boot["refresh_token"]

    r1 = client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert r1.status_code == 200
    rt2 = r1.json()["refresh_token"]
    assert rt2 != rt1

    # Reusing already rotated rt1 must fail AND revoke rt2's entire family
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"

    after_revocation = client.post("/api/v1/auth/refresh", json={"refresh_token": rt2})
    assert after_revocation.status_code == 401


def test_expired_access_token_rejected_and_password_change_revokes_refresh(client: TestClient) -> None:
    boot = bootstrap_super_admin(client)
    uid = boot["user"]["id"]

    # Mint an already-expired JWT
    now = datetime.now(UTC)
    expired_jwt = jwt.encode(
        {
            "sub": uid,
            "role": "super_admin",
            "perms": [],
            "type": "access",
            "jti": "expired-jti",
            "iat": int((now - timedelta(minutes=20)).timestamp()),
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        },
        client.app.state.jwt_secret,
        algorithm=client.app.state.settings.jwt_algorithm,
    )
    resp = client.get("/api/v1/auth/me", headers=bearer(expired_jwt))
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "TOKEN_EXPIRED"

    # Change password
    chg = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "SuperPassword123!", "new_password": "NewStrongPass456!"},
        headers=bearer(boot["access_token"]),
    )
    assert chg.status_code == 200

    # Prior refresh token is now revoked
    old_refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": boot["refresh_token"]})
    assert old_refresh.status_code == 401

    # Old password fails, new password succeeds
    old_login = client.post("/api/v1/auth/login", json={"identifier": "SUP-001", "password": "SuperPassword123!"})
    assert old_login.status_code == 401
    new_login = client.post("/api/v1/auth/login", json={"identifier": "SUP-001", "password": "NewStrongPass456!"})
    assert new_login.status_code == 200


def test_failed_login_lockout_and_controlled_self_registration(client: TestClient) -> None:
    boot = bootstrap_super_admin(client)
    sup_headers = bearer(boot["access_token"])

    # Self-registration is disabled by default
    reg_disabled = client.post(
        "/api/v1/auth/register",
        json={
            "institutional_id": "STU-900",
            "email": "reg@campusone.local",
            "full_name": "Self Reg Student",
            "password": "StudentPass123!",
        },
    )
    assert reg_disabled.status_code == 403

    # Super Admin enables self-registration without approval for direct active test
    assert (
        client.put(
            "/api/v1/settings/auth.self_registration_enabled",
            json={"value": True},
            headers=sup_headers,
        ).status_code
        == 200
    )
    assert (
        client.put(
            "/api/v1/settings/auth.self_registration_requires_approval",
            json={"value": False},
            headers=sup_headers,
        ).status_code
        == 200
    )

    reg_ok = client.post(
        "/api/v1/auth/register",
        json={
            "institutional_id": "STU-900",
            "email": "reg@campusone.local",
            "full_name": "Self Reg Student",
            "password": "StudentPass123!",
        },
    )
    assert reg_ok.status_code == 201
    assert reg_ok.json()["role"] == "student"

    # 5 failed attempts lock the student account
    for _ in range(4):
        bad = client.post("/api/v1/auth/login", json={"identifier": "STU-900", "password": "WrongPassword1!"})
        assert bad.status_code == 401

    locked = client.post("/api/v1/auth/login", json={"identifier": "STU-900", "password": "WrongPassword1!"})
    assert locked.status_code == 423
    assert locked.json()["error"]["code"] == "ACCOUNT_LOCKED"

    # Even correct password is blocked while locked
    blocked = client.post("/api/v1/auth/login", json={"identifier": "STU-900", "password": "StudentPass123!"})
    assert blocked.status_code == 423
