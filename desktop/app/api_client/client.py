"""Synchronous httpx client with Bearer JWT auth & single-retry token refresh for QThreadPool."""

from __future__ import annotations

import ssl
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

_TRANSIENT_HTTP_CODES = {502, 503, 504}


@dataclass
class ApiError(Exception):
    """Structured API/network error surfaced cleanly to Desktop views."""

    message: str
    code: str = "NETWORK_ERROR"
    status_code: int | None = None

    def __str__(self) -> str:
        return self.message


class BackendApiClient:
    """HTTP client communicating with the independent CAMPUS ONE FastAPI server."""

    def __init__(
        self,
        base_url: str,
        device_id: str,
        app_version: str = "1.0.0",
        timeout_seconds: float = 10.0,
        ca_cert_path: str | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.device_id = device_id
        self.app_version = app_version
        self.timeout_seconds = timeout_seconds
        self.ca_cert_path = (ca_cert_path or "").strip()
        self.access_token: str | None = None
        self.refresh_token: str | None = None
        self.on_tokens_refreshed: Callable[[dict[str, Any]], None] | None = None
        self.on_session_expired: Callable[[], None] | None = None
        self._refresh_lock = threading.Lock()

    def _ssl_verify(self) -> bool | ssl.SSLContext:
        """Return an SSLContext pinned to the institutional CA when configured, else enforce OS trust."""
        if self.ca_cert_path:
            return ssl.create_default_context(cafile=str(Path(self.ca_cert_path).expanduser()))
        return True

    def set_tokens(self, access_token: str | None, refresh_token: str | None) -> None:
        self.access_token = access_token
        self.refresh_token = refresh_token

    def clear_tokens(self) -> None:
        self.access_token = None
        self.refresh_token = None

    def _headers(self, include_auth: bool = True) -> dict[str, str]:
        headers = {
            "X-Client-Platform": "desktop-windows",
            "X-Client-Version": self.app_version,
            "X-Device-Id": self.device_id,
        }
        if include_auth and self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        return headers

    def _raise_for_error(self, resp: httpx.Response, parsed_body: Any | None = None) -> None:
        data = parsed_body
        if data is None:
            try:
                data = resp.json()
            except ValueError:
                data = None
        if isinstance(data, dict) and isinstance(data.get("error"), dict):
            err = data["error"]
            raise ApiError(
                str(err.get("message", f"HTTP {resp.status_code}")),
                code=str(err.get("code", f"HTTP_{resp.status_code}")),
                status_code=resp.status_code,
            )
        raise ApiError(
            f"Backend error (HTTP {resp.status_code}).",
            code=f"HTTP_{resp.status_code}",
            status_code=resp.status_code,
        )

    def _try_refresh_tokens(self) -> bool:
        if not self.refresh_token:
            return False
        with self._refresh_lock:
            rt = self.refresh_token
            if not rt:
                return False
            url = f"{self.base_url}/api/v1/auth/refresh"
            try:
                with httpx.Client(timeout=self.timeout_seconds, verify=self._ssl_verify()) as client:
                    resp = client.post(url, headers=self._headers(include_auth=False), json={"refresh_token": rt})
            except httpx.RequestError:
                return False
            if resp.status_code != 200:
                self.clear_tokens()
                if self.on_session_expired:
                    self.on_session_expired()
                return False
            try:
                data = resp.json()
            except ValueError:
                return False
            if isinstance(data, dict) and data.get("access_token") and data.get("refresh_token"):
                self.set_tokens(str(data["access_token"]), str(data["refresh_token"]))
                if self.on_tokens_refreshed:
                    self.on_tokens_refreshed(data)
                return True
            return False

    def _request_raw(
        self,
        method: str,
        path: str,
        *,
        json_body: Any | None = None,
        params: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
        auth: bool = True,
        retry_refresh: bool = True,
    ) -> httpx.Response:
        url = f"{self.base_url}{path}"
        cleaned_params = {k: v for k, v in (params or {}).items() if v is not None}
        merged_headers = self._headers(include_auth=auth)
        if extra_headers:
            merged_headers.update(extra_headers)

        safe_to_retry = method.upper() in {"GET", "HEAD"} or "Idempotency-Key" in merged_headers
        delays = (0.25, 0.6) if safe_to_retry else ()
        resp: httpx.Response | None = None
        last_exc: httpx.RequestError | None = None

        for attempt in range(len(delays) + 1):
            try:
                with httpx.Client(timeout=self.timeout_seconds, verify=self._ssl_verify()) as client:
                    resp = client.request(
                        method,
                        url,
                        headers=merged_headers,
                        json=json_body,
                        params=cleaned_params or None,
                    )
                if resp.status_code in _TRANSIENT_HTTP_CODES and attempt < len(delays):
                    time.sleep(delays[attempt])
                    continue
                break
            except httpx.RequestError as exc:
                last_exc = exc
                if attempt < len(delays):
                    time.sleep(delays[attempt])
                    continue
                raise ApiError(
                    f"Cannot reach backend at {self.base_url}: {exc}",
                    code="CONNECTION_FAILED",
                ) from exc

        if resp is None:
            raise ApiError(
                f"Cannot reach backend at {self.base_url}: {last_exc}",
                code="CONNECTION_FAILED",
            )

        if resp.status_code == 401 and auth and retry_refresh and self.refresh_token:
            if self._try_refresh_tokens():
                return self._request_raw(
                    method,
                    path,
                    json_body=json_body,
                    params=params,
                    extra_headers=extra_headers,
                    auth=auth,
                    retry_refresh=False,
                )
        return resp

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        json_body: Any | None = None,
        params: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
        auth: bool = True,
    ) -> Any:
        resp = self._request_raw(
            method,
            path,
            json_body=json_body,
            params=params,
            extra_headers=extra_headers,
            auth=auth,
        )
        try:
            data = resp.json()
        except ValueError as exc:
            raise ApiError(
                f"Backend returned non-JSON response (HTTP {resp.status_code}).",
                code="INVALID_RESPONSE",
                status_code=resp.status_code,
            ) from exc

        if resp.status_code >= 400:
            self._raise_for_error(resp, data)
        return data

    def _request_text(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        auth: bool = True,
    ) -> str:
        resp = self._request_raw(method, path, params=params, auth=auth)
        if resp.status_code >= 400:
            self._raise_for_error(resp)
        return resp.text

    def _request_bytes(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        auth: bool = True,
    ) -> tuple[bytes, dict[str, str]]:
        resp = self._request_raw(method, path, params=params, auth=auth)
        if resp.status_code >= 400:
            self._raise_for_error(resp)
        return resp.content, {str(k): str(v) for k, v in resp.headers.items()}

    def _upload_file(
        self,
        path: str,
        *,
        filename: str,
        content: bytes,
        content_type: str = "application/octet-stream",
        retry_refresh: bool = True,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        headers = self._headers(include_auth=True)
        headers.pop("Content-Type", None)
        try:
            with httpx.Client(timeout=self.timeout_seconds, verify=self._ssl_verify()) as client:
                resp = client.post(
                    url,
                    headers=headers,
                    files={"file": (filename, content, content_type)},
                )
        except httpx.RequestError as exc:
            raise ApiError(
                f"Cannot reach backend at {self.base_url}: {exc}",
                code="CONNECTION_FAILED",
            ) from exc

        if resp.status_code == 401 and retry_refresh and self.refresh_token:
            if self._try_refresh_tokens():
                return self._upload_file(
                    path,
                    filename=filename,
                    content=content,
                    content_type=content_type,
                    retry_refresh=False,
                )

        try:
            data = resp.json()
        except ValueError as exc:
            raise ApiError(
                f"Backend returned non-JSON response (HTTP {resp.status_code}).",
                code="INVALID_RESPONSE",
                status_code=resp.status_code,
            ) from exc
        if resp.status_code >= 400:
            self._raise_for_error(resp, data)
        return dict(data)

    # --- System ---
    def get_health(self) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/system/health", auth=False))

    def get_info(self) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/system/info", auth=False))

    def get_database_status(self) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/system/database/status"))

    def run_integrity_check(self) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/system/database/integrity-check"))

    def run_wal_checkpoint(self) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/system/database/checkpoint"))

    def list_backups(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/system/backups"))

    def create_backup(self) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/system/backups"))

    def verify_backup(self, backup_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/system/backups/{backup_id}/verify"))

    def restore_backup(self, backup_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/system/backups/{backup_id}/restore"))

    def list_connected_clients(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/system/clients"))

    # --- Authentication & Profile ---
    def bootstrap_super_admin(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = dict(self._request_json("POST", "/api/v1/auth/bootstrap", json_body=payload, auth=False))
        self.set_tokens(data.get("access_token"), data.get("refresh_token"))
        return data

    def login(self, identifier: str, password: str) -> dict[str, Any]:
        payload = {
            "identifier": identifier,
            "password": password,
            "device_id": self.device_id,
            "platform": "desktop-windows",
            "app_version": self.app_version,
        }
        data = dict(self._request_json("POST", "/api/v1/auth/login", json_body=payload, auth=False))
        self.set_tokens(data.get("access_token"), data.get("refresh_token"))
        return data

    def logout(self) -> dict[str, Any]:
        at = self.access_token
        rt = self.refresh_token
        self.clear_tokens()
        return self.logout_with_tokens(at, rt)

    def logout_with_tokens(self, access_token: str | None, refresh_token: str | None) -> dict[str, Any]:
        """Explicitly call /auth/logout using snapshotted tokens without relying on mutable client state."""
        if not access_token:
            return {"message": "Signed out locally."}
        headers = self._headers(include_auth=False)
        headers["Authorization"] = f"Bearer {access_token}"
        with httpx.Client(timeout=self.timeout_seconds, verify=self._ssl_verify()) as client:
            resp = client.post(
                f"{self.base_url}/api/v1/auth/logout",
                headers=headers,
                json={"refresh_token": refresh_token, "device_id": self.device_id},
            )
        if resp.status_code >= 400:
            self._raise_for_error(resp)
        return dict(resp.json())

    def heartbeat(self) -> dict[str, Any]:
        return dict(
            self._request_json(
                "POST",
                "/api/v1/auth/heartbeat",
                json_body={
                    "device_id": self.device_id,
                    "platform": "desktop-windows",
                    "app_version": self.app_version,
                },
            )
        )

    def get_me(self) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/auth/me"))

    def update_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PATCH", "/api/v1/profile", json_body=payload))

    def change_password(self, current_password: str, new_password: str) -> dict[str, Any]:
        return dict(
            self._request_json(
                "POST",
                "/api/v1/auth/change-password",
                json_body={"current_password": current_password, "new_password": new_password},
            )
        )

    # --- Dashboard, Reports & Search ---
    def get_dashboard(self) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/reports/dashboard"))

    def get_requests_report(self) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/reports/requests"))

    def export_report_csv(self, kind: str = "requests") -> str:
        return self._request_text("GET", "/api/v1/reports/export", params={"kind": kind})

    def global_search(self, query: str, limit: int = 10) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/search", params={"q": query, "limit": limit}))

    # --- Users, Roles & Permissions ---
    def list_users(
        self,
        *,
        q: str | None = None,
        role: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        return dict(
            self._request_json(
                "GET",
                "/api/v1/users",
                params={"q": q or None, "role": role or None, "status": status or None, "page": page, "page_size": page_size},
            )
        )

    def create_user(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/users", json_body=payload))

    def update_user(self, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PATCH", f"/api/v1/users/{user_id}", json_body=payload))

    def activate_user(self, user_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/users/{user_id}/activate"))

    def deactivate_user(self, user_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/users/{user_id}/deactivate"))

    def revoke_user_sessions(self, user_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/users/{user_id}/revoke-sessions"))

    def delete_user(self, user_id: str) -> dict[str, Any]:
        return dict(self._request_json("DELETE", f"/api/v1/users/{user_id}"))

    def list_roles(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/roles"))

    def list_permissions(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/permissions"))

    def update_role_permissions(self, role_id: str, permission_codes: list[str]) -> dict[str, Any]:
        return dict(
            self._request_json(
                "PUT",
                f"/api/v1/roles/{role_id}/permissions",
                json_body={"permission_codes": permission_codes},
            )
        )

    # --- Students, Teachers & Admins ---
    def list_students(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/students"))

    def upsert_student_profile(self, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PUT", f"/api/v1/students/{user_id}", json_body=payload))

    def list_teachers(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/teachers"))

    def get_my_teacher_record(self) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/teachers/me"))

    def upsert_teacher_profile(self, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PUT", f"/api/v1/teachers/{user_id}", json_body=payload))

    def list_admins(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/admins"))

    def upsert_admin_profile(self, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PUT", f"/api/v1/admins/{user_id}", json_body=payload))

    # --- Academics ---
    def list_faculties(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/academics/faculties"))

    def create_faculty(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/academics/faculties", json_body=payload))

    def update_faculty(self, faculty_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PATCH", f"/api/v1/academics/faculties/{faculty_id}", json_body=payload))

    def list_departments(self, faculty_id: str | None = None) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/academics/departments", params={"faculty_id": faculty_id}))

    def create_department(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/academics/departments", json_body=payload))

    def update_department(self, department_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PATCH", f"/api/v1/academics/departments/{department_id}", json_body=payload))

    def list_programs(self, department_id: str | None = None) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/academics/programs", params={"department_id": department_id}))

    def create_program(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/academics/programs", json_body=payload))

    def update_program(self, program_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PATCH", f"/api/v1/academics/programs/{program_id}", json_body=payload))

    def list_terms(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/academics/terms"))

    def create_term(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/academics/terms", json_body=payload))

    def update_term(self, term_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PATCH", f"/api/v1/academics/terms/{term_id}", json_body=payload))

    def list_courses(self, term_id: str | None = None) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/academics/courses", params={"term_id": term_id}))

    def create_course(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/academics/courses", json_body=payload))

    def update_course(self, course_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PATCH", f"/api/v1/academics/courses/{course_id}", json_body=payload))

    def list_enrollments(self, course_id: str | None = None, student_id: str | None = None) -> list[dict[str, Any]]:
        return list(
            self._request_json(
                "GET",
                "/api/v1/academics/enrollments",
                params={"course_id": course_id, "student_id": student_id},
            )
        )

    def enroll_student(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/academics/enrollments", json_body=payload))

    def delete_enrollment(self, enrollment_id: str) -> dict[str, Any]:
        return dict(self._request_json("DELETE", f"/api/v1/academics/enrollments/{enrollment_id}"))

    def list_teacher_assignments(self, course_id: str | None = None, teacher_id: str | None = None) -> list[dict[str, Any]]:
        return list(
            self._request_json(
                "GET",
                "/api/v1/academics/teacher-assignments",
                params={"course_id": course_id, "teacher_id": teacher_id},
            )
        )

    def assign_teacher(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/academics/teacher-assignments", json_body=payload))

    def delete_teacher_assignment(self, assignment_id: str) -> dict[str, Any]:
        return dict(self._request_json("DELETE", f"/api/v1/academics/teacher-assignments/{assignment_id}"))

    # --- Paperwork Services, Templates & Requests ---
    def list_templates(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/templates"))

    def create_template(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/templates", json_body=payload))

    def list_services(self, active_only: bool = False) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/services", params={"active_only": active_only}))

    def create_service(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/services", json_body=payload))

    def update_service(self, service_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PATCH", f"/api/v1/services/{service_id}", json_body=payload))

    def list_requests(
        self,
        *,
        status: str | None = None,
        priority: str | None = None,
        service_id: str | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        return dict(
            self._request_json(
                "GET",
                "/api/v1/requests",
                params={
                    "status": status or None,
                    "priority": priority or None,
                    "service_id": service_id or None,
                    "q": q or None,
                    "page": page,
                    "page_size": page_size,
                },
            )
        )

    def create_request(
        self,
        payload: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        extra = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        return dict(self._request_json("POST", "/api/v1/requests", json_body=payload, extra_headers=extra))

    def get_sync_status(self) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/sync/status"))

    def get_request(self, request_id: str) -> dict[str, Any]:
        return dict(self._request_json("GET", f"/api/v1/requests/{request_id}"))

    def transition_request(self, request_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/requests/{request_id}/transition", json_body=payload))

    def cancel_request(self, request_id: str, reason: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/requests/{request_id}/cancel", json_body={"reason": reason}))

    def update_template(self, template_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PATCH", f"/api/v1/templates/{template_id}", json_body=payload))

    # --- Documents & Verification Engine ---
    def generate_official_pdf(self, request_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/requests/{request_id}/generate-pdf"))

    def upload_request_attachment(
        self,
        request_id: str,
        filename: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> dict[str, Any]:
        return self._upload_file(
            f"/api/v1/requests/{request_id}/attachments",
            filename=filename,
            content=content,
            content_type=content_type,
        )

    def list_documents(self, *, request_id: str | None = None, kind: str | None = None) -> list[dict[str, Any]]:
        return list(
            self._request_json(
                "GET",
                "/api/v1/documents",
                params={"request_id": request_id, "kind": kind},
            )
        )

    def download_document_bytes(self, document_id: str) -> bytes:
        content, _headers = self._request_bytes("GET", f"/api/v1/documents/{document_id}/download")
        return content

    def inspect_document(self, document_id: str) -> dict[str, Any]:
        return dict(self._request_json("GET", f"/api/v1/documents/{document_id}/inspect"))

    def preview_document_page(self, document_id: str, page_number: int = 1, dpi: int = 144) -> tuple[bytes, int]:
        content, headers = self._request_bytes(
            "GET",
            f"/api/v1/documents/{document_id}/preview-pages/{page_number}",
            params={"dpi": dpi},
        )
        lowered = {k.lower(): v for k, v in headers.items()}
        try:
            total_pages = int(lowered.get("x-document-total-pages", "1"))
        except ValueError:
            total_pages = 1
        return content, max(1, total_pages)

    def verify_document_code(self, verification_code: str) -> dict[str, Any]:
        code = verification_code.strip()
        return dict(self._request_json("GET", f"/api/v1/documents/verify/{code}", auth=False))

    def get_storage_policy(self) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/documents/storage-policy"))

    def verify_vault_integrity(self) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/documents/verify-vault-integrity"))

    # --- Notifications & Announcements ---
    def list_notifications(self, unread_only: bool = False, limit: int = 50) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/notifications", params={"unread_only": unread_only, "limit": limit}))

    def mark_notification_read(self, notification_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/notifications/{notification_id}/read"))

    def mark_all_notifications_read(self) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/notifications/read-all"))

    def broadcast_notification(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/notifications/broadcast", json_body=payload))

    def list_announcements(self, limit: int = 50) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/announcements", params={"limit": limit}))

    def create_announcement(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/announcements", json_body=payload))

    def mark_announcement_read(self, announcement_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/announcements/{announcement_id}/read"))

    # --- Scoped Threaded Messaging (M12) ---
    def list_message_contacts(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/messages/contacts"))

    def list_message_threads(self, limit: int = 50) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/messages/threads", params={"limit": limit}))

    def create_message_thread(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/messages/threads", json_body=payload))

    def get_message_thread(self, thread_id: str) -> dict[str, Any]:
        return dict(self._request_json("GET", f"/api/v1/messages/threads/{thread_id}"))

    def reply_message_thread(self, thread_id: str, body: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/messages/threads/{thread_id}/reply", json_body={"body": body}))

    def mark_message_thread_read(self, thread_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/messages/threads/{thread_id}/read"))

    # --- Audit Logs & Settings ---
    def list_audit_logs(
        self,
        *,
        action: str | None = None,
        resource_type: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        return dict(
            self._request_json(
                "GET",
                "/api/v1/audit-logs",
                params={"action": action or None, "resource_type": resource_type or None, "page": page, "page_size": page_size},
            )
        )

    def export_audit_logs_csv(self) -> str:
        return self._request_text("GET", "/api/v1/audit-logs/export")

    def list_settings(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/settings"))

    def update_setting(self, key: str, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("PUT", f"/api/v1/settings/{key}", json_body=payload))

    # --- Local CPU AI Engine (M13, Strictly Advisory) ---
    def get_ai_status(self) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/ai/status"))

    def list_ai_model_runs(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/ai/models/runs"))

    def retrain_ai_models(self, models: list[str] | None = None) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/ai/models/retrain", json_body={"models": models}))

    def activate_ai_model_run(self, run_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/ai/models/runs/{run_id}/activate"))

    def triage_request(self, request_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/ai/triage/{request_id}"))

    def check_request_completeness(self, request_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/ai/requests/{request_id}/completeness"))

    def analyze_document(self, document_id: str) -> dict[str, Any]:
        return dict(self._request_json("POST", f"/api/v1/ai/documents/{document_id}/analyze"))

    def ai_intelligent_search(self, query: str, limit: int = 10) -> dict[str, Any]:
        return dict(self._request_json("GET", "/api/v1/ai/search", params={"q": query, "limit": limit}))

    def list_policy_documents(self) -> list[dict[str, Any]]:
        return list(self._request_json("GET", "/api/v1/ai/policies"))

    def create_policy_document(self, payload: dict[str, Any]) -> dict[str, Any]:
        return dict(self._request_json("POST", "/api/v1/ai/policies", json_body=payload))

    def delete_policy_document(self, policy_id: str) -> dict[str, Any]:
        return dict(self._request_json("DELETE", f"/api/v1/ai/policies/{policy_id}"))
