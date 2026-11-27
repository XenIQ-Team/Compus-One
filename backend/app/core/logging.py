"""Structured logging setup for console and rotating file output."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.security.sanitization import redact_sensitive_text

LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


class SensitiveDataFilter(logging.Filter):
    """Redact Bearer tokens and credentials from structured log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)
        redacted = redact_sensitive_text(rendered)
        if redacted != rendered:
            record.msg = redacted
            record.args = ()
        return True


def configure_logging(log_level: str = "INFO", log_dir: Path | None = None) -> logging.Logger:
    """Configure application logging cleanly without duplicate handlers."""
    root_logger = logging.getLogger("campusone")
    level = getattr(logging, log_level.upper(), logging.INFO)
    root_logger.setLevel(level)

    if root_logger.handlers:
        for existing in list(root_logger.handlers):
            existing.close()
            root_logger.removeHandler(existing)

    formatter = logging.Formatter(LOG_FORMAT)
    sensitive_filter = SensitiveDataFilter()

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(level)
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(sensitive_filter)
    root_logger.addHandler(stream_handler)

    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / "backend.log",
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        file_handler.addFilter(sensitive_filter)
        root_logger.addHandler(file_handler)

    root_logger.propagate = False
    return root_logger
