"""Scoped threaded institutional messaging service (M12)."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ForbiddenError, NotFoundError, ValidationAppError
from app.db.base import uuid_str
from app.db.models.academics import Enrollment, TeacherAssignment
from app.db.models.comms import Message, Notification
from app.db.models.identity import Role, User
from app.db.models.paperwork import AdministrativeRequest
from app.schemas.messages import (
    MessageContactOut,
    MessageOut,
    MessageReadResponse,
    MessageReplyCreate,
    MessageThreadCreate,
    MessageThreadDetailOut,
    MessageThreadSummaryOut,
)
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext


def _allowed_contact_users(db: Session, auth: AuthContext) -> list[User]:
    """Return active users whom the authenticated caller is RBAC-authorized to message."""
    base_stmt = select(User).join(User.role).options(joinedload(User.role)).where(
        User.id != auth.user.id,
        User.status == "active",
    )
    if auth.role_slug in {"admin", "super_admin"}:
        return list(db.scalars(base_stmt.order_by(User.full_name.asc())).unique().all())

    if auth.role_slug == "student":
        enrolled_courses = list(
            db.scalars(select(Enrollment.course_id).where(Enrollment.student_id == auth.user.id)).all()
        )
        teacher_ids: list[str] = []
        if enrolled_courses:
            teacher_ids = list(
                db.scalars(
                    select(TeacherAssignment.teacher_id).where(TeacherAssignment.course_id.in_(enrolled_courses))
                ).all()
            )
        cond: ColumnElement[bool] = Role.slug.in_(["admin", "super_admin"])
        if teacher_ids:
            cond = or_(cond, User.id.in_(set(teacher_ids)))
        return list(db.scalars(base_stmt.where(cond).order_by(User.full_name.asc())).unique().all())

    if auth.role_slug == "teacher":
        assigned_courses = list(
            db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
        )
        student_ids: list[str] = []
        if assigned_courses:
            student_ids = list(
                db.scalars(
                    select(Enrollment.student_id).where(Enrollment.course_id.in_(assigned_courses))
                ).all()
            )
        cond_teacher: ColumnElement[bool] = Role.slug.in_(["admin", "super_admin"])
        if student_ids:
            cond_teacher = or_(cond_teacher, User.id.in_(set(student_ids)))
        return list(db.scalars(base_stmt.where(cond_teacher).order_by(User.full_name.asc())).unique().all())

    return []


def list_contacts(db: Session, *, auth: AuthContext) -> list[MessageContactOut]:
    """List authorized messaging counterparts for the current user."""
    users = _allowed_contact_users(db, auth)
    return [
        MessageContactOut(
            id=u.id,
            institutional_id=u.institutional_id,
            full_name=u.full_name,
            role=u.role.slug if u.role else "",
            email=u.email,
        )
        for u in users
    ]


def _assert_request_messaging_scope(
    db: Session, *, request_id: str, user_id: str, role_slug: str
) -> AdministrativeRequest:
    req = db.get(AdministrativeRequest, request_id)
    if req is None:
        raise NotFoundError("Linked administrative request not found.")
    if role_slug in {"admin", "super_admin"}:
        return req
    if role_slug == "student":
        if req.student_id != user_id:
            raise ForbiddenError("Students may only link threads to their own requests.")
        return req
    if role_slug == "teacher":
        if req.assigned_teacher_id == user_id:
            return req
        if req.course_id is not None:
            assigned = set(
                db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == user_id)).all()
            )
            if req.course_id in assigned:
                return req
        raise ForbiddenError("Teachers may only link threads to requests within their assigned scope.")
    raise ForbiddenError("Operation is not permitted.")


def _load_users_map(db: Session, user_ids: set[str]) -> dict[str, User]:
    if not user_ids:
        return {}
    users = db.scalars(
        select(User).options(joinedload(User.role)).where(User.id.in_(user_ids))
    ).unique().all()
    return {u.id: u for u in users}


def _to_message_out(m: Message, users_map: dict[str, User]) -> MessageOut:
    sender = users_map.get(m.sender_id)
    recipient = users_map.get(m.recipient_id) if m.recipient_id else None
    return MessageOut(
        id=m.id,
        thread_id=m.thread_id,
        request_id=m.request_id,
        sender_id=m.sender_id,
        sender_name=sender.full_name if sender else "Unknown User",
        sender_role=sender.role.slug if sender and sender.role else "",
        recipient_id=m.recipient_id,
        recipient_name=recipient.full_name if recipient else None,
        recipient_role=recipient.role.slug if recipient and recipient.role else None,
        body=m.body,
        created_at=m.created_at,
        read_at=m.read_at,
    )


def _resolve_counterpart_id(rows: list[Message], self_id: str) -> str | None:
    for m in rows:
        if m.sender_id != self_id:
            return m.sender_id
        if m.recipient_id and m.recipient_id != self_id:
            return m.recipient_id
    return None


def create_thread(
    db: Session, *, payload: MessageThreadCreate, auth: AuthContext
) -> MessageThreadDetailOut:
    """Start a new RBAC-scoped message thread with an authorized recipient."""
    body = payload.body.strip()
    if not body:
        raise ValidationAppError("Message body cannot be empty.")
    if payload.recipient_id == auth.user.id:
        raise ValidationAppError("You cannot start a message thread with yourself.")

    recipient = db.scalars(
        select(User).options(joinedload(User.role)).where(User.id == payload.recipient_id)
    ).first()
    if recipient is None:
        raise NotFoundError("Recipient user not found.")
    if recipient.status != "active":
        raise ValidationAppError("Recipient account is not active.")

    allowed_ids = {u.id for u in _allowed_contact_users(db, auth)}
    if recipient.id not in allowed_ids:
        raise ForbiddenError("You are not authorized to message this recipient.")

    if payload.request_id:
        _assert_request_messaging_scope(
            db, request_id=payload.request_id, user_id=auth.user.id, role_slug=auth.role_slug
        )
        _assert_request_messaging_scope(
            db,
            request_id=payload.request_id,
            user_id=recipient.id,
            role_slug=recipient.role.slug if recipient.role else "",
        )

    thread_id = uuid_str()
    msg = Message(
        thread_id=thread_id,
        request_id=payload.request_id,
        sender_id=auth.user.id,
        recipient_id=recipient.id,
        body=body,
    )
    db.add(msg)
    db.add(
        Notification(
            user_id=recipient.id,
            kind="message_received",
            title=f"New message from {auth.user.full_name}",
            body=body[:240],
            entity_type="message_thread",
            entity_id=thread_id,
        )
    )
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="message.sent",
        resource_type="message_thread",
        resource_id=thread_id,
        ip_address=auth.ip_address,
        metadata={"recipient_id": recipient.id, "request_id": payload.request_id},
    )
    db.commit()
    return get_thread_detail(db, thread_id=thread_id, auth=auth)


def list_threads(
    db: Session, *, auth: AuthContext, limit: int = 50
) -> list[MessageThreadSummaryOut]:
    """Return message threads in which the caller participates, ordered by latest activity."""
    rows = list(
        db.scalars(
            select(Message)
            .where(or_(Message.sender_id == auth.user.id, Message.recipient_id == auth.user.id))
            .order_by(Message.created_at.asc())
        ).all()
    )
    if not rows:
        return []

    grouped: dict[str, list[Message]] = defaultdict(list)
    for row in rows:
        grouped[row.thread_id].append(row)

    user_ids: set[str] = set()
    req_ids: set[str] = set()
    for t_rows in grouped.values():
        for m in t_rows:
            user_ids.add(m.sender_id)
            if m.recipient_id:
                user_ids.add(m.recipient_id)
            if m.request_id:
                req_ids.add(m.request_id)

    users_map = _load_users_map(db, user_ids)
    req_ref_map: dict[str, str] = {}
    if req_ids:
        reqs = db.scalars(select(AdministrativeRequest).where(AdministrativeRequest.id.in_(req_ids))).all()
        req_ref_map = {r.id: r.reference_code for r in reqs}

    summaries: list[MessageThreadSummaryOut] = []
    for thread_id, t_rows in grouped.items():
        latest = t_rows[-1]
        counterpart_id = _resolve_counterpart_id(t_rows, auth.user.id)
        counterpart = users_map.get(counterpart_id) if counterpart_id else None
        req_id = next((m.request_id for m in t_rows if m.request_id), None)
        unread_count = sum(1 for m in t_rows if m.recipient_id == auth.user.id and m.read_at is None)
        summaries.append(
            MessageThreadSummaryOut(
                thread_id=thread_id,
                request_id=req_id,
                request_reference_code=req_ref_map.get(req_id) if req_id else None,
                counterpart_id=counterpart_id,
                counterpart_name=counterpart.full_name if counterpart else "Former User",
                counterpart_role=(counterpart.role.slug if counterpart and counterpart.role else ""),
                last_message_body=latest.body,
                last_message_at=latest.created_at,
                unread_count=unread_count,
                message_count=len(t_rows),
            )
        )

    summaries.sort(key=lambda item: item.last_message_at, reverse=True)
    return summaries[:limit]


def get_thread_detail(db: Session, *, thread_id: str, auth: AuthContext) -> MessageThreadDetailOut:
    """Return full chronological message history for an authorized participant."""
    rows = list(
        db.scalars(
            select(Message).where(Message.thread_id == thread_id).order_by(Message.created_at.asc())
        ).all()
    )
    if not rows:
        raise NotFoundError("Message thread not found.")
    if not any(m.sender_id == auth.user.id or m.recipient_id == auth.user.id for m in rows):
        raise ForbiddenError("You are not a participant in this message thread.")

    user_ids: set[str] = set()
    for m in rows:
        user_ids.add(m.sender_id)
        if m.recipient_id:
            user_ids.add(m.recipient_id)
    users_map = _load_users_map(db, user_ids)

    counterpart_id = _resolve_counterpart_id(rows, auth.user.id)
    counterpart = users_map.get(counterpart_id) if counterpart_id else None
    req_id = next((m.request_id for m in rows if m.request_id), None)
    req_obj = db.get(AdministrativeRequest, req_id) if req_id else None

    return MessageThreadDetailOut(
        thread_id=thread_id,
        request_id=req_id,
        request_reference_code=req_obj.reference_code if req_obj else None,
        counterpart_id=counterpart_id,
        counterpart_name=counterpart.full_name if counterpart else "Former User",
        counterpart_role=(counterpart.role.slug if counterpart and counterpart.role else ""),
        messages=[_to_message_out(m, users_map) for m in rows],
    )


def reply_to_thread(
    db: Session, *, thread_id: str, payload: MessageReplyCreate, auth: AuthContext
) -> MessageOut:
    """Append a reply to an existing participated message thread."""
    body = payload.body.strip()
    if not body:
        raise ValidationAppError("Reply body cannot be empty.")

    rows = list(
        db.scalars(
            select(Message).where(Message.thread_id == thread_id).order_by(Message.created_at.asc())
        ).all()
    )
    if not rows:
        raise NotFoundError("Message thread not found.")
    if not any(m.sender_id == auth.user.id or m.recipient_id == auth.user.id for m in rows):
        raise ForbiddenError("You are not a participant in this message thread.")

    counterpart_id = _resolve_counterpart_id(rows, auth.user.id)
    if not counterpart_id:
        raise ValidationAppError("Message thread has no active recipient.")

    recipient = db.scalars(
        select(User).options(joinedload(User.role)).where(User.id == counterpart_id)
    ).first()
    if recipient is None or recipient.status != "active":
        raise ValidationAppError("Counterpart user is no longer active.")

    req_id = next((m.request_id for m in rows if m.request_id), None)
    msg = Message(
        thread_id=thread_id,
        request_id=req_id,
        sender_id=auth.user.id,
        recipient_id=recipient.id,
        body=body,
    )
    db.add(msg)
    db.add(
        Notification(
            user_id=recipient.id,
            kind="message_received",
            title=f"Reply from {auth.user.full_name}",
            body=body[:240],
            entity_type="message_thread",
            entity_id=thread_id,
        )
    )
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="message.replied",
        resource_type="message_thread",
        resource_id=thread_id,
        ip_address=auth.ip_address,
        metadata={"recipient_id": recipient.id, "request_id": req_id},
    )
    db.commit()
    db.refresh(msg)
    users_map = _load_users_map(db, {auth.user.id, recipient.id})
    return _to_message_out(msg, users_map)


def mark_thread_read(db: Session, *, thread_id: str, auth: AuthContext) -> MessageReadResponse:
    """Mark all incoming messages in the given thread for the current user as read."""
    rows = list(db.scalars(select(Message).where(Message.thread_id == thread_id)).all())
    if not rows:
        raise NotFoundError("Message thread not found.")
    if not any(m.sender_id == auth.user.id or m.recipient_id == auth.user.id for m in rows):
        raise ForbiddenError("You are not a participant in this message thread.")

    now = datetime.now(UTC)
    marked = 0
    for m in rows:
        if m.recipient_id == auth.user.id and m.read_at is None:
            m.read_at = now
            marked += 1
    if marked:
        db.commit()
    return MessageReadResponse(thread_id=thread_id, marked_count=marked)
