"""Offline institutional CA & LAN TLS certificate generation for CAMPUS ONE."""

from __future__ import annotations

import hashlib
import ipaddress
import socket
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psutil
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from app.security.file_permissions import harden_private_path


def discover_local_lan_ipv4s() -> list[str]:
    """Return unique non-loopback IPv4 addresses configured on local host interfaces."""
    found: list[str] = []
    try:
        for addrs in psutil.net_if_addrs().values():
            for addr in addrs:
                if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                    if addr.address not in found:
                        found.append(addr.address)
    except Exception:
        pass
    return found


def _cert_sha256_colon(cert: x509.Certificate) -> str:
    digest = cert.fingerprint(hashes.SHA256()).hex().upper()
    return ":".join(digest[i : i + 2] for i in range(0, len(digest), 2))


def generate_lan_tls_bundle(
    tls_dir: Path,
    *,
    organization: str = "CAMPUS ONE University",
    common_name: str = "campusone.local",
    san_ips: list[str] | None = None,
    san_dns: list[str] | None = None,
    ca_days: int = 3650,
    server_days: int = 825,
    overwrite: bool = False,
    restrict_acl: bool = False,
) -> dict[str, Any]:
    """Generate an offline institutional Root CA and SAN-enabled LAN TLS server certificate."""
    resolved_dir = tls_dir.expanduser().resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)
    harden_private_path(resolved_dir, is_dir=True, apply_windows_acl=restrict_acl)

    ca_key_path = resolved_dir / "campus_root_ca.key"
    ca_cert_path = resolved_dir / "campus_root_ca.crt"
    srv_key_path = resolved_dir / "server.key"
    srv_cert_path = resolved_dir / "server.crt"

    targets = (ca_key_path, ca_cert_path, srv_key_path, srv_cert_path)
    if not overwrite and any(p.exists() for p in targets):
        existing = [p.name for p in targets if p.exists()]
        raise FileExistsError(
            f"TLS artifacts already exist in {resolved_dir}: {', '.join(existing)}. Pass overwrite=True to replace."
        )

    now = datetime.now(UTC)
    ca_not_before = now - timedelta(minutes=5)
    ca_not_after = now + timedelta(days=max(30, ca_days))
    srv_not_after = now + timedelta(days=min(825, max(30, server_days)))

    # 1. Institutional Root CA Key & Certificate
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ca_subject = x509.Name(
        [
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, organization),
            x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Campus PKI Authority"),
            x509.NameAttribute(NameOID.COMMON_NAME, f"{organization} Root CA"),
        ]
    )
    ca_ski = x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key())
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_subject)
        .issuer_name(ca_subject)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(ca_not_before)
        .not_valid_after(ca_not_after)
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(ca_ski, critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(ca_ski),
            critical=False,
        )
        .sign(private_key=ca_key, algorithm=hashes.SHA256())
    )

    # 2. Server Leaf Key & SAN Certificate
    srv_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    srv_subject = x509.Name(
        [
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, organization),
            x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "CAMPUS ONE Backend"),
            x509.NameAttribute(NameOID.COMMON_NAME, common_name),
        ]
    )

    ip_strings: list[str] = ["127.0.0.1"]
    for raw_ip in (san_ips if san_ips is not None else discover_local_lan_ipv4s()):
        cleaned = str(raw_ip).strip()
        if cleaned and cleaned not in ip_strings:
            ipaddress.ip_address(cleaned)
            ip_strings.append(cleaned)

    dns_strings: list[str] = ["localhost"]
    for raw_dns in [common_name, socket.gethostname(), *(san_dns or [])]:
        cleaned = str(raw_dns).strip()
        if cleaned and cleaned not in dns_strings:
            dns_strings.append(cleaned)

    san_entries: list[x509.GeneralName] = [
        *[x509.DNSName(d) for d in dns_strings],
        *[x509.IPAddress(ipaddress.ip_address(ip)) for ip in ip_strings],
    ]
    srv_ski = x509.SubjectKeyIdentifier.from_public_key(srv_key.public_key())

    srv_cert = (
        x509.CertificateBuilder()
        .subject_name(srv_subject)
        .issuer_name(ca_cert.subject)
        .public_key(srv_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(ca_not_before)
        .not_valid_after(srv_not_after)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=True,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(x509.SubjectAlternativeName(san_entries), critical=False)
        .add_extension(srv_ski, critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(ca_ski),
            critical=False,
        )
        .sign(private_key=ca_key, algorithm=hashes.SHA256())
    )

    ca_key_path.write_bytes(
        ca_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    srv_key_path.write_bytes(
        srv_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    ca_cert_pem = ca_cert.public_bytes(serialization.Encoding.PEM)
    srv_cert_pem = srv_cert.public_bytes(serialization.Encoding.PEM)
    ca_cert_path.write_bytes(ca_cert_pem)
    srv_cert_path.write_bytes(srv_cert_pem)

    harden_private_path(ca_key_path, apply_windows_acl=restrict_acl)
    harden_private_path(srv_key_path, apply_windows_acl=restrict_acl)

    return {
        "ok": True,
        "tls_dir": str(resolved_dir),
        "ca_cert_path": str(ca_cert_path),
        "ca_key_path": str(ca_key_path),
        "server_cert_path": str(srv_cert_path),
        "server_key_path": str(srv_key_path),
        "ca_sha256_fingerprint": _cert_sha256_colon(ca_cert),
        "server_sha256_fingerprint": _cert_sha256_colon(srv_cert),
        "ca_file_sha256": hashlib.sha256(ca_cert_pem).hexdigest(),
        "san_ips": ip_strings,
        "san_dns": dns_strings,
        "server_valid_until_utc": srv_not_after.isoformat(),
    }
