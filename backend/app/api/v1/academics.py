"""Institutional hierarchy, courses, enrollments, and teacher assignments endpoints (M06)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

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
from app.schemas.common import MessageResponse
from app.security.dependencies import AuthContext, get_current_auth, get_db, require_roles
from app.services import academic_service

router = APIRouter(prefix="/academics", tags=["academics"])


# Faculties
@router.get("/faculties", response_model=list[FacultyOut])
def list_faculties(
    _auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[FacultyOut]:
    return academic_service.list_faculties(db)


@router.post("/faculties", response_model=FacultyOut, status_code=status.HTTP_201_CREATED)
def create_faculty(
    payload: FacultyCreate,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> FacultyOut:
    return academic_service.create_faculty(db, payload=payload, auth=auth)


@router.patch("/faculties/{faculty_id}", response_model=FacultyOut)
def update_faculty(
    faculty_id: str,
    payload: FacultyUpdate,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> FacultyOut:
    return academic_service.update_faculty(db, faculty_id=faculty_id, payload=payload, auth=auth)


# Departments
@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(
    faculty_id: str | None = Query(default=None),
    _auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[DepartmentOut]:
    return academic_service.list_departments(db, faculty_id=faculty_id)


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    return academic_service.create_department(db, payload=payload, auth=auth)


@router.patch("/departments/{department_id}", response_model=DepartmentOut)
def update_department(
    department_id: str,
    payload: DepartmentUpdate,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    return academic_service.update_department(db, department_id=department_id, payload=payload, auth=auth)


# Programs
@router.get("/programs", response_model=list[ProgramOut])
def list_programs(
    department_id: str | None = Query(default=None),
    _auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[ProgramOut]:
    return academic_service.list_programs(db, department_id=department_id)


@router.post("/programs", response_model=ProgramOut, status_code=status.HTTP_201_CREATED)
def create_program(
    payload: ProgramCreate,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> ProgramOut:
    return academic_service.create_program(db, payload=payload, auth=auth)


@router.patch("/programs/{program_id}", response_model=ProgramOut)
def update_program(
    program_id: str,
    payload: ProgramUpdate,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> ProgramOut:
    return academic_service.update_program(db, program_id=program_id, payload=payload, auth=auth)


# Academic Terms
@router.get("/terms", response_model=list[TermOut])
def list_terms(
    _auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[TermOut]:
    return academic_service.list_terms(db)


@router.post("/terms", response_model=TermOut, status_code=status.HTTP_201_CREATED)
def create_term(
    payload: TermCreate,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> TermOut:
    return academic_service.create_term(db, payload=payload, auth=auth)


@router.patch("/terms/{term_id}", response_model=TermOut)
def update_term(
    term_id: str,
    payload: TermUpdate,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> TermOut:
    return academic_service.update_term(db, term_id=term_id, payload=payload, auth=auth)


# Courses
@router.get("/courses", response_model=list[CourseOut])
def list_courses(
    term_id: str | None = Query(default=None),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[CourseOut]:
    return academic_service.list_courses(db, auth=auth, term_id=term_id)


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreate,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> CourseOut:
    return academic_service.create_course(db, payload=payload, auth=auth)


@router.patch("/courses/{course_id}", response_model=CourseOut)
def update_course(
    course_id: str,
    payload: CourseUpdate,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> CourseOut:
    return academic_service.update_course(db, course_id=course_id, payload=payload, auth=auth)


# Enrollments & Teacher Assignments
@router.get("/enrollments", response_model=list[EnrollmentDetailOut])
def list_enrollments(
    course_id: str | None = Query(default=None),
    student_id: str | None = Query(default=None),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[EnrollmentDetailOut]:
    return academic_service.list_enrollments(db, auth=auth, course_id=course_id, student_id=student_id)


@router.get("/teacher-assignments", response_model=list[TeacherAssignmentDetailOut])
def list_teacher_assignments(
    course_id: str | None = Query(default=None),
    teacher_id: str | None = Query(default=None),
    auth: AuthContext = Depends(require_roles("teacher", "admin", "super_admin")),
    db: Session = Depends(get_db),
) -> list[TeacherAssignmentDetailOut]:
    return academic_service.list_teacher_assignments(db, auth=auth, course_id=course_id, teacher_id=teacher_id)


@router.post("/enrollments", response_model=EnrollmentOut, status_code=status.HTTP_201_CREATED)
def enroll_student(
    payload: EnrollmentCreate,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> EnrollmentOut:
    return academic_service.enroll_student(db, payload=payload, auth=auth)


@router.delete("/enrollments/{enrollment_id}", response_model=MessageResponse)
def delete_enrollment(
    enrollment_id: str,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    academic_service.delete_enrollment(db, enrollment_id=enrollment_id, auth=auth)
    return MessageResponse(message="Enrollment removed.")


@router.post(
    "/teacher-assignments",
    response_model=TeacherAssignmentOut,
    status_code=status.HTTP_201_CREATED,
)
def assign_teacher(
    payload: TeacherAssignmentCreate,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> TeacherAssignmentOut:
    return academic_service.assign_teacher(db, payload=payload, auth=auth)


@router.delete("/teacher-assignments/{assignment_id}", response_model=MessageResponse)
def delete_teacher_assignment(
    assignment_id: str,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    academic_service.delete_teacher_assignment(db, assignment_id=assignment_id, auth=auth)
    return MessageResponse(message="Teacher assignment removed.")
