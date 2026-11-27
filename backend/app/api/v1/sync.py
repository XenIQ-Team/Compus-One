"""Lightweight sync cursor & multi-client consistency summary endpoint."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models.academics import TeacherAssignment
from app.db.models.comms import Announcement, Message, Notification
from app.db.models.paperwork import AdministrativeRequest
from app.db.session import check_database_health
from app.security.dependencies import AuthContext, get_current_auth, get_db
from app.services.notification_service import visible_announcements_stmt

router = APIRouter(prefix="/sync", tags=["sync"])

PENDING_STATUSES = ("submitted", "in_review", "action_required")


class SyncStatusOut(BaseModel):
    server_time: datetime
    unread_notifications: int
    unread_messages: int = 0
    latest_notification_at: datetime | None = None
    latest_message_at: datetime | None = None
    latest_request_updated_at: datetime | None = None
    latest_announcement_at: datetime | None = None
    pending_requests_count: int
    schema_revision: str | None = None


@router.get("/status", response_model=SyncStatusOut)
def get_system_sync_status(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> SyncStatusOut:
    """Return authoritative server timestamps and unread/pending cursors with Cache-Control: no-store."""
    response.headers["Cache-Control"] = "no-store"

    unread_notifications = int(
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == auth.user.id, Notification.is_read.is_(False))
        )
        or 0
    )
    unread_messages = int(
        db.scalar(
            select(func.count())
            .select_from(Message)
            .where(Message.recipient_id == auth.user.id, Message.read_at.is_(None))
        )
        or 0
    )
    latest_notification_at = db.scalar(
        select(func.max(Notification.created_at)).where(Notification.user_id == auth.user.id)
    )
    latest_message_at = db.scalar(
        select(func.max(Message.created_at)).where(
            or_(Message.sender_id == auth.user.id, Message.recipient_id == auth.user.id)
        )
    )
    visible_ann_subq = visible_announcements_stmt(db, auth).with_only_columns(Announcement.published_at).subquery()
    latest_announcement_at = db.scalar(select(func.max(visible_ann_subq.c.published_at)))

    req_filter = None
    if auth.role_slug == "student":
        req_filter = AdministrativeRequest.student_id == auth.user.id
    elif auth.role_slug == "teacher":
        course_ids = list(
            db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
        )
        req_filter = AdministrativeRequest.assigned_teacher_id == auth.user.id
        if course_ids:
            req_filter = or_(req_filter, AdministrativeRequest.course_id.in_(course_ids))

    latest_req_stmt = select(func.max(AdministrativeRequest.updated_at))
    pending_stmt = (
        select(func.count())
        .select_from(AdministrativeRequest)
        .where(AdministrativeRequest.status.in_(PENDING_STATUSES))
    )
    if req_filter is not None:
        latest_req_stmt = latest_req_stmt.where(req_filter)
        pending_stmt = pending_stmt.where(req_filter)

    latest_request_updated_at = db.scalar(latest_req_stmt)
    pending_requests_count = int(db.scalar(pending_stmt) or 0)
    db_info = check_database_health(request.app.state.db_engine)

    return SyncStatusOut(
        server_time=datetime.now(UTC),
        unread_notifications=unread_notifications,
        unread_messages=unread_messages,
        latest_notification_at=latest_notification_at,
        latest_message_at=latest_message_at,
        latest_request_updated_at=latest_request_updated_at,
        latest_announcement_at=latest_announcement_at,
        pending_requests_count=pending_requests_count,
        schema_revision=str(db_info.get("schema_revision")) if db_info.get("schema_revision") else None,
    )
