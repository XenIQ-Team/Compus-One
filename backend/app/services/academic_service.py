"""Institutional hierarchy, student/teacher/admin records, and academic catalog services (M04/M05/M06)."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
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
from app.schemas.academics import (
    CourseCreate,
    CourseOut,
    CourseUpdate,
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    EnrollmentCreate,
    EnrollmentDetailOut,
    EnrollmentOut,
    FacultyCreate,
    FacultyOut,
    FacultyUpdate,
    ProgramCreate,
    ProgramOut,
    ProgramUpdate,
    TeacherAssignmentCreate,
    TeacherAssignmentDetailOut,
    TeacherAssignmentOut,
    TermCreate,
    TermOut,
    TermUpdate,
)
from app.schemas.users import (
    AdminProfileInput,
    AdminRecordOut,
    StudentProfileInput,
    StudentRecordOut,
    TeacherProfileInput,
    TeacherRecordOut,
)
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext
from app.security.ownership import assert_student_record_access, assert_teacher_record_access
from app.services.user_service import to_user_out


def _commit_with_conflict_guard(db: Session, conflict_message: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(conflict_message) from exc


# --- Faculties ---
def list_faculties(db: Session) -> list[FacultyOut]:
    rows = db.scalars(select(Faculty).order_by(Faculty.code)).all()
    return [FacultyOut(id=r.id, code=r.code, name=r.name, created_at=r.created_at, updated_at=r.updated_at) for r in rows]


def create_faculty(db: Session, *, payload: FacultyCreate, auth: AuthContext) -> FacultyOut:
    fac = Faculty(code=payload.code.strip().upper(), name=payload.name.strip())
    db.add(fac)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Faculty code already exists.") from exc
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.faculty_created",
        resource_type="faculty",
        resource_id=fac.id,
        ip_address=auth.ip_address,
    )
    db.commit()
    return FacultyOut(id=fac.id, code=fac.code, name=fac.name, created_at=fac.created_at, updated_at=fac.updated_at)


def update_faculty(db: Session, *, faculty_id: str, payload: FacultyUpdate, auth: AuthContext) -> FacultyOut:
    fac = db.get(Faculty, faculty_id)
    if fac is None:
        raise NotFoundError("Faculty not found.")
    if payload.code is not None:
        fac.code = payload.code.strip().upper()
    if payload.name is not None:
        fac.name = payload.name.strip()
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.faculty_updated",
        resource_type="faculty",
        resource_id=fac.id,
        ip_address=auth.ip_address,
    )
    _commit_with_conflict_guard(db, "Faculty code already exists.")
    return FacultyOut(id=fac.id, code=fac.code, name=fac.name, created_at=fac.created_at, updated_at=fac.updated_at)


# --- Departments ---
def list_departments(db: Session, *, faculty_id: str | None = None) -> list[DepartmentOut]:
    stmt = select(Department).order_by(Department.code)
    if faculty_id:
        stmt = stmt.where(Department.faculty_id == faculty_id)
    rows = db.scalars(stmt).all()
    return [
        DepartmentOut(
            id=r.id, faculty_id=r.faculty_id, code=r.code, name=r.name, created_at=r.created_at, updated_at=r.updated_at
        )
        for r in rows
    ]


def create_department(db: Session, *, payload: DepartmentCreate, auth: AuthContext) -> DepartmentOut:
    if db.get(Faculty, payload.faculty_id) is None:
        raise NotFoundError("Parent faculty not found.")
    dept = Department(faculty_id=payload.faculty_id, code=payload.code.strip().upper(), name=payload.name.strip())
    db.add(dept)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Department code already exists.") from exc
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.department_created",
        resource_type="department",
        resource_id=dept.id,
        ip_address=auth.ip_address,
    )
    db.commit()
    return DepartmentOut(
        id=dept.id,
        faculty_id=dept.faculty_id,
        code=dept.code,
        name=dept.name,
        created_at=dept.created_at,
        updated_at=dept.updated_at,
    )


def update_department(db: Session, *, department_id: str, payload: DepartmentUpdate, auth: AuthContext) -> DepartmentOut:
    dept = db.get(Department, department_id)
    if dept is None:
        raise NotFoundError("Department not found.")
    if payload.faculty_id is not None:
        if db.get(Faculty, payload.faculty_id) is None:
            raise NotFoundError("Parent faculty not found.")
        dept.faculty_id = payload.faculty_id
    if payload.code is not None:
        dept.code = payload.code.strip().upper()
    if payload.name is not None:
        dept.name = payload.name.strip()
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.department_updated",
        resource_type="department",
        resource_id=dept.id,
        ip_address=auth.ip_address,
    )
    _commit_with_conflict_guard(db, "Department code already exists.")
    return DepartmentOut(
        id=dept.id,
        faculty_id=dept.faculty_id,
        code=dept.code,
        name=dept.name,
        created_at=dept.created_at,
        updated_at=dept.updated_at,
    )


# --- Academic Programs ---
def list_programs(db: Session, *, department_id: str | None = None) -> list[ProgramOut]:
    stmt = select(AcademicProgram).order_by(AcademicProgram.code)
    if department_id:
        stmt = stmt.where(AcademicProgram.department_id == department_id)
    rows = db.scalars(stmt).all()
    return [
        ProgramOut(
            id=r.id,
            department_id=r.department_id,
            code=r.code,
            name=r.name,
            degree_level=r.degree_level,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


def create_program(db: Session, *, payload: ProgramCreate, auth: AuthContext) -> ProgramOut:
    if db.get(Department, payload.department_id) is None:
        raise NotFoundError("Department not found.")
    prog = AcademicProgram(
        department_id=payload.department_id,
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        degree_level=payload.degree_level.strip(),
    )
    db.add(prog)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Academic program code already exists.") from exc
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.program_created",
        resource_type="academic_program",
        resource_id=prog.id,
        ip_address=auth.ip_address,
    )
    db.commit()
    return ProgramOut(
        id=prog.id,
        department_id=prog.department_id,
        code=prog.code,
        name=prog.name,
        degree_level=prog.degree_level,
        created_at=prog.created_at,
        updated_at=prog.updated_at,
    )


def update_program(db: Session, *, program_id: str, payload: ProgramUpdate, auth: AuthContext) -> ProgramOut:
    prog = db.get(AcademicProgram, program_id)
    if prog is None:
        raise NotFoundError("Academic program not found.")
    if payload.department_id is not None:
        if db.get(Department, payload.department_id) is None:
            raise NotFoundError("Department not found.")
        prog.department_id = payload.department_id
    if payload.code is not None:
        prog.code = payload.code.strip().upper()
    if payload.name is not None:
        prog.name = payload.name.strip()
    if payload.degree_level is not None:
        prog.degree_level = payload.degree_level.strip()
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.program_updated",
        resource_type="academic_program",
        resource_id=prog.id,
        ip_address=auth.ip_address,
    )
    _commit_with_conflict_guard(db, "Academic program code already exists.")
    return ProgramOut(
        id=prog.id,
        department_id=prog.department_id,
        code=prog.code,
        name=prog.name,
        degree_level=prog.degree_level,
        created_at=prog.created_at,
        updated_at=prog.updated_at,
    )


# --- Academic Terms ---
def list_terms(db: Session) -> list[TermOut]:
    rows = db.scalars(select(AcademicTerm).order_by(AcademicTerm.start_date.desc())).all()
    return [
        TermOut(
            id=r.id,
            code=r.code,
            name=r.name,
            start_date=r.start_date,
            end_date=r.end_date,
            is_active=r.is_active,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


def create_term(db: Session, *, payload: TermCreate, auth: AuthContext) -> TermOut:
    term = AcademicTerm(
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=payload.is_active,
    )
    db.add(term)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Academic term code already exists.") from exc
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.term_created",
        resource_type="academic_term",
        resource_id=term.id,
        ip_address=auth.ip_address,
    )
    db.commit()
    return TermOut(
        id=term.id,
        code=term.code,
        name=term.name,
        start_date=term.start_date,
        end_date=term.end_date,
        is_active=term.is_active,
        created_at=term.created_at,
        updated_at=term.updated_at,
    )


def update_term(db: Session, *, term_id: str, payload: TermUpdate, auth: AuthContext) -> TermOut:
    term = db.get(AcademicTerm, term_id)
    if term is None:
        raise NotFoundError("Academic term not found.")
    if payload.code is not None:
        term.code = payload.code.strip().upper()
    if payload.name is not None:
        term.name = payload.name.strip()
    if payload.start_date is not None:
        term.start_date = payload.start_date
    if payload.end_date is not None:
        term.end_date = payload.end_date
    if term.end_date <= term.start_date:
        raise ValidationAppError("end_date must be after start_date.")
    if payload.is_active is not None:
        term.is_active = payload.is_active
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.term_updated",
        resource_type="academic_term",
        resource_id=term.id,
        ip_address=auth.ip_address,
    )
    _commit_with_conflict_guard(db, "Academic term code already exists.")
    return TermOut(
        id=term.id,
        code=term.code,
        name=term.name,
        start_date=term.start_date,
        end_date=term.end_date,
        is_active=term.is_active,
        created_at=term.created_at,
        updated_at=term.updated_at,
    )


# --- Courses ---
def _to_course_out(c: Course) -> CourseOut:
    return CourseOut(
        id=c.id,
        department_id=c.department_id,
        term_id=c.term_id,
        code=c.code,
        title=c.title,
        credits=c.credits,
        schedule=json.loads(c.schedule_json),
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


def list_courses(db: Session, *, auth: AuthContext, term_id: str | None = None) -> list[CourseOut]:
    stmt = select(Course).order_by(Course.code)
    if term_id:
        stmt = stmt.where(Course.term_id == term_id)
    if auth.role_slug == "student":
        stmt = stmt.join(Enrollment, Enrollment.course_id == Course.id).where(Enrollment.student_id == auth.user.id)
    elif auth.role_slug == "teacher":
        stmt = stmt.join(TeacherAssignment, TeacherAssignment.course_id == Course.id).where(
            TeacherAssignment.teacher_id == auth.user.id
        )
    rows = db.scalars(stmt).all()
    return [_to_course_out(r) for r in rows]


def create_course(db: Session, *, payload: CourseCreate, auth: AuthContext) -> CourseOut:
    if db.get(Department, payload.department_id) is None:
        raise NotFoundError("Department not found.")
    if db.get(AcademicTerm, payload.term_id) is None:
        raise NotFoundError("Academic term not found.")
    course = Course(
        department_id=payload.department_id,
        term_id=payload.term_id,
        code=payload.code.strip().upper(),
        title=payload.title.strip(),
        credits=payload.credits,
        schedule_json=json.dumps(payload.schedule),
    )
    db.add(course)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Course code already exists in this term.") from exc
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.course_created",
        resource_type="course",
        resource_id=course.id,
        ip_address=auth.ip_address,
    )
    db.commit()
    return _to_course_out(course)


def update_course(db: Session, *, course_id: str, payload: CourseUpdate, auth: AuthContext) -> CourseOut:
    course = db.get(Course, course_id)
    if course is None:
        raise NotFoundError("Course not found.")
    if payload.department_id is not None:
        if db.get(Department, payload.department_id) is None:
            raise NotFoundError("Department not found.")
        course.department_id = payload.department_id
    if payload.term_id is not None:
        if db.get(AcademicTerm, payload.term_id) is None:
            raise NotFoundError("Academic term not found.")
        course.term_id = payload.term_id
    if payload.code is not None:
        course.code = payload.code.strip().upper()
    if payload.title is not None:
        course.title = payload.title.strip()
    if payload.credits is not None:
        course.credits = payload.credits
    if payload.schedule is not None:
        course.schedule_json = json.dumps(payload.schedule)
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.course_updated",
        resource_type="course",
        resource_id=course.id,
        ip_address=auth.ip_address,
    )
    _commit_with_conflict_guard(db, "Course code already exists in this term.")
    return _to_course_out(course)


# --- Enrollments & Teacher Assignments ---
def list_enrollments(
    db: Session,
    *,
    auth: AuthContext,
    course_id: str | None = None,
    student_id: str | None = None,
) -> list[EnrollmentDetailOut]:
    stmt = (
        select(Enrollment, User, Course)
        .join(User, User.id == Enrollment.student_id)
        .join(Course, Course.id == Enrollment.course_id)
        .order_by(Course.code, User.full_name)
    )
    if auth.role_slug == "student":
        if student_id and student_id != auth.user.id:
            raise ForbiddenError("Students may only view their own course enrollments.")
        stmt = stmt.where(Enrollment.student_id == auth.user.id)
    elif auth.role_slug == "teacher":
        assigned_course_ids = set(
            db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
        )
        if course_id and course_id not in assigned_course_ids:
            raise ForbiddenError("Teachers may only view enrollments for their assigned courses.")
        if not assigned_course_ids:
            return []
        stmt = stmt.where(Enrollment.course_id.in_(assigned_course_ids))

    if course_id:
        stmt = stmt.where(Enrollment.course_id == course_id)
    if student_id:
        stmt = stmt.where(Enrollment.student_id == student_id)

    rows = db.execute(stmt).all()
    return [
        EnrollmentDetailOut(
            id=enr.id,
            student_id=enr.student_id,
            student_name=stu.full_name,
            student_institutional_id=stu.institutional_id,
            course_id=enr.course_id,
            course_code=crs.code,
            course_title=crs.title,
            status=enr.status,
            enrolled_at=enr.enrolled_at,
        )
        for enr, stu, crs in rows
    ]


def list_teacher_assignments(
    db: Session,
    *,
    auth: AuthContext,
    course_id: str | None = None,
    teacher_id: str | None = None,
) -> list[TeacherAssignmentDetailOut]:
    if auth.role_slug == "student":
        raise ForbiddenError("Students may not list teacher course assignments.")

    stmt = (
        select(TeacherAssignment, User, Course)
        .join(User, User.id == TeacherAssignment.teacher_id)
        .join(Course, Course.id == TeacherAssignment.course_id)
        .order_by(Course.code, User.full_name)
    )
    if auth.role_slug == "teacher":
        stmt = stmt.where(TeacherAssignment.teacher_id == auth.user.id)
    elif teacher_id:
        stmt = stmt.where(TeacherAssignment.teacher_id == teacher_id)

    if course_id:
        stmt = stmt.where(TeacherAssignment.course_id == course_id)

    rows = db.execute(stmt).all()
    return [
        TeacherAssignmentDetailOut(
            id=ta.id,
            teacher_id=ta.teacher_id,
            teacher_name=tch.full_name,
            teacher_institutional_id=tch.institutional_id,
            course_id=ta.course_id,
            course_code=crs.code,
            course_title=crs.title,
            assignment_role=ta.assignment_role,
            assigned_at=ta.assigned_at,
        )
        for ta, tch, crs in rows
    ]


def enroll_student(db: Session, *, payload: EnrollmentCreate, auth: AuthContext) -> EnrollmentOut:
    student = db.scalars(select(User).options(joinedload(User.role)).where(User.id == payload.student_id)).first()
    if student is None or student.role.slug != "student":
        raise NotFoundError("Student user not found.")
    if db.get(Course, payload.course_id) is None:
        raise NotFoundError("Course not found.")
    enr = Enrollment(student_id=payload.student_id, course_id=payload.course_id, status=payload.status)
    db.add(enr)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Student is already enrolled in this course.") from exc
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.student_enrolled",
        resource_type="enrollment",
        resource_id=enr.id,
        ip_address=auth.ip_address,
        metadata={"student_id": payload.student_id, "course_id": payload.course_id},
    )
    db.commit()
    return EnrollmentOut(
        id=enr.id, student_id=enr.student_id, course_id=enr.course_id, status=enr.status, enrolled_at=enr.enrolled_at
    )


def delete_enrollment(db: Session, *, enrollment_id: str, auth: AuthContext) -> None:
    enr = db.get(Enrollment, enrollment_id)
    if enr is None:
        raise NotFoundError("Enrollment not found.")
    db.delete(enr)
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.enrollment_removed",
        resource_type="enrollment",
        resource_id=enrollment_id,
        ip_address=auth.ip_address,
    )
    db.commit()


def assign_teacher(db: Session, *, payload: TeacherAssignmentCreate, auth: AuthContext) -> TeacherAssignmentOut:
    teacher = db.scalars(select(User).options(joinedload(User.role)).where(User.id == payload.teacher_id)).first()
    if teacher is None or teacher.role.slug != "teacher":
        raise NotFoundError("Teacher user not found.")
    if db.get(Course, payload.course_id) is None:
        raise NotFoundError("Course not found.")
    ta = TeacherAssignment(teacher_id=payload.teacher_id, course_id=payload.course_id, assignment_role=payload.assignment_role)
    db.add(ta)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Teacher is already assigned to this course.") from exc
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.teacher_assigned",
        resource_type="teacher_assignment",
        resource_id=ta.id,
        ip_address=auth.ip_address,
        metadata={"teacher_id": payload.teacher_id, "course_id": payload.course_id},
    )
    db.commit()
    return TeacherAssignmentOut(
        id=ta.id,
        teacher_id=ta.teacher_id,
        course_id=ta.course_id,
        assignment_role=ta.assignment_role,
        assigned_at=ta.assigned_at,
    )


def delete_teacher_assignment(db: Session, *, assignment_id: str, auth: AuthContext) -> None:
    ta = db.get(TeacherAssignment, assignment_id)
    if ta is None:
        raise NotFoundError("Teacher assignment not found.")
    db.delete(ta)
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="academics.teacher_unassigned",
        resource_type="teacher_assignment",
        resource_id=assignment_id,
        ip_address=auth.ip_address,
    )
    db.commit()


# --- Student, Teacher & Admin Records ---
def get_student_record(db: Session, *, student_user_id: str, auth: AuthContext) -> StudentRecordOut:
    assert_student_record_access(auth, student_user_id, db)
    user = db.scalars(select(User).options(joinedload(User.role)).where(User.id == student_user_id)).first()
    if user is None or user.role.slug != "student":
        raise NotFoundError("Student record not found.")

    profile = db.get(StudentProfile, student_user_id)
    program = db.get(AcademicProgram, profile.program_id) if profile else None
    dept = db.get(Department, program.department_id) if program else None
    enr_stmt = (
        select(Enrollment, Course)
        .join(Course, Course.id == Enrollment.course_id)
        .where(Enrollment.student_id == student_user_id)
        .order_by(Course.code)
    )
    if auth.role_slug == "teacher":
        assigned_courses = select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)
        enr_stmt = enr_stmt.where(Enrollment.course_id.in_(assigned_courses))
    enr_rows = db.execute(enr_stmt).all()
    enrollments = [
        {"enrollment_id": e.id, "course_id": c.id, "course_code": c.code, "course_title": c.title, "status": e.status}
        for e, c in enr_rows
    ]
    return StudentRecordOut(
        user=to_user_out(user),
        student_number=profile.student_number if profile else None,
        program_id=profile.program_id if profile else None,
        program_name=program.name if program else None,
        department_id=dept.id if dept else None,
        department_name=dept.name if dept else None,
        admission_year=profile.admission_year if profile else None,
        academic_standing=profile.academic_standing if profile else None,
        advisor_id=profile.advisor_id if profile else None,
        enrollments=enrollments,
    )


def list_scoped_students(db: Session, *, auth: AuthContext) -> list[StudentRecordOut]:
    if auth.role_slug in {"admin", "super_admin"}:
        users = (
            db.scalars(select(User).join(User.role).options(joinedload(User.role)).where(User.role.has(slug="student")))
            .unique()
            .all()
        )
    elif auth.role_slug == "teacher":
        users = (
            db.scalars(
                select(User)
                .options(joinedload(User.role))
                .join(Enrollment, Enrollment.student_id == User.id)
                .join(TeacherAssignment, TeacherAssignment.course_id == Enrollment.course_id)
                .where(TeacherAssignment.teacher_id == auth.user.id)
            )
            .unique()
            .all()
        )
    else:
        raise ForbiddenError("Students may not list other student records.")
    return [get_student_record(db, student_user_id=u.id, auth=auth) for u in users]


def upsert_student_profile(
    db: Session, *, student_user_id: str, payload: StudentProfileInput, auth: AuthContext
) -> StudentRecordOut:
    user = db.scalars(select(User).options(joinedload(User.role)).where(User.id == student_user_id)).first()
    if user is None or user.role.slug != "student":
        raise NotFoundError("Student user not found.")
    if db.get(AcademicProgram, payload.program_id) is None:
        raise NotFoundError("Academic program not found.")

    profile = db.get(StudentProfile, student_user_id)
    if profile is None:
        profile = StudentProfile(
            user_id=student_user_id,
            student_number=payload.student_number.strip(),
            program_id=payload.program_id,
            admission_year=payload.admission_year,
            academic_standing=payload.academic_standing,
            advisor_id=payload.advisor_id,
        )
        db.add(profile)
    else:
        profile.student_number = payload.student_number.strip()
        profile.program_id = payload.program_id
        profile.admission_year = payload.admission_year
        profile.academic_standing = payload.academic_standing
        profile.advisor_id = payload.advisor_id
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="student.profile_upserted",
        resource_type="student_profile",
        resource_id=student_user_id,
        ip_address=auth.ip_address,
    )
    _commit_with_conflict_guard(db, "Duplicate student number or invalid advisor.")
    return get_student_record(db, student_user_id=student_user_id, auth=auth)


def get_teacher_record(db: Session, *, teacher_user_id: str, auth: AuthContext) -> TeacherRecordOut:
    assert_teacher_record_access(auth, teacher_user_id)
    user = db.scalars(select(User).options(joinedload(User.role)).where(User.id == teacher_user_id)).first()
    if user is None or user.role.slug != "teacher":
        raise NotFoundError("Teacher record not found.")

    profile = db.get(TeacherProfile, teacher_user_id)
    dept = db.get(Department, profile.department_id) if profile else None
    assign_rows = db.execute(
        select(TeacherAssignment, Course)
        .join(Course, Course.id == TeacherAssignment.course_id)
        .where(TeacherAssignment.teacher_id == teacher_user_id)
        .order_by(Course.code)
    ).all()
    assignments = [
        {
            "assignment_id": ta.id,
            "course_id": c.id,
            "course_code": c.code,
            "course_title": c.title,
            "assignment_role": ta.assignment_role,
        }
        for ta, c in assign_rows
    ]
    return TeacherRecordOut(
        user=to_user_out(user),
        employee_number=profile.employee_number if profile else None,
        department_id=profile.department_id if profile else None,
        department_name=dept.name if dept else None,
        academic_rank=profile.academic_rank if profile else None,
        office_location=profile.office_location if profile else None,
        assignments=assignments,
    )


def list_teachers(db: Session, *, auth: AuthContext) -> list[TeacherRecordOut]:
    users = db.scalars(select(User).options(joinedload(User.role)).where(User.role.has(slug="teacher"))).unique().all()
    return [get_teacher_record(db, teacher_user_id=u.id, auth=auth) for u in users]


def upsert_teacher_profile(
    db: Session, *, teacher_user_id: str, payload: TeacherProfileInput, auth: AuthContext
) -> TeacherRecordOut:
    user = db.scalars(select(User).options(joinedload(User.role)).where(User.id == teacher_user_id)).first()
    if user is None or user.role.slug != "teacher":
        raise NotFoundError("Teacher user not found.")
    if db.get(Department, payload.department_id) is None:
        raise NotFoundError("Department not found.")
    profile = db.get(TeacherProfile, teacher_user_id)
    if profile is None:
        db.add(
            TeacherProfile(
                user_id=teacher_user_id,
                employee_number=payload.employee_number.strip(),
                department_id=payload.department_id,
                academic_rank=payload.academic_rank,
                office_location=payload.office_location,
            )
        )
    else:
        profile.employee_number = payload.employee_number.strip()
        profile.department_id = payload.department_id
        profile.academic_rank = payload.academic_rank
        profile.office_location = payload.office_location
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="teacher.profile_upserted",
        resource_type="teacher_profile",
        resource_id=teacher_user_id,
        ip_address=auth.ip_address,
    )
    _commit_with_conflict_guard(db, "Duplicate employee number.")
    return get_teacher_record(db, teacher_user_id=teacher_user_id, auth=auth)


def list_admins(db: Session) -> list[AdminRecordOut]:
    users = (
        db.scalars(select(User).join(User.role).options(joinedload(User.role)).where(Role.slug.in_(["admin", "super_admin"])))
        .unique()
        .all()
    )
    out: list[AdminRecordOut] = []
    for u in users:
        prof = db.get(AdminProfile, u.id)
        out.append(
            AdminRecordOut(
                user=to_user_out(u),
                staff_number=prof.staff_number if prof else None,
                office_unit=prof.office_unit if prof else None,
                department_id=prof.department_id if prof else None,
            )
        )
    return out


def upsert_admin_profile(db: Session, *, admin_user_id: str, payload: AdminProfileInput, auth: AuthContext) -> AdminRecordOut:
    user = db.scalars(select(User).options(joinedload(User.role)).where(User.id == admin_user_id)).first()
    if user is None or user.role.slug not in {"admin", "super_admin"}:
        raise NotFoundError("Administrator user not found.")
    prof = db.get(AdminProfile, admin_user_id)
    if prof is None:
        prof = AdminProfile(
            user_id=admin_user_id,
            staff_number=payload.staff_number.strip(),
            office_unit=payload.office_unit.strip(),
            department_id=payload.department_id,
        )
        db.add(prof)
    else:
        prof.staff_number = payload.staff_number.strip()
        prof.office_unit = payload.office_unit.strip()
        prof.department_id = payload.department_id
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="admin.profile_upserted",
        resource_type="admin_profile",
        resource_id=admin_user_id,
        ip_address=auth.ip_address,
    )
    _commit_with_conflict_guard(db, "Duplicate staff number or invalid department.")
    return AdminRecordOut(
        user=to_user_out(user),
        staff_number=prof.staff_number,
        office_unit=prof.office_unit,
        department_id=prof.department_id,
    )
