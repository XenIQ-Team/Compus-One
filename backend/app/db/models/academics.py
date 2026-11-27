"""Institutional hierarchy, student/teacher/admin profiles, courses, and enrollments."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, utc_now, uuid_str


class Faculty(Base, TimestampMixin):
    """Top-level academic division (M06)."""

    __tablename__ = "faculties"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)


class Department(Base, TimestampMixin):
    """Academic department belonging to a faculty (M06)."""

    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    faculty_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("faculties.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)


class AcademicProgram(Base, TimestampMixin):
    """Degree program offered by a department (M06)."""

    __tablename__ = "academic_programs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    department_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    degree_level: Mapped[str] = mapped_column(String(64), nullable=False)


class AcademicTerm(Base, TimestampMixin):
    """Academic semester or year (M06)."""

    __tablename__ = "academic_terms"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


class StudentProfile(Base, TimestampMixin):
    """Student-specific academic record linked 1:1 to a user (M04)."""

    __tablename__ = "student_profiles"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    student_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    program_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("academic_programs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    admission_year: Mapped[int] = mapped_column(Integer, nullable=False)
    academic_standing: Mapped[str] = mapped_column(String(32), default="good", nullable=False)
    advisor_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class TeacherProfile(Base, TimestampMixin):
    """Teacher-specific institutional record linked 1:1 to a user (M05)."""

    __tablename__ = "teacher_profiles"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    employee_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    department_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    academic_rank: Mapped[str] = mapped_column(String(64), default="lecturer", nullable=False)
    office_location: Mapped[str | None] = mapped_column(String(128), nullable=True)


class AdminProfile(Base, TimestampMixin):
    """Administrative account metadata linked 1:1 to an admin/super_admin user (M02)."""

    __tablename__ = "admin_profiles"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    staff_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    office_unit: Mapped[str] = mapped_column(String(128), nullable=False)
    department_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )


class Course(Base, TimestampMixin):
    """Course offering per department and term (M06)."""

    __tablename__ = "courses"
    __table_args__ = (UniqueConstraint("code", "term_id", name="uq_courses_code_term"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    department_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    term_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("academic_terms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    credits: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    schedule_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)


class Enrollment(Base):
    """Student course enrollment (M04/M06)."""

    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_enrollments_student_course"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id: Mapped[str] = mapped_column(String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="enrolled", nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class TeacherAssignment(Base):
    """Authoritative teacher-to-course assignment enforcing teacher scope (M05/M06)."""

    __tablename__ = "teacher_assignments"
    __table_args__ = (UniqueConstraint("teacher_id", "course_id", name="uq_teacher_assignments_teacher_course"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    teacher_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id: Mapped[str] = mapped_column(String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    assignment_role: Mapped[str] = mapped_column(String(32), default="lead", nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
