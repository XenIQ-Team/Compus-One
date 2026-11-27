"""Notifications and announcements endpoints (M12)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.schemas.common import MessageResponse
from app.schemas.comms import (
    AnnouncementCreate,
    AnnouncementOut,
    NotificationBroadcastRequest,
    NotificationBroadcastResponse,
    NotificationListResponse,
    NotificationOut,
)
from app.security.dependencies import AuthContext, get_current_auth, get_db, require_roles
from app.services import notification_service

router = APIRouter(tags=["communications"])


@router.get("/notifications", response_model=NotificationListResponse)
def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    return notification_service.list_notifications(db, auth=auth, unread_only=unread_only, limit=limit)


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> NotificationOut:
    return notification_service.mark_notification_read(db, notification_id=notification_id, auth=auth)


@router.post("/notifications/read-all", response_model=MessageResponse)
def mark_all_notifications_read(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> MessageResponse:
    count = notification_service.mark_all_notifications_read(db, auth=auth)
    return MessageResponse(message=f"Marked {count} notification(s) as read.")


@router.post(
    "/notifications/broadcast",
    response_model=NotificationBroadcastResponse,
    status_code=status.HTTP_201_CREATED,
)
def broadcast_notification(
    payload: NotificationBroadcastRequest,
    auth: AuthContext = Depends(require_roles("teacher", "admin", "super_admin")),
    db: Session = Depends(get_db),
) -> NotificationBroadcastResponse:
    return notification_service.broadcast_notification(db, payload=payload, auth=auth)


@router.get("/announcements", response_model=list[AnnouncementOut])
def list_announcements(
    limit: int = Query(default=50, ge=1, le=200),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[AnnouncementOut]:
    return notification_service.list_announcements(db, auth=auth, limit=limit)


@router.post("/announcements", response_model=AnnouncementOut, status_code=status.HTTP_201_CREATED)
def create_announcement(
    payload: AnnouncementCreate,
    auth: AuthContext = Depends(require_roles("teacher", "admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AnnouncementOut:
    return notification_service.create_announcement(db, payload=payload, auth=auth)


@router.post("/announcements/{announcement_id}/read", response_model=MessageResponse)
def mark_announcement_read(
    announcement_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> MessageResponse:
    notification_service.mark_announcement_read(db, announcement_id=announcement_id, auth=auth)
    return MessageResponse(message="Announcement marked as read.")
