"""Document templates, administrative services, and paperwork workflow endpoints (M07/M08/M11)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query, Request, status
from sqlalchemy.orm import Session

from app.schemas.common import PaginatedResponse
from app.schemas.requests import (
    AdministrativeServiceCreate,
    AdministrativeServiceOut,
    AdministrativeServiceUpdate,
    DocumentTemplateCreate,
    DocumentTemplateOut,
    DocumentTemplateUpdate,
    RequestCancelInput,
    RequestCreate,
    RequestDetailOut,
    RequestOut,
    RequestResubmitInput,
    RequestTransitionInput,
)
from app.security.dependencies import AuthContext, get_current_auth, get_db, require_roles
from app.services import request_service

router = APIRouter(tags=["paperwork"])


@router.get("/templates", response_model=list[DocumentTemplateOut])
def list_templates(
    _auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[DocumentTemplateOut]:
    return request_service.list_templates(db)


@router.post("/templates", response_model=DocumentTemplateOut, status_code=status.HTTP_201_CREATED)
def create_template(
    payload: DocumentTemplateCreate,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> DocumentTemplateOut:
    return request_service.create_template(db, payload=payload, auth=auth)


@router.patch("/templates/{template_id}", response_model=DocumentTemplateOut)
def update_template(
    template_id: str,
    payload: DocumentTemplateUpdate,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> DocumentTemplateOut:
    return request_service.update_template(db, template_id=template_id, payload=payload, auth=auth)


@router.get("/services", response_model=list[AdministrativeServiceOut])
def list_services(
    active_only: bool = Query(default=False),
    _auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[AdministrativeServiceOut]:
    return request_service.list_services(db, active_only=active_only)


@router.post("/services", response_model=AdministrativeServiceOut, status_code=status.HTTP_201_CREATED)
def create_service(
    payload: AdministrativeServiceCreate,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdministrativeServiceOut:
    return request_service.create_service(db, payload=payload, auth=auth)


@router.patch("/services/{service_id}", response_model=AdministrativeServiceOut)
def update_service(
    service_id: str,
    payload: AdministrativeServiceUpdate,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AdministrativeServiceOut:
    return request_service.update_service(db, service_id=service_id, payload=payload, auth=auth)


@router.get("/requests", response_model=PaginatedResponse[RequestOut])
def list_requests(
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = Query(default=None),
    service_id: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> PaginatedResponse[RequestOut]:
    return request_service.list_requests(
        db,
        auth=auth,
        status_filter=status_filter,
        priority_filter=priority,
        service_id=service_id,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.post("/requests", response_model=RequestDetailOut, status_code=status.HTTP_201_CREATED)
def create_request(
    payload: RequestCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=128),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> RequestDetailOut:
    return request_service.create_request(
        db,
        payload=payload,
        auth=auth,
        idempotency_key=idempotency_key,
    )


@router.get("/requests/{request_id}", response_model=RequestDetailOut)
def get_request(
    request_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> RequestDetailOut:
    return request_service.get_request_detail(db, request_id=request_id, auth=auth)


@router.post("/requests/{request_id}/transition", response_model=RequestDetailOut)
def transition_request(
    request_id: str,
    payload: RequestTransitionInput,
    request: Request,
    auth: AuthContext = Depends(require_roles("teacher", "admin", "super_admin")),
    db: Session = Depends(get_db),
) -> RequestDetailOut:
    return request_service.transition_request(
        db,
        request_id=request_id,
        payload=payload,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.post("/requests/{request_id}/resubmit", response_model=RequestDetailOut)
def resubmit_request(
    request_id: str,
    payload: RequestResubmitInput,
    auth: AuthContext = Depends(require_roles("student")),
    db: Session = Depends(get_db),
) -> RequestDetailOut:
    return request_service.resubmit_request(db, request_id=request_id, payload=payload, auth=auth)


@router.post("/requests/{request_id}/cancel", response_model=RequestDetailOut)
def cancel_request(
    request_id: str,
    payload: RequestCancelInput,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> RequestDetailOut:
    return request_service.cancel_request(db, request_id=request_id, payload=payload, auth=auth)
