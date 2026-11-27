"""Offline university LAN HTTPS, institutional CA verification, and TLS discovery tests."""

from __future__ import annotations

import socket
import ssl
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import serialization

from app.core.config import Settings
from app.core.lan_discovery import LanDiscoveryResponder
from app.main import create_app
from app.security.lan_tls import generate_lan_tls_bundle


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_generate_lan_tls_bundle_x509_san_and_overwrite_guard(tmp_path: Path) -> None:
    tls_dir = tmp_path / "tls"
    res = generate_lan_tls_bundle(
        tls_dir,
        organization="Test Campus PKI",
        san_ips=["192.168.50.10"],
        san_dns=["campus-host.local"],
    )
    assert res["ok"] is True
    assert "127.0.0.1" in res["san_ips"]
    assert "192.168.50.10" in res["san_ips"]
    assert "campus-host.local" in res["san_dns"]

    ca_cert = x509.load_pem_x509_certificate(Path(res["ca_cert_path"]).read_bytes())
    srv_cert = x509.load_pem_x509_certificate(Path(res["server_cert_path"]).read_bytes())

    ca_bc = ca_cert.extensions.get_extension_for_class(x509.BasicConstraints).value
    srv_bc = srv_cert.extensions.get_extension_for_class(x509.BasicConstraints).value
    assert ca_bc.ca is True
    assert srv_bc.ca is False
    assert ca_cert.subject == srv_cert.issuer

    # Verify private keys are valid RSA PEM files and not overwritten without overwrite=True
    srv_key = serialization.load_pem_private_key(Path(res["server_key_path"]).read_bytes(), password=None)
    assert srv_key.key_size == 2048
    with pytest.raises(FileExistsError):
        generate_lan_tls_bundle(tls_dir, overwrite=False)


def test_https_uvicorn_requires_institutional_ca_and_discovery_advertises_https(tmp_path: Path) -> None:
    tls_dir = tmp_path / "tls"
    bundle = generate_lan_tls_bundle(tls_dir, san_ips=["127.0.0.1"])
    port = _free_port()

    settings = Settings(
        env="test",
        host="127.0.0.1",
        port=port,
        data_dir=tmp_path / "data",
        lan_discovery_enabled=False,
        ssl_certfile=Path(bundle["server_cert_path"]),
        ssl_keyfile=Path(bundle["server_key_path"]),
        ssl_ca_certfile=Path(bundle["ca_cert_path"]),
    )
    settings.validate_tls_config()
    assert settings.tls_enabled is True

    app = create_app(settings)
    uv_config = uvicorn.Config(
        app=app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        ssl_certfile=str(settings.ssl_certfile),
        ssl_keyfile=str(settings.ssl_keyfile),
    )
    server = uvicorn.Server(uv_config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"https://127.0.0.1:{port}"
    ca_ctx = ssl.create_default_context(cafile=bundle["ca_cert_path"])
    try:
        deadline = time.monotonic() + 10.0
        ready = False
        while time.monotonic() < deadline:
            try:
                resp = httpx.get(f"{base_url}/api/v1/system/health", verify=ca_ctx, timeout=1.0)
                if resp.status_code == 200:
                    ready = True
                    assert resp.headers.get("strict-transport-security")
                    break
            except httpx.RequestError:
                time.sleep(0.15)
        assert ready, "HTTPS server failed to become healthy"

        # Strict TLS: default verify=True (without campus CA) MUST reject self-signed campus CA
        with pytest.raises(httpx.ConnectError):
            httpx.get(f"{base_url}/api/v1/system/health", verify=True, timeout=2.0)

        # LAN discovery responder configured for TLS advertises https:// URLs
        responder = LanDiscoveryResponder(
            api_port=port,
            discovery_port=0,
            bind_host="127.0.0.1",
            use_tls=True,
        )
        assert responder.start() is True
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as cli:
                cli.settimeout(2.0)
                cli.sendto(b'{"campusone_discover": 1}', ("127.0.0.1", responder.actual_port))
                raw, _ = cli.recvfrom(4096)
            import json

            ad = json.loads(raw.decode("utf-8"))
            assert ad["tls_enabled"] is True
            assert all(u.startswith("https://") for u in ad["lan_urls"])
        finally:
            responder.stop()
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
