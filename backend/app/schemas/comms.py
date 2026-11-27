"""Notifications and institutional announcements schemas (M12)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class NotificationOut(BaseModel):
    id: str
    user_id: str
    kind: str
    title: str
    body: str
    entity_type: str | None
    entity_id: str | None
    is_read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationOut]
    unread_count: int


class NotificationBroadcastRequest(BaseModel):
    target_scope: Literal["all", "role", "course", "users"]
    target_role: str | None = None
    target_course_id: str | None = None
    user_ids: list[str] = Field(default_factory=list)
    kind: str = Field(default="institutional_alert", min_length=2, max_length=48)
    title: str = Field(min_length=2, max_length=200)
    body: str = ""


class NotificationBroadcastResponse(BaseModel):
    recipients_count: int
    message: str


class AnnouncementCreate(BaseModel):
    scope_type: Literal["campus", "role", "course"]
    scope_target_id: str | None = None
    title: str = Field(min_length=2, max_length=200)
    body: str = Field(min_length=2)
    is_pinned: bool = False
    notify_audience: bool = True


class AnnouncementOut(BaseModel):
    id: str
    author_id: str | None
    author_name: str | None
    scope_type: str
    scope_target_id: str | None
    title: str
    body: str
    is_pinned: bool
    is_read: bool
    published_at: datetime
