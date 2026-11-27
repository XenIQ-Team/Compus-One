"""User management and student/teacher/admin profile DTOs."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import InstitutionalEmail

UserRoleSlug = Literal["student", "teacher", "admin", "super_admin"]
UserStatusSlug = Literal["active", "pending_activation", "suspended", "locked"]


class StudentProfileInput(BaseModel):
    student_number: str = Field(min_length=2, max_length=64)
    program_id: str = Field(min_length=1, max_length=36)
    admission_year: int = Field(ge=1950, le=2100)
    academic_standing: str = Field(default="good", max_length=32)
    advisor_id: str | None = Field(default=None, max_length=36)


class TeacherProfileInput(BaseModel):
    employee_number: str = Field(min_length=2, max_length=64)
    department_id: str = Field(min_length=1, max_length=36)
    academic_rank: str = Field(default="lecturer", max_length=64)
    office_location: str | None = Field(default=None, max_length=128)


class AdminProfileInput(BaseModel):
    staff_number: str = Field(min_length=2, max_length=64)
    office_unit: str = Field(min_length=2, max_length=128)
    department_id: str | None = Field(default=None, max_length=36)


class UserCreateRequest(BaseModel):
    institutional_id: str = Field(min_length=2, max_length=64)
    email: InstitutionalEmail
    full_name: str = Field(min_length=2, max_length=255)
    role: UserRoleSlug
    password: str = Field(min_length=8, max_length=128)
    status: UserStatusSlug = "active"
    must_change_password: bool = True
    phone: str | None = Field(default=None, max_length=32)
    student_profile: StudentProfileInput | None = None
    teacher_profile: TeacherProfileInput | None = None
    admin_profile: AdminProfileInput | None = None


class UserUpdateRequest(BaseModel):
    email: InstitutionalEmail | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    role: UserRoleSlug | None = None
    status: UserStatusSlug | None = None
    must_change_password: bool | None = None
    phone: str | None = Field(default=None, max_length=32)
    preferred_theme: Literal["system", "light", "dark"] | None = None


class UserOut(BaseModel):
    id: str
    institutional_id: str
    email: str
    full_name: str
    role: str
    status: str
    must_change_password: bool
    phone: str | None
    preferred_theme: str
    failed_login_attempts: int
    locked_until: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class StudentRecordOut(BaseModel):
    user: UserOut
    student_number: str | None = None
    program_id: str | None = None
    program_name: str | None = None
    department_id: str | None = None
    department_name: str | None = None
    admission_year: int | None = None
    academic_standing: str | None = None
    advisor_id: str | None = None
    enrollments: list[dict] = Field(default_factory=list)


class TeacherRecordOut(BaseModel):
    user: UserOut
    employee_number: str | None = None
    department_id: str | None = None
    department_name: str | None = None
    academic_rank: str | None = None
    office_location: str | None = None
    assignments: list[dict] = Field(default_factory=list)


class AdminRecordOut(BaseModel):
    user: UserOut
    staff_number: str | None = None
    office_unit: str | None = None
    department_id: str | None = None
