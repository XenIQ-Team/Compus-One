"""Document templates, administrative services, and paperwork request schemas (M07/M08/M11)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

RequestStatus = Literal[
    "submitted",
    "in_review",
    "action_required",
    "approved",
    "rejected",
    "issued",
    "completed",
    "cancelled",
]
RequestPriority = Literal["low", "normal", "high", "urgent"]


class DocumentTemplateCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=160)
    form_schema: dict = Field(default_factory=dict)
    pdf_layout_config: dict = Field(default_factory=dict)
    version: int = Field(default=1, ge=1)
    is_active: bool = True


class DocumentTemplateOut(BaseModel):
    id: str
    slug: str
    title: str
    form_schema: dict
    pdf_layout_config: dict
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AdministrativeServiceCreate(BaseModel):
    code: str = Field(min_length=2, max_length=48)
    title: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=64)
    description: str = ""
    template_id: str = Field(min_length=1, max_length=36)
    requires_teacher_endorsement: bool = False
    sla_hours: int = Field(default=72, ge=1, le=8760)
    is_active: bool = True


class AdministrativeServiceUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    category: str | None = Field(default=None, min_length=2, max_length=64)
    description: str | None = None
    template_id: str | None = Field(default=None, min_length=1, max_length=36)
    requires_teacher_endorsement: bool | None = None
    sla_hours: int | None = Field(default=None, ge=1, le=8760)
    is_active: bool | None = None


class AdministrativeServiceOut(BaseModel):
    id: str
    code: str
    title: str
    category: str
    description: str
    template_id: str
    template_title: str
    form_schema: dict = Field(default_factory=dict)
    requires_teacher_endorsement: bool
    sla_hours: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class DocumentOut(BaseModel):
    id: str
    request_id: str | None
    owner_id: str
    kind: str
    original_filename: str
    mime_type: str
    size_bytes: int
    sha256_hex: str
    verification_code: str | None
    created_at: datetime


class DocumentVerificationResponse(BaseModel):
    valid: bool
    verification_code: str
    document_status: str = "not_found"
    institution_name: str | None = None
    service_title: str | None = None
    reference_code: str | None = None
    sha256_prefix: str | None = None
    issued_at: datetime | None = None
    integrity_verified: bool = False


class DocumentTemplateUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    form_schema: dict[str, object] | None = None
    pdf_layout_config: dict[str, object] | None = None
    is_active: bool | None = None


class RequestCancelInput(BaseModel):
    reason: str = Field(default="Cancelled by requester", min_length=2, max_length=1000)
    expected_updated_at: datetime | None = None


class DocumentInspectOut(BaseModel):
    id: str
    request_id: str | None = None
    kind: str
    original_filename: str
    mime_type: str
    size_bytes: int
    sha256_hex: str
    verification_code: str | None = None
    created_at: datetime
    retention_days: int
    retention_until: datetime
    file_exists: bool
    integrity_verified: bool
    pdf_valid: bool
    page_count: int | None = None
    is_encrypted: bool = False
    has_javascript: bool = False
    pdf_metadata: dict[str, str] = Field(default_factory=dict)
    validation_error: str | None = None


class StoragePolicyOut(BaseModel):
    max_upload_mb: int
    retention_days: int
    student_cancellation_allowed: bool
    institution_name: str
    vault_document_count: int
    vault_total_bytes: int


class VaultIntegrityIssue(BaseModel):
    document_id: str
    original_filename: str
    kind: str
    issue: str


class VaultIntegrityReportOut(BaseModel):
    checked_count: int
    valid_count: int
    issue_count: int
    issues: list[VaultIntegrityIssue] = Field(default_factory=list)
    checked_at: datetime


class RequestCreate(BaseModel):
    service_id: str = Field(min_length=1, max_length=36)
    student_id: str | None = Field(default=None, min_length=1, max_length=36)
    course_id: str | None = Field(default=None, min_length=1, max_length=36)
    assigned_teacher_id: str | None = Field(default=None, min_length=1, max_length=36)
    priority: RequestPriority = "normal"
    payload: dict = Field(default_factory=dict)


class RequestTransitionInput(BaseModel):
    to_status: RequestStatus
    rationale: str = ""
    assigned_teacher_id: str | None = None
    assigned_admin_id: str | None = None
    expected_updated_at: datetime | None = None


class RequestResubmitInput(BaseModel):
    payload: dict = Field(default_factory=dict)
    rationale: str = ""


class RequestHistoryOut(BaseModel):
    id: str
    from_status: str | None
    to_status: str
    actor_id: str | None
    actor_name: str | None
    rationale: str
    created_at: datetime


class RequestOut(BaseModel):
    id: str
    reference_code: str
    service_id: str
    service_code: str
    service_title: str
    student_id: str
    student_name: str
    student_institutional_id: str
    course_id: str | None
    course_code: str | None
    assigned_teacher_id: str | None
    assigned_teacher_name: str | None
    assigned_admin_id: str | None
    assigned_admin_name: str | None
    status: str
    priority: str
    payload: dict
    submitted_at: datetime
    updated_at: datetime


class RequestDetailOut(RequestOut):
    history: list[RequestHistoryOut]
    documents: list[DocumentOut] = Field(default_factory=list)
