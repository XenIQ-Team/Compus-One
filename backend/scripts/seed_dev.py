"""Development-only deterministic seed utility (strictly blocked in production)."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select

from app.core.config import get_settings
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
from app.db.models.identity import Role, User
from app.db.session import create_db_engine, create_session_factory
from app.security.passwords import hash_password


def main() -> int:
    settings = get_settings()
    if settings.env == "production":
        raise RuntimeError("seed_dev.py must NEVER be executed in production.")

    settings.ensure_directories()
    run_migrations(settings.resolved_database_url)
    engine = create_db_engine(settings.resolved_database_url)
    session_factory = create_session_factory(engine)

    with session_factory() as db:
        roles = {r.slug: r for r in db.scalars(select(Role)).all()}
        if db.scalars(select(User)).first() is not None:
            print("Database already contains users; skipping seed.")
            return 0

        fac = Faculty(code="FST", name="Faculty of Science & Technology")
        db.add(fac)
        db.flush()

        dept = Department(faculty_id=fac.id, code="CS", name="Computer Science")
        db.add(dept)
        db.flush()

        prog = AcademicProgram(
            department_id=dept.id,
            code="BS-CS",
            name="B.Sc. in Computer Science",
            degree_level="Bachelor",
        )
        term = AcademicTerm(
            code="2026-FALL",
            name="Fall 2026",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 1, 15),
            is_active=True,
        )
        db.add_all([prog, term])
        db.flush()

        course = Course(
            department_id=dept.id,
            term_id=term.id,
            code="CS-101",
            title="Algorithms & Systems Foundations",
            credits=4,
            schedule_json='{"days": ["Mon", "Wed"], "time": "10:00-11:30", "room": "B-204"}',
        )
        db.add(course)
        db.flush()

        super_user = User(
            institutional_id="SUP-001",
            email="superadmin@campusone.local",
            full_name="Dev Super Administrator",
            role_id=roles["super_admin"].id,
            status="active",
            password_hash=hash_password("SuperAdmin123!"),
        )
        admin_user = User(
            institutional_id="ADM-001",
            email="admin@campusone.local",
            full_name="Dev Registrar Admin",
            role_id=roles["admin"].id,
            status="active",
            password_hash=hash_password("AdminPass123!"),
        )
        teacher_user = User(
            institutional_id="TCH-001",
            email="teacher@campusone.local",
            full_name="Dr. Ada Lovelace",
            role_id=roles["teacher"].id,
            status="active",
            password_hash=hash_password("TeacherPass123!"),
        )
        student_user = User(
            institutional_id="STU-001",
            email="student@campusone.local",
            full_name="Samira Benali",
            role_id=roles["student"].id,
            status="active",
            password_hash=hash_password("StudentPass123!"),
        )
        db.add_all([super_user, admin_user, teacher_user, student_user])
        db.flush()

        db.add(AdminProfile(user_id=super_user.id, staff_number="STF-001", office_unit="IT Governance"))
        db.add(AdminProfile(user_id=admin_user.id, staff_number="STF-002", office_unit="Registrar Office"))
        db.add(
            TeacherProfile(user_id=teacher_user.id, employee_number="EMP-001", department_id=dept.id, academic_rank="Professor")
        )
        db.add(StudentProfile(user_id=student_user.id, student_number="2026-0001", program_id=prog.id, admission_year=2026))
        db.add(Enrollment(student_id=student_user.id, course_id=course.id, status="enrolled"))
        db.add(TeacherAssignment(teacher_id=teacher_user.id, course_id=course.id, assignment_role="lead"))
        db.commit()

    engine.dispose()
    print("Development seed completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
