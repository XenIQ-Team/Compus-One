"""Realistic LAN HTTPS multi-client concurrency & recovery test against standalone campusone-server.exe.

Note on scope: binds 0.0.0.0 on the host machine and connects via the host's active non-loopback LAN IPv4
address over TLS 1.2/1.3 using an offline-generated Institutional Root CA. Because all 14 concurrent clients
run on this workstation, this measures single-host LAN-NIC HTTPS concurrency rather than multi-device RF Wi-Fi.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import ssl
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
import psutil

REPO_ROOT = Path(__file__).resolve().parents[1]
SERVER_SRC_BUNDLE = REPO_ROOT / "dist" / "CAMPUS-ONE-Desktop-Windows-x64" / "server"
SERVER_FALLBACK_BUNDLE = REPO_ROOT / "dist" / "CAMPUS-ONE-Server-Windows-x64"


def _detect_primary_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.168.1.1", 80))
            ip = str(s.getsockname()[0])
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    for addrs in psutil.net_if_addrs().values():
        for addr in addrs:
            if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                return str(addr.address)
    return "127.0.0.1"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("0.0.0.0", 0))
        return int(s.getsockname()[1])


def _clean_env() -> dict[str, str]:
    env = os.environ.copy()
    parts = [p for p in env.get("PATH", "").split(";") if p and ".venv" not in p and "CAMPUS ONE" not in p]
    env["PATH"] = ";".join(parts)
    env.pop("PYTHONPATH", None)
    for k in [k for k in env if k.startswith("CAMPUSONE_")]:
        env.pop(k, None)
    return env


def _measure_call(
    client: httpx.Client,
    method: str,
    path: str,
    latencies: list[float],
    lat_lock: threading.Lock,
    **kwargs: Any,
) -> httpx.Response:
    t0 = time.perf_counter()
    resp = client.request(method, path, **kwargs)
    ms = (time.perf_counter() - t0) * 1000.0
    with lat_lock:
        latencies.append(ms)
    return resp


def main() -> int:
    bundle_dir = SERVER_SRC_BUNDLE if SERVER_SRC_BUNDLE.exists() else SERVER_FALLBACK_BUNDLE
    if not bundle_dir.exists():
        raise FileNotFoundError("Built standalone server distribution not found under dist/.")

    lan_ip = _detect_primary_lan_ip()
    port = _free_port()
    discovery_port = _free_port()
    stage = Path(tempfile.mkdtemp(prefix="CampusOne_LAN_TLS_"))
    server_dir = stage / "server"
    data_dir = stage / "data"
    env_file = stage / "server.env"
    pid_file = data_dir / "backend.pid"
    stdout_log = stage / "server_stdout.log"
    clean_env = _clean_env()

    proc: subprocess.Popen[str] | None = None
    try:
        shutil.copytree(bundle_dir, server_dir)
        server_exe = server_dir / "campusone-server.exe"
        if not server_exe.exists():
            raise FileNotFoundError(f"Missing {server_exe}")

        tls_proc = subprocess.run(
            [
                str(server_exe),
                "--init-lan-tls",
                "--data-dir",
                str(data_dir),
                "--tls-dir",
                str(data_dir / "tls"),
                "--san-ip",
                lan_ip,
                "--env",
                "production",
            ],
            cwd=str(server_dir),
            env=clean_env,
            capture_output=True,
            text=True,
            check=True,
        )
        tls_info = json.loads(tls_proc.stdout)
        ca_cert = tls_info["ca_cert_path"]
        ca_ctx = ssl.create_default_context(cafile=ca_cert)

        env_lines = [
            "CAMPUSONE_ENV=production",
            "CAMPUSONE_HOST=0.0.0.0",
            f"CAMPUSONE_PORT={port}",
            f"CAMPUSONE_DATA_DIR={data_dir}",
            "CAMPUSONE_JWT_SECRET=CampusOneLanTlsConcurrencyVerifySecretKey9876543210",
            f"CAMPUSONE_SSL_CERTFILE={tls_info['server_cert_path']}",
            f"CAMPUSONE_SSL_KEYFILE={tls_info['server_key_path']}",
            f"CAMPUSONE_SSL_CA_CERTFILE={ca_cert}",
            "CAMPUSONE_LAN_DISCOVERY_ENABLED=true",
            f"CAMPUSONE_LAN_DISCOVERY_PORT={discovery_port}",
            # Note: All 14 concurrent test clients share one host IP in this single-host LAN-NIC test.
            "CAMPUSONE_AUTH_RATE_LIMIT_PER_MINUTE=180",
        ]
        env_file.write_text("\n".join(env_lines) + "\n", encoding="utf-8")

        subprocess.run(
            [str(server_exe), "--env-file", str(env_file), "--init-db"],
            cwd=str(server_dir),
            env=clean_env,
            capture_output=True,
            text=True,
            check=True,
        )

        def _start_detached() -> subprocess.Popen[str]:
            log_fh = stdout_log.open("a", encoding="utf-8")
            p = subprocess.Popen(
                [str(server_exe), "--env-file", str(env_file), "--pid-file", str(pid_file)],
                cwd=str(server_dir),
                env=clean_env,
                stdout=log_fh,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW,
            )
            log_fh.close()
            deadline = time.monotonic() + 25.0
            while time.monotonic() < deadline:
                if p.poll() is not None:
                    raise RuntimeError(f"Server exited early ({p.returncode})")
                try:
                    r = httpx.get(f"https://{lan_ip}:{port}/api/v1/system/health", verify=ca_ctx, timeout=1.5)
                    if r.status_code == 200:
                        return p
                except httpx.RequestError:
                    time.sleep(0.2)
            raise TimeoutError("Timed out waiting for LAN HTTPS backend health")

        proc = _start_detached()
        base_url = f"https://{lan_ip}:{port}"

        # 1. Verify strict TLS rejection without CA & CLI --check-health with CA
        untrusted_rejected = False
        try:
            httpx.get(f"{base_url}/api/v1/system/health", verify=True, timeout=2.0)
        except httpx.ConnectError:
            untrusted_rejected = True
        if not untrusted_rejected:
            raise AssertionError("Untrusted HTTPS connection was not rejected!")

        subprocess.run(
            [str(server_exe), "--env-file", str(env_file), "--check-health", "--url", base_url],
            cwd=str(server_dir),
            env=clean_env,
            capture_output=True,
            text=True,
            check=True,
        )

        # Verify UDP LAN discovery over actual host LAN IP advertises https://
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as dsock:
            dsock.settimeout(2.0)
            dsock.sendto(b'{"campusone_discover": 1}', (lan_ip, discovery_port))
            raw_ad, _ = dsock.recvfrom(4096)
        ad = json.loads(raw_ad.decode("utf-8"))
        assert ad["tls_enabled"] is True
        assert any(u.startswith(f"https://{lan_ip}:{port}") for u in ad["lan_urls"])

        # 2. Provision institution & 14 concurrent user accounts over LAN HTTPS
        latencies: list[float] = []
        lat_lock = threading.Lock()
        errors_5xx = 0
        sqlite_lock_errors = 0
        isolation_violations = 0
        duplicate_requests = 0

        with httpx.Client(base_url=base_url, verify=ca_ctx, timeout=15.0) as admin_cli:
            r = _measure_call(
                admin_cli,
                "POST",
                "/api/v1/auth/bootstrap",
                latencies,
                lat_lock,
                json={
                    "institutional_id": "SUP-LAN-01",
                    "email": "sup.lan@campusone.local",
                    "full_name": "LAN TLS Super Admin",
                    "password": "LanPassword123!",
                    "institution_name": "CAMPUS ONE LAN Test",
                },
            )
            assert r.status_code == 201, r.text
            sup_tok = r.json()["access_token"]
            hdr = {"Authorization": f"Bearer {sup_tok}"}

            fac = admin_cli.post("/api/v1/academics/faculties", headers=hdr, json={"code": "ENG", "name": "Engineering"}).json()
            dept = admin_cli.post(
                "/api/v1/academics/departments",
                headers=hdr,
                json={"faculty_id": fac["id"], "code": "CS", "name": "Computer Science"},
            ).json()
            prog = admin_cli.post(
                "/api/v1/academics/programs",
                headers=hdr,
                json={"department_id": dept["id"], "code": "BSCS", "name": "B.Sc. CS", "degree_level": "Bachelor"},
            ).json()
            term = admin_cli.post(
                "/api/v1/academics/terms",
                headers=hdr,
                json={"code": "2026-FALL", "name": "Fall 2026", "start_date": "2026-09-01", "end_date": "2026-12-20", "is_current": True},
            ).json()
            course = admin_cli.post(
                "/api/v1/academics/courses",
                headers=hdr,
                json={"department_id": dept["id"], "term_id": term["id"], "code": "CS-301", "title": "Distributed Systems", "credits": 4},
            ).json()

            tpl = admin_cli.post(
                "/api/v1/templates",
                headers=hdr,
                json={
                    "slug": "tpl-lan-cert",
                    "title": "OFFICIAL LAN ATTESTATION",
                    "form_schema": {"fields": [{"name": "purpose", "label": "Purpose", "type": "text", "required": True}]},
                    "pdf_layout_config": {
                        "subtitle": "Registrar",
                        "body_template": "Certifies {student_name} ({student_institutional_id}) submitted {service_title}.",
                        "signature_label": "Registrar",
                    },
                    "is_active": True,
                },
            ).json()
            svc = admin_cli.post(
                "/api/v1/services",
                headers=hdr,
                json={
                    "code": "LAN-CERT",
                    "title": "LAN Enrollment Certificate",
                    "category": "enrollment",
                    "template_id": tpl["id"],
                    "sla_hours": 24,
                    "is_active": True,
                    "requires_teacher_endorsement": False,
                },
            ).json()

            students: list[dict[str, str]] = []
            for idx in range(10):
                u = admin_cli.post(
                    "/api/v1/users",
                    headers=hdr,
                    json={
                        "institutional_id": f"STU-LAN-{idx:02d}",
                        "email": f"stu{idx}@campusone.local",
                        "full_name": f"LAN Student {idx}",
                        "role": "student",
                        "password": "StuPassword123!",
                        "must_change_password": False,
                        "student_profile": {"student_number": f"SLAN{idx:03d}", "program_id": prog["id"], "admission_year": 2026},
                    },
                ).json()
                admin_cli.post("/api/v1/academics/enrollments", headers=hdr, json={"course_id": course["id"], "student_id": u["id"]})
                students.append({"id": u["id"], "ident": f"stu{idx}@campusone.local"})

            teachers: list[dict[str, str]] = []
            for idx in range(2):
                t = admin_cli.post(
                    "/api/v1/users",
                    headers=hdr,
                    json={
                        "institutional_id": f"TCH-LAN-{idx:02d}",
                        "email": f"tch{idx}@campusone.local",
                        "full_name": f"LAN Teacher {idx}",
                        "role": "teacher",
                        "password": "TchPassword123!",
                        "must_change_password": False,
                        "teacher_profile": {"employee_number": f"TLAN{idx:03d}", "department_id": dept["id"]},
                    },
                ).json()
                admin_cli.post("/api/v1/academics/teacher-assignments", headers=hdr, json={"course_id": course["id"], "teacher_id": t["id"]})
                teachers.append({"id": t["id"], "ident": f"tch{idx}@campusone.local"})

            admins: list[dict[str, str]] = []
            for idx in range(2):
                a = admin_cli.post(
                    "/api/v1/users",
                    headers=hdr,
                    json={
                        "institutional_id": f"ADM-LAN-{idx:02d}",
                        "email": f"adm{idx}@campusone.local",
                        "full_name": f"LAN Admin {idx}",
                        "role": "admin",
                        "password": "AdmPassword123!",
                        "must_change_password": False,
                    },
                ).json()
                admins.append({"id": a["id"], "ident": f"adm{idx}@campusone.local"})

        # 3. Run 14 concurrent clients (10 students + 2 teachers + 2 admins) over LAN HTTPS
        created_reqs: list[dict[str, Any]] = []
        reqs_lock = threading.Lock()
        admin_tokens: list[str] = []
        state_lock = threading.Lock()

        def _check_err(resp: httpx.Response) -> None:
            nonlocal errors_5xx, sqlite_lock_errors
            if resp.status_code >= 500:
                with state_lock:
                    errors_5xx += 1
                    if "locked" in resp.text.lower():
                        sqlite_lock_errors += 1

        def _student_worker(idx: int, ident: str) -> dict[str, Any]:
            nonlocal duplicate_requests
            with httpx.Client(base_url=base_url, verify=ca_ctx, timeout=15.0) as cli:
                lr = _measure_call(
                    cli,
                    "POST",
                    "/api/v1/auth/login",
                    latencies,
                    lat_lock,
                    json={"identifier": ident, "password": "StuPassword123!", "device_id": f"lan-stu-{idx}", "platform": "android"},
                )
                _check_err(lr)
                assert lr.status_code == 200, lr.text
                tok = lr.json()["access_token"]
                h = {"Authorization": f"Bearer {tok}"}

                _measure_call(cli, "GET", "/api/v1/academics/my", latencies, lat_lock, headers=h)
                idem = f"lan-idem-{idx}-{uuid.uuid4().hex[:8]}"
                payload = {"service_id": svc["id"], "priority": "normal", "payload": {"purpose": f"Concurrent LAN test {idx}"}}
                r1 = _measure_call(cli, "POST", "/api/v1/requests", latencies, lat_lock, headers={**h, "Idempotency-Key": idem}, json=payload)
                _check_err(r1)
                assert r1.status_code == 201, r1.text
                req_obj = r1.json()

                # Simulate retry after mid-flight network drop using identical Idempotency-Key
                r2 = _measure_call(cli, "POST", "/api/v1/requests", latencies, lat_lock, headers={**h, "Idempotency-Key": idem}, json=payload)
                _check_err(r2)
                if r2.json()["id"] != req_obj["id"]:
                    with state_lock:
                        duplicate_requests += 1

                # Mutated payload under same Idempotency-Key MUST return 409 Conflict
                r_conflict = _measure_call(
                    cli,
                    "POST",
                    "/api/v1/requests",
                    latencies,
                    lat_lock,
                    headers={**h, "Idempotency-Key": idem},
                    json={"service_id": svc["id"], "priority": "urgent", "payload": {"purpose": "Tampered retry"}},
                )
                assert r_conflict.status_code == 409, r_conflict.text

                with reqs_lock:
                    created_reqs.append(req_obj)
                return {"student_token": tok, "request_id": req_obj["id"]}

        def _teacher_worker(idx: int, ident: str) -> None:
            nonlocal isolation_violations
            with httpx.Client(base_url=base_url, verify=ca_ctx, timeout=15.0) as cli:
                lr = _measure_call(
                    cli,
                    "POST",
                    "/api/v1/auth/login",
                    latencies,
                    lat_lock,
                    json={"identifier": ident, "password": "TchPassword123!", "device_id": f"lan-tch-{idx}", "platform": "desktop-windows"},
                )
                _check_err(lr)
                assert lr.status_code == 200, lr.text
                h = {"Authorization": f"Bearer {lr.json()['access_token']}"}
                assert _measure_call(cli, "GET", "/api/v1/teachers/me", latencies, lat_lock, headers=h).status_code == 200
                # Teachers MUST be blocked from admin user management & super-admin settings
                if _measure_call(cli, "GET", "/api/v1/audit-logs", latencies, lat_lock, headers=h).status_code != 403:
                    with state_lock:
                        isolation_violations += 1
                if _measure_call(
                    cli,
                    "PUT",
                    "/api/v1/settings/institution.name",
                    latencies,
                    lat_lock,
                    headers=h,
                    json={"value": "Hijacked"},
                ).status_code != 403:
                    with state_lock:
                        isolation_violations += 1

        def _admin_login_worker(idx: int, ident: str) -> str:
            nonlocal isolation_violations
            with httpx.Client(base_url=base_url, verify=ca_ctx, timeout=15.0) as cli:
                lr = _measure_call(
                    cli,
                    "POST",
                    "/api/v1/auth/login",
                    latencies,
                    lat_lock,
                    json={"identifier": ident, "password": "AdmPassword123!", "device_id": f"lan-adm-{idx}", "platform": "desktop-windows"},
                )
                _check_err(lr)
                assert lr.status_code == 200, lr.text
                tok = lr.json()["access_token"]
                h = {"Authorization": f"Bearer {tok}"}
                # Standard admin MUST be blocked from super-admin system database status
                if _measure_call(cli, "GET", "/api/v1/system/database/status", latencies, lat_lock, headers=h).status_code != 403:
                    with state_lock:
                        isolation_violations += 1
                with state_lock:
                    admin_tokens.append(tok)
                return tok

        student_contexts: list[dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=14) as pool:
            futs = [pool.submit(_student_worker, i, s["ident"]) for i, s in enumerate(students)]
            t_futs = [pool.submit(_teacher_worker, i, t["ident"]) for i, t in enumerate(teachers)]
            a_futs = [pool.submit(_admin_login_worker, i, a["ident"]) for i, a in enumerate(admins)]
            for f in futs:
                student_contexts.append(f.result())
            for f in t_futs + a_futs:
                f.result()

        # Cross-student isolation check & concurrent Desktop Admin approvals + PDF generation
        with httpx.Client(base_url=base_url, verify=ca_ctx, timeout=15.0) as probe_cli:
            s0_hdr = {"Authorization": f"Bearer {student_contexts[0]['student_token']}"}
            other_req_id = student_contexts[1]["request_id"]
            if _measure_call(probe_cli, "GET", f"/api/v1/requests/{other_req_id}", latencies, lat_lock, headers=s0_hdr).status_code != 403:
                isolation_violations += 1

        issued_codes: list[str] = []
        codes_lock = threading.Lock()

        def _approve_and_pdf(idx: int, req_obj: dict[str, Any]) -> None:
            tok = admin_tokens[idx % len(admin_tokens)]
            h = {"Authorization": f"Bearer {tok}"}
            with httpx.Client(base_url=base_url, verify=ca_ctx, timeout=20.0) as cli:
                tr = _measure_call(
                    cli,
                    "POST",
                    f"/api/v1/requests/{req_obj['id']}/transition",
                    latencies,
                    lat_lock,
                    headers=h,
                    json={"to_status": "approved", "rationale": "Concurrent LAN batch approval", "expected_updated_at": req_obj["updated_at"]},
                )
                _check_err(tr)
                assert tr.status_code == 200, tr.text

                gp = _measure_call(cli, "POST", f"/api/v1/requests/{req_obj['id']}/generate-pdf", latencies, lat_lock, headers=h)
                _check_err(gp)
                assert gp.status_code == 201, gp.text
                code = gp.json()["verification_code"]
                with codes_lock:
                    issued_codes.append(code)

        with ThreadPoolExecutor(max_workers=4) as pool:
            for f in [pool.submit(_approve_and_pdf, i, r) for i, r in enumerate(created_reqs)]:
                f.result()

        # Notification & sync consistency check for every student + public QR non-PII check
        with httpx.Client(base_url=base_url, verify=ca_cert, timeout=15.0) as cli:
            for ctx in student_contexts:
                sh = {"Authorization": f"Bearer {ctx['student_token']}"}
                sync = _measure_call(cli, "GET", "/api/v1/sync/status", latencies, lat_lock, headers=sh).json()
                assert int(sync["unread_notifications"]) >= 1
            for code in issued_codes:
                ver = _measure_call(cli, "GET", f"/api/v1/documents/verify/{code}", latencies, lat_lock).json()
                assert ver["valid"] is True
                assert "email" not in json.dumps(ver).lower()

        rss_mb = round(psutil.Process(proc.pid).memory_info().rss / (1024 * 1024), 2)

        # 4. Restart server gracefully and verify state + TLS persistence
        p_obj = psutil.Process(proc.pid)
        p_obj.terminate()
        p_obj.wait(timeout=8.0)
        proc = _start_detached()

        with httpx.Client(base_url=base_url, verify=ca_cert, timeout=15.0) as cli:
            re_login = cli.post(
                "/api/v1/auth/login",
                json={"identifier": "sup.lan@campusone.local", "password": "LanPassword123!", "device_id": "lan-recheck"},
            )
            assert re_login.status_code == 200
            sh = {"Authorization": f"Bearer {re_login.json()['access_token']}"}
            listed_reqs = cli.get("/api/v1/requests?page_size=50", headers=sh).json()["items"]
            assert len(listed_reqs) == 10
            vault_chk = cli.post("/api/v1/documents/verify-vault-integrity", headers=sh).json()
            assert vault_chk["checked_count"] == 10 and vault_chk["valid_count"] == 10 and vault_chk["issue_count"] == 0

        sorted_lat = sorted(latencies)
        p95_idx = min(len(sorted_lat) - 1, round(0.95 * (len(sorted_lat) - 1)))
        summary = {
            "ok": True,
            "execution_scope": "single_host_lan_nic_https",
            "lan_ip": lan_ip,
            "port": port,
            "tls_enabled": True,
            "untrusted_tls_rejected": untrusted_rejected,
            "udp_discovery_https_ok": True,
            "concurrent_clients": 14,
            "concurrent_breakdown": {"students": 10, "teachers": 2, "admins": 2},
            "total_measured_http_calls": len(latencies),
            "requests_created": len(created_reqs),
            "official_pdfs_issued": len(issued_codes),
            "errors_5xx": errors_5xx,
            "sqlite_lock_errors": sqlite_lock_errors,
            "isolation_violations": isolation_violations,
            "duplicate_requests": duplicate_requests,
            "latency_p50_ms": round(statistics.median(sorted_lat), 2),
            "latency_p95_ms": round(sorted_lat[p95_idx], 2),
            "latency_max_ms": round(max(sorted_lat), 2),
            "backend_rss_mb": rss_mb,
            "restart_persistence_ok": True,
        }
        assert errors_5xx == 0 and sqlite_lock_errors == 0 and isolation_violations == 0 and duplicate_requests == 0
        print(json.dumps(summary, indent=2))
        return 0
    finally:
        if proc is not None and proc.poll() is None:
            try:
                psutil.Process(proc.pid).terminate()
                psutil.Process(proc.pid).wait(timeout=5.0)
            except (psutil.Error, OSError):
                proc.kill()
        if pid_file.exists():
            try:
                pid_val = int(pid_file.read_text(encoding="utf-8").strip())
                if psutil.pid_exists(pid_val):
                    psutil.Process(pid_val).terminate()
            except (OSError, ValueError, psutil.Error):
                pass
        time.sleep(0.3)
        shutil.rmtree(stage, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
