"""Desktop UDP LAN discovery helper to locate CAMPUS ONE servers on the university network."""

from __future__ import annotations

import json
import socket
import time
from typing import Any


def discover_lan_servers(
    *,
    port: int = 41234,
    timeout_seconds: float = 1.2,
    target_host: str = "255.255.255.255",
) -> list[dict[str, Any]]:
    """Send UDP discovery broadcast and collect unique CAMPUS ONE server advertisements."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    results: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(0.25)
        probe = json.dumps({"campusone_discover": 1}).encode("utf-8")
        sock.sendto(probe, (target_host, port))

        deadline = time.monotonic() + max(0.2, timeout_seconds)
        while time.monotonic() < deadline:
            try:
                raw, addr = sock.recvfrom(4096)
            except TimeoutError:
                continue
            except OSError:
                break
            try:
                data = json.loads(raw.decode("utf-8", errors="replace"))
            except ValueError:
                continue
            if not isinstance(data, dict) or data.get("product") != "CAMPUS ONE":
                continue

            api_port = int(data.get("api_port", 8000))
            lan_urls = [str(u) for u in (data.get("lan_urls") or []) if isinstance(u, str)]
            primary_url = lan_urls[0] if lan_urls else f"http://{addr[0]}:{api_port}"
            if primary_url in seen_urls:
                continue
            seen_urls.add(primary_url)
            results.append(
                {
                    "product": str(data.get("product", "CAMPUS ONE")),
                    "version": str(data.get("version", "")),
                    "api_port": api_port,
                    "institution_name": str(data.get("institution_name", "CAMPUS ONE University")),
                    "lan_urls": lan_urls or [primary_url],
                    "primary_url": primary_url,
                    "source_ip": addr[0],
                }
            )
    finally:
        sock.close()
    return results
