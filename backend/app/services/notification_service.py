"""Notifications and institutional/course announcements service (M12)."""

from __future__ import annotations

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError, ValidationAppError
from app.db.models.academics import Course, Enrollment, TeacherAssignment
from app.db.models.comms import Announcement, AnnouncementRead, Notification
from app.db.models.identity import Role, User
from app.schemas.comms import (
    AnnouncementCreate,
    AnnouncementOut,
    NotificationBroadcastRequest,
    NotificationBroadcastResponse,
    NotificationListResponse,
    NotificationOut,
)
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext


def _notif_out(n: Notification) -> NotificationOut:
    return NotificationOut(
        id=n.id,
        user_id=n.user_id,
        kind=n.kind,
        title=n.title,
        body=n.body,
        entity_type=n.entity_type,
        entity_id=n.entity_id,
        is_read=n.is_read,
        created_at=n.created_at,
    )


def list_notifications(
    db: Session, *, auth: AuthContext, unread_only: bool = False, limit: int = 50
) -> NotificationListResponse:
    stmt = select(Notification).where(Notification.user_id == auth.user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    rows = db.scalars(stmt.order_by(Notification.created_at.desc()).limit(limit)).all()
    unread_count = int(
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == auth.user.id, Notification.is_read.is_(False))
        )
        or 0
    )
    return NotificationListResponse(items=[_notif_out(r) for r in rows], unread_count=unread_count)


def mark_notification_read(db: Session, *, notification_id: str, auth: AuthContext) -> NotificationOut:
    notif = db.get(Notification, notification_id)
    if notif is None:
        raise NotFoundError("Notification not found.")
    if notif.user_id != auth.user.id:
        raise ForbiddenError("You can only mark your own notifications as read.")
    notif.is_read = True
    db.commit()
    return _notif_out(notif)


def mark_all_notifications_read(db: Session, *, auth: AuthContext) -> int:
    res = db.execute(
        update(Notification)
        .where(Notification.user_id == auth.user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return int(getattr(res, "rowcount", 0) or 0)


def _assert_teacher_course_scope(db: Session, teacher_id: str, course_id: str) -> None:
    assigned = db.scalars(
        select(TeacherAssignment.id).where(
            TeacherAssignment.teacher_id == teacher_id,
            TeacherAssignment.course_id == course_id,
        )
    ).first()
    if assigned is None:
        raise ForbiddenError("Teachers may only target courses they are assigned to.")


def broadcast_notification(
    db: Session, *, payload: NotificationBroadcastRequest, auth: AuthContext
) -> NotificationBroadcastResponse:
    if auth.role_slug == "teacher" and payload.target_scope != "course":
        raise ForbiddenError("Teachers may only broadcast notifications to an assigned course.")

    recipient_ids: list[str] = []
    if payload.target_scope == "all":
        recipient_ids = list(db.scalars(select(User.id).where(User.status == "active")).all())
    elif payload.target_scope == "role":
        if not payload.target_role:
            raise ValidationAppError("target_role is required when target_scope='role'.")
        role = db.scalars(select(Role).where(Role.slug == payload.target_role)).first()
        if role is None:
            raise NotFoundError("Target role not found.")
        recipient_ids = list(
            db.scalars(select(User.id).where(User.role_id == role.id, User.status == "active")).all()
        )
    elif payload.target_scope == "course":
        if not payload.target_course_id:
            raise ValidationAppError("target_course_id is required when target_scope='course'.")
        if db.get(Course, payload.target_course_id) is None:
            raise NotFoundError("Target course not found.")
        if auth.role_slug == "teacher":
            _assert_teacher_course_scope(db, auth.user.id, payload.target_course_id)
        recipient_ids = list(
            db.scalars(
                select(Enrollment.student_id)
                .join(User, User.id == Enrollment.student_id)
                .where(
                    Enrollment.course_id == payload.target_course_id,
                    Enrollment.status == "enrolled",
                    User.status == "active",
                )
            ).all()
        )
    elif payload.target_scope == "users":
        if not payload.user_ids:
            raise ValidationAppError("user_ids cannot be empty when target_scope='users'.")
        recipient_ids = list(
            db.scalars(select(User.id).where(User.id.in_(payload.user_ids), User.status == "active")).all()
        )

    unique_ids = sorted(set(recipient_ids))
    for uid in unique_ids:
        db.add(
            Notification(
                user_id=uid,
                kind=payload.kind.strip(),
                title=payload.title.strip(),
                body=payload.body.strip(),
                entity_type="broadcast",
                entity_id=payload.target_course_id or payload.target_role or None,
            )
        )

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="notification.broadcast",
        resource_type="notification",
        resource_id=None,
        ip_address=auth.ip_address,
        metadata={"scope": payload.target_scope, "recipients_count": len(unique_ids)},
    )
    db.commit()
    return NotificationBroadcastResponse(
        recipients_count=len(unique_ids),
        message=f"Notification sent to {len(unique_ids)} recipient(s).",
    )


def visible_announcements_stmt(db: Session, auth: AuthContext):
    return _announcement_visible_stmt(db, auth)


def _announcement_visible_stmt(db: Session, auth: AuthContext):
    stmt = select(Announcement)
    if auth.role_slug in {"admin", "super_admin"}:
        return stmt
    if auth.role_slug == "teacher":
        course_ids = list(
            db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
        )
        cond = or_(
            Announcement.scope_type == "campus",
            (Announcement.scope_type == "role") & (Announcement.scope_target_id == "teacher"),
        )
        if course_ids:
            cond = or_(cond, (Announcement.scope_type == "course") & (Announcement.scope_target_id.in_(course_ids)))
        return stmt.where(cond)
    # student
    course_ids = list(
        db.scalars(select(Enrollment.course_id).where(Enrollment.student_id == auth.user.id)).all()
    )
    cond = or_(
        Announcement.scope_type == "campus",
        (Announcement.scope_type == "role") & (Announcement.scope_target_id == "student"),
    )
    if course_ids:
        cond = or_(cond, (Announcement.scope_type == "course") & (Announcement.scope_target_id.in_(course_ids)))
    return stmt.where(cond)


def _to_announcement_out(db: Session, row: Announcement, user_id: str) -> AnnouncementOut:
    author = db.get(User, row.author_id) if row.author_id else None
    read_rec = db.get(AnnouncementRead, (row.id, user_id))
    return AnnouncementOut(
        id=row.id,
        author_id=row.author_id,
        author_name=author.full_name if author else None,
        scope_type=row.scope_type,
        scope_target_id=row.scope_target_id,
        title=row.title,
        body=row.body,
        is_pinned=row.is_pinned,
        is_read=read_rec is not None,
        published_at=row.published_at,
    )


def list_announcements(db: Session, *, auth: AuthContext, limit: int = 50) -> list[AnnouncementOut]:
    stmt = _announcement_visible_stmt(db, auth).order_by(
        Announcement.is_pinned.desc(), Announcement.published_at.desc()
    )
    rows = db.scalars(stmt.limit(limit)).all()
    return [_to_announcement_out(db, r, auth.user.id) for r in rows]


def create_announcement(db: Session, *, payload: AnnouncementCreate, auth: AuthContext) -> AnnouncementOut:
    if auth.role_slug == "teacher" and payload.scope_type != "course":
        raise ForbiddenError("Teachers may only publish course-scoped announcements.")

    if payload.scope_type == "course":
        if not payload.scope_target_id or db.get(Course, payload.scope_target_id) is None:
            raise NotFoundError("Target course not found.")
        if auth.role_slug == "teacher":
            _assert_teacher_course_scope(db, auth.user.id, payload.scope_target_id)
    elif payload.scope_type == "role":
        if not payload.scope_target_id or db.scalars(select(Role).where(Role.slug == payload.scope_target_id)).first() is None:
            raise NotFoundError("Target role not found.")

    ann = Announcement(
        author_id=auth.user.id,
        scope_type=payload.scope_type,
        scope_target_id=payload.scope_target_id,
        title=payload.title.strip(),
        body=payload.body.strip(),
        is_pinned=payload.is_pinned,
    )
    db.add(ann)
    db.flush()

    if payload.notify_audience:
        target_users: list[str] = []
        if payload.scope_type == "campus":
            target_users = list(db.scalars(select(User.id).where(User.status == "active")).all())
        elif payload.scope_type == "role" and payload.scope_target_id:
            target_users = list(
                db.scalars(
                    select(User.id)
                    .join(Role, Role.id == User.role_id)
                    .where(Role.slug == payload.scope_target_id, User.status == "active")
                ).all()
            )
        elif payload.scope_type == "course" and payload.scope_target_id:
            target_users = list(
                db.scalars(
                    select(Enrollment.student_id)
                    .where(Enrollment.course_id == payload.scope_target_id, Enrollment.status == "enrolled")
                ).all()
            )
        for uid in set(target_users) - {auth.user.id}:
            db.add(
                Notification(
                    user_id=uid,
                    kind="announcement",
                    title=f"Announcement: {ann.title}",
                    body=ann.body[:240],
                    entity_type="announcement",
                    entity_id=ann.id,
                )
            )

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="announcement.published",
        resource_type="announcement",
        resource_id=ann.id,
        ip_address=auth.ip_address,
        metadata={"scope_type": ann.scope_type, "scope_target_id": ann.scope_target_id},
    )
    db.commit()
    return _to_announcement_out(db, ann, auth.user.id)


def mark_announcement_read(db: Session, *, announcement_id: str, auth: AuthContext) -> None:
    ann = db.get(Announcement, announcement_id)
    if ann is None:
        raise NotFoundError("Announcement not found.")
    visible = db.scalars(
        _announcement_visible_stmt(db, auth).where(Announcement.id == announcement_id)
    ).first()
    if visible is None:
        raise ForbiddenError("You are not authorized to access this announcement.")
    existing = db.get(AnnouncementRead, (announcement_id, auth.user.id))
    if existing is None:
        db.add(AnnouncementRead(announcement_id=announcement_id, user_id=auth.user.id))
        db.commit()
