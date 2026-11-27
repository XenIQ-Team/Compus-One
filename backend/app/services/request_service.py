"""Document templates, administrative services, and paperwork workflow services (M07/M08/M11)."""

from __future__ import annotations

import json
import math
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.db.models.academics import Course, Enrollment, TeacherAssignment
from app.db.models.comms import Notification
from app.db.models.identity import Role, User
from app.db.models.paperwork import (
    AdministrativeRequest,
    AdministrativeService,
    Document,
    DocumentTemplate,
    RequestStatusHistory,
)
from app.db.models.system import IdempotencyRecord, SystemSetting
from app.schemas.common import PaginatedResponse
from app.schemas.requests import (
    AdministrativeServiceCreate,
    AdministrativeServiceOut,
    AdministrativeServiceUpdate,
    DocumentTemplateCreate,
    DocumentTemplateOut,
    DocumentTemplateUpdate,
    RequestCancelInput,
    RequestCreate,
    RequestDetailOut,
    RequestHistoryOut,
    RequestOut,
    RequestResubmitInput,
    RequestTransitionInput,
)
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext
from app.security.sanitization import canonical_payload_hash, escape_like
from app.services import document_service

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "submitted": {"in_review", "action_required", "approved", "rejected", "cancelled"},
    "in_review": {"action_required", "approved", "rejected", "cancelled"},
    "action_required": {"in_review", "approved", "rejected", "cancelled"},
    "approved": {"issued", "rejected", "cancelled"},
    "rejected": set(),
    "issued": {"completed"},
    "completed": set(),
    "cancelled": set(),
}


def _template_to_out(row: DocumentTemplate) -> DocumentTemplateOut:
    return DocumentTemplateOut(
        id=row.id,
        slug=row.slug,
        title=row.title,
        form_schema=json.loads(row.form_schema_json),
        pdf_layout_config=json.loads(row.pdf_layout_config_json),
        version=row.version,
        is_active=row.is_active,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_templates(db: Session) -> list[DocumentTemplateOut]:
    rows = db.scalars(select(DocumentTemplate).order_by(DocumentTemplate.slug)).all()
    return [_template_to_out(r) for r in rows]


def create_template(db: Session, *, payload: DocumentTemplateCreate, auth: AuthContext) -> DocumentTemplateOut:
    tpl = DocumentTemplate(
        slug=payload.slug.strip().lower(),
        title=payload.title.strip(),
        form_schema_json=json.dumps(payload.form_schema),
        pdf_layout_config_json=json.dumps(payload.pdf_layout_config),
        version=payload.version,
        is_active=payload.is_active,
    )
    db.add(tpl)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Document template slug already exists.") from exc
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="template.created",
        resource_type="document_template",
        resource_id=tpl.id,
        ip_address=auth.ip_address,
        metadata={"slug": tpl.slug},
    )
    db.commit()
    return _template_to_out(tpl)


def _service_to_out(svc: AdministrativeService, template_title: str, form_schema_json: str = "{}") -> AdministrativeServiceOut:
    return AdministrativeServiceOut(
        id=svc.id,
        code=svc.code,
        title=svc.title,
        category=svc.category,
        description=svc.description,
        template_id=svc.template_id,
        template_title=template_title,
        form_schema=json.loads(form_schema_json or "{}"),
        requires_teacher_endorsement=svc.requires_teacher_endorsement,
        sla_hours=svc.sla_hours,
        is_active=svc.is_active,
        created_at=svc.created_at,
        updated_at=svc.updated_at,
    )


def list_services(db: Session, *, active_only: bool = False) -> list[AdministrativeServiceOut]:
    stmt = (
        select(AdministrativeService, DocumentTemplate.title, DocumentTemplate.form_schema_json)
        .join(DocumentTemplate, DocumentTemplate.id == AdministrativeService.template_id)
        .order_by(AdministrativeService.code)
    )
    if active_only:
        stmt = stmt.where(AdministrativeService.is_active.is_(True))
    rows = db.execute(stmt).all()
    return [_service_to_out(svc, tpl_title, schema_json) for svc, tpl_title, schema_json in rows]


def create_service(db: Session, *, payload: AdministrativeServiceCreate, auth: AuthContext) -> AdministrativeServiceOut:
    tpl = db.get(DocumentTemplate, payload.template_id)
    if tpl is None:
        raise NotFoundError("Document template not found.")
    svc = AdministrativeService(
        code=payload.code.strip().upper(),
        title=payload.title.strip(),
        category=payload.category.strip(),
        description=payload.description.strip(),
        template_id=payload.template_id,
        requires_teacher_endorsement=payload.requires_teacher_endorsement,
        sla_hours=payload.sla_hours,
        is_active=payload.is_active,
    )
    db.add(svc)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Administrative service code already exists.") from exc
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="service.created",
        resource_type="administrative_service",
        resource_id=svc.id,
        ip_address=auth.ip_address,
        metadata={"code": svc.code},
    )
    db.commit()
    return _service_to_out(svc, tpl.title, tpl.form_schema_json)


def update_template(
    db: Session,
    *,
    template_id: str,
    payload: DocumentTemplateUpdate,
    auth: AuthContext,
) -> DocumentTemplateOut:
    """Update an institutional document template and bump its version when content changes."""
    tpl = db.get(DocumentTemplate, template_id)
    if tpl is None:
        raise NotFoundError("Document template not found.")

    bump_version = False
    if payload.title is not None:
        tpl.title = payload.title.strip()
        bump_version = True
    if payload.form_schema is not None:
        tpl.form_schema_json = json.dumps(payload.form_schema)
        bump_version = True
    if payload.pdf_layout_config is not None:
        tpl.pdf_layout_config_json = json.dumps(payload.pdf_layout_config)
        bump_version = True
    if payload.is_active is not None:
        tpl.is_active = payload.is_active
    if bump_version:
        tpl.version += 1

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="template.updated",
        resource_type="document_template",
        resource_id=tpl.id,
        ip_address=auth.ip_address,
        metadata={"version": tpl.version, "is_active": tpl.is_active},
    )
    db.commit()
    db.refresh(tpl)
    return _template_to_out(tpl)


def update_service(
    db: Session, *, service_id: str, payload: AdministrativeServiceUpdate, auth: AuthContext
) -> AdministrativeServiceOut:
    svc = db.get(AdministrativeService, service_id)
    if svc is None:
        raise NotFoundError("Administrative service not found.")
    if payload.template_id is not None:
        if db.get(DocumentTemplate, payload.template_id) is None:
            raise NotFoundError("Document template not found.")
        svc.template_id = payload.template_id
    if payload.title is not None:
        svc.title = payload.title.strip()
    if payload.category is not None:
        svc.category = payload.category.strip()
    if payload.description is not None:
        svc.description = payload.description.strip()
    if payload.requires_teacher_endorsement is not None:
        svc.requires_teacher_endorsement = payload.requires_teacher_endorsement
    if payload.sla_hours is not None:
        svc.sla_hours = payload.sla_hours
    if payload.is_active is not None:
        svc.is_active = payload.is_active
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="service.updated",
        resource_type="administrative_service",
        resource_id=svc.id,
        ip_address=auth.ip_address,
    )
    db.commit()
    tpl = db.get(DocumentTemplate, svc.template_id)
    return _service_to_out(svc, tpl.title if tpl else "", tpl.form_schema_json if tpl else "{}")


def _hydrate_request(db: Session, req: AdministrativeRequest) -> RequestOut:
    svc = db.get(AdministrativeService, req.service_id)
    student = db.get(User, req.student_id)
    course = db.get(Course, req.course_id) if req.course_id else None
    teacher = db.get(User, req.assigned_teacher_id) if req.assigned_teacher_id else None
    admin = db.get(User, req.assigned_admin_id) if req.assigned_admin_id else None
    return RequestOut(
        id=req.id,
        reference_code=req.reference_code,
        service_id=req.service_id,
        service_code=svc.code if svc else "",
        service_title=svc.title if svc else "",
        student_id=req.student_id,
        student_name=student.full_name if student else "",
        student_institutional_id=student.institutional_id if student else "",
        course_id=req.course_id,
        course_code=course.code if course else None,
        assigned_teacher_id=req.assigned_teacher_id,
        assigned_teacher_name=teacher.full_name if teacher else None,
        assigned_admin_id=req.assigned_admin_id,
        assigned_admin_name=admin.full_name if admin else None,
        status=req.status,
        priority=req.priority,
        payload=json.loads(req.payload_json),
        submitted_at=req.submitted_at,
        updated_at=req.updated_at,
    )


def _teacher_course_ids(db: Session, teacher_id: str) -> set[str]:
    return set(db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == teacher_id)).all())


def _assert_request_read_access(db: Session, auth: AuthContext, req: AdministrativeRequest) -> None:
    if auth.role_slug in {"admin", "super_admin"}:
        return
    if auth.role_slug == "student":
        if req.student_id != auth.user.id:
            raise ForbiddenError("Students may only access their own requests.")
        return
    if auth.role_slug == "teacher":
        if req.assigned_teacher_id == auth.user.id:
            return
        if req.course_id and req.course_id in _teacher_course_ids(db, auth.user.id):
            return
        raise ForbiddenError("Teachers may only access requests assigned to them or their courses.")
    raise ForbiddenError("Access to administrative request denied.")


def list_requests(
    db: Session,
    *,
    auth: AuthContext,
    status_filter: str | None = None,
    priority_filter: str | None = None,
    service_id: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> PaginatedResponse[RequestOut]:
    stmt = select(AdministrativeRequest)
    count_stmt = select(func.count()).select_from(AdministrativeRequest)

    if auth.role_slug == "student":
        stmt = stmt.where(AdministrativeRequest.student_id == auth.user.id)
        count_stmt = count_stmt.where(AdministrativeRequest.student_id == auth.user.id)
    elif auth.role_slug == "teacher":
        course_ids = list(_teacher_course_ids(db, auth.user.id))
        cond = AdministrativeRequest.assigned_teacher_id == auth.user.id
        if course_ids:
            cond = or_(cond, AdministrativeRequest.course_id.in_(course_ids))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if status_filter:
        stmt = stmt.where(AdministrativeRequest.status == status_filter)
        count_stmt = count_stmt.where(AdministrativeRequest.status == status_filter)
    if priority_filter:
        stmt = stmt.where(AdministrativeRequest.priority == priority_filter)
        count_stmt = count_stmt.where(AdministrativeRequest.priority == priority_filter)
    if service_id:
        stmt = stmt.where(AdministrativeRequest.service_id == service_id)
        count_stmt = count_stmt.where(AdministrativeRequest.service_id == service_id)

    if q and q.strip():
        like = f"%{escape_like(q.strip())}%"
        matching_students = select(User.id).where(
            or_(User.full_name.ilike(like, escape="\\"), User.institutional_id.ilike(like, escape="\\"))
        )
        matching_services = select(AdministrativeService.id).where(
            or_(AdministrativeService.code.ilike(like, escape="\\"), AdministrativeService.title.ilike(like, escape="\\"))
        )
        search_cond = or_(
            AdministrativeRequest.reference_code.ilike(like, escape="\\"),
            AdministrativeRequest.student_id.in_(matching_students),
            AdministrativeRequest.service_id.in_(matching_services),
        )
        stmt = stmt.where(search_cond)
        count_stmt = count_stmt.where(search_cond)

    total = int(db.scalar(count_stmt) or 0)
    offset = (page - 1) * page_size
    rows = db.scalars(stmt.order_by(AdministrativeRequest.submitted_at.desc()).offset(offset).limit(page_size)).all()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 0
    return PaginatedResponse(
        items=[_hydrate_request(db, r) for r in rows],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _assert_expected_updated_at(req: AdministrativeRequest, expected: datetime | None) -> None:
    if expected is None:
        return
    req_ts = _normalize_utc(req.updated_at)
    exp_ts = _normalize_utc(expected)
    if abs((req_ts - exp_ts).total_seconds()) > 0.001:
        raise ConflictError(
            "Request was modified by another session; refresh before retrying.",
            details={
                "current_status": req.status,
                "current_updated_at": req_ts.isoformat(),
            },
        )


def _active_admin_ids(db: Session) -> list[str]:
    return list(
        db.scalars(
            select(User.id)
            .join(Role, Role.id == User.role_id)
            .where(Role.slug.in_(["admin", "super_admin"]), User.status == "active")
        ).all()
    )


def create_request(
    db: Session,
    *,
    payload: RequestCreate,
    auth: AuthContext,
    idempotency_key: str | None = None,
) -> RequestDetailOut:
    if auth.role_slug == "teacher":
        raise ForbiddenError("Teachers cannot submit student administrative requests.")

    cleaned_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    req_hash = canonical_payload_hash(payload.model_dump())
    if cleaned_key is not None:
        existing_idem = db.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.idempotency_key == cleaned_key,
                IdempotencyRecord.user_id == auth.user.id,
                IdempotencyRecord.method == "POST",
                IdempotencyRecord.path == "/api/v1/requests",
            )
        )
        if existing_idem is not None:
            if existing_idem.request_hash and existing_idem.request_hash != req_hash:
                raise ConflictError("Idempotency-Key was already used with a different request payload.")
            return RequestDetailOut.model_validate_json(existing_idem.response_body_json)

    svc = db.get(AdministrativeService, payload.service_id)
    if svc is None or not svc.is_active:
        raise NotFoundError("Active administrative service not found.")

    if auth.role_slug == "student":
        target_student_id = auth.user.id
    else:
        if not payload.student_id:
            raise ValidationAppError("student_id is required when creating a request on behalf of a student.")
        target_student_id = payload.student_id

    student = db.scalars(select(User).options(joinedload(User.role)).where(User.id == target_student_id)).first()
    if student is None or student.role.slug != "student":
        raise NotFoundError("Target student user not found.")

    if payload.course_id and db.get(Course, payload.course_id) is None:
        raise NotFoundError("Course not found.")
    if payload.assigned_teacher_id:
        teacher = db.scalars(select(User).options(joinedload(User.role)).where(User.id == payload.assigned_teacher_id)).first()
        if teacher is None or teacher.role.slug != "teacher":
            raise NotFoundError("Assigned teacher user not found.")

    if auth.role_slug == "student":
        if payload.course_id:
            enrolled = db.scalars(
                select(Enrollment.id).where(
                    Enrollment.student_id == auth.user.id,
                    Enrollment.course_id == payload.course_id,
                )
            ).first()
            if enrolled is None:
                raise ForbiddenError("You can only link requests to courses you are enrolled in.")
        if payload.assigned_teacher_id:
            if payload.course_id:
                t_assign = db.scalars(
                    select(TeacherAssignment.id).where(
                        TeacherAssignment.teacher_id == payload.assigned_teacher_id,
                        TeacherAssignment.course_id == payload.course_id,
                    )
                ).first()
            else:
                enrolled_courses = select(Enrollment.course_id).where(Enrollment.student_id == auth.user.id)
                t_assign = db.scalars(
                    select(TeacherAssignment.id).where(
                        TeacherAssignment.teacher_id == payload.assigned_teacher_id,
                        TeacherAssignment.course_id.in_(enrolled_courses),
                    )
                ).first()
            if t_assign is None:
                raise ForbiddenError("You can only assign a teacher from your enrolled courses.")

    date_part = datetime.now(UTC).strftime("%Y%m%d")
    ref = f"REQ-{date_part}-{uuid.uuid4().hex[:6].upper()}"

    req = AdministrativeRequest(
        reference_code=ref,
        service_id=svc.id,
        student_id=target_student_id,
        course_id=payload.course_id,
        assigned_teacher_id=payload.assigned_teacher_id,
        assigned_admin_id=auth.user.id if auth.role_slug in {"admin", "super_admin"} else None,
        status="submitted",
        priority=payload.priority,
        payload_json=json.dumps(payload.payload),
    )
    db.add(req)
    db.flush()

    db.add(
        RequestStatusHistory(
            request_id=req.id,
            from_status=None,
            to_status="submitted",
            actor_id=auth.user.id,
            rationale="Request submitted.",
        )
    )
    if payload.assigned_teacher_id:
        db.add(
            Notification(
                user_id=payload.assigned_teacher_id,
                kind="request_assigned",
                title=f"New Request Assigned: {ref}",
                body=f"{student.full_name} submitted {svc.title} requiring endorsement.",
                entity_type="administrative_request",
                entity_id=req.id,
            )
        )
    for admin_id in _active_admin_ids(db):
        if admin_id != auth.user.id:
            db.add(
                Notification(
                    user_id=admin_id,
                    kind="request_submitted",
                    title=f"New Request Submitted: {ref}",
                    body=f"{student.full_name} requested {svc.title}.",
                    entity_type="administrative_request",
                    entity_id=req.id,
                )
            )
    if auth.user.id != target_student_id:
        db.add(
            Notification(
                user_id=target_student_id,
                kind="request_submitted",
                title=f"Request Opened: {ref}",
                body=f"An administrative request for {svc.title} was submitted on your behalf.",
                entity_type="administrative_request",
                entity_id=req.id,
            )
        )
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="request.submitted",
        resource_type="administrative_request",
        resource_id=req.id,
        ip_address=auth.ip_address,
        metadata={"reference_code": ref, "service_code": svc.code, "student_id": target_student_id},
    )
    db.flush()
    detail_out = get_request_detail(db, request_id=req.id, auth=auth)
    if cleaned_key is not None:
        db.add(
            IdempotencyRecord(
                idempotency_key=cleaned_key,
                user_id=auth.user.id,
                method="POST",
                path="/api/v1/requests",
                request_hash=req_hash,
                response_status=201,
                response_body_json=detail_out.model_dump_json(),
            )
        )
    db.commit()
    return detail_out


def get_request_detail(db: Session, *, request_id: str, auth: AuthContext) -> RequestDetailOut:
    req = db.get(AdministrativeRequest, request_id)
    if req is None:
        raise NotFoundError("Administrative request not found.")
    _assert_request_read_access(db, auth, req)

    base = _hydrate_request(db, req)
    hist_rows = db.scalars(
        select(RequestStatusHistory)
        .where(RequestStatusHistory.request_id == req.id)
        .order_by(RequestStatusHistory.created_at.asc())
    ).all()
    history: list[RequestHistoryOut] = []
    for h in hist_rows:
        actor = db.get(User, h.actor_id) if h.actor_id else None
        history.append(
            RequestHistoryOut(
                id=h.id,
                from_status=h.from_status,
                to_status=h.to_status,
                actor_id=h.actor_id,
                actor_name=actor.full_name if actor else None,
                rationale=h.rationale,
                created_at=h.created_at,
            )
        )
    doc_rows = db.scalars(
        select(Document).where(Document.request_id == req.id).order_by(Document.created_at.desc())
    ).all()
    docs = [document_service.to_document_out(d) for d in doc_rows]
    return RequestDetailOut(**base.model_dump(), history=history, documents=docs)


def transition_request(
    db: Session,
    *,
    request_id: str,
    payload: RequestTransitionInput,
    auth: AuthContext,
    settings: Settings | None = None,
) -> RequestDetailOut:
    req = db.get(AdministrativeRequest, request_id)
    if req is None:
        raise NotFoundError("Administrative request not found.")
    _assert_request_read_access(db, auth, req)
    _assert_expected_updated_at(req, payload.expected_updated_at)

    if auth.role_slug == "teacher" and payload.to_status not in {"in_review", "action_required"}:
        raise ForbiddenError("Teachers may only endorse (in_review) or return (action_required) requests.")

    allowed = ALLOWED_TRANSITIONS.get(req.status, set())
    if payload.to_status not in allowed:
        raise ValidationAppError(
            f"Cannot transition request from '{req.status}' to '{payload.to_status}'.",
            details={"current_status": req.status, "allowed": sorted(allowed)},
        )

    rationale = payload.rationale.strip()
    if payload.to_status in {"rejected", "action_required", "cancelled"} and not rationale:
        raise ValidationAppError(f"A rationale is required when transitioning a request to '{payload.to_status}'.")

    prev_status = req.status
    req.status = payload.to_status
    if auth.role_slug in {"admin", "super_admin"}:
        if payload.assigned_teacher_id is not None:
            if payload.assigned_teacher_id:
                target_teacher = db.scalars(
                    select(User).options(joinedload(User.role)).where(User.id == payload.assigned_teacher_id)
                ).first()
                if target_teacher is None or target_teacher.role.slug != "teacher":
                    raise ValidationAppError("Assigned teacher must be an existing teacher user.")
            req.assigned_teacher_id = payload.assigned_teacher_id or None
        if payload.assigned_admin_id is not None:
            if payload.assigned_admin_id:
                target_admin = db.scalars(
                    select(User).options(joinedload(User.role)).where(User.id == payload.assigned_admin_id)
                ).first()
                if target_admin is None or target_admin.role.slug not in {"admin", "super_admin"}:
                    raise ValidationAppError("Assigned admin must be an existing administrator user.")
            req.assigned_admin_id = payload.assigned_admin_id or None
        elif req.assigned_admin_id is None:
            req.assigned_admin_id = auth.user.id

    db.add(
        RequestStatusHistory(
            request_id=req.id,
            from_status=prev_status,
            to_status=payload.to_status,
            actor_id=auth.user.id,
            rationale=rationale or f"Transitioned from {prev_status} to {payload.to_status}.",
        )
    )
    db.add(
        Notification(
            user_id=req.student_id,
            kind="request_status_updated",
            title=f"Request {req.reference_code}: {payload.to_status.replace('_', ' ').title()}",
            body=rationale or f"Your request status changed from {prev_status} to {payload.to_status}.",
            entity_type="administrative_request",
            entity_id=req.id,
        )
    )
    if auth.role_slug == "teacher":
        admin_targets = [req.assigned_admin_id] if req.assigned_admin_id else _active_admin_ids(db)
        for admin_id in admin_targets:
            if admin_id and admin_id != auth.user.id:
                db.add(
                    Notification(
                        user_id=admin_id,
                        kind=f"request_teacher_{payload.to_status}",
                        title=f"Faculty Review ({req.reference_code}): {payload.to_status.replace('_', ' ').title()}",
                        body=rationale or f"Teacher updated status from {prev_status} to {payload.to_status}.",
                        entity_type="administrative_request",
                        entity_id=req.id,
                    )
                )
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="request.status_transitioned",
        resource_type="administrative_request",
        resource_id=req.id,
        ip_address=auth.ip_address,
        metadata={"from_status": prev_status, "to_status": payload.to_status, "reference_code": req.reference_code},
    )
    if payload.to_status == "issued" and settings is not None:
        has_pdf = (
            db.scalars(
                select(Document.id).where(Document.request_id == req.id, Document.kind == "official_pdf")
            ).first()
            is not None
        )
        if not has_pdf:
            document_service.issue_official_pdf_for_request(
                db,
                settings=settings,
                request_id=req.id,
                auth=auth,
                commit=False,
            )
    db.commit()
    return get_request_detail(db, request_id=req.id, auth=auth)


def resubmit_request(
    db: Session,
    *,
    request_id: str,
    payload: RequestResubmitInput,
    auth: AuthContext,
) -> RequestDetailOut:
    req = db.get(AdministrativeRequest, request_id)
    if req is None:
        raise NotFoundError("Administrative request not found.")
    if auth.role_slug != "student" or req.student_id != auth.user.id:
        raise ForbiddenError("Only the owning student may resubmit a request.")
    if req.status != "action_required":
        raise ValidationAppError("Requests can only be resubmitted when status is 'action_required'.")

    existing_payload = json.loads(req.payload_json or "{}")
    if isinstance(existing_payload, dict) and payload.payload:
        existing_payload.update(payload.payload)
    req.payload_json = json.dumps(existing_payload)
    req.status = "in_review"
    rationale = payload.rationale.strip() or "Updated and resubmitted by student."
    db.add(
        RequestStatusHistory(
            request_id=req.id,
            from_status="action_required",
            to_status="in_review",
            actor_id=auth.user.id,
            rationale=rationale,
        )
    )
    for target_uid in {req.assigned_teacher_id, req.assigned_admin_id}:
        if target_uid:
            db.add(
                Notification(
                    user_id=target_uid,
                    kind="request_resubmitted",
                    title=f"Request Resubmitted: {req.reference_code}",
                    body=rationale,
                    entity_type="administrative_request",
                    entity_id=req.id,
                )
            )
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="request.resubmitted",
        resource_type="administrative_request",
        resource_id=req.id,
        ip_address=auth.ip_address,
        metadata={"reference_code": req.reference_code},
    )
    db.commit()
    return get_request_detail(db, request_id=req.id, auth=auth)


def cancel_request(
    db: Session,
    *,
    request_id: str,
    payload: RequestCancelInput,
    auth: AuthContext,
) -> RequestDetailOut:
    """Cancel an active pre-issued paperwork request subject to institutional policy."""
    req = db.get(AdministrativeRequest, request_id)
    if req is None:
        raise NotFoundError("Administrative request not found.")

    _assert_expected_updated_at(req, payload.expected_updated_at)

    if auth.role_slug == "student":
        if req.student_id != auth.user.id:
            raise ForbiddenError("You can only cancel your own administrative requests.")
        policy_row = db.get(SystemSetting, "requests.student_cancellation_allowed")
        allowed = True
        if policy_row is not None:
            try:
                allowed = bool(json.loads(policy_row.value_json))
            except ValueError:
                allowed = True
        if not allowed:
            raise ForbiddenError("Student cancellation of requests is disabled by institutional policy.")
    elif auth.role_slug not in {"admin", "super_admin"}:
        raise ForbiddenError("Only the requester (when permitted) or an administrator may cancel a request.")

    if req.status in {"issued", "completed"}:
        raise ValidationAppError("Cannot cancel a request after official documents have been issued.")
    if req.status in {"cancelled", "rejected"}:
        raise ValidationAppError(f"Request is already '{req.status}'.")

    reason = payload.reason.strip()
    if len(reason) < 2:
        raise ValidationAppError("A cancellation reason is required.")

    prev_status = req.status
    req.status = "cancelled"
    db.add(
        RequestStatusHistory(
            request_id=req.id,
            from_status=prev_status,
            to_status="cancelled",
            actor_id=auth.user.id,
            rationale=reason,
        )
    )

    notify_targets = {req.student_id} if auth.user.id != req.student_id else set()
    if auth.user.id == req.student_id:
        for staff_id in (req.assigned_teacher_id, req.assigned_admin_id):
            if staff_id:
                notify_targets.add(staff_id)
    for uid in notify_targets:
        db.add(
            Notification(
                user_id=uid,
                kind="request_cancelled",
                title=f"Request Cancelled: {req.reference_code}",
                body=reason,
                entity_type="administrative_request",
                entity_id=req.id,
            )
        )

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="request.cancelled",
        resource_type="administrative_request",
        resource_id=req.id,
        ip_address=auth.ip_address,
        metadata={"reference_code": req.reference_code, "from_status": prev_status},
    )
    db.commit()
    return get_request_detail(db, request_id=req.id, auth=auth)
