"""Student record endpoints with strict self-only & teacher course-scope isolation (M04)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.schemas.users import StudentProfileInput, StudentRecordOut
from app.security.dependencies import AuthContext, get_current_auth, get_db, require_roles
from app.services import academic_service

router = APIRouter(prefix="/students", tags=["students"])


@router.get("", response_model=list[StudentRecordOut])
def list_students(
    auth: AuthContext = Depends(require_roles("teacher", "admin", "super_admin")),
    db: Session = Depends(get_db),
) -> list[StudentRecordOut]:
    return academic_service.list_scoped_students(db, auth=auth)


@router.get("/me", response_model=StudentRecordOut)
def get_my_student_record(
    auth: AuthContext = Depends(require_roles("student")),
    db: Session = Depends(get_db),
) -> StudentRecordOut:
    return academic_service.get_student_record(db, student_user_id=auth.user.id, auth=auth)


@router.get("/{user_id}", response_model=StudentRecordOut)
def get_student_record(
    user_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> StudentRecordOut:
    return academic_service.get_student_record(db, student_user_id=user_id, auth=auth)


@router.put("/{user_id}", response_model=StudentRecordOut)
def upsert_student_profile(
    user_id: str,
    payload: StudentProfileInput,
    auth: AuthContext = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> StudentRecordOut:
    return academic_service.upsert_student_profile(db, student_user_id=user_id, payload=payload, auth=auth)
