"""UDP LAN server discovery responder for offline university Wi-Fi / LAN auto-configuration."""

from __future__ import annotations

import json
import logging
import socket
import threading
from collections.abc import Callable

import psutil

logger = logging.getLogger("campusone.lan_discovery")


def _discover_local_lan_ips() -> list[str]:
    ips: list[str] = []
    try:
        for addrs in psutil.net_if_addrs().values():
            for addr in addrs:
                if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                    if addr.address not in ips:
                        ips.append(addr.address)
    except Exception:
        pass
    return ips


class LanDiscoveryResponder:
    """Listens for UDP broadcast probes and replies with CAMPUS ONE LAN server coordinates."""

    def __init__(
        self,
        *,
        api_port: int,
        discovery_port: int = 41234,
        app_version: str = "1.0.0",
        institution_name_provider: Callable[[], str] | None = None,
        bind_host: str = "0.0.0.0",
        use_tls: bool = False,
    ) -> None:
        self.api_port = api_port
        self.discovery_port = discovery_port
        self.app_version = app_version
        self.institution_name_provider = institution_name_provider or (lambda: "CAMPUS ONE University")
        self.bind_host = bind_host
        self.use_tls = use_tls
        self._sock: socket.socket | None = None
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self.actual_port: int = discovery_port

    def start(self) -> bool:
        """Bind UDP socket and launch background responder thread; returns False cleanly on bind failure."""
        if self._thread is not None and self._thread.is_alive():
            return True
        self._stop_event.clear()
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.settimeout(0.5)
            sock.bind((self.bind_host, self.discovery_port))
            self.actual_port = int(sock.getsockname()[1])
            self._sock = sock
        except OSError as exc:
            logger.warning("LAN UDP discovery listener could not bind port %s: %s", self.discovery_port, exc)
            sock.close()
            self._sock = None
            return False

        self._thread = threading.Thread(target=self._serve_loop, name="campusone-udp-discovery", daemon=True)
        self._thread.start()
        return True

    def _serve_loop(self) -> None:
        sock = self._sock
        if sock is None:
            return
        while not self._stop_event.is_set():
            try:
                data, addr = sock.recvfrom(1024)
            except TimeoutError:
                continue
            except OSError:
                break

            try:
                msg = json.loads(data.decode("utf-8", errors="replace"))
            except ValueError:
                continue
            if not isinstance(msg, dict) or msg.get("campusone_discover") != 1:
                continue

            lan_ips = _discover_local_lan_ips() or ["127.0.0.1"]
            scheme = "https" if self.use_tls else "http"
            reply = {
                "product": "CAMPUS ONE",
                "version": self.app_version,
                "api_port": self.api_port,
                "tls_enabled": self.use_tls,
                "institution_name": self.institution_name_provider(),
                "lan_urls": [f"{scheme}://{ip}:{self.api_port}" for ip in lan_ips],
            }
            try:
                sock.sendto(json.dumps(reply).encode("utf-8"), addr)
            except OSError:
                continue

    def stop(self) -> None:
        self._stop_event.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        if self._thread is not None:
            self._thread.join(timeout=1.5)
            self._thread = None
