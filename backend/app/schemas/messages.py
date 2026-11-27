"""Scoped threaded institutional messaging schemas (M12)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class MessageContactOut(BaseModel):
    id: str
    institutional_id: str
    full_name: str
    role: str
    email: str


class MessageOut(BaseModel):
    id: str
    thread_id: str
    request_id: str | None
    sender_id: str
    sender_name: str
    sender_role: str
    recipient_id: str | None
    recipient_name: str | None
    recipient_role: str | None
    body: str
    created_at: datetime
    read_at: datetime | None


class MessageThreadSummaryOut(BaseModel):
    thread_id: str
    request_id: str | None
    request_reference_code: str | None
    counterpart_id: str | None
    counterpart_name: str
    counterpart_role: str
    last_message_body: str
    last_message_at: datetime
    unread_count: int
    message_count: int


class MessageThreadDetailOut(BaseModel):
    thread_id: str
    request_id: str | None
    request_reference_code: str | None
    counterpart_id: str | None
    counterpart_name: str
    counterpart_role: str
    messages: list[MessageOut]


class MessageThreadCreate(BaseModel):
    recipient_id: str
    body: str = Field(min_length=1, max_length=4000)
    request_id: str | None = None


class MessageReplyCreate(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class MessageReadResponse(BaseModel):
    thread_id: str
    marked_count: int
