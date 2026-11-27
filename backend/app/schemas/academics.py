"""Institutional hierarchy, academic terms, courses, enrollments, and teacher assignments."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class FacultyCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)


class FacultyUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=32)
    name: str | None = Field(default=None, min_length=2, max_length=160)


class FacultyOut(BaseModel):
    id: str
    code: str
    name: str
    created_at: datetime
    updated_at: datetime


class DepartmentCreate(BaseModel):
    faculty_id: str = Field(min_length=1, max_length=36)
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)


class DepartmentUpdate(BaseModel):
    faculty_id: str | None = Field(default=None, min_length=1, max_length=36)
    code: str | None = Field(default=None, min_length=2, max_length=32)
    name: str | None = Field(default=None, min_length=2, max_length=160)


class DepartmentOut(BaseModel):
    id: str
    faculty_id: str
    code: str
    name: str
    created_at: datetime
    updated_at: datetime


class ProgramCreate(BaseModel):
    department_id: str = Field(min_length=1, max_length=36)
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    degree_level: str = Field(min_length=2, max_length=64)


class ProgramUpdate(BaseModel):
    department_id: str | None = Field(default=None, min_length=1, max_length=36)
    code: str | None = Field(default=None, min_length=2, max_length=32)
    name: str | None = Field(default=None, min_length=2, max_length=160)
    degree_level: str | None = Field(default=None, min_length=2, max_length=64)


class ProgramOut(BaseModel):
    id: str
    department_id: str
    code: str
    name: str
    degree_level: str
    created_at: datetime
    updated_at: datetime


class TermCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    start_date: date
    end_date: date
    is_active: bool = False

    @model_validator(mode="after")
    def _validate_dates(self) -> TermCreate:
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date.")
        return self


class TermUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=32)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None


class TermOut(BaseModel):
    id: str
    code: str
    name: str
    start_date: date
    end_date: date
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CourseCreate(BaseModel):
    department_id: str = Field(min_length=1, max_length=36)
    term_id: str = Field(min_length=1, max_length=36)
    code: str = Field(min_length=2, max_length=32)
    title: str = Field(min_length=2, max_length=200)
    credits: int = Field(default=3, ge=1, le=30)
    schedule: dict = Field(default_factory=dict)


class CourseUpdate(BaseModel):
    department_id: str | None = Field(default=None, min_length=1, max_length=36)
    term_id: str | None = Field(default=None, min_length=1, max_length=36)
    code: str | None = Field(default=None, min_length=2, max_length=32)
    title: str | None = Field(default=None, min_length=2, max_length=200)
    credits: int | None = Field(default=None, ge=1, le=30)
    schedule: dict | None = None


class CourseOut(BaseModel):
    id: str
    department_id: str
    term_id: str
    code: str
    title: str
    credits: int
    schedule: dict
    created_at: datetime
    updated_at: datetime


class EnrollmentCreate(BaseModel):
    student_id: str = Field(min_length=1, max_length=36)
    course_id: str = Field(min_length=1, max_length=36)
    status: Literal["enrolled", "dropped", "completed"] = "enrolled"


class EnrollmentOut(BaseModel):
    id: str
    student_id: str
    course_id: str
    status: str
    enrolled_at: datetime


class EnrollmentDetailOut(BaseModel):
    id: str
    student_id: str
    student_name: str
    student_institutional_id: str
    course_id: str
    course_code: str
    course_title: str
    status: str
    enrolled_at: datetime


class TeacherAssignmentCreate(BaseModel):
    teacher_id: str = Field(min_length=1, max_length=36)
    course_id: str = Field(min_length=1, max_length=36)
    assignment_role: Literal["lead", "assistant"] = "lead"


class TeacherAssignmentOut(BaseModel):
    id: str
    teacher_id: str
    course_id: str
    assignment_role: str
    assigned_at: datetime


class TeacherAssignmentDetailOut(BaseModel):
    id: str
    teacher_id: str
    teacher_name: str
    teacher_institutional_id: str
    course_id: str
    course_code: str
    course_title: str
    assignment_role: str
    assigned_at: datetime
