"""Local CPU AI endpoints (strictly advisory, zero autonomous decision authority)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.schemas.ai import (
    AiModelRunOut,
    AiRetrainRequest,
    AiRetrainResponse,
    AiSearchResponse,
    AiStatusOut,
    DocumentAnalysisOut,
    PolicyDocumentCreate,
    PolicyDocumentOut,
    PolicyDocumentUpdate,
    RequestCompletenessOut,
    RequestTriageOut,
)
from app.schemas.common import MessageResponse
from app.security.dependencies import AuthContext, get_current_auth, get_db, require_roles
from app.services import ai_service

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status", response_model=AiStatusOut)
def get_ai_status(
    request: Request,
    _auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> AiStatusOut:
    return ai_service.get_ai_status(db, settings=request.app.state.settings)


@router.get("/models/runs", response_model=list[AiModelRunOut])
def list_model_runs(
    _auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> list[AiModelRunOut]:
    return ai_service.list_model_runs(db)


@router.post("/models/retrain", response_model=AiRetrainResponse, status_code=status.HTTP_201_CREATED)
def retrain_models(
    payload: AiRetrainRequest,
    request: Request,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> AiRetrainResponse:
    return ai_service.retrain_models(
        db,
        models=payload.models,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.post("/models/runs/{run_id}/activate", response_model=AiModelRunOut)
def activate_model_run(
    run_id: str,
    request: Request,
    auth: AuthContext = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> AiModelRunOut:
    return ai_service.activate_model_run(
        db,
        run_id=run_id,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.post("/triage/{request_id}", response_model=RequestTriageOut)
def triage_request(
    request_id: str,
    request: Request,
    auth: AuthContext = Depends(require_roles("teacher", "admin", "super_admin")),
    db: Session = Depends(get_db),
) -> RequestTriageOut:
    return ai_service.triage_request(
        db,
        request_id=request_id,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.post("/requests/{request_id}/completeness", response_model=RequestCompletenessOut)
def check_request_completeness(
    request_id: str,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> RequestCompletenessOut:
    return ai_service.check_request_completeness(
        db,
        request_id=request_id,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.post("/documents/{document_id}/analyze", response_model=DocumentAnalysisOut)
def analyze_document(
    document_id: str,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> DocumentAnalysisOut:
    return ai_service.analyze_document(
        db,
        document_id=document_id,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.get("/search", response_model=AiSearchResponse)
def intelligent_search(
    request: Request,
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=10, ge=1, le=30),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> AiSearchResponse:
    return ai_service.intelligent_search(
        db,
        query=q,
        limit=limit,
        auth=auth,
        settings=request.app.state.settings,
    )


@router.get("/policies", response_model=list[PolicyDocumentOut])
def list_policies(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[PolicyDocumentOut]:
    return ai_service.list_policies(db, auth=auth)


@router.post("/policies", response_model=PolicyDocumentOut, status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: PolicyDocumentCreate,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> PolicyDocumentOut:
    return ai_service.create_policy(db, payload=payload, auth=auth)


@router.patch("/policies/{policy_id}", response_model=PolicyDocumentOut)
def update_policy(
    policy_id: str,
    payload: PolicyDocumentUpdate,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> PolicyDocumentOut:
    return ai_service.update_policy(db, policy_id=policy_id, payload=payload, auth=auth)


@router.delete("/policies/{policy_id}", response_model=MessageResponse)
def delete_policy(
    policy_id: str,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    ai_service.delete_policy(db, policy_id=policy_id, auth=auth)
    return MessageResponse(message="Policy document deleted.")
