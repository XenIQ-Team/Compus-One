"""Manages launching, monitoring, and stopping the independent FastAPI backend process."""

from __future__ import annotations

import json
import os
import secrets
import signal
import socket
import ssl
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx
import psutil

from app.config import _restrict_config_file
from app.resources import default_data_dir, find_bundled_server_exe, is_frozen


def list_lan_ipv4_addresses() -> list[str]:
    """Discover non-loopback IPv4 addresses on local network interfaces."""
    found: list[str] = []
    for addrs in psutil.net_if_addrs().values():
        for addr in addrs:
            if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                if addr.address not in found:
                    found.append(addr.address)
    return found


class ServerHostManager:
    """Starts and stops the FastAPI backend as an independent detached OS process."""

    def __init__(self, repo_root: Path | None = None, data_dir: Path | None = None) -> None:
        self.repo_root = (repo_root or Path(__file__).resolve().parents[3]).resolve()
        self.backend_dir = self.repo_root / "backend"
        self.data_dir = (data_dir or default_data_dir()).resolve()
        self.pid_file = self.data_dir / "backend.pid"
        self.log_file = self.data_dir / "logs" / "backend_host.log"
        self._python_exe = self._resolve_python_executable()

    def _resolve_python_executable(self) -> Path:
        venv_py = self.repo_root / ".venv" / "Scripts" / "python.exe"
        if venv_py.exists():
            return venv_py
        return Path(sys.executable)

    def _resolve_server_launch(self) -> tuple[list[str], Path]:
        """Return base argv and working directory for either frozen campusone-server.exe or source app.server."""
        bundled = find_bundled_server_exe()
        if bundled is not None:
            return [str(bundled)], bundled.parent
        return [str(self._python_exe), "-m", "app.server"], self.backend_dir

    def _ensure_production_env_file(self) -> Path:
        """Ensure server.env exists in data_dir with a unique generated JWT secret."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        env_file = self.data_dir / "server.env"
        if env_file.exists():
            text = env_file.read_text(encoding="utf-8", errors="replace")
            if "CAMPUSONE_JWT_SECRET=" in text and "REPLACE_WITH" not in text:
                return env_file
        secret = secrets.token_urlsafe(48)
        content = (
            "# Auto-generated local production configuration for CAMPUS ONE\n"
            f"CAMPUSONE_ENV=production\n"
            f"CAMPUSONE_DATA_DIR={self.data_dir}\n"
            f"CAMPUSONE_JWT_SECRET={secret}\n"
        )
        env_file.write_text(content, encoding="utf-8")
        _restrict_config_file(env_file)
        return env_file

    def get_pid(self) -> int | None:
        if not self.pid_file.exists():
            return None
        try:
            pid = int(self.pid_file.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            return None
        if psutil.pid_exists(pid):
            try:
                proc = psutil.Process(pid)
                if proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE:
                    return pid
            except psutil.Error:
                return None
        return None

    def is_running(self) -> bool:
        return self.get_pid() is not None

    def init_database(self, env_name: str | None = None) -> dict[str, Any]:
        """Run database initialization and Alembic migrations synchronously via the backend CLI."""
        resolved_env = env_name or ("production" if is_frozen() else "development")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        base_cmd, work_dir = self._resolve_server_launch()
        cmd = [*base_cmd, "--init-db", "--data-dir", str(self.data_dir), "--env", resolved_env]
        env_file = self.data_dir / "server.env"
        if resolved_env == "production" and "CAMPUSONE_JWT_SECRET" not in os.environ:
            env_file = self._ensure_production_env_file()
        if env_file.exists():
            cmd.extend(["--env-file", str(env_file)])

        proc = subprocess.run(
            cmd,
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        if proc.returncode != 0:
            raise RuntimeError((proc.stderr or proc.stdout or f"Exit code {proc.returncode}").strip())
        try:
            data = json.loads(proc.stdout.strip().splitlines()[-1] if proc.stdout.strip().startswith("{") else proc.stdout)
            return dict(data)
        except ValueError:
            return {"ok": True, "raw": proc.stdout.strip()}

    def read_tls_config(self) -> dict[str, str]:
        """Inspect data_dir/server.env for configured TLS certificate, key, and CA bundle paths."""
        env_file = self.data_dir / "server.env"
        parsed: dict[str, str] = {}
        if env_file.exists():
            for raw_line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                parsed[k.strip()] = v.strip().strip('"').strip("'")
        cert = parsed.get("CAMPUSONE_SSL_CERTFILE", "") or os.getenv("CAMPUSONE_SSL_CERTFILE", "")
        key = parsed.get("CAMPUSONE_SSL_KEYFILE", "") or os.getenv("CAMPUSONE_SSL_KEYFILE", "")
        ca = parsed.get("CAMPUSONE_SSL_CA_CERTFILE", "") or os.getenv("CAMPUSONE_SSL_CA_CERTFILE", "")
        return {
            "enabled": "1" if (cert and key) else "",
            "certfile": cert,
            "keyfile": key,
            "ca_certfile": ca,
        }

    def start(
        self,
        bind_host: str = "0.0.0.0",
        port: int = 8000,
        env_name: str | None = None,
        wait_healthy_seconds: float = 20.0,
    ) -> int:
        """Spawn FastAPI backend as a detached process that survives Desktop GUI closure."""
        existing = self.get_pid()
        if existing is not None:
            return existing

        resolved_env = env_name or ("production" if is_frozen() else "development")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

        base_cmd, work_dir = self._resolve_server_launch()
        cmd = [
            *base_cmd,
            "--host",
            bind_host,
            "--port",
            str(port),
            "--data-dir",
            str(self.data_dir),
            "--env",
            resolved_env,
            "--pid-file",
            str(self.pid_file),
        ]
        env_file = self.data_dir / "server.env"
        if resolved_env == "production" and "CAMPUSONE_JWT_SECRET" not in os.environ:
            env_file = self._ensure_production_env_file()
        if env_file.exists():
            cmd.extend(["--env-file", str(env_file)])

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"

        creationflags = 0
        if os.name == "nt":
            creationflags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW

        log_handle = self.log_file.open("a", encoding="utf-8")
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(work_dir),
                env=env,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                creationflags=creationflags,
                close_fds=True,
            )
        finally:
            log_handle.close()

        tls = self.read_tls_config()
        scheme = "https" if tls["enabled"] else "http"
        verify: bool | ssl.SSLContext = ssl.create_default_context(cafile=tls["ca_certfile"]) if tls["ca_certfile"] else True
        probe_host = "127.0.0.1" if bind_host == "0.0.0.0" else bind_host
        probe_url = f"{scheme}://{probe_host}:{port}/api/v1/system/health"
        deadline = time.monotonic() + wait_healthy_seconds
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                tail = ""
                if self.log_file.exists():
                    tail = self.log_file.read_text(encoding="utf-8", errors="replace")[-1000:]
                raise RuntimeError(f"Backend exited prematurely ({proc.returncode}): {tail}")
            try:
                resp = httpx.get(probe_url, timeout=1.0, verify=verify)
                if resp.status_code == 200:
                    return proc.pid
            except httpx.RequestError:
                time.sleep(0.2)

        raise TimeoutError(f"Backend did not become healthy within {wait_healthy_seconds}s.")

    def stop(self, timeout_seconds: float = 8.0) -> bool:
        """Explicitly stop the detached backend process gracefully."""
        pid = self.get_pid()
        if pid is None:
            if self.pid_file.exists():
                self.pid_file.unlink(missing_ok=True)
            return False

        proc = psutil.Process(pid)
        if os.name == "nt":
            sigbreak = getattr(signal, "CTRL_BREAK_EVENT", None)
            if sigbreak is not None:
                try:
                    os.kill(pid, sigbreak)
                    proc.wait(timeout=min(timeout_seconds, 4.0))
                except (OSError, SystemError, psutil.TimeoutExpired):
                    pass

        if proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE:
            proc.terminate()
            try:
                proc.wait(timeout=timeout_seconds)
            except psutil.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3.0)

        self.pid_file.unlink(missing_ok=True)
        return True

    def set_data_dir(self, data_dir: Path) -> None:
        """Update managed data, PID, and log paths."""
        self.data_dir = data_dir.resolve()
        self.pid_file = self.data_dir / "backend.pid"
        self.log_file = self.data_dir / "logs" / "backend_host.log"

    def read_recent_logs(self, max_lines: int = 200) -> str:
        """Return recent log lines from host stdout and backend structured log."""
        chunks: list[str] = []
        candidates = [
            ("backend_host.log", self.log_file),
            ("backend.log", self.data_dir / "logs" / "backend.log"),
        ]
        for label, path in candidates:
            if path.exists():
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
                tail = lines[-max_lines:]
                if tail:
                    chunks.append(f"=== {label} ({len(tail)} lines shown) ===\n" + "\n".join(tail))
        if not chunks:
            return f"No backend logs found yet in {self.data_dir / 'logs'}."
        return "\n\n".join(chunks)

    def probe_health(self, base_url: str, ca_cert_path: str | None = None) -> dict[str, Any]:
        """Query backend health endpoint directly with strict certificate validation."""
        verify: bool | ssl.SSLContext = (
            ssl.create_default_context(cafile=str(Path(ca_cert_path).expanduser())) if ca_cert_path else True
        )
        resp = httpx.get(f"{base_url.rstrip('/')}/api/v1/system/health", timeout=2.0, verify=verify)
        resp.raise_for_status()
        data = resp.json()
        return dict(data)
