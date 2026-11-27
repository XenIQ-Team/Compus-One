"""Vault attachment handling, ReportLab PDF issuance, PyMuPDF inspection, and verification."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ForbiddenError, NotFoundError, ValidationAppError
from app.db.models.academics import (
    AcademicProgram,
    Course,
    Department,
    Enrollment,
    StudentProfile,
    TeacherAssignment,
)
from app.db.models.comms import Notification
from app.db.models.identity import User
from app.db.models.paperwork import (
    AdministrativeRequest,
    AdministrativeService,
    Document,
    DocumentTemplate,
    RequestStatusHistory,
)
from app.db.models.system import SystemSetting
from app.documents.pdf_generator import generate_official_request_pdf
from app.documents.pdf_processor import (
    PdfValidationError,
    inspect_and_validate_pdf,
    render_pdf_page_png,
)
from app.schemas.requests import (
    DocumentInspectOut,
    DocumentOut,
    DocumentVerificationResponse,
    StoragePolicyOut,
    VaultIntegrityIssue,
    VaultIntegrityReportOut,
)
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext
from app.security.file_permissions import harden_private_path
from app.security.sanitization import sanitize_filename


def _read_setting_value(db: Session, key: str, default: Any) -> Any:
    row = db.get(SystemSetting, key)
    if row is None:
        return default
    try:
        return json.loads(row.value_json)
    except ValueError:
        return default


def _read_setting_int(db: Session, key: str, default: int, *, min_value: int = 1, max_value: int = 100000) -> int:
    raw = _read_setting_value(db, key, default)
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return default
    return max(min_value, min(max_value, val))


def _read_setting_bool(db: Session, key: str, default: bool) -> bool:
    raw = _read_setting_value(db, key, default)
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    return bool(raw)


def _read_setting_str(db: Session, key: str, default: str) -> str:
    raw = _read_setting_value(db, key, default)
    text = str(raw).strip() if raw is not None else ""
    return text or default


def _detect_mime_from_magic(raw: bytes, ext: str) -> str:
    if ext == ".pdf" and raw.startswith(b"%PDF-"):
        return "application/pdf"
    if ext == ".png" and raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if ext in {".jpg", ".jpeg"} and raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    raise ValidationAppError("Unsupported file signature or extension mismatch. Allowed: PDF, PNG, JPEG.")


def get_max_upload_mb(db: Session) -> int:
    """Return configured maximum attachment size in megabytes."""
    return _read_setting_int(db, "documents.max_upload_mb", 10, min_value=1, max_value=100)


def _safe_vault_path(settings: Settings, storage_key: str) -> Path:
    vault_root = settings.resolved_vault_dir.resolve()
    safe_name = Path(storage_key).name
    target = (vault_root / safe_name).resolve()
    if target.parent != vault_root:
        raise ValidationAppError("Invalid storage key.")
    return target


def to_document_out(doc: Document) -> DocumentOut:
    """Serialize a persisted Document ORM row into a public DTO."""
    return DocumentOut(
        id=doc.id,
        request_id=doc.request_id,
        owner_id=doc.owner_id,
        kind=doc.kind,
        original_filename=doc.original_filename,
        mime_type=doc.mime_type,
        size_bytes=doc.size_bytes,
        sha256_hex=doc.sha256_hex,
        verification_code=doc.verification_code,
        created_at=doc.created_at,
    )


def _assert_request_doc_access(db: Session, auth: AuthContext, req: AdministrativeRequest) -> None:
    if auth.role_slug in {"admin", "super_admin"}:
        return
    if auth.role_slug == "student" and req.student_id == auth.user.id:
        return
    if auth.role_slug == "teacher":
        if req.assigned_teacher_id == auth.user.id:
            return
        if req.course_id is not None:
            assigned = db.scalars(
                select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)
            ).all()
            if req.course_id in set(assigned):
                return
    raise ForbiddenError("You are not authorized to access documents for this request.")


def _resolve_authorized_document(db: Session, *, document_id: str, auth: AuthContext) -> Document:
    doc = db.get(Document, document_id)
    if doc is None:
        raise NotFoundError("Document not found.")
    if auth.role_slug in {"admin", "super_admin"} or doc.owner_id == auth.user.id:
        return doc
    if auth.role_slug == "teacher" and doc.kind == "official_pdf":
        raise ForbiddenError("Teachers are not authorized to access issued official PDFs.")
    if doc.request_id is not None:
        req = db.get(AdministrativeRequest, doc.request_id)
        if req is not None:
            _assert_request_doc_access(db, auth, req)
            return doc
    raise ForbiddenError("You are not authorized to access this document.")


def _load_student_academic_context(
    db: Session, *, student_id: str
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    profile_row = db.get(StudentProfile, student_id)
    profile_ctx: dict[str, Any] = {}
    if profile_row is not None:
        prog = db.get(AcademicProgram, profile_row.program_id)
        dept = db.get(Department, prog.department_id) if prog else None
        profile_ctx = {
            "student_number": profile_row.student_number,
            "admission_year": profile_row.admission_year,
            "academic_standing": profile_row.academic_standing,
            "program_name": prog.name if prog else None,
            "degree_level": prog.degree_level if prog else None,
            "department_name": dept.name if dept else None,
        }

    enroll_rows = db.execute(
        select(Course.code, Course.title, Course.credits, Enrollment.status)
        .join(Enrollment, Enrollment.course_id == Course.id)
        .where(Enrollment.student_id == student_id)
        .order_by(Course.code)
    ).all()
    courses = [
        {
            "code": row.code,
            "title": row.title,
            "credits": row.credits,
            "status": row.status,
        }
        for row in enroll_rows
    ]
    return profile_ctx, courses


def upload_request_attachment(
    db: Session,
    *,
    request_id: str,
    filename: str,
    raw_bytes: bytes,
    auth: AuthContext,
    settings: Settings,
) -> DocumentOut:
    """Validate and persist a safe student/staff attachment inside the local vault."""
    req = db.get(AdministrativeRequest, request_id)
    if req is None:
        raise NotFoundError("Administrative request not found.")
    _assert_request_doc_access(db, auth, req)
    if auth.role_slug == "student" and req.status not in {"submitted", "in_review", "action_required"}:
        raise ValidationAppError("Attachments cannot be uploaded once a request has left active review.")

    if not raw_bytes:
        raise ValidationAppError("Uploaded file is empty.")

    max_mb = get_max_upload_mb(db)
    max_bytes = max_mb * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise ValidationAppError(f"Attachment exceeds maximum size of {max_mb} MB.")

    safe_original = sanitize_filename(filename)
    ext = Path(safe_original).suffix.lower()
    if ext not in {".pdf", ".png", ".jpg", ".jpeg"}:
        raise ValidationAppError("Unsupported file extension. Allowed: .pdf, .png, .jpg, .jpeg.")

    mime = _detect_mime_from_magic(raw_bytes, ext)
    pdf_page_count: int | None = None
    if mime == "application/pdf":
        try:
            inspection = inspect_and_validate_pdf(raw_bytes, max_pages=100, reject_javascript=True)
            pdf_page_count = inspection.page_count
        except PdfValidationError as exc:
            raise ValidationAppError(str(exc)) from exc

    digest = hashlib.sha256(raw_bytes).hexdigest()
    storage_key = f"att_{uuid.uuid4().hex}{ext}"
    settings.ensure_directories()
    target = _safe_vault_path(settings, storage_key)
    target.write_bytes(raw_bytes)
    harden_private_path(target, apply_windows_acl=(settings.env == "production"))

    doc = Document(
        request_id=req.id,
        owner_id=req.student_id,
        kind="attachment",
        original_filename=safe_original[:255],
        mime_type=mime,
        size_bytes=len(raw_bytes),
        sha256_hex=digest,
        storage_key=storage_key,
        verification_code=None,
        issued_by_id=auth.user.id,
    )
    db.add(doc)
    db.flush()
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="document.uploaded",
        resource_type="document",
        resource_id=doc.id,
        ip_address=auth.ip_address,
        metadata={
            "request_id": req.id,
            "mime_type": mime,
            "size_bytes": len(raw_bytes),
            "page_count": pdf_page_count,
        },
    )
    db.commit()
    db.refresh(doc)
    return to_document_out(doc)


def issue_official_pdf_for_request(
    db: Session,
    *,
    request_id: str,
    auth: AuthContext,
    settings: Settings,
    commit: bool = True,
) -> DocumentOut:
    """Generate an official ReportLab PDF document for an approved/issued request and verify via PyMuPDF."""
    req = db.get(AdministrativeRequest, request_id)
    if req is None:
        raise NotFoundError("Administrative request not found.")
    if req.status not in {"approved", "issued", "completed"}:
        raise ValidationAppError("Official PDF can only be generated once a request is approved or issued.")

    svc = db.get(AdministrativeService, req.service_id)
    tpl = db.get(DocumentTemplate, svc.template_id) if svc else None
    owner = db.get(User, req.student_id)
    institution_name = _read_setting_str(db, "institution.name", "CAMPUS ONE University")

    try:
        payload_dict = json.loads(req.payload_json or "{}")
    except ValueError:
        payload_dict = {}
    if not isinstance(payload_dict, dict):
        payload_dict = {}

    try:
        layout_config = json.loads(tpl.pdf_layout_config_json or "{}") if tpl else {}
    except ValueError:
        layout_config = {}
    if not isinstance(layout_config, dict):
        layout_config = {}

    student_profile_ctx, enrolled_courses = _load_student_academic_context(db, student_id=req.student_id)
    verification_code = f"VER-{uuid.uuid4().hex[:12].upper()}"
    storage_key = f"official_{req.reference_code.lower()}_{uuid.uuid4().hex[:8]}.pdf"
    settings.ensure_directories()
    target = _safe_vault_path(settings, storage_key)
    issued_at = datetime.now(UTC)

    generate_official_request_pdf(
        target,
        reference_code=req.reference_code,
        verification_code=verification_code,
        service_title=svc.title if svc else "Official Institutional Document",
        owner_name=owner.full_name if owner else req.student_id,
        owner_institutional_id=owner.institutional_id if owner else req.student_id,
        reason=payload_dict.get("reason") or payload_dict.get("notes"),
        issued_by_name=auth.user.full_name,
        issued_at=issued_at,
        institution_name=institution_name,
        layout_config=layout_config,
        student_profile=student_profile_ctx,
        enrolled_courses=enrolled_courses,
        request_payload=payload_dict,
    )

    raw = target.read_bytes()
    try:
        inspection = inspect_and_validate_pdf(raw, max_pages=100, reject_javascript=True)
    except PdfValidationError as exc:
        target.unlink(missing_ok=True)
        raise ValidationAppError(f"Generated PDF failed integrity check: {exc}") from exc

    harden_private_path(target, apply_windows_acl=(settings.env == "production"))
    digest = hashlib.sha256(raw).hexdigest()

    doc = Document(
        request_id=req.id,
        owner_id=req.student_id,
        kind="official_pdf",
        original_filename=f"{req.reference_code}.pdf",
        mime_type="application/pdf",
        size_bytes=len(raw),
        sha256_hex=digest,
        storage_key=storage_key,
        verification_code=verification_code,
        issued_by_id=auth.user.id,
    )
    db.add(doc)
    db.flush()

    if req.status == "approved":
        req.status = "issued"
        db.add(
            RequestStatusHistory(
                request_id=req.id,
                from_status="approved",
                to_status="issued",
                actor_id=auth.user.id,
                rationale=f"Official PDF issued ({verification_code})",
            )
        )

    db.add(
        Notification(
            user_id=req.student_id,
            kind="document_issued",
            title=f"Official document ready ({req.reference_code})",
            body=(
                f"Your document for {svc.title if svc else 'your request'} "
                f"has been generated (Verification: {verification_code})."
            ),
            entity_type="document",
            entity_id=doc.id,
        )
    )
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="document.issued",
        resource_type="document",
        resource_id=doc.id,
        ip_address=auth.ip_address,
        metadata={
            "request_id": req.id,
            "verification_code": verification_code,
            "page_count": inspection.page_count,
        },
    )
    if commit:
        db.commit()
        db.refresh(doc)
    return to_document_out(doc)


def list_documents(
    db: Session,
    *,
    auth: AuthContext,
    request_id: str | None = None,
    kind: str | None = None,
) -> list[DocumentOut]:
    """List documents authorized for the current user."""
    stmt = select(Document).order_by(Document.created_at.desc())
    if request_id:
        stmt = stmt.where(Document.request_id == request_id)
    if kind:
        stmt = stmt.where(Document.kind == kind)
    rows = db.scalars(stmt).all()

    if auth.role_slug in {"admin", "super_admin"}:
        return [to_document_out(row) for row in rows]
    if auth.role_slug == "student":
        return [to_document_out(row) for row in rows if row.owner_id == auth.user.id]

    assigned_courses = set(
        db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
    )
    req_ids = {row.request_id for row in rows if row.request_id is not None}
    req_map: dict[str, AdministrativeRequest] = {}
    if req_ids:
        reqs = db.scalars(select(AdministrativeRequest).where(AdministrativeRequest.id.in_(req_ids))).all()
        req_map = {r.id: r for r in reqs}

    visible: list[DocumentOut] = []
    for row in rows:
        if row.owner_id == auth.user.id:
            visible.append(to_document_out(row))
            continue
        if row.kind == "official_pdf":
            continue
        if row.request_id and row.request_id in req_map:
            r = req_map[row.request_id]
            if r.assigned_teacher_id == auth.user.id or (r.course_id is not None and r.course_id in assigned_courses):
                visible.append(to_document_out(row))
    return visible


def resolve_document_download(
    db: Session,
    *,
    document_id: str,
    auth: AuthContext,
    settings: Settings,
) -> tuple[Document, Path]:
    """Authorize, audit, and resolve the disk vault path for a document download."""
    doc = _resolve_authorized_document(db, document_id=document_id, auth=auth)
    file_path = _safe_vault_path(settings, doc.storage_key)
    if not file_path.exists():
        raise NotFoundError("Document binary is missing from storage vault.")
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="document.downloaded",
        resource_type="document",
        resource_id=doc.id,
        ip_address=auth.ip_address,
        metadata={"kind": doc.kind, "request_id": doc.request_id},
    )
    db.commit()
    return doc, file_path


def inspect_document(
    db: Session,
    *,
    document_id: str,
    auth: AuthContext,
    settings: Settings,
) -> DocumentInspectOut:
    """Inspect document SHA-256 vault integrity, retention window, and PyMuPDF metadata."""
    doc = _resolve_authorized_document(db, document_id=document_id, auth=auth)
    retention_days = _read_setting_int(db, "documents.retention_days", 1825, min_value=30, max_value=36500)
    retention_until = doc.created_at + timedelta(days=retention_days)
    file_path = _safe_vault_path(settings, doc.storage_key)
    file_exists = file_path.exists()

    integrity_verified = False
    pdf_valid = False
    page_count: int | None = None
    is_encrypted = False
    has_javascript = False
    pdf_metadata: dict[str, str] = {}
    validation_error: str | None = None

    if file_exists:
        raw_bytes = file_path.read_bytes()
        integrity_verified = hashlib.sha256(raw_bytes).hexdigest() == doc.sha256_hex
        if doc.mime_type == "application/pdf":
            try:
                inspection = inspect_and_validate_pdf(raw_bytes, max_pages=100, reject_javascript=True)
                pdf_valid = True
                page_count = inspection.page_count
                is_encrypted = inspection.is_encrypted
                has_javascript = inspection.has_javascript
                pdf_metadata = inspection.metadata
            except PdfValidationError as exc:
                pdf_valid = False
                validation_error = str(exc)
        else:
            pdf_valid = True
            page_count = 1
    else:
        validation_error = "Document binary missing from storage vault."

    return DocumentInspectOut(
        id=doc.id,
        request_id=doc.request_id,
        kind=doc.kind,
        original_filename=doc.original_filename,
        mime_type=doc.mime_type,
        size_bytes=doc.size_bytes,
        sha256_hex=doc.sha256_hex,
        verification_code=doc.verification_code,
        created_at=doc.created_at,
        retention_days=retention_days,
        retention_until=retention_until,
        file_exists=file_exists,
        integrity_verified=integrity_verified,
        pdf_valid=pdf_valid,
        page_count=page_count,
        is_encrypted=is_encrypted,
        has_javascript=has_javascript,
        pdf_metadata=pdf_metadata,
        validation_error=validation_error,
    )


def render_document_preview_page(
    db: Session,
    *,
    document_id: str,
    page_number: int,
    auth: AuthContext,
    settings: Settings,
    dpi: int = 144,
) -> tuple[bytes, int, str]:
    """Render an authorized PDF page to PNG bytes via PyMuPDF or stream supported images."""
    doc = _resolve_authorized_document(db, document_id=document_id, auth=auth)
    file_path = _safe_vault_path(settings, doc.storage_key)
    if not file_path.exists():
        raise NotFoundError("Document binary is missing from storage vault.")

    if doc.mime_type == "application/pdf":
        try:
            png_bytes, total_pages = render_pdf_page_png(file_path, page_number=page_number, dpi=dpi)
            return png_bytes, total_pages, "image/png"
        except PdfValidationError as exc:
            raise ValidationAppError(str(exc)) from exc

    if doc.mime_type in {"image/png", "image/jpeg"} and page_number == 1:
        return file_path.read_bytes(), 1, doc.mime_type

    raise ValidationAppError("Preview rendering is only supported for PDFs and single-page images.")


def verify_document_code(
    db: Session,
    *,
    verification_code: str,
    settings: Settings | None = None,
) -> DocumentVerificationResponse:
    """Verify an official document code and disk SHA-256 without exposing private PII."""
    code = verification_code.strip().upper()
    institution_name = _read_setting_str(db, "institution.name", "CAMPUS ONE University")
    doc = db.scalar(select(Document).where(Document.verification_code == code))
    if doc is None:
        return DocumentVerificationResponse(
            valid=False,
            verification_code=code,
            document_status="not_found",
            institution_name=institution_name,
            integrity_verified=False,
        )

    req = db.get(AdministrativeRequest, doc.request_id) if doc.request_id else None
    svc = db.get(AdministrativeService, req.service_id) if req else None

    integrity_verified = True
    if settings is not None:
        file_path = _safe_vault_path(settings, doc.storage_key)
        if not file_path.exists():
            integrity_verified = False
        else:
            actual_sha = hashlib.sha256(file_path.read_bytes()).hexdigest()
            integrity_verified = actual_sha == doc.sha256_hex

    if req is not None and req.status in {"cancelled", "rejected"}:
        doc_status = "revoked"
        is_valid = False
    elif not integrity_verified:
        doc_status = "tampered"
        is_valid = False
    else:
        doc_status = "authentic"
        is_valid = True

    return DocumentVerificationResponse(
        valid=is_valid,
        verification_code=code,
        document_status=doc_status,
        institution_name=institution_name,
        service_title=svc.title if svc else None,
        reference_code=req.reference_code if req else None,
        sha256_prefix=doc.sha256_hex[:12],
        issued_at=doc.created_at,
        integrity_verified=integrity_verified,
    )


def get_storage_policy(db: Session) -> StoragePolicyOut:
    """Return active storage governance limits and current vault footprint."""
    docs = db.scalars(select(Document)).all()
    return StoragePolicyOut(
        max_upload_mb=_read_setting_int(db, "documents.max_upload_mb", 10, min_value=1, max_value=100),
        retention_days=_read_setting_int(db, "documents.retention_days", 1825, min_value=30, max_value=36500),
        student_cancellation_allowed=_read_setting_bool(db, "requests.student_cancellation_allowed", True),
        institution_name=_read_setting_str(db, "institution.name", "CAMPUS ONE University"),
        vault_document_count=len(docs),
        vault_total_bytes=sum(int(d.size_bytes) for d in docs),
    )


def verify_vault_integrity(
    db: Session,
    *,
    auth: AuthContext,
    settings: Settings,
) -> VaultIntegrityReportOut:
    """Audit every persisted vault document for file presence, SHA-256 match, and PDF safety."""
    docs = db.scalars(select(Document).order_by(Document.created_at.desc())).all()
    issues: list[VaultIntegrityIssue] = []
    valid_count = 0

    for doc in docs:
        try:
            file_path = _safe_vault_path(settings, doc.storage_key)
        except ValidationAppError as exc:
            issues.append(
                VaultIntegrityIssue(
                    document_id=doc.id,
                    original_filename=doc.original_filename,
                    kind=doc.kind,
                    issue=str(exc),
                )
            )
            continue

        if not file_path.exists():
            issues.append(
                VaultIntegrityIssue(
                    document_id=doc.id,
                    original_filename=doc.original_filename,
                    kind=doc.kind,
                    issue="Missing file on disk in storage vault.",
                )
            )
            continue

        raw_bytes = file_path.read_bytes()
        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
        if actual_sha != doc.sha256_hex:
            issues.append(
                VaultIntegrityIssue(
                    document_id=doc.id,
                    original_filename=doc.original_filename,
                    kind=doc.kind,
                    issue=f"SHA-256 mismatch (expected {doc.sha256_hex[:12]}, actual {actual_sha[:12]}).",
                )
            )
            continue

        if doc.mime_type == "application/pdf":
            try:
                inspect_and_validate_pdf(raw_bytes, max_pages=100, reject_javascript=True)
            except PdfValidationError as exc:
                issues.append(
                    VaultIntegrityIssue(
                        document_id=doc.id,
                        original_filename=doc.original_filename,
                        kind=doc.kind,
                        issue=f"PDF validation failure: {exc}",
                    )
                )
                continue

        valid_count += 1

    checked_at = datetime.now(UTC)
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="document.vault_integrity_checked",
        resource_type="system",
        resource_id="vault",
        ip_address=auth.ip_address,
        metadata={
            "checked_count": len(docs),
            "valid_count": valid_count,
            "issue_count": len(issues),
        },
    )
    db.commit()

    return VaultIntegrityReportOut(
        checked_count=len(docs),
        valid_count=valid_count,
        issue_count=len(issues),
        issues=issues,
        checked_at=checked_at,
    )
