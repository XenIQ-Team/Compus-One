"""Authentication, token lifecycle, and self-service profile schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import InstitutionalEmail


class BootstrapRequest(BaseModel):
    institutional_id: str = Field(min_length=2, max_length=64)
    email: InstitutionalEmail
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    institution_name: str | None = Field(default=None, min_length=2, max_length=160)
    staff_number: str = Field(default="ADMIN-0001", min_length=2, max_length=64)
    office_unit: str = Field(default="University Administration", min_length=2, max_length=128)


class RegisterRequest(BaseModel):
    institutional_id: str = Field(min_length=2, max_length=64)
    email: InstitutionalEmail
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=32)


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    device_id: str | None = Field(default=None, max_length=64)
    platform: Literal["desktop-windows", "android", "api-client"] = "api-client"
    app_version: str = Field(default="1.0.0", max_length=32)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=16, max_length=512)


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, max_length=512)
    device_id: str | None = Field(default=None, max_length=64)


class HeartbeatRequest(BaseModel):
    device_id: str = Field(min_length=2, max_length=64)
    platform: Literal["desktop-windows", "android", "api-client"] = "api-client"
    app_version: str = Field(default="1.0.0", max_length=32)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AuthUserSummary(BaseModel):
    id: str
    institutional_id: str
    email: str
    full_name: str
    role: str
    status: str
    must_change_password: bool
    phone: str | None
    preferred_theme: str
    permissions: list[str]
    last_login_at: datetime | None


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: AuthUserSummary


class ProfileUpdateRequest(BaseModel):
    phone: str | None = Field(default=None, max_length=32)
    preferred_theme: Literal["system", "light", "dark"] | None = None
