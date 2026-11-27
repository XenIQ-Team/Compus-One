"""Dashboard statistics, reporting, and unified RBAC search schemas (M14/M15)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ActivityItemOut(BaseModel):
    id: str
    actor_name: str | None
    action: str
    resource_type: str
    resource_id: str | None
    created_at: datetime


class DashboardStatsResponse(BaseModel):
    role: str
    students_total: int
    teachers_total: int
    admins_total: int
    courses_total: int
    pending_requests: int
    processed_requests: int
    total_requests: int
    unread_notifications: int
    online_clients: int
    requests_by_status: dict[str, int]
    recent_activity: list[ActivityItemOut]


class ServiceBreakdownItem(BaseModel):
    service_id: str
    service_code: str
    service_title: str
    category: str
    total: int
    pending: int
    approved_or_issued: int
    rejected: int


class RequestsReportResponse(BaseModel):
    total_requests: int
    by_status: dict[str, int]
    by_priority: dict[str, int]
    by_service: list[ServiceBreakdownItem]


class SearchHitOut(BaseModel):
    id: str
    entity_type: str
    title: str
    subtitle: str
    route_hint: str


class SearchResponse(BaseModel):
    query: str
    users: list[SearchHitOut]
    courses: list[SearchHitOut]
    requests: list[SearchHitOut]
    announcements: list[SearchHitOut]
