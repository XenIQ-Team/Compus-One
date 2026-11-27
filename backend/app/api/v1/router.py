"""Aggregated v1 API router."""

from fastapi import APIRouter

from app.api.v1 import (
    academics,
    admins,
    ai,
    audit,
    auth,
    documents,
    messages,
    notifications,
    reports,
    requests,
    roles,
    search,
    settings,
    students,
    sync,
    system,
    teachers,
    users,
)

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(system.router)
api_v1_router.include_router(sync.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(roles.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(students.router)
api_v1_router.include_router(teachers.router)
api_v1_router.include_router(admins.router)
api_v1_router.include_router(academics.router)
api_v1_router.include_router(requests.router)
api_v1_router.include_router(documents.router)
api_v1_router.include_router(ai.router)
api_v1_router.include_router(notifications.router)
api_v1_router.include_router(messages.router)
api_v1_router.include_router(reports.router)
api_v1_router.include_router(search.router)
api_v1_router.include_router(settings.router)
api_v1_router.include_router(audit.router)
