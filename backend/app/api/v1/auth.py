"""Authentication, bootstrap, registration, token lifecycle, and profile endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.schemas.auth import (
    AuthUserSummary,
    BootstrapRequest,
    ChangePasswordRequest,
    HeartbeatRequest,
    LoginRequest,
    LogoutRequest,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
)
from app.schemas.common import MessageResponse
from app.schemas.users import UserOut
from app.security.dependencies import AuthContext, get_client_ip, get_current_auth, get_db
from app.services import auth_service, user_service

router = APIRouter(tags=["auth"])


@router.post("/auth/bootstrap", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
def bootstrap_super_admin(
    payload: BootstrapRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    """Provision the initial Super Administrator before institutional setup completes."""
    return auth_service.bootstrap_super_admin(
        db,
        payload=payload,
        settings=request.app.state.settings,
        jwt_secret=request.app.state.jwt_secret,
        ip_address=get_client_ip(request),
    )


@router.post("/auth/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_student(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserOut:
    """Student self-registration workflow when authorized by institutional settings."""
    user = auth_service.register_student(db, payload=payload, ip_address=get_client_ip(request))
    return user_service.to_user_out(user)


@router.post("/auth/login", response_model=TokenPairResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    """Authenticate by email or institutional ID and issue JWT + rotating refresh token."""
    return auth_service.login(
        db,
        payload=payload,
        settings=request.app.state.settings,
        jwt_secret=request.app.state.jwt_secret,
        ip_address=get_client_ip(request),
    )


@router.post("/auth/refresh", response_model=TokenPairResponse)
def refresh(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    """Rotate refresh token and issue a fresh token pair."""
    return auth_service.refresh_session(
        db,
        raw_refresh_token=payload.refresh_token,
        settings=request.app.state.settings,
        jwt_secret=request.app.state.jwt_secret,
        ip_address=get_client_ip(request),
    )


@router.post("/auth/logout", response_model=MessageResponse)
def logout(
    payload: LogoutRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Revoke refresh token family and mark client session offline."""
    auth_service.logout(
        db,
        user_id=auth.user.id,
        raw_refresh_token=payload.refresh_token,
        device_id=payload.device_id,
        token_jti=auth.token_jti,
        token_exp=auth.token_exp,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(message="Logged out successfully.")


@router.post("/auth/heartbeat", response_model=MessageResponse)
def heartbeat(
    payload: HeartbeatRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Update active client session telemetry."""
    auth_service.record_heartbeat(
        db,
        user_id=auth.user.id,
        payload=payload,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(message="Heartbeat recorded.")


@router.post("/auth/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Verify current password, update Argon2id hash, and revoke existing refresh tokens."""
    auth_service.change_password(
        db,
        user=auth.user,
        payload=payload,
        ip_address=auth.ip_address,
    )
    return MessageResponse(message="Password updated successfully.")


@router.get("/auth/me", response_model=AuthUserSummary)
def get_me(auth: AuthContext = Depends(get_current_auth)) -> AuthUserSummary:
    """Return the authenticated caller's profile, role, and resolved permissions."""
    return AuthUserSummary(
        id=auth.user.id,
        institutional_id=auth.user.institutional_id,
        email=auth.user.email,
        full_name=auth.user.full_name,
        role=auth.role_slug,
        status=auth.user.status,
        must_change_password=auth.user.must_change_password,
        phone=auth.user.phone,
        preferred_theme=auth.user.preferred_theme,
        permissions=sorted(auth.permissions),
        last_login_at=auth.user.last_login_at,
    )


@router.get("/profile", response_model=AuthUserSummary)
def get_profile(auth: AuthContext = Depends(get_current_auth)) -> AuthUserSummary:
    """Alias for viewing own profile summary."""
    return get_me(auth)


@router.patch("/profile", response_model=AuthUserSummary)
def update_profile(
    payload: ProfileUpdateRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> AuthUserSummary:
    """Update own non-privileged profile fields (phone and theme preference)."""
    return user_service.update_self_profile(db, auth=auth, payload=payload)
