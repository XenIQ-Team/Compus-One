"""Desktop client logging configuration."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"

_REDACT_BEARER_RE = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-~+/]+=*")
_REDACT_KV_RE = re.compile(
    r'(?i)(["\']?(?:password|current_password|new_password|access_token|refresh_token|jwt_secret|token)["\']?\s*[:=]\s*["\']?)([^"\'\s,}&]+)'
)


class SensitiveDataFilter(logging.Filter):
    """Redact Bearer tokens and credential strings from desktop logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)
        masked = _REDACT_BEARER_RE.sub(r"\1[REDACTED]", rendered)
        masked = _REDACT_KV_RE.sub(r"\1[REDACTED]", masked)
        if masked != rendered:
            record.msg = masked
            record.args = ()
        return True


def configure_desktop_logging(log_dir: Path | None = None) -> logging.Logger:
    """Configure rotating file and stream logging for the PySide6 desktop app."""
    logger = logging.getLogger("campusone.desktop")
    logger.setLevel(logging.INFO)
    if logger.handlers:
        for h in list(logger.handlers):
            h.close()
            logger.removeHandler(h)

    formatter = logging.Formatter(LOG_FORMAT)
    sensitive_filter = SensitiveDataFilter()
    stream = logging.StreamHandler()
    stream.setFormatter(formatter)
    stream.addFilter(sensitive_filter)
    logger.addHandler(stream)

    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        fh = RotatingFileHandler(
            log_dir / "desktop.log",
            maxBytes=3 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        fh.setFormatter(formatter)
        fh.addFilter(sensitive_filter)
        logger.addHandler(fh)

    logger.propagate = False
    return logger
