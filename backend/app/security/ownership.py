"""Resource ownership and role-scope authorization helpers."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError
from app.db.models.academics import Enrollment, TeacherAssignment
from app.security.dependencies import AuthContext


def assert_student_record_access(
    auth: AuthContext,
    student_user_id: str,
    db: Session,
) -> None:
    """Verify caller may read a specific student's academic records."""
    if auth.role_slug in {"admin", "super_admin"}:
        return
    if auth.role_slug == "student":
        if auth.user.id != student_user_id:
            raise ForbiddenError("Students may only access their own academic records.")
        return
    if auth.role_slug == "teacher":
        stmt = (
            select(Enrollment.id)
            .join(TeacherAssignment, TeacherAssignment.course_id == Enrollment.course_id)
            .where(
                Enrollment.student_id == student_user_id,
                TeacherAssignment.teacher_id == auth.user.id,
            )
            .limit(1)
        )
        if db.scalars(stmt).first() is None:
            raise ForbiddenError("Teachers may only access records of students enrolled in their assigned courses.")
        return
    raise ForbiddenError("Access to student record denied.")


def assert_teacher_record_access(auth: AuthContext, teacher_user_id: str) -> None:
    """Verify caller may read a specific teacher's profile and assignments."""
    if auth.role_slug in {"admin", "super_admin"}:
        return
    if auth.role_slug == "teacher" and auth.user.id == teacher_user_id:
        return
    raise ForbiddenError("You are not authorized to access this teacher record.")


def assert_user_management_scope(auth: AuthContext, target_role_slug: str) -> None:
    """Enforce Admin vs Super Admin user provisioning & modification boundaries."""
    if auth.role_slug == "super_admin":
        return
    if auth.role_slug == "admin":
        if target_role_slug in {"student", "teacher"}:
            return
        raise ForbiddenError(
            "Administrators may only manage Student and Teacher accounts.",
            details={"target_role": target_role_slug},
        )
    raise ForbiddenError("You are not authorized to manage user accounts.")
