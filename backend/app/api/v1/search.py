"""Unified role-scoped global search endpoint (M14)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.schemas.reports import SearchResponse
from app.security.dependencies import AuthContext, get_current_auth, get_db
from app.services import report_service

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResponse)
def global_search(
    q: str = Query(min_length=1, max_length=120),
    limit: int = Query(default=10, ge=1, le=50),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> SearchResponse:
    return report_service.unified_search(db, query=q, auth=auth, limit=limit)
