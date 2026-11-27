"""Environment-aware application configuration using Pydantic Settings."""

from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _default_data_dir() -> Path:
    if _is_frozen():
        local_app_data = os.getenv("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else (Path.home() / ".campusone")
        return (base / "CampusOne" / "data").resolve()
    return (Path(__file__).resolve().parents[3] / "data").resolve()


def default_demo_data_dir() -> Path:
    """Return isolated default storage directory for demo mode (never overlaps data/)."""
    if _is_frozen():
        local_app_data = os.getenv("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else (Path.home() / ".campusone")
        return (base / "CampusOne" / "data_demo").resolve()
    return (Path(__file__).resolve().parents[3] / "data_demo").resolve()


class Settings(BaseSettings):
    """Runtime settings for the CAMPUS ONE FastAPI backend."""

    model_config = SettingsConfigDict(
        env_prefix="CAMPUSONE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CAMPUS ONE Backend"
    app_version: str = "1.0.0"
    env: Literal["development", "test", "demo", "production"] = "development"
    host: str = "0.0.0.0"
    port: int = Field(default=8000, ge=1, le=65535)

    data_dir: Path = Field(default_factory=_default_data_dir)
    database_url: str | None = None
    vault_dir: Path | None = None
    models_dir: Path | None = None
    log_dir: Path | None = None
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    auto_migrate: bool = True
    jwt_secret: str | None = None
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    max_failed_login_attempts: int = 5
    account_lockout_minutes: int = 15
    lan_discovery_enabled: bool = True
    lan_discovery_port: int = Field(default=41234, ge=1024, le=65535)
    trust_proxy_headers: bool = False
    trusted_proxies: list[str] = Field(default_factory=list)
    rate_limit_enabled: bool = True
    auth_rate_limit_per_minute: int = Field(default=30, ge=1, le=1000)
    verify_rate_limit_per_minute: int = Field(default=60, ge=1, le=2000)

    ssl_certfile: Path | None = None
    ssl_keyfile: Path | None = None
    ssl_ca_certfile: Path | None = None

    @field_validator("data_dir", mode="before")
    @classmethod
    def _coerce_path(cls, value: str | Path) -> Path:
        return Path(value)

    @field_validator("ssl_certfile", "ssl_keyfile", "ssl_ca_certfile", mode="before")
    @classmethod
    def _coerce_optional_path(cls, value: str | Path | None) -> Path | None:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return None
            return Path(stripped)
        return Path(value)

    @property
    def tls_enabled(self) -> bool:
        """True when both server TLS certificate and private key are configured."""
        return bool(self.ssl_certfile and self.ssl_keyfile)

    def validate_tls_config(self) -> None:
        """Verify TLS certificate and private key configuration completeness and existence."""
        has_cert = self.ssl_certfile is not None
        has_key = self.ssl_keyfile is not None
        if has_cert != has_key:
            raise RuntimeError("Both CAMPUSONE_SSL_CERTFILE and CAMPUSONE_SSL_KEYFILE must be set together.")
        if self.ssl_certfile and not self.ssl_certfile.expanduser().exists():
            raise FileNotFoundError(f"TLS certificate not found: {self.ssl_certfile}")
        if self.ssl_keyfile and not self.ssl_keyfile.expanduser().exists():
            raise FileNotFoundError(f"TLS private key not found: {self.ssl_keyfile}")
        if self.ssl_ca_certfile and not self.ssl_ca_certfile.expanduser().exists():
            raise FileNotFoundError(f"TLS CA certificate not found: {self.ssl_ca_certfile}")

    @property
    def is_demo(self) -> bool:
        """True only when explicitly running in isolated demo mode."""
        return self.env == "demo"

    @property
    def resolved_data_dir(self) -> Path:
        return self.data_dir.resolve()

    @property
    def resolved_db_path(self) -> Path:
        db_name = "campus_one_demo.db" if self.env == "demo" else "campus_one.db"
        return self.resolved_data_dir / db_name

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        db_posix = self.resolved_db_path.as_posix()
        return f"sqlite:///{db_posix}"

    @property
    def resolved_vault_dir(self) -> Path:
        if self.vault_dir is not None:
            return self.vault_dir.resolve()
        return self.resolved_data_dir / "vault"

    @property
    def resolved_models_dir(self) -> Path:
        if self.models_dir is not None:
            return self.models_dir.resolve()
        return self.resolved_data_dir / "models"

    @property
    def resolved_log_dir(self) -> Path:
        if self.log_dir is not None:
            return self.log_dir.resolve()
        return self.resolved_data_dir / "logs"

    def ensure_directories(self) -> None:
        """Create required runtime directories safely with restricted OS permissions."""
        from app.security.file_permissions import harden_private_path

        self.resolved_data_dir.mkdir(parents=True, exist_ok=True)
        (self.resolved_vault_dir / "uploads").mkdir(parents=True, exist_ok=True)
        (self.resolved_vault_dir / "generated").mkdir(parents=True, exist_ok=True)
        backups_dir = self.resolved_data_dir / "backups"
        backups_dir.mkdir(parents=True, exist_ok=True)
        self.resolved_models_dir.mkdir(parents=True, exist_ok=True)
        self.resolved_log_dir.mkdir(parents=True, exist_ok=True)

        restrict_acl = self.env == "production"
        for d in (
            self.resolved_data_dir,
            self.resolved_vault_dir,
            backups_dir,
            self.resolved_models_dir,
            self.resolved_log_dir,
        ):
            harden_private_path(d, is_dir=True, apply_windows_acl=restrict_acl)

    def resolve_jwt_secret(self) -> str:
        """Return configured JWT secret; fail fast in production if missing."""
        if self.jwt_secret and len(self.jwt_secret.strip()) >= 32:
            return self.jwt_secret.strip()
        if self.env == "production":
            raise RuntimeError("CAMPUSONE_JWT_SECRET (>= 32 chars) must be set when CAMPUSONE_ENV=production.")
        return secrets.token_urlsafe(48)


def get_settings() -> Settings:
    """Factory returning current environment settings."""
    return Settings()
