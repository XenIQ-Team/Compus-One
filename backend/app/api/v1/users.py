"""User lifecycle, search, filtering, pagination, and activation endpoints (M02)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.users import UserCreateRequest, UserOut, UserUpdateRequest
from app.security.dependencies import AuthContext, get_db, require_roles
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=PaginatedResponse[UserOut])
def list_users(
    q: str | None = Query(default=None, max_length=120),
    role: str | None = Query(default=None, max_length=32),
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserOut]:
    return user_service.list_users(
        db,
        auth=auth,
        q=q,
        role=role,
        status=status_filter,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    return user_service.create_user(db, payload=payload, auth=auth)


@router.get("/{user_id}", response_model=UserOut)
def get_user(
    user_id: str,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    return user_service.get_user_by_id(db, user_id=user_id, auth=auth)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    return user_service.update_user(db, user_id=user_id, payload=payload, auth=auth)


@router.post("/{user_id}/activate", response_model=UserOut)
def activate_user(
    user_id: str,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    return user_service.set_user_activation(db, user_id=user_id, active=True, auth=auth)


@router.post("/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(
    user_id: str,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    return user_service.set_user_activation(db, user_id=user_id, active=False, auth=auth)


@router.post("/{user_id}/revoke-sessions", response_model=MessageResponse)
def revoke_sessions(
    user_id: str,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    user_service.revoke_user_sessions(db, user_id=user_id, auth=auth)
    return MessageResponse(message="All user sessions revoked.")


@router.delete("/{user_id}", response_model=MessageResponse)
def delete_user(
    user_id: str,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    user_service.delete_user(db, user_id=user_id, auth=auth)
    return MessageResponse(message="User deleted.")
