"""Standardized error hierarchy and FastAPI exception handlers."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette import status
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("campusone.errors")


class AppError(Exception):
    """Base domain/application error serialized into the API error envelope."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class NotFoundError(AppError):
    """Resource does not exist."""

    def __init__(self, message: str = "Requested resource was not found.", details: dict[str, Any] | None = None) -> None:
        super().__init__("NOT_FOUND", message, status.HTTP_404_NOT_FOUND, details)


class ConflictError(AppError):
    """Resource conflict or duplicate constraint."""

    def __init__(self, message: str = "Resource conflict.", details: dict[str, Any] | None = None) -> None:
        super().__init__("CONFLICT", message, status.HTTP_409_CONFLICT, details)


class ForbiddenError(AppError):
    """Caller lacks permission or scope."""

    def __init__(
        self,
        message: str = "Operation is not permitted.",
        details: dict[str, Any] | None = None,
        code: str = "FORBIDDEN_SCOPE",
    ) -> None:
        super().__init__(code, message, status.HTTP_403_FORBIDDEN, details)


class UnauthorizedError(AppError):
    """Missing, invalid, or expired authentication credentials."""

    def __init__(
        self,
        message: str = "Authentication credentials are missing or invalid.",
        code: str = "UNAUTHORIZED",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code, message, status.HTTP_401_UNAUTHORIZED, details)


class AccountLockedError(AppError):
    """Account temporarily locked due to repeated failed login attempts."""

    def __init__(self, message: str = "Account is temporarily locked.", details: dict[str, Any] | None = None) -> None:
        super().__init__("ACCOUNT_LOCKED", message, status.HTTP_423_LOCKED, details)


_HTTP_422 = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)


class ValidationAppError(AppError):
    """Domain validation error."""

    def __init__(self, message: str = "Validation failed.", details: dict[str, Any] | None = None) -> None:
        super().__init__("VALIDATION_ERROR", message, _HTTP_422, details)


class DatabaseUnavailableError(AppError):
    """SQLite database unavailable or unhealthy."""

    def __init__(self, message: str = "Database is currently unavailable.", details: dict[str, Any] | None = None) -> None:
        super().__init__("DATABASE_UNAVAILABLE", message, status.HTTP_503_SERVICE_UNAVAILABLE, details)


class RateLimitError(AppError):
    """Per-IP request rate limit exceeded."""

    def __init__(
        self,
        message: str = "Too many requests; please try again shortly.",
        retry_after_seconds: int = 60,
    ) -> None:
        super().__init__(
            "RATE_LIMITED",
            message,
            status.HTTP_429_TOO_MANY_REQUESTS,
            {"retry_after_seconds": retry_after_seconds},
        )


def _envelope(request: Request, code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "request_id": request_id,
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach consistent JSON error handlers to the FastAPI app."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_envelope(request, exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        safe_errors = [
            {
                "loc": list(err.get("loc", ())),
                "msg": str(err.get("msg", "Invalid parameter.")),
                "type": str(err.get("type", "value_error")),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=_HTTP_422,
            content=_envelope(
                request,
                "REQUEST_VALIDATION_ERROR",
                "Request parameters failed validation.",
                {"errors": safe_errors},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "NOT_FOUND" if exc.status_code == status.HTTP_404_NOT_FOUND else f"HTTP_{exc.status_code}"
        detail_msg = exc.detail if isinstance(exc.detail, str) else "HTTP request failed."
        return JSONResponse(
            status_code=exc.status_code,
            content=_envelope(request, code, detail_msg),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_envelope(
                request,
                "INTERNAL_SERVER_ERROR",
                "An unexpected internal server error occurred.",
            ),
        )
