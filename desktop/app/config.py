"""Desktop persistent configuration management."""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from app.resources import config_template_path, default_data_dir, is_frozen

_CONTROL_OR_SPACE_RE = re.compile(r"[\s\x00-\x1f\x7f]")
_FILE_ATTRIBUTE_NOT_CONTENT_INDEXED = 0x2000


def validate_backend_url(raw: str) -> str:
    """Validate and normalize a Desktop backend URL, rejecting credentials, query strings, and control chars."""
    candidate = str(raw or "").strip()
    if not candidate or _CONTROL_OR_SPACE_RE.search(candidate):
        raise ValueError("Server URL cannot be empty or contain whitespace/control characters.")
    parsed = urlparse(candidate)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("Server URL must start with http:// or https://.")
    if parsed.username or parsed.password:
        raise ValueError("Embedded credentials in server URL are prohibited.")
    if not parsed.hostname:
        raise ValueError("Server URL must include a valid host or IP address.")
    if parsed.query or parsed.fragment:
        raise ValueError("Server URL must not include query parameters or fragments.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Server URL contains an invalid port number.") from exc
    scheme = parsed.scheme.lower()
    host = parsed.hostname
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    netloc = f"{host}:{port}" if port is not None else host
    base_path = parsed.path.rstrip("/")
    return f"{scheme}://{netloc}{base_path}"


def _restrict_config_file(path: Path) -> None:
    if not path.exists():
        return
    if os.name != "nt":
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    else:
        try:
            import ctypes

            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
            if attrs != -1 and not (attrs & _FILE_ATTRIBUTE_NOT_CONTENT_INDEXED):
                ctypes.windll.kernel32.SetFileAttributesW(
                    str(path), attrs | _FILE_ATTRIBUTE_NOT_CONTENT_INDEXED
                )
        except Exception:
            pass


def _default_config_path() -> Path:
    override = os.getenv("CAMPUSONE_DESKTOP_CONFIG")
    if override:
        return Path(override).expanduser().resolve()
    local_app_data = os.getenv("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else (Path.home() / ".campusone")
    return (base / "CampusOne" / "desktop_config.json").resolve()


@dataclass
class DesktopConfig:
    """User and host settings persisted locally for the Desktop client."""

    backend_url: str = "http://127.0.0.1:8000"
    server_bind_host: str = "0.0.0.0"
    server_port: int = 8000
    server_data_dir: str = field(default_factory=lambda: str(default_data_dir()))
    server_env: Literal["development", "demo", "production"] = field(
        default_factory=lambda: "production" if is_frozen() else "development"
    )
    theme_mode: Literal["light", "dark"] = "light"
    device_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    ca_cert_path: str = ""

    @classmethod
    def _from_raw_dict(cls, raw: dict[str, object]) -> DesktopConfig:
        defaults = cls()
        raw_url = str(raw.get("backend_url", defaults.backend_url))
        try:
            safe_url = validate_backend_url(raw_url)
        except ValueError:
            safe_url = defaults.backend_url
        raw_data_dir = str(raw.get("server_data_dir") or "").strip()
        resolved_data_dir = raw_data_dir if raw_data_dir else defaults.server_data_dir
        raw_env = str(raw.get("server_env") or defaults.server_env)
        if raw_env == "production":
            safe_env: Literal["development", "demo", "production"] = "production"
        elif raw_env == "demo":
            safe_env = "demo"
        else:
            safe_env = "development"
        return cls(
            backend_url=safe_url,
            server_bind_host=str(raw.get("server_bind_host", defaults.server_bind_host)),
            server_port=int(str(raw.get("server_port", defaults.server_port))),
            server_data_dir=resolved_data_dir,
            server_env=safe_env,
            theme_mode="dark" if raw.get("theme_mode") == "dark" else "light",
            device_id=str(raw.get("device_id") or defaults.device_id),
            ca_cert_path=str(raw.get("ca_cert_path") or "").strip(),
        )

    @classmethod
    def load(cls, path: Path | None = None) -> DesktopConfig:
        target = path or _default_config_path()
        if not target.exists():
            template = config_template_path()
            if template is not None:
                try:
                    raw_tmpl = json.loads(template.read_text(encoding="utf-8"))
                    if isinstance(raw_tmpl, dict):
                        cfg = cls._from_raw_dict(raw_tmpl)
                        cfg.save(target)
                        return cfg
                except (OSError, ValueError):
                    pass
            cfg = cls()
            cfg.save(target)
            return cfg
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cfg = cls()
            cfg.save(target)
            return cfg
        if not isinstance(raw, dict):
            cfg = cls()
            cfg.save(target)
            return cfg
        return cls._from_raw_dict(raw)

    def save(self, path: Path | None = None) -> Path:
        self.backend_url = validate_backend_url(self.backend_url)
        target = path or _default_config_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        _restrict_config_file(target)
        return target
