"""Scoped threaded institutional messaging endpoints (M12)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.schemas.messages import (
    MessageContactOut,
    MessageOut,
    MessageReadResponse,
    MessageReplyCreate,
    MessageThreadCreate,
    MessageThreadDetailOut,
    MessageThreadSummaryOut,
)
from app.security.dependencies import AuthContext, get_current_auth, get_db
from app.services import message_service

router = APIRouter(prefix="/messages", tags=["messages"])


@router.get("/contacts", response_model=list[MessageContactOut])
def list_message_contacts(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[MessageContactOut]:
    return message_service.list_contacts(db, auth=auth)


@router.get("/threads", response_model=list[MessageThreadSummaryOut])
def list_message_threads(
    limit: int = Query(default=50, ge=1, le=200),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[MessageThreadSummaryOut]:
    return message_service.list_threads(db, auth=auth, limit=limit)


@router.post("/threads", response_model=MessageThreadDetailOut, status_code=status.HTTP_201_CREATED)
def create_message_thread(
    payload: MessageThreadCreate,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> MessageThreadDetailOut:
    return message_service.create_thread(db, payload=payload, auth=auth)


@router.get("/threads/{thread_id}", response_model=MessageThreadDetailOut)
def get_message_thread(
    thread_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> MessageThreadDetailOut:
    return message_service.get_thread_detail(db, thread_id=thread_id, auth=auth)


@router.post("/threads/{thread_id}/reply", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
def reply_message_thread(
    thread_id: str,
    payload: MessageReplyCreate,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> MessageOut:
    return message_service.reply_to_thread(db, thread_id=thread_id, payload=payload, auth=auth)


@router.post("/threads/{thread_id}/read", response_model=MessageReadResponse)
def mark_message_thread_read(
    thread_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> MessageReadResponse:
    return message_service.mark_thread_read(db, thread_id=thread_id, auth=auth)
