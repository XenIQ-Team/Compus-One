"""FastAPI application factory, lifecycle management, and request middleware."""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.errors import _envelope, register_exception_handlers
from app.core.events import EventBus
from app.core.lan_discovery import LanDiscoveryResponder
from app.core.logging import configure_logging
from app.db.migrations import run_migrations
from app.db.models.system import SystemSetting
from app.db.session import check_database_health, create_db_engine, create_session_factory
from app.security.dependencies import get_client_ip
from app.security.file_permissions import harden_private_path
from app.security.rate_limit import InMemorySlidingWindowRateLimiter
from app.security.sanitization import sanitize_request_id

_AUTH_RATE_LIMITED_PATHS = (
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/refresh",
    "/api/v1/auth/bootstrap",
)
_NO_STORE_PREFIXES = (
    "/api/v1/auth/",
    "/api/v1/profile",
    "/api/v1/documents/",
    "/api/v1/audit-logs",
    "/api/v1/sync/",
    "/api/v1/messages/",
    "/api/v1/system/",
)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure an independent CAMPUS ONE FastAPI instance."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        resolved_settings.ensure_directories()
        configure_logging(resolved_settings.log_level, resolved_settings.resolved_log_dir)
        log = logging.getLogger("campusone.lifecycle")

        db_url = resolved_settings.resolved_database_url
        if resolved_settings.auto_migrate:
            run_migrations(db_url)

        engine = create_db_engine(db_url)
        session_factory = create_session_factory(engine)
        health = check_database_health(engine)

        app.state.settings = resolved_settings
        app.state.db_engine = engine
        app.state.db_session_factory = session_factory
        app.state.event_bus = EventBus()
        app.state.started_at = time.monotonic()
        app.state.jwt_secret = resolved_settings.resolve_jwt_secret()
        app.state.rate_limiter = InMemorySlidingWindowRateLimiter()
        if resolved_settings.resolved_db_path.exists():
            harden_private_path(
                resolved_settings.resolved_db_path,
                apply_windows_acl=(resolved_settings.env == "production"),
            )

        def _read_institution_name() -> str:
            import json

            with session_factory() as db:
                row = db.get(SystemSetting, "institution.name")
                if row is not None:
                    try:
                        val = str(json.loads(row.value_json)).strip()
                        if val:
                            return val
                    except ValueError:
                        pass
            return "CAMPUS ONE University"

        discovery: LanDiscoveryResponder | None = None
        if resolved_settings.lan_discovery_enabled and resolved_settings.env != "test":
            discovery = LanDiscoveryResponder(
                api_port=resolved_settings.port,
                discovery_port=resolved_settings.lan_discovery_port,
                app_version=resolved_settings.app_version,
                institution_name_provider=_read_institution_name,
                bind_host=resolved_settings.host,
                use_tls=resolved_settings.tls_enabled,
            )
            discovery.start()
        app.state.lan_discovery = discovery

        if resolved_settings.is_demo:
            log.warning(
                "DEMO MODE ACTIVE — serving isolated showcase database %s (never auto-seeding production).",
                resolved_settings.resolved_db_path,
            )
        log.info(
            "Backend started env=%s host=%s port=%s tls=%s db_wal=%s rev=%s",
            resolved_settings.env,
            resolved_settings.host,
            resolved_settings.port,
            resolved_settings.tls_enabled,
            health["journal_mode"],
            health["schema_revision"],
        )
        try:
            yield
        finally:
            if discovery is not None:
                discovery.stop()
            engine.dispose()
            log.info("Backend stopped cleanly.")

    is_prod = resolved_settings.env == "production"
    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def attach_security_and_request_id(request: Request, call_next) -> Response:
        req_id = sanitize_request_id(request.headers.get("X-Request-Id"))
        request.state.request_id = req_id

        limiter: InMemorySlidingWindowRateLimiter | None = getattr(app.state, "rate_limiter", None)
        if limiter is not None and resolved_settings.rate_limit_enabled:
            path = request.url.path
            client_ip = get_client_ip(request) or "unknown"
            bucket: str | None = None
            limit = 0
            if request.method == "POST" and path in _AUTH_RATE_LIMITED_PATHS:
                bucket = f"auth:{path}"
                limit = resolved_settings.auth_rate_limit_per_minute
            elif request.method == "GET" and path.startswith("/api/v1/documents/verify/"):
                bucket = "doc_verify"
                limit = resolved_settings.verify_rate_limit_per_minute

            if bucket is not None and limit > 0:
                allowed, retry_after = limiter.check(bucket, client_ip, limit=limit, window_seconds=60.0)
                if not allowed:
                    logging.getLogger("campusone.security").warning(
                        "Rate limit exceeded bucket=%s ip=%s path=%s", bucket, client_ip, path
                    )
                    limited_resp = JSONResponse(
                        status_code=429,
                        content=_envelope(
                            request,
                            "RATE_LIMITED",
                            "Too many requests from this client; please wait before retrying.",
                            {"retry_after_seconds": retry_after},
                        ),
                        headers={"Retry-After": str(retry_after), "X-Request-Id": req_id},
                    )
                    limited_resp.headers["X-Content-Type-Options"] = "nosniff"
                    limited_resp.headers["X-Frame-Options"] = "DENY"
                    return limited_resp

        response: Response = await call_next(request)
        response.headers["X-Request-Id"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if resolved_settings.tls_enabled:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if any(request.url.path.startswith(prefix) for prefix in _NO_STORE_PREFIXES):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
        return response

    register_exception_handlers(app)
    app.include_router(api_v1_router)
    return app


app = create_app()
