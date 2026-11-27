"""Dashboard statistics, reporting breakdowns, and CSV export endpoints (M15)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.schemas.reports import DashboardStatsResponse, RequestsReportResponse
from app.security.dependencies import AuthContext, get_db, require_roles
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/dashboard", response_model=DashboardStatsResponse)
def get_dashboard(
    auth: AuthContext = Depends(require_roles("student", "teacher", "admin", "super_admin")),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    return report_service.get_dashboard_stats(db, auth=auth)


@router.get("/requests", response_model=RequestsReportResponse)
def get_requests_report(
    _auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> RequestsReportResponse:
    return report_service.get_requests_report(db)


@router.get("/export", response_class=PlainTextResponse)
def export_report_csv(
    kind: Literal["requests", "users"] = Query(default="requests"),
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    csv_body = report_service.export_report_csv(db, kind=kind, auth=auth)
    return PlainTextResponse(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="campus_one_{kind}_report.csv"'},
    )
