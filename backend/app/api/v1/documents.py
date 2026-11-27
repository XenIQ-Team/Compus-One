"""Document attachment upload, official ReportLab PDF generation, PyMuPDF preview, and verification endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.errors import ValidationAppError
from app.schemas.requests import (
    DocumentInspectOut,
    DocumentOut,
    DocumentVerificationResponse,
    StoragePolicyOut,
    VaultIntegrityReportOut,
)
from app.security.dependencies import AuthContext, get_current_auth, get_db, require_roles
from app.services import document_service

router = APIRouter(tags=["documents"])


@router.post(
    "/requests/{request_id}/attachments",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_request_attachment(
    request_id: str,
    request: Request,
    file: UploadFile = File(...),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> DocumentOut:
    max_mb = document_service.get_max_upload_mb(db)
    max_bytes = max_mb * 1024 * 1024
    chunks: list[bytes] = []
    total_size = 0
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > max_bytes:
            raise ValidationAppError(f"Attachment exceeds maximum size of {max_mb} MB.")
        chunks.append(chunk)
    raw = b"".join(chunks)
    return document_service.upload_request_attachment(
        db,
        request_id=request_id,
        filename=file.filename or "attachment",
        raw_bytes=raw,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.post(
    "/requests/{request_id}/generate-pdf",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
def generate_official_pdf(
    request_id: str,
    request: Request,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> DocumentOut:
    return document_service.issue_official_pdf_for_request(
        db,
        request_id=request_id,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(
    request_id: str | None = Query(default=None),
    kind: str | None = Query(default=None),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    return document_service.list_documents(db, auth=auth, request_id=request_id, kind=kind)


@router.get("/documents/storage-policy", response_model=StoragePolicyOut)
def get_storage_policy(
    _auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> StoragePolicyOut:
    return document_service.get_storage_policy(db)


@router.post("/documents/verify-vault-integrity", response_model=VaultIntegrityReportOut)
def verify_vault_integrity(
    request: Request,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> VaultIntegrityReportOut:
    return document_service.verify_vault_integrity(
        db,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.get("/documents/verify/{verification_code}", response_model=DocumentVerificationResponse)
def verify_document(
    verification_code: str,
    request: Request,
    db: Session = Depends(get_db),
) -> DocumentVerificationResponse:
    """Public privacy-preserving document authenticity check over the university LAN."""
    return document_service.verify_document_code(
        db,
        verification_code=verification_code,
        settings=request.app.state.settings,
    )


@router.get("/documents/{document_id}/inspect", response_model=DocumentInspectOut)
def inspect_document(
    document_id: str,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> DocumentInspectOut:
    return document_service.inspect_document(
        db,
        document_id=document_id,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.get("/documents/{document_id}/preview-pages/{page_number}")
def preview_document_page(
    document_id: str,
    page_number: int,
    request: Request,
    dpi: int = Query(default=144, ge=36, le=300),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> Response:
    payload, total_pages, media_type = document_service.render_document_preview_page(
        db,
        document_id=document_id,
        page_number=page_number,
        auth=auth,
        settings=request.app.state.settings,
        dpi=dpi,
    )
    return Response(
        content=payload,
        media_type=media_type,
        headers={
            "X-Document-Page": str(page_number),
            "X-Document-Total-Pages": str(total_pages),
        },
    )


@router.get("/documents/{document_id}/download")
def download_document(
    document_id: str,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> FileResponse:
    doc, path = document_service.resolve_document_download(
        db, document_id=document_id, auth=auth, settings=request.app.state.settings
    )
    return FileResponse(
        path=path,
        media_type=doc.mime_type,
        filename=doc.original_filename,
    )
