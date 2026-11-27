"""Standalone headless server entry point decoupled from any desktop GUI."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import signal
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path

import uvicorn

from app import __version__


def _load_env_file(env_path: Path) -> None:
    """Populate os.environ defaults from a KEY=VALUE env file before CLI overrides."""
    if not env_path.exists():
        raise FileNotFoundError(f"Environment file not found: {env_path}")
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
            val = val[1:-1]
        if key:
            os.environ.setdefault(key, val)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run and manage CAMPUS ONE FastAPI backend server")
    parser.add_argument("--version", action="store_true", help="Print backend version and exit")
    parser.add_argument("--env-file", default=None, help="Path to server.env configuration file")
    parser.add_argument("--host", default=None, help="Bind host override (default 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None, help="Bind port override (default 8000)")
    parser.add_argument("--data-dir", default=None, help="Data directory override for SQLite, vault, logs, backups")
    parser.add_argument(
        "--env",
        choices=["development", "test", "demo", "production"],
        default=None,
        help="Runtime environment",
    )
    parser.add_argument("--pid-file", default=None, help="Write running PID to file")
    parser.add_argument("--ssl-certfile", default=None, help="Path to PEM server TLS certificate for LAN HTTPS")
    parser.add_argument("--ssl-keyfile", default=None, help="Path to PEM server TLS private key for LAN HTTPS")
    parser.add_argument("--ca-cert", default=None, help="Path to institutional Root CA PEM used by --check-health")

    ops = parser.add_mutually_exclusive_group()
    ops.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize directories, run Alembic migrations, verify WAL/integrity",
    )
    ops.add_argument(
        "--init-demo",
        action="store_true",
        help="Initialize and idempotently seed the isolated demo database (requires --env demo)",
    )
    ops.add_argument(
        "--reset-demo",
        action="store_true",
        help="Reset and regenerate the isolated demo database and vault cleanly (requires --env demo)",
    )
    ops.add_argument(
        "--init-lan-tls",
        action="store_true",
        help="Generate an offline institutional Root CA and SAN server TLS certificate bundle",
    )
    ops.add_argument("--check-health", action="store_true", help="Probe running backend /api/v1/system/health")
    ops.add_argument("--backup", action="store_true", help="Create verified offline/online SQLite snapshot")
    ops.add_argument("--restore", metavar="BACKUP_PATH", default=None, help="Verify and restore SQLite DB from backup path")

    parser.add_argument("--url", default=None, help="Target server base URL for --check-health")
    parser.add_argument("--output", default=None, help="Optional backup output file path for --backup")
    parser.add_argument("--expected-sha256", default=None, help="Expected SHA-256 hex digest for --restore")
    parser.add_argument("--tls-dir", default=None, help="Output directory for --init-lan-tls (default <data_dir>/tls)")
    parser.add_argument("--san-ip", action="append", default=None, help="Additional SAN IPv4/IPv6 for --init-lan-tls")
    parser.add_argument("--san-dns", action="append", default=None, help="Additional SAN DNS name for --init-lan-tls")
    parser.add_argument("--org-name", default="CAMPUS ONE University", help="Organization name for --init-lan-tls")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing TLS files in --init-lan-tls")
    return parser.parse_args(argv)


def _apply_runtime_env(args: argparse.Namespace) -> None:
    from app.core.config import default_demo_data_dir

    if args.env_file:
        _load_env_file(Path(args.env_file).expanduser().resolve())
    if args.host is not None:
        os.environ["CAMPUSONE_HOST"] = args.host
    if args.port is not None:
        os.environ["CAMPUSONE_PORT"] = str(args.port)
    if args.env is not None:
        os.environ["CAMPUSONE_ENV"] = args.env
    if args.data_dir is not None:
        os.environ["CAMPUSONE_DATA_DIR"] = str(Path(args.data_dir).expanduser().resolve())
    elif os.environ.get("CAMPUSONE_ENV") == "demo" and not os.environ.get("CAMPUSONE_DATA_DIR"):
        os.environ["CAMPUSONE_DATA_DIR"] = str(default_demo_data_dir())
    if args.ssl_certfile is not None:
        os.environ["CAMPUSONE_SSL_CERTFILE"] = str(Path(args.ssl_certfile).expanduser().resolve())
    if args.ssl_keyfile is not None:
        os.environ["CAMPUSONE_SSL_KEYFILE"] = str(Path(args.ssl_keyfile).expanduser().resolve())
    if args.ca_cert is not None:
        os.environ["CAMPUSONE_SSL_CA_CERTFILE"] = str(Path(args.ca_cert).expanduser().resolve())


def _run_init_db() -> int:
    from app.core.config import get_settings
    from app.core.logging import configure_logging
    from app.db.migrations import run_migrations
    from app.db.session import check_database_health, create_db_engine
    from app.security.file_permissions import harden_private_path

    settings = get_settings()
    settings.ensure_directories()
    configure_logging(settings.log_level, settings.resolved_log_dir)

    db_url = settings.resolved_database_url
    run_migrations(db_url)
    engine = create_db_engine(db_url)
    try:
        health = check_database_health(engine)
    finally:
        engine.dispose()

    db_path = settings.resolved_db_path
    with contextlib.closing(sqlite3.connect(str(db_path))) as conn:
        row = conn.execute("PRAGMA integrity_check;").fetchone()
        integrity_ok = bool(row and str(row[0]).lower() == "ok")

    harden_private_path(db_path, apply_windows_acl=(settings.env == "production"))
    payload = {
        "ok": bool(health.get("ok")) and integrity_ok,
        "db_path": str(db_path),
        "schema_revision": health.get("schema_revision"),
        "journal_mode": health.get("journal_mode"),
        "foreign_keys": health.get("foreign_keys"),
    }
    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


def _run_init_demo() -> int:
    from app.core.config import get_settings
    from app.demo.seeder import seed_demo_environment

    settings = get_settings()
    try:
        report = seed_demo_environment(settings)
    except RuntimeError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 1
    print(json.dumps(report, indent=2))
    return 0


def _run_reset_demo() -> int:
    from app.core.config import get_settings
    from app.demo.seeder import reset_demo_environment

    settings = get_settings()
    try:
        report = reset_demo_environment(settings)
    except RuntimeError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 1
    print(json.dumps(report, indent=2))
    return 0


def _run_init_lan_tls(args: argparse.Namespace) -> int:
    from app.core.config import get_settings
    from app.security.lan_tls import generate_lan_tls_bundle

    settings = get_settings()
    tls_dir = Path(args.tls_dir).expanduser().resolve() if args.tls_dir else (settings.resolved_data_dir / "tls")
    result = generate_lan_tls_bundle(
        tls_dir,
        organization=str(args.org_name or "CAMPUS ONE University"),
        san_ips=args.san_ip,
        san_dns=args.san_dns,
        overwrite=bool(args.overwrite),
        restrict_acl=(settings.env == "production"),
    )
    print(json.dumps(result, indent=2))
    return 0


def _run_check_health(url_override: str | None, ca_cert_override: str | None = None) -> int:
    import ssl

    import httpx

    from app.core.config import get_settings

    settings = get_settings()
    if url_override:
        base_url = url_override.rstrip("/")
    else:
        scheme = "https" if settings.tls_enabled else "http"
        probe_host = "127.0.0.1" if settings.host == "0.0.0.0" else settings.host
        base_url = f"{scheme}://{probe_host}:{settings.port}"

    ca_path: Path | None = None
    if ca_cert_override:
        ca_path = Path(ca_cert_override).expanduser().resolve()
    elif settings.ssl_ca_certfile is not None:
        ca_path = settings.ssl_ca_certfile.expanduser().resolve()
    verify: bool | ssl.SSLContext = ssl.create_default_context(cafile=str(ca_path)) if ca_path is not None else True

    try:
        resp = httpx.get(f"{base_url}/api/v1/system/health", timeout=3.0, verify=verify)
        print(json.dumps(resp.json(), indent=2))
        return 0 if resp.status_code == 200 else 1
    except Exception as exc:
        print(json.dumps({"ok": False, "url": base_url, "error": str(exc)}))
        return 1


def _sha256_file(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            sha.update(chunk)
    return sha.hexdigest()


def _run_cli_backup(output_override: str | None) -> int:
    from app.core.config import get_settings
    from app.security.file_permissions import harden_private_path

    settings = get_settings()
    settings.ensure_directories()
    src_path = settings.resolved_db_path
    if not src_path.exists():
        print(json.dumps({"ok": False, "error": f"Live SQLite database not found: {src_path}"}))
        return 1

    if output_override:
        target_path = Path(output_override).expanduser().resolve()
        target_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        filename = f"campus_one_cli_backup_{ts}_{uuid.uuid4().hex[:8]}.db"
        target_path = (settings.resolved_data_dir / "backups" / filename).resolve()

    with (
        contextlib.closing(sqlite3.connect(str(src_path))) as src_conn,
        contextlib.closing(sqlite3.connect(str(target_path))) as dst_conn,
    ):
        src_conn.backup(dst_conn)
        dst_conn.execute("PRAGMA journal_mode = DELETE;")
        row = dst_conn.execute("PRAGMA integrity_check;").fetchone()
        if not row or str(row[0]).lower() != "ok":
            print(json.dumps({"ok": False, "error": "Backup failed SQLite PRAGMA integrity_check"}))
            return 1

    harden_private_path(target_path, apply_windows_acl=(settings.env == "production"))
    digest = _sha256_file(target_path)
    payload = {
        "ok": True,
        "filename": target_path.name,
        "path": str(target_path),
        "size_bytes": target_path.stat().st_size,
        "sha256_hex": digest,
    }
    print(json.dumps(payload, indent=2))
    return 0


def _run_cli_restore(backup_arg: str, expected_sha256: str | None) -> int:
    from app.core.config import get_settings
    from app.security.file_permissions import harden_private_path

    settings = get_settings()
    settings.ensure_directories()
    backup_path = Path(backup_arg).expanduser().resolve()
    if not backup_path.exists():
        print(json.dumps({"ok": False, "error": f"Backup file not found: {backup_path}"}))
        return 1

    if expected_sha256:
        actual_sha = _sha256_file(backup_path)
        if actual_sha.lower() != expected_sha256.strip().lower():
            print(json.dumps({"ok": False, "error": "Backup SHA-256 mismatch; restore aborted."}))
            return 1

    with contextlib.closing(sqlite3.connect(str(backup_path))) as chk_conn:
        chk_row = chk_conn.execute("PRAGMA integrity_check;").fetchone()
        if not chk_row or str(chk_row[0]).lower() != "ok":
            print(json.dumps({"ok": False, "error": "Backup failed SQLite integrity_check; restore aborted."}))
            return 1

    live_path = settings.resolved_db_path
    safety_snapshot: str | None = None
    if live_path.exists():
        ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        snap_path = (settings.resolved_data_dir / "backups" / f"pre_restore_cli_{ts}_{uuid.uuid4().hex[:6]}.db").resolve()
        with (
            contextlib.closing(sqlite3.connect(str(live_path))) as src_conn,
            contextlib.closing(sqlite3.connect(str(snap_path))) as snap_conn,
        ):
            src_conn.backup(snap_conn)
            snap_conn.execute("PRAGMA journal_mode = DELETE;")
        harden_private_path(snap_path, apply_windows_acl=(settings.env == "production"))
        safety_snapshot = str(snap_path)

    with (
        contextlib.closing(sqlite3.connect(str(backup_path))) as src_conn,
        contextlib.closing(sqlite3.connect(str(live_path))) as dst_conn,
    ):
        src_conn.backup(dst_conn)
        dst_conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        restored_chk = dst_conn.execute("PRAGMA integrity_check;").fetchone()
        if not restored_chk or str(restored_chk[0]).lower() != "ok":
            print(json.dumps({"ok": False, "error": "Restored database failed SQLite integrity_check."}))
            return 1

    harden_private_path(live_path, apply_windows_acl=(settings.env == "production"))
    payload = {
        "ok": True,
        "restored_from": str(backup_path),
        "safety_snapshot": safety_snapshot,
        "live_db": str(live_path),
    }
    print(json.dumps(payload, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.version:
        print(f"CAMPUS ONE Backend {__version__}")
        return 0

    _apply_runtime_env(args)

    if args.init_db:
        return _run_init_db()
    if args.init_demo:
        return _run_init_demo()
    if args.reset_demo:
        return _run_reset_demo()
    if args.init_lan_tls:
        return _run_init_lan_tls(args)
    if args.check_health:
        return _run_check_health(args.url, args.ca_cert)
    if args.backup:
        return _run_cli_backup(args.output)
    if args.restore:
        return _run_cli_restore(args.restore, args.expected_sha256)

    from app.core.config import get_settings
    from app.main import create_app

    settings = get_settings()
    settings.validate_tls_config()
    pid_path = Path(args.pid_file) if args.pid_file else None
    if pid_path is not None:
        pid_path.parent.mkdir(parents=True, exist_ok=True)
        pid_path.write_text(str(os.getpid()), encoding="utf-8")

    def _cleanup_pid() -> None:
        if pid_path is not None and pid_path.exists():
            try:
                pid_path.unlink()
            except OSError:
                pass

    uvicorn_kwargs: dict[str, object] = {
        "app": create_app(settings),
        "host": settings.host,
        "port": settings.port,
        "log_level": settings.log_level.lower(),
        "access_log": True,
    }
    if settings.tls_enabled and settings.ssl_certfile and settings.ssl_keyfile:
        uvicorn_kwargs["ssl_certfile"] = str(settings.ssl_certfile.expanduser().resolve())
        uvicorn_kwargs["ssl_keyfile"] = str(settings.ssl_keyfile.expanduser().resolve())

    config = uvicorn.Config(**uvicorn_kwargs)  # type: ignore[arg-type]
    server = uvicorn.Server(config)

    def _request_shutdown(*_: object) -> None:
        server.should_exit = True

    signal.signal(signal.SIGINT, _request_shutdown)
    signal.signal(signal.SIGTERM, _request_shutdown)
    sigbreak = getattr(signal, "SIGBREAK", None)
    if sigbreak is not None:
        signal.signal(sigbreak, _request_shutdown)

    try:
        server.run()
    finally:
        _cleanup_pid()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
