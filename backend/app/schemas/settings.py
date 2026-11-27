"""Institutional and operational system settings schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class SystemSettingOut(BaseModel):
    key: str
    scope: str
    value: Any
    description: str
    updated_by_id: str | None
    updated_at: datetime


class SystemSettingUpdateRequest(BaseModel):
    value: Any
    scope: Literal["operational", "institutional"] | None = None
    description: str | None = Field(default=None, max_length=500)
