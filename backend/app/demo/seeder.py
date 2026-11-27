"""Isolated, idempotent, guarded demo database seeder and reset utilities."""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.migrations import run_migrations
from app.db.models.academics import (
    AcademicProgram,
    AcademicTerm,
    AdminProfile,
    Course,
    Department,
    Enrollment,
    Faculty,
    StudentProfile,
    TeacherAssignment,
    TeacherProfile,
)
from app.db.models.ai import AiModelRun, AiPrediction, PolicyDocument
from app.db.models.comms import Announcement, AnnouncementRead, Message, Notification
from app.db.models.identity import Role, User
from app.db.models.paperwork import (
    AdministrativeRequest,
    AdministrativeService,
    Document,
    DocumentTemplate,
    RequestStatusHistory,
)
from app.db.models.system import AuditLog, BackupRecord, SystemSetting
from app.db.session import create_db_engine, create_session_factory
from app.demo.dataset import (
    ADMINISTRATIVE_SERVICES,
    COURSES,
    DEMO_ANNOUNCEMENTS,
    DEMO_MESSAGE_THREADS,
    DEMO_POLICY_DOCUMENTS,
    DEMO_REQUESTS,
    DEMO_SETTINGS,
    DEMO_USERS,
    DEPARTMENTS,
    DOCUMENT_TEMPLATES,
    ENROLLMENTS,
    FACULTIES,
    PROGRAMS,
    TEACHER_ASSIGNMENTS,
    TERMS,
)
from app.documents.pdf_generator import generate_official_request_pdf
from app.documents.pdf_processor import inspect_and_validate_pdf
from app.security.dependencies import AuthContext
from app.security.file_permissions import harden_private_path
from app.security.passwords import hash_password
from app.services import ai_service, db_ops_service


def assert_demo_environment(settings: Settings) -> None:
    """Strictly refuse any demo operation outside isolated CAMPUSONE_ENV=demo."""
    if settings.env == "production":
        raise RuntimeError("SECURITY VIOLATION BLOCKED: demo seeding/reset is strictly forbidden in production mode.")
    if settings.env != "demo":
        raise RuntimeError(
            f"Demo operations require CAMPUSONE_ENV=demo (current env='{settings.env}'). Operation aborted."
        )
    if settings.resolved_db_path.name != "campus_one_demo.db":
        raise RuntimeError(
            f"Demo operations must target 'campus_one_demo.db' (resolved '{settings.resolved_db_path}')."
        )


def _generate_supporting_attachment_pdf(target: Path, *, title: str, body: str, ref_code: str) -> None:
    """Generate a valid readable embedded-text PDF attachment for demo requests."""
    target.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(target), pagesize=A4)
    c.setTitle(f"{title} ({ref_code})")
    c.setAuthor("Northbridge Institute of Technology (DEMO)")
    c.setCreator("CAMPUS ONE Demo Attachment Generator")
    c.setFont("Helvetica-Bold", 14)
    c.drawString(54, 770, "NORTHBRIDGE INSTITUTE OF TECHNOLOGY (DEMO)")
    c.setFont("Helvetica-Bold", 11)
    c.drawString(54, 742, title)
    c.setFont("Helvetica", 9)
    c.drawString(54, 722, f"Supporting Document Reference: {ref_code}")
    c.line(54, 712, 540, 712)
    c.setFont("Helvetica", 10)
    c.drawString(54, 686, body[:110])
    if len(body) > 110:
        c.drawString(54, 668, body[110:220])
    c.setFont("Helvetica-Oblique", 8.5)
    c.drawString(54, 628, "Synthetic demo attachment generated locally for offline showcase.")
    c.showPage()
    c.save()


def _count_entities(db: Session) -> dict[str, int]:
    return {
        "faculties": int(db.scalar(select(func.count()).select_from(Faculty)) or 0),
        "departments": int(db.scalar(select(func.count()).select_from(Department)) or 0),
        "programs": int(db.scalar(select(func.count()).select_from(AcademicProgram)) or 0),
        "terms": int(db.scalar(select(func.count()).select_from(AcademicTerm)) or 0),
        "courses": int(db.scalar(select(func.count()).select_from(Course)) or 0),
        "users": int(db.scalar(select(func.count()).select_from(User)) or 0),
        "student_profiles": int(db.scalar(select(func.count()).select_from(StudentProfile)) or 0),
        "teacher_profiles": int(db.scalar(select(func.count()).select_from(TeacherProfile)) or 0),
        "admin_profiles": int(db.scalar(select(func.count()).select_from(AdminProfile)) or 0),
        "enrollments": int(db.scalar(select(func.count()).select_from(Enrollment)) or 0),
        "teacher_assignments": int(db.scalar(select(func.count()).select_from(TeacherAssignment)) or 0),
        "templates": int(db.scalar(select(func.count()).select_from(DocumentTemplate)) or 0),
        "services": int(db.scalar(select(func.count()).select_from(AdministrativeService)) or 0),
        "requests": int(db.scalar(select(func.count()).select_from(AdministrativeRequest)) or 0),
        "status_histories": int(db.scalar(select(func.count()).select_from(RequestStatusHistory)) or 0),
        "documents": int(db.scalar(select(func.count()).select_from(Document)) or 0),
        "announcements": int(db.scalar(select(func.count()).select_from(Announcement)) or 0),
        "messages": int(db.scalar(select(func.count()).select_from(Message)) or 0),
        "notifications": int(db.scalar(select(func.count()).select_from(Notification)) or 0),
        "policy_documents": int(db.scalar(select(func.count()).select_from(PolicyDocument)) or 0),
        "ai_model_runs": int(db.scalar(select(func.count()).select_from(AiModelRun)) or 0),
        "ai_predictions": int(db.scalar(select(func.count()).select_from(AiPrediction)) or 0),
        "audit_logs": int(db.scalar(select(func.count()).select_from(AuditLog)) or 0),
        "backup_records": int(db.scalar(select(func.count()).select_from(BackupRecord)) or 0),
    }


def seed_demo_environment(settings: Settings) -> dict[str, Any]:
    """Initialize and idempotently seed the isolated demo database & file vault."""
    assert_demo_environment(settings)
    settings.ensure_directories()
    run_migrations(settings.resolved_database_url)

    engine = create_db_engine(settings.resolved_database_url)
    session_factory = create_session_factory(engine)
    now = datetime.now(UTC)

    try:
        with session_factory() as db:
            already_seeded = (
                db.scalar(select(User.id).where(User.institutional_id == "SUP-DEMO-01")) is not None
            )

            # 1. Demo Settings (set institution.name & demo marker idempotently)
            for key, scope, value, desc in DEMO_SETTINGS:
                val_json = json.dumps(value)
                row = db.get(SystemSetting, key)
                if row is None:
                    db.add(SystemSetting(key=key, scope=scope, value_json=val_json, description=desc))
                else:
                    row.value_json = val_json
                    row.description = desc
            db.flush()

            # 2. Faculties, Departments, Programs, Terms, Courses
            faculty_map: dict[str, Faculty] = {}
            for item in FACULTIES:
                fac = db.scalar(select(Faculty).where(Faculty.code == item["code"]))
                if fac is None:
                    fac = Faculty(code=item["code"], name=item["name"])
                    db.add(fac)
                    db.flush()
                faculty_map[item["code"]] = fac

            dept_map: dict[str, Department] = {}
            for item in DEPARTMENTS:
                dept = db.scalar(select(Department).where(Department.code == item["code"]))
                if dept is None:
                    dept = Department(
                        faculty_id=faculty_map[item["faculty_code"]].id,
                        code=item["code"],
                        name=item["name"],
                    )
                    db.add(dept)
                    db.flush()
                dept_map[item["code"]] = dept

            prog_map: dict[str, AcademicProgram] = {}
            for item in PROGRAMS:
                prog = db.scalar(select(AcademicProgram).where(AcademicProgram.code == item["code"]))
                if prog is None:
                    prog = AcademicProgram(
                        department_id=dept_map[item["department_code"]].id,
                        code=item["code"],
                        name=item["name"],
                        degree_level=item["degree_level"],
                    )
                    db.add(prog)
                    db.flush()
                prog_map[item["code"]] = prog

            term_map: dict[str, AcademicTerm] = {}
            for item in TERMS:
                term = db.scalar(select(AcademicTerm).where(AcademicTerm.code == item["code"]))
                if term is None:
                    term = AcademicTerm(
                        code=item["code"],
                        name=item["name"],
                        start_date=date.fromisoformat(str(item["start_date"])),
                        end_date=date.fromisoformat(str(item["end_date"])),
                        is_active=bool(item["is_active"]),
                    )
                    db.add(term)
                    db.flush()
                term_map[item["code"]] = term

            course_map: dict[str, Course] = {}
            for item in COURSES:
                t_id = term_map[str(item["term_code"])].id
                course = db.scalar(select(Course).where(Course.code == item["code"], Course.term_id == t_id))
                if course is None:
                    course = Course(
                        department_id=dept_map[str(item["department_code"])].id,
                        term_id=t_id,
                        code=str(item["code"]),
                        title=str(item["title"]),
                        credits=int(item["credits"]),
                        schedule_json=json.dumps(item["schedule"]),
                    )
                    db.add(course)
                    db.flush()
                course_map[str(item["code"])] = course

            # 3. Users & Role Profiles
            roles = {r.slug: r for r in db.scalars(select(Role)).all()}
            user_map: dict[str, User] = {}
            for item in DEMO_USERS:
                u = db.scalar(select(User).where(User.institutional_id == item["institutional_id"]))
                if u is None:
                    u = User(
                        institutional_id=str(item["institutional_id"]),
                        email=str(item["email"]),
                        full_name=str(item["full_name"]),
                        role_id=roles[str(item["role"])].id,
                        status="active",
                        password_hash=hash_password(str(item["password"])),
                        must_change_password=False,
                        phone=str(item["phone"]),
                        preferred_theme="light",
                    )
                    db.add(u)
                    db.flush()
                user_map[str(item["institutional_id"])] = u

            for item in DEMO_USERS:
                u = user_map[str(item["institutional_id"])]
                ap = item.get("admin_profile")
                if isinstance(ap, dict) and db.get(AdminProfile, u.id) is None:
                    d_code = ap.get("department_code")
                    db.add(
                        AdminProfile(
                            user_id=u.id,
                            staff_number=str(ap["staff_number"]),
                            office_unit=str(ap["office_unit"]),
                            department_id=dept_map[str(d_code)].id if d_code else None,
                        )
                    )
                tp = item.get("teacher_profile")
                if isinstance(tp, dict) and db.get(TeacherProfile, u.id) is None:
                    db.add(
                        TeacherProfile(
                            user_id=u.id,
                            employee_number=str(tp["employee_number"]),
                            department_id=dept_map[str(tp["department_code"])].id,
                            academic_rank=str(tp["academic_rank"]),
                            office_location=str(tp["office_location"]),
                        )
                    )
                sp = item.get("student_profile")
                if isinstance(sp, dict) and db.get(StudentProfile, u.id) is None:
                    adv_id = sp.get("advisor_inst_id")
                    db.add(
                        StudentProfile(
                            user_id=u.id,
                            student_number=str(sp["student_number"]),
                            program_id=prog_map[str(sp["program_code"])].id,
                            admission_year=int(sp["admission_year"]),
                            academic_standing=str(sp["academic_standing"]),
                            advisor_id=user_map[str(adv_id)].id if adv_id else None,
                        )
                    )
            db.flush()

            # 4. Teacher Assignments & Enrollments
            for t_id_code, c_code, role_name in TEACHER_ASSIGNMENTS:
                t_user = user_map[t_id_code]
                course_row = course_map[c_code]
                exists_ta = db.scalar(
                    select(TeacherAssignment.id).where(
                        TeacherAssignment.teacher_id == t_user.id,
                        TeacherAssignment.course_id == course_row.id,
                    )
                )
                if exists_ta is None:
                    db.add(
                        TeacherAssignment(
                            teacher_id=t_user.id,
                            course_id=course_row.id,
                            assignment_role=role_name,
                        )
                    )

            for s_id_code, c_code, enr_status in ENROLLMENTS:
                s_user = user_map[s_id_code]
                course_row = course_map[c_code]
                exists_enr = db.scalar(
                    select(Enrollment.id).where(
                        Enrollment.student_id == s_user.id,
                        Enrollment.course_id == course_row.id,
                    )
                )
                if exists_enr is None:
                    db.add(Enrollment(student_id=s_user.id, course_id=course_row.id, status=enr_status))
            db.flush()

            # 5. Document Templates & Administrative Services
            tpl_map: dict[str, DocumentTemplate] = {}
            for item in DOCUMENT_TEMPLATES:
                tpl = db.scalar(select(DocumentTemplate).where(DocumentTemplate.slug == item["slug"]))
                if tpl is None:
                    tpl = DocumentTemplate(
                        slug=str(item["slug"]),
                        title=str(item["title"]),
                        form_schema_json=json.dumps(item["form_schema"]),
                        pdf_layout_config_json=json.dumps(item["pdf_layout_config"]),
                        version=1,
                        is_active=True,
                    )
                    db.add(tpl)
                    db.flush()
                tpl_map[str(item["slug"])] = tpl

            svc_map: dict[str, AdministrativeService] = {}
            for item in ADMINISTRATIVE_SERVICES:
                svc = db.scalar(select(AdministrativeService).where(AdministrativeService.code == item["code"]))
                if svc is None:
                    svc = AdministrativeService(
                        code=str(item["code"]),
                        title=str(item["title"]),
                        category=str(item["category"]),
                        description=str(item["description"]),
                        template_id=tpl_map[str(item["template_slug"])].id,
                        requires_teacher_endorsement=bool(item["requires_teacher_endorsement"]),
                        sla_hours=int(item["sla_hours"]),
                        is_active=True,
                    )
                    db.add(svc)
                    db.flush()
                svc_map[str(item["code"])] = svc

            # 6. Paperwork Requests, Chronological Histories, Attachments, Official PDFs & Request Notifications
            req_map: dict[str, AdministrativeRequest] = {}
            for spec in DEMO_REQUESTS:
                ref_code = str(spec["reference_code"])
                req = db.scalar(select(AdministrativeRequest).where(AdministrativeRequest.reference_code == ref_code))
                svc_row = svc_map[str(spec["service_code"])]
                stu_user = user_map[str(spec["student_inst_id"])]
                course_obj = course_map[str(spec["course_code"])] if spec.get("course_code") else None
                teacher_obj = user_map[str(spec["teacher_inst_id"])] if spec.get("teacher_inst_id") else None
                admin_obj = user_map[str(spec["admin_inst_id"])] if spec.get("admin_inst_id") else None
                sub_dt = now - timedelta(days=int(spec["days_ago_submitted"]))

                if req is None:
                    req = AdministrativeRequest(
                        reference_code=ref_code,
                        service_id=svc_row.id,
                        student_id=stu_user.id,
                        course_id=course_obj.id if course_obj else None,
                        assigned_teacher_id=teacher_obj.id if teacher_obj else None,
                        assigned_admin_id=admin_obj.id if admin_obj else None,
                        status=str(spec["status"]),
                        priority=str(spec["priority"]),
                        payload_json=json.dumps(spec["payload"]),
                        submitted_at=sub_dt,
                    )
                    db.add(req)
                    db.flush()

                    # Chronological status history transitions
                    prev_status: str | None = None
                    for to_st, actor_code, rationale, days_ago in spec["history"]:
                        actor_u = user_map[str(actor_code)]
                        hist_dt = now - timedelta(days=int(days_ago), hours=1)
                        db.add(
                            RequestStatusHistory(
                                request_id=req.id,
                                from_status=prev_status,
                                to_status=str(to_st),
                                actor_id=actor_u.id,
                                rationale=str(rationale),
                                created_at=hist_dt,
                            )
                        )
                        prev_status = str(to_st)

                    # Supporting attachment PDF directly in vault_dir (matching _safe_vault_path invariant)
                    att = spec.get("attachment")
                    if isinstance(att, dict):
                        att_key = f"demo_att_{ref_code.lower()}.pdf"
                        att_path = (settings.resolved_vault_dir / att_key).resolve()
                        _generate_supporting_attachment_pdf(
                            att_path,
                            title=str(att["title"]),
                            body=str(att["text"]),
                            ref_code=ref_code,
                        )
                        raw_att = att_path.read_bytes()
                        inspect_and_validate_pdf(raw_att, max_pages=100, reject_javascript=True)
                        harden_private_path(att_path, apply_windows_acl=False)
                        db.add(
                            Document(
                                request_id=req.id,
                                owner_id=stu_user.id,
                                kind="attachment",
                                original_filename=str(att["filename"]),
                                mime_type="application/pdf",
                                size_bytes=len(raw_att),
                                sha256_hex=hashlib.sha256(raw_att).hexdigest(),
                                storage_key=att_key,
                                verification_code=None,
                                issued_by_id=stu_user.id,
                                created_at=sub_dt + timedelta(minutes=15),
                            )
                        )

                    # Official ReportLab PDF directly in vault_dir
                    ver_code = spec.get("official_verification_code")
                    if ver_code:
                        tpl_row = db.get(DocumentTemplate, svc_row.template_id)
                        layout_cfg = json.loads(tpl_row.pdf_layout_config_json) if tpl_row else {}
                        stu_ctx, enr_courses = _student_pdf_context(db, stu_user.id)
                        issuer = admin_obj or user_map["ADM-DEMO-01"]
                        off_key = f"demo_official_{ref_code.lower()}.pdf"
                        off_path = (settings.resolved_vault_dir / off_key).resolve()
                        issued_dt = now - timedelta(days=int(spec["history"][-1][3]))
                        generate_official_request_pdf(
                            off_path,
                            reference_code=ref_code,
                            verification_code=str(ver_code),
                            service_title=svc_row.title,
                            owner_name=stu_user.full_name,
                            owner_institutional_id=stu_user.institutional_id,
                            reason=str(spec["payload"].get("reason") or spec["payload"].get("purpose") or ""),
                            issued_by_name=issuer.full_name,
                            issued_at=issued_dt,
                            institution_name=str(DEMO_SETTINGS[0][2]),
                            layout_config=layout_cfg,
                            student_profile=stu_ctx,
                            enrolled_courses=enr_courses,
                            request_payload=dict(spec["payload"]),
                        )
                        raw_off = off_path.read_bytes()
                        inspect_and_validate_pdf(raw_off, max_pages=100, reject_javascript=True)
                        harden_private_path(off_path, apply_windows_acl=False)
                        off_doc = Document(
                            request_id=req.id,
                            owner_id=stu_user.id,
                            kind="official_pdf",
                            original_filename=f"{ref_code}.pdf",
                            mime_type="application/pdf",
                            size_bytes=len(raw_off),
                            sha256_hex=hashlib.sha256(raw_off).hexdigest(),
                            storage_key=off_key,
                            verification_code=str(ver_code),
                            issued_by_id=issuer.id,
                            created_at=issued_dt,
                        )
                        db.add(off_doc)
                        db.flush()

                        db.add(
                            Notification(
                                user_id=stu_user.id,
                                kind="document_issued",
                                title=f"Official document ready ({ref_code})",
                                body=f"{svc_row.title} issued and verifiable offline ({ver_code}).",
                                entity_type="document",
                                entity_id=off_doc.id,
                                is_read=(req.status == "completed"),
                                created_at=issued_dt,
                            )
                        )
                    elif req.status in {"action_required", "rejected", "approved", "in_review"}:
                        db.add(
                            Notification(
                                user_id=stu_user.id,
                                kind=f"request_{req.status}",
                                title=f"Request update: {ref_code} ({req.status.replace('_', ' ')})",
                                body=str(spec["history"][-1][2]),
                                entity_type="request",
                                entity_id=req.id,
                                is_read=False,
                                created_at=now - timedelta(days=int(spec["history"][-1][3])),
                            )
                        )
                    elif req.status == "submitted":
                        target_reviewer = (
                            teacher_obj
                            if svc_row.requires_teacher_endorsement and teacher_obj
                            else user_map["ADM-DEMO-01"]
                        )
                        db.add(
                            Notification(
                                user_id=target_reviewer.id,
                                kind="request_submitted",
                                title=f"Pending review: {ref_code}",
                                body=f"{stu_user.full_name} submitted {svc_row.title}.",
                                entity_type="request",
                                entity_id=req.id,
                                is_read=False,
                                created_at=sub_dt,
                            )
                        )
                req_map[ref_code] = req
            db.flush()

            # 7. Announcements & Selective Read Receipts
            ann_map: dict[str, Announcement] = {}
            for spec in DEMO_ANNOUNCEMENTS:
                title = str(spec["title"])
                ann = db.scalar(select(Announcement).where(Announcement.title == title))
                if ann is None:
                    scope_type = str(spec["scope_type"])
                    scope_target: str | None = None
                    if scope_type == "course":
                        scope_target = course_map[str(spec["scope_target"])].id
                    elif scope_type == "role":
                        scope_target = str(spec["scope_target"])
                    pub_dt = now - timedelta(days=int(spec["days_ago"]))
                    ann = Announcement(
                        author_id=user_map[str(spec["author_inst_id"])].id,
                        scope_type=scope_type,
                        scope_target_id=scope_target,
                        title=title,
                        body=str(spec["body"]),
                        is_pinned=bool(spec["is_pinned"]),
                        published_at=pub_dt,
                    )
                    db.add(ann)
                    db.flush()

                    if scope_type == "course" and scope_target:
                        stu1_id = user_map["STU-DEMO-01"].id
                        if spec["scope_target"] == "CS-301":
                            db.add(
                                Notification(
                                    user_id=stu1_id,
                                    kind="announcement",
                                    title=f"Announcement: {title}",
                                    body=str(spec["body"])[:200],
                                    entity_type="announcement",
                                    entity_id=ann.id,
                                    is_read=False,
                                    created_at=pub_dt,
                                )
                            )
                    elif scope_type == "campus" and bool(spec["is_pinned"]):
                        stu2_id = user_map["STU-DEMO-02"].id
                        if db.get(AnnouncementRead, (ann.id, stu2_id)) is None:
                            db.add(AnnouncementRead(announcement_id=ann.id, user_id=stu2_id))
                ann_map[title] = ann
            db.flush()

            # 8. Scoped Threaded Messages (deterministic uuid5 thread_id for idempotency)
            for t_spec in DEMO_MESSAGE_THREADS:
                tid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"campusone-demo-{t_spec['key']}"))
                existing_msg = db.scalar(select(Message.id).where(Message.thread_id == tid))
                if existing_msg is None:
                    linked_req_id = req_map[str(t_spec["request_ref"])].id if t_spec.get("request_ref") else None
                    last_msg: Message | None = None
                    last_rec: User | None = None
                    last_sender: User | None = None
                    last_dt = now
                    for sender_code, rec_code, body, days_ago, is_read in t_spec["messages"]:
                        sender_u = user_map[str(sender_code)]
                        rec_u = user_map[str(rec_code)]
                        msg_dt = now - timedelta(days=int(days_ago), hours=2)
                        m = Message(
                            thread_id=tid,
                            request_id=linked_req_id,
                            sender_id=sender_u.id,
                            recipient_id=rec_u.id,
                            body=str(body),
                            created_at=msg_dt,
                            read_at=(msg_dt + timedelta(minutes=25)) if is_read else None,
                        )
                        db.add(m)
                        db.flush()
                        last_msg = m
                        last_rec = rec_u
                        last_sender = sender_u
                        last_dt = msg_dt

                    if last_msg is not None and last_rec is not None and last_msg.read_at is None:
                        db.add(
                            Notification(
                                user_id=last_rec.id,
                                kind="message_received",
                                title=f"New message from {last_sender.full_name if last_sender else 'Staff'}",
                                body=last_msg.body[:200],
                                entity_type="message_thread",
                                entity_id=tid,
                                is_read=False,
                                created_at=last_dt,
                            )
                        )
            db.flush()

            # 9. Local CPU AI Policies, Trained scikit-learn Models & Sample Triage
            sup_user = user_map["SUP-DEMO-01"]
            for p_spec in DEMO_POLICY_DOCUMENTS:
                exists_pol = db.scalar(select(PolicyDocument.id).where(PolicyDocument.title == p_spec["title"]))
                if exists_pol is None:
                    db.add(
                        PolicyDocument(
                            title=p_spec["title"],
                            category=p_spec["category"],
                            content_text=p_spec["content_text"],
                            is_active=True,
                            created_by_id=sup_user.id,
                        )
                    )
            db.commit()

            sup_auth = AuthContext(
                user=sup_user,
                role_slug="super_admin",
                permissions=frozenset({"ai.assist", "ai.manage_policies", "ai.manage_models", "system.backup"}),
                ip_address="127.0.0.1",
            )
            has_ready_cat = (
                db.scalar(
                    select(AiModelRun.id).where(
                        AiModelRun.model_name == "request_categorizer",
                        AiModelRun.is_active.is_(True),
                        AiModelRun.status == "ready",
                    )
                )
                is not None
            )
            has_ready_doc = (
                db.scalar(
                    select(AiModelRun.id).where(
                        AiModelRun.model_name == "document_classifier",
                        AiModelRun.is_active.is_(True),
                        AiModelRun.status == "ready",
                    )
                )
                is not None
            )
            if not (has_ready_cat and has_ready_doc):
                ai_service.retrain_models(
                    db,
                    models=["request_categorizer", "document_classifier"],
                    auth=sup_auth,
                    settings=settings,
                )

            if db.scalar(select(AiPrediction.id)) is None:
                ai_service.triage_request(
                    db,
                    request_id=req_map["REQ-DEMO-2026-005"].id,
                    auth=sup_auth,
                    settings=settings,
                )

            # 10. Verified Online Backup & Demo Audit Event (idempotent)
            if db.scalar(select(BackupRecord.id)) is None:
                backup = db_ops_service.create_online_backup(settings, db, auth=sup_auth)
                db_ops_service.verify_backup(settings, db, backup_id=backup.id, auth=sup_auth)

            if db.scalar(select(AuditLog.id).where(AuditLog.action == "demo.environment_seeded")) is None:
                db.add(
                    AuditLog(
                        actor_id=sup_user.id,
                        action="demo.environment_seeded",
                        resource_type="system",
                        resource_id="campus_one_demo.db",
                        ip_address="127.0.0.1",
                        metadata_json=json.dumps(
                            {"institution": str(DEMO_SETTINGS[0][2]), "dataset_version": str(DEMO_SETTINGS[3][2])}
                        ),
                    )
                )
                db.commit()

            counts = _count_entities(db)

        return {
            "ok": True,
            "environment": settings.env,
            "db_path": str(settings.resolved_db_path),
            "data_dir": str(settings.resolved_data_dir),
            "already_seeded": already_seeded,
            "counts": counts,
        }
    finally:
        engine.dispose()


def _student_pdf_context(db: Session, student_id: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    sp = db.get(StudentProfile, student_id)
    ctx: dict[str, Any] = {}
    if sp is not None:
        prog = db.get(AcademicProgram, sp.program_id)
        dept = db.get(Department, prog.department_id) if prog else None
        ctx = {
            "student_number": sp.student_number,
            "admission_year": sp.admission_year,
            "academic_standing": sp.academic_standing,
            "program_name": prog.name if prog else "",
            "degree_level": prog.degree_level if prog else "",
            "department_name": dept.name if dept else "",
        }
    rows = db.execute(
        select(Course.code, Course.title, Course.credits, Enrollment.status)
        .join(Enrollment, Enrollment.course_id == Course.id)
        .where(Enrollment.student_id == student_id)
        .order_by(Course.code)
    ).all()
    courses = [{"code": r.code, "title": r.title, "credits": r.credits, "status": r.status} for r in rows]
    return ctx, courses


def reset_demo_environment(settings: Settings) -> dict[str, Any]:
    """Safely wipe the isolated demo database & vault artifacts and re-seed from scratch."""
    assert_demo_environment(settings)
    db_path = settings.resolved_db_path

    if db_path.exists():
        engine = create_db_engine(settings.resolved_database_url)
        try:
            with engine.connect() as conn:
                tables = {r[0] for r in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                if "users" in tables and "system_settings" in tables:
                    user_count = int(conn.exec_driver_sql("SELECT COUNT(*) FROM users").scalar_one() or 0)
                    demo_flag = conn.exec_driver_sql(
                        "SELECT value_json FROM system_settings WHERE key = 'system.demo_mode'"
                    ).scalar_one_or_none()
                    if user_count > 0 and str(demo_flag).lower() != "true":
                        raise RuntimeError(
                            f"Refusing to reset {db_path}: database has users without system.demo_mode=true marker."
                        )
        finally:
            engine.dispose()

        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{db_path}{suffix}")
            if p.exists():
                p.unlink()

    for sub in ("vault", "models", "backups"):
        target = settings.resolved_data_dir / sub
        if target.exists():
            shutil.rmtree(target)

    res = seed_demo_environment(settings)
    res["reset_performed"] = True
    return res
