"""RBAC role and permission schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PermissionOut(BaseModel):
    id: str
    code: str
    module_id: str
    description: str


class RoleOut(BaseModel):
    id: str
    slug: str
    display_name: str
    is_system: bool
    permissions: list[str]


class RolePermissionsUpdateRequest(BaseModel):
    permission_codes: list[str] = Field(min_length=0)
