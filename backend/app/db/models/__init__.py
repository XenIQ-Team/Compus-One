"""ORM model registry exported for SQLAlchemy metadata and Alembic."""

from app.db.models.academics import (
    AcademicProgram,
    AcademicTerm,
    AdminProfile,
    Course,
    Department,
    Enrollment,
    Faculty,
    StudentProfile,
    TeacherAssignment,
    TeacherProfile,
)
from app.db.models.ai import AiModelRun, AiPrediction, PolicyDocument
from app.db.models.comms import Announcement, AnnouncementRead, Message, Notification
from app.db.models.identity import ClientSession, Permission, RefreshToken, RevokedAccessToken, Role, RolePermission, User
from app.db.models.paperwork import (
    AdministrativeRequest,
    AdministrativeService,
    Document,
    DocumentTemplate,
    RequestStatusHistory,
)
from app.db.models.system import AuditLog, BackupRecord, IdempotencyRecord, SystemSetting

__all__ = [
    "AcademicProgram",
    "AcademicTerm",
    "AdminProfile",
    "AdministrativeRequest",
    "AdministrativeService",
    "AiModelRun",
    "AiPrediction",
    "Announcement",
    "AnnouncementRead",
    "AuditLog",
    "BackupRecord",
    "ClientSession",
    "Course",
    "Department",
    "Document",
    "DocumentTemplate",
    "Enrollment",
    "Faculty",
    "IdempotencyRecord",
    "Message",
    "Notification",
    "Permission",
    "PolicyDocument",
    "RefreshToken",
    "RequestStatusHistory",
    "RevokedAccessToken",
    "Role",
    "RolePermission",
    "StudentProfile",
    "SystemSetting",
    "TeacherAssignment",
    "TeacherProfile",
    "User",
]
