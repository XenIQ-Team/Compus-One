"""Authenticated Desktop session state holding user identity, role, permissions, and tokens."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SessionState:
    """In-memory authenticated session state synchronized with BackendApiClient."""

    user: dict[str, Any] | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    unread_notifications: int = 0
    _permissions: frozenset[str] = field(default_factory=frozenset, init=False, repr=False)

    def set_token_pair(self, token_pair: dict[str, Any]) -> None:
        self.access_token = str(token_pair["access_token"])
        self.refresh_token = str(token_pair["refresh_token"])
        user = token_pair.get("user")
        if isinstance(user, dict):
            self.set_user(user)

    def set_user(self, user: dict[str, Any]) -> None:
        self.user = user
        perms = user.get("permissions") or []
        self._permissions = frozenset(str(p) for p in perms)

    def clear(self) -> None:
        self.user = None
        self.access_token = None
        self.refresh_token = None
        self.unread_notifications = 0
        self._permissions = frozenset()

    @property
    def is_authenticated(self) -> bool:
        return self.user is not None and bool(self.access_token)

    @property
    def role(self) -> str | None:
        if not self.user:
            return None
        return str(self.user.get("role", "")) or None

    @property
    def user_id(self) -> str | None:
        if not self.user:
            return None
        return str(self.user.get("id", "")) or None

    @property
    def full_name(self) -> str:
        if not self.user:
            return ""
        return str(self.user.get("full_name", ""))

    @property
    def institutional_id(self) -> str:
        if not self.user:
            return ""
        return str(self.user.get("institutional_id", ""))

    @property
    def email(self) -> str:
        if not self.user:
            return ""
        return str(self.user.get("email", ""))

    @property
    def is_super_admin(self) -> bool:
        return self.role == "super_admin"

    @property
    def is_admin_or_above(self) -> bool:
        return self.role in {"admin", "super_admin"}

    @property
    def is_teacher(self) -> bool:
        return self.role == "teacher"

    @property
    def permissions(self) -> frozenset[str]:
        return self._permissions

    def has_permission(self, code: str) -> bool:
        return self.is_super_admin or code in self._permissions
