"""Teacher record endpoints with self & admin scope enforcement (M05)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.schemas.users import TeacherProfileInput, TeacherRecordOut
from app.security.dependencies import AuthContext, get_current_auth, get_db, require_roles
from app.services import academic_service

router = APIRouter(prefix="/teachers", tags=["teachers"])


@router.get("", response_model=list[TeacherRecordOut])
def list_teachers(
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> list[TeacherRecordOut]:
    return academic_service.list_teachers(db, auth=auth)


@router.get("/me", response_model=TeacherRecordOut)
def get_my_teacher_record(
    auth: AuthContext = Depends(require_roles("teacher")),
    db: Session = Depends(get_db),
) -> TeacherRecordOut:
    return academic_service.get_teacher_record(db, teacher_user_id=auth.user.id, auth=auth)


@router.get("/{user_id}", response_model=TeacherRecordOut)
def get_teacher_record(
    user_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> TeacherRecordOut:
    return academic_service.get_teacher_record(db, teacher_user_id=user_id, auth=auth)


@router.put("/{user_id}", response_model=TeacherRecordOut)
def upsert_teacher_profile(
    user_id: str,
    payload: TeacherProfileInput,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> TeacherRecordOut:
    return academic_service.upsert_teacher_profile(db, teacher_user_id=user_id, payload=payload, auth=auth)
