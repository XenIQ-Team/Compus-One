"""SQLite WAL engine factory, PRAGMA enforcement, and database health diagnostics."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker


def _configure_sqlite_connection(dbapi_connection: Any, _connection_record: Any) -> None:
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode = WAL;")
        cursor.execute("PRAGMA synchronous = NORMAL;")
        cursor.execute("PRAGMA foreign_keys = ON;")
        cursor.execute("PRAGMA busy_timeout = 5000;")
        cursor.execute("PRAGMA temp_store = MEMORY;")
        cursor.close()


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine configured for SQLite WAL concurrency."""
    connect_args: dict[str, Any] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        if not database_url.endswith(":memory:"):
            raw_path = database_url.replace("sqlite:///", "", 1)
            Path(raw_path).parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(
        database_url,
        connect_args=connect_args,
        future=True,
        pool_pre_ping=True,
    )
    if database_url.startswith("sqlite"):
        event.listen(engine, "connect", _configure_sqlite_connection)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create bound SQLAlchemy session factory."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy session."""
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def check_database_health(engine: Engine) -> dict[str, Any]:
    """Inspect SQLite PRAGMAs, Alembic revision, and table count."""
    with engine.connect() as conn:
        journal_mode = str(conn.execute(text("PRAGMA journal_mode;")).scalar_one())
        foreign_keys = int(conn.execute(text("PRAGMA foreign_keys;")).scalar_one())
        sqlite_version = str(conn.execute(text("SELECT sqlite_version();")).scalar_one())
        tables = (
            conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"))
            .scalars()
            .all()
        )
        schema_revision: str | None = None
        if "alembic_version" in tables:
            schema_revision = conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1;")).scalar_one_or_none()
        return {
            "ok": True,
            "journal_mode": journal_mode.lower(),
            "foreign_keys": foreign_keys == 1,
            "sqlite_version": sqlite_version,
            "schema_revision": schema_revision,
            "tables_count": len(tables),
        }
