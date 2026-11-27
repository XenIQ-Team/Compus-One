"""Live persisted dashboard metrics, request breakdowns, CSV exports, and RBAC search (M14/M15)."""

from __future__ import annotations

import csv
import io
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.db.models.academics import Course, Enrollment, TeacherAssignment
from app.db.models.comms import Announcement, Notification
from app.db.models.identity import ClientSession, Role, User
from app.db.models.paperwork import AdministrativeRequest, AdministrativeService, RequestStatusHistory
from app.db.models.system import AuditLog
from app.schemas.reports import (
    ActivityItemOut,
    DashboardStatsResponse,
    RequestsReportResponse,
    SearchHitOut,
    SearchResponse,
    ServiceBreakdownItem,
)
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext
from app.security.sanitization import escape_like, sanitize_csv_cell
from app.services.audit_service import SUPER_ADMIN_ONLY_AUDIT_RESOURCES

PENDING_STATUSES = ("submitted", "in_review", "action_required")
PROCESSED_STATUSES = ("approved", "rejected", "issued", "completed", "cancelled")


def get_dashboard_stats(db: Session, *, auth: AuthContext) -> DashboardStatsResponse:
    unread_notifs = int(
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == auth.user.id, Notification.is_read.is_(False))
        )
        or 0
    )

    if auth.role_slug == "student":
        courses_total = int(
            db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.student_id == auth.user.id)) or 0
        )
        req_cond = AdministrativeRequest.student_id == auth.user.id
        req_rows = db.execute(
            select(AdministrativeRequest.status, func.count()).where(req_cond).group_by(AdministrativeRequest.status)
        ).all()
        by_status = {str(st): int(cnt) for st, cnt in req_rows}
        hist_rows = db.scalars(
            select(RequestStatusHistory)
            .join(AdministrativeRequest, AdministrativeRequest.id == RequestStatusHistory.request_id)
            .where(req_cond)
            .order_by(RequestStatusHistory.created_at.desc())
            .limit(15)
        ).all()
        activity = []
        for h in hist_rows:
            actor = db.get(User, h.actor_id) if h.actor_id else None
            activity.append(
                ActivityItemOut(
                    id=h.id,
                    actor_name=actor.full_name if actor else "System",
                    action=f"request -> {h.to_status}",
                    resource_type="administrative_request",
                    resource_id=h.request_id,
                    created_at=h.created_at,
                )
            )
        return DashboardStatsResponse(
            role=auth.role_slug,
            students_total=1,
            teachers_total=0,
            admins_total=0,
            courses_total=courses_total,
            pending_requests=sum(by_status.get(s, 0) for s in PENDING_STATUSES),
            processed_requests=sum(by_status.get(s, 0) for s in PROCESSED_STATUSES),
            total_requests=sum(by_status.values()),
            unread_notifications=unread_notifs,
            online_clients=0,
            requests_by_status=by_status,
            recent_activity=activity,
        )

    if auth.role_slug == "teacher":
        course_ids = list(
            db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
        )
        students_total = (
            int(
                db.scalar(
                    select(func.count(func.distinct(Enrollment.student_id))).where(Enrollment.course_id.in_(course_ids))
                )
                or 0
            )
            if course_ids
            else 0
        )
        req_cond = AdministrativeRequest.assigned_teacher_id == auth.user.id
        if course_ids:
            req_cond = or_(req_cond, AdministrativeRequest.course_id.in_(course_ids))

        req_rows = db.execute(
            select(AdministrativeRequest.status, func.count()).where(req_cond).group_by(AdministrativeRequest.status)
        ).all()
        by_status = {str(st): int(cnt) for st, cnt in req_rows}

        hist_rows = db.scalars(
            select(RequestStatusHistory)
            .join(AdministrativeRequest, AdministrativeRequest.id == RequestStatusHistory.request_id)
            .where(req_cond)
            .order_by(RequestStatusHistory.created_at.desc())
            .limit(15)
        ).all()
        activity = []
        for h in hist_rows:
            actor = db.get(User, h.actor_id) if h.actor_id else None
            activity.append(
                ActivityItemOut(
                    id=h.id,
                    actor_name=actor.full_name if actor else "System",
                    action=f"request -> {h.to_status}",
                    resource_type="administrative_request",
                    resource_id=h.request_id,
                    created_at=h.created_at,
                )
            )
        return DashboardStatsResponse(
            role=auth.role_slug,
            students_total=students_total,
            teachers_total=1,
            admins_total=0,
            courses_total=len(course_ids),
            pending_requests=sum(by_status.get(s, 0) for s in PENDING_STATUSES),
            processed_requests=sum(by_status.get(s, 0) for s in PROCESSED_STATUSES),
            total_requests=sum(by_status.values()),
            unread_notifications=unread_notifs,
            online_clients=0,
            requests_by_status=by_status,
            recent_activity=activity,
        )

    students_total = int(
        db.scalar(select(func.count()).select_from(User).join(Role, Role.id == User.role_id).where(Role.slug == "student")) or 0
    )
    teachers_total = int(
        db.scalar(select(func.count()).select_from(User).join(Role, Role.id == User.role_id).where(Role.slug == "teacher")) or 0
    )
    admins_total = int(
        db.scalar(
            select(func.count())
            .select_from(User)
            .join(Role, Role.id == User.role_id)
            .where(Role.slug.in_(["admin", "super_admin"]))
        )
        or 0
    )
    courses_total = int(db.scalar(select(func.count()).select_from(Course)) or 0)
    online_clients = int(
        db.scalar(select(func.count()).select_from(ClientSession).where(ClientSession.is_online.is_(True))) or 0
    )

    req_rows = db.execute(select(AdministrativeRequest.status, func.count()).group_by(AdministrativeRequest.status)).all()
    by_status = {str(st): int(cnt) for st, cnt in req_rows}

    audit_stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if auth.role_slug != "super_admin":
        audit_stmt = audit_stmt.where(AuditLog.resource_type.notin_(SUPER_ADMIN_ONLY_AUDIT_RESOURCES))
    audit_rows = db.scalars(audit_stmt.limit(15)).all()
    activity = []
    for a in audit_rows:
        actor = db.get(User, a.actor_id) if a.actor_id else None
        activity.append(
            ActivityItemOut(
                id=a.id,
                actor_name=actor.full_name if actor else "System",
                action=a.action,
                resource_type=a.resource_type,
                resource_id=a.resource_id,
                created_at=a.created_at,
            )
        )

    return DashboardStatsResponse(
        role=auth.role_slug,
        students_total=students_total,
        teachers_total=teachers_total,
        admins_total=admins_total,
        courses_total=courses_total,
        pending_requests=sum(by_status.get(s, 0) for s in PENDING_STATUSES),
        processed_requests=sum(by_status.get(s, 0) for s in PROCESSED_STATUSES),
        total_requests=sum(by_status.values()),
        unread_notifications=unread_notifs,
        online_clients=online_clients,
        requests_by_status=by_status,
        recent_activity=activity,
    )


def get_requests_report(db: Session) -> RequestsReportResponse:
    by_status = {
        str(st): int(cnt)
        for st, cnt in db.execute(
            select(AdministrativeRequest.status, func.count()).group_by(AdministrativeRequest.status)
        ).all()
    }
    by_priority = {
        str(pr): int(cnt)
        for pr, cnt in db.execute(
            select(AdministrativeRequest.priority, func.count()).group_by(AdministrativeRequest.priority)
        ).all()
    }

    services = db.scalars(select(AdministrativeService).order_by(AdministrativeService.code)).all()
    breakdown: list[ServiceBreakdownItem] = []
    for svc in services:
        counts = {
            str(st): int(cnt)
            for st, cnt in db.execute(
                select(AdministrativeRequest.status, func.count())
                .where(AdministrativeRequest.service_id == svc.id)
                .group_by(AdministrativeRequest.status)
            ).all()
        }
        breakdown.append(
            ServiceBreakdownItem(
                service_id=svc.id,
                service_code=svc.code,
                service_title=svc.title,
                category=svc.category,
                total=sum(counts.values()),
                pending=sum(counts.get(s, 0) for s in PENDING_STATUSES),
                approved_or_issued=counts.get("approved", 0) + counts.get("issued", 0) + counts.get("completed", 0),
                rejected=counts.get("rejected", 0),
            )
        )

    return RequestsReportResponse(
        total_requests=sum(by_status.values()),
        by_status=by_status,
        by_priority=by_priority,
        by_service=breakdown,
    )


def export_report_csv(db: Session, *, kind: Literal["requests", "users"], auth: AuthContext) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    row_count = 0

    if kind == "requests":
        writer.writerow(
            [
                "reference_code",
                "service_code",
                "service_title",
                "student_id",
                "student_name",
                "status",
                "priority",
                "submitted_at",
            ]
        )
        rows = db.execute(
            select(AdministrativeRequest, AdministrativeService, User)
            .join(AdministrativeService, AdministrativeService.id == AdministrativeRequest.service_id)
            .join(User, User.id == AdministrativeRequest.student_id)
            .order_by(AdministrativeRequest.submitted_at.desc())
        ).all()
        for req, svc, student in rows:
            writer.writerow(
                [
                    sanitize_csv_cell(req.reference_code),
                    sanitize_csv_cell(svc.code),
                    sanitize_csv_cell(svc.title),
                    sanitize_csv_cell(student.institutional_id),
                    sanitize_csv_cell(student.full_name),
                    sanitize_csv_cell(req.status),
                    sanitize_csv_cell(req.priority),
                    sanitize_csv_cell(req.submitted_at.isoformat()),
                ]
            )
        row_count = len(rows)
    else:
        writer.writerow(["institutional_id", "full_name", "email", "role", "status", "created_at"])
        u_stmt = select(User).join(User.role).options(joinedload(User.role)).order_by(User.created_at.desc())
        if auth.role_slug == "admin":
            u_stmt = u_stmt.where(Role.slug.in_(["student", "teacher"]))
        users = db.scalars(u_stmt).unique().all()
        for u in users:
            writer.writerow(
                [
                    sanitize_csv_cell(u.institutional_id),
                    sanitize_csv_cell(u.full_name),
                    sanitize_csv_cell(u.email),
                    sanitize_csv_cell(u.role.slug),
                    sanitize_csv_cell(u.status),
                    sanitize_csv_cell(u.created_at.isoformat()),
                ]
            )
        row_count = len(users)

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="report.exported",
        resource_type="report",
        resource_id=kind,
        ip_address=auth.ip_address,
        metadata={"kind": kind, "rows": row_count},
    )
    db.commit()
    return buf.getvalue()


def unified_search(db: Session, *, query: str, auth: AuthContext, limit: int = 10) -> SearchResponse:
    q = query.strip()
    like = f"%{escape_like(q)}%"

    user_hits: list[SearchHitOut] = []
    if auth.role_slug in {"admin", "super_admin"}:
        u_stmt = (
            select(User)
            .join(User.role)
            .options(joinedload(User.role))
            .where(
                or_(
                    User.full_name.ilike(like, escape="\\"),
                    User.email.ilike(like, escape="\\"),
                    User.institutional_id.ilike(like, escape="\\"),
                )
            )
        )
        if auth.role_slug == "admin":
            u_stmt = u_stmt.where(Role.slug.in_(["student", "teacher"]))
        u_rows = db.scalars(u_stmt.limit(limit)).unique().all()
        for u in u_rows:
            route = "students" if u.role.slug == "student" else ("teachers" if u.role.slug == "teacher" else "users")
            user_hits.append(
                SearchHitOut(
                    id=u.id,
                    entity_type="user",
                    title=f"{u.full_name} ({u.institutional_id})",
                    subtitle=f"{u.role.display_name} · {u.email}",
                    route_hint=route,
                )
            )
    elif auth.role_slug == "teacher":
        t_courses = list(
            db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
        )
        if t_courses:
            u_rows = (
                db.scalars(
                    select(User)
                    .options(joinedload(User.role))
                    .join(Enrollment, Enrollment.student_id == User.id)
                    .where(
                        Enrollment.course_id.in_(t_courses),
                        or_(
                            User.full_name.ilike(like, escape="\\"),
                            User.institutional_id.ilike(like, escape="\\"),
                        ),
                    )
                    .limit(limit)
                )
                .unique()
                .all()
            )
            for u in u_rows:
                user_hits.append(
                    SearchHitOut(
                        id=u.id,
                        entity_type="student",
                        title=f"{u.full_name} ({u.institutional_id})",
                        subtitle=f"Enrolled Student · {u.email}",
                        route_hint="students",
                    )
                )

    c_stmt = select(Course).where(or_(Course.code.ilike(like, escape="\\"), Course.title.ilike(like, escape="\\")))
    if auth.role_slug == "teacher":
        c_stmt = c_stmt.join(TeacherAssignment, TeacherAssignment.course_id == Course.id).where(
            TeacherAssignment.teacher_id == auth.user.id
        )
    elif auth.role_slug == "student":
        c_stmt = c_stmt.join(Enrollment, Enrollment.course_id == Course.id).where(Enrollment.student_id == auth.user.id)
    course_hits = [
        SearchHitOut(
            id=c.id,
            entity_type="course",
            title=f"{c.code} — {c.title}",
            subtitle=f"{c.credits} credits",
            route_hint="academics",
        )
        for c in db.scalars(c_stmt.limit(limit)).all()
    ]

    r_stmt = (
        select(AdministrativeRequest, AdministrativeService)
        .join(AdministrativeService, AdministrativeService.id == AdministrativeRequest.service_id)
        .where(
            or_(
                AdministrativeRequest.reference_code.ilike(like, escape="\\"),
                AdministrativeService.title.ilike(like, escape="\\"),
                AdministrativeService.code.ilike(like, escape="\\"),
            )
        )
    )
    if auth.role_slug == "student":
        r_stmt = r_stmt.where(AdministrativeRequest.student_id == auth.user.id)
    elif auth.role_slug == "teacher":
        t_courses = list(
            db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
        )
        cond = AdministrativeRequest.assigned_teacher_id == auth.user.id
        if t_courses:
            cond = or_(cond, AdministrativeRequest.course_id.in_(t_courses))
        r_stmt = r_stmt.where(cond)
    req_hits = [
        SearchHitOut(
            id=req.id,
            entity_type="request",
            title=f"{req.reference_code} · {svc.title}",
            subtitle=f"Status: {req.status} · Priority: {req.priority}",
            route_hint="requests",
        )
        for req, svc in db.execute(r_stmt.limit(limit)).all()
    ]

    a_stmt = select(Announcement).where(
        or_(Announcement.title.ilike(like, escape="\\"), Announcement.body.ilike(like, escape="\\"))
    )
    if auth.role_slug == "teacher":
        t_courses = list(
            db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
        )
        a_cond = or_(
            Announcement.scope_type == "campus",
            (Announcement.scope_type == "role") & (Announcement.scope_target_id == "teacher"),
        )
        if t_courses:
            a_cond = or_(a_cond, (Announcement.scope_type == "course") & (Announcement.scope_target_id.in_(t_courses)))
        a_stmt = a_stmt.where(a_cond)
    elif auth.role_slug == "student":
        s_courses = list(db.scalars(select(Enrollment.course_id).where(Enrollment.student_id == auth.user.id)).all())
        a_cond = or_(
            Announcement.scope_type == "campus",
            (Announcement.scope_type == "role") & (Announcement.scope_target_id == "student"),
        )
        if s_courses:
            a_cond = or_(a_cond, (Announcement.scope_type == "course") & (Announcement.scope_target_id.in_(s_courses)))
        a_stmt = a_stmt.where(a_cond)

    ann_hits = [
        SearchHitOut(
            id=a.id,
            entity_type="announcement",
            title=a.title,
            subtitle=f"Scope: {a.scope_type}",
            route_hint="notifications",
        )
        for a in db.scalars(a_stmt.limit(limit)).all()
    ]

    return SearchResponse(
        query=q,
        users=user_hits,
        courses=course_hits,
        requests=req_hits,
        announcements=ann_hits,
    )
