"""Shared pytest fixtures for isolated SQLite WAL & FastAPI TestClient testing."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture()
def isolated_settings(tmp_path: Path) -> Settings:
    """Return isolated test settings backed by a temporary directory."""
    return Settings(
        env="test",
        data_dir=tmp_path / "campus_data",
        log_level="WARNING",
        jwt_secret="test-only-secret-key-with-at-least-32-chars",
        auto_migrate=True,
    )


@pytest.fixture()
def client(isolated_settings: Settings) -> Generator[TestClient, None, None]:
    """Yield a TestClient with lifespan startup/shutdown executed."""
    app = create_app(isolated_settings)
    with TestClient(app) as test_client:
        yield test_client


def bootstrap_super_admin(client: TestClient) -> dict:
    """Provision the initial Super Administrator and return token response JSON."""
    resp = client.post(
        "/api/v1/auth/bootstrap",
        json={
            "institutional_id": "SUP-001",
            "email": "superadmin@campusone.local",
            "full_name": "Root Super Admin",
            "password": "SuperPassword123!",
            "institution_name": "CAMPUS ONE Test University",
        },
    )
    assert resp.status_code == 201, resp.text
    return dict(resp.json())


def bearer(token: str) -> dict[str, str]:
    """Build Authorization header."""
    return {"Authorization": f"Bearer {token}"}
