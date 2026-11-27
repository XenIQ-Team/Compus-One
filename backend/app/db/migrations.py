"""Programmatic Alembic migration runner."""

from __future__ import annotations

import sys
from pathlib import Path

from alembic.config import Config

from alembic import command


def _resolve_backend_root() -> Path:
    """Resolve directory containing alembic.ini and alembic/ across source & PyInstaller builds."""
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        return Path(str(meipass)).resolve()
    return Path(__file__).resolve().parents[2]


def build_alembic_config(database_url: str) -> Config:
    """Create an Alembic Config bound to the target database URL."""
    backend_root = _resolve_backend_root()
    ini_path = backend_root / "alembic.ini"
    script_dir = backend_root / "alembic"
    if not ini_path.exists():
        raise FileNotFoundError(f"Alembic configuration file missing: {ini_path}")
    if not script_dir.is_dir():
        raise FileNotFoundError(f"Alembic scripts directory missing: {script_dir}")
    cfg = Config(str(ini_path))
    cfg.set_main_option("script_location", str(script_dir))
    cfg.set_main_option("sqlalchemy.url", database_url)
    return cfg


def run_migrations(database_url: str, revision: str = "head") -> None:
    """Upgrade the SQLite database schema to the specified Alembic revision."""
    cfg = build_alembic_config(database_url)
    command.upgrade(cfg, revision)


def downgrade_migrations(database_url: str, revision: str = "base") -> None:
    """Downgrade the SQLite database schema (primarily for migration round-trip tests)."""
    cfg = build_alembic_config(database_url)
    command.downgrade(cfg, revision)
