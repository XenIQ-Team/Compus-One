"""Unified User Lifecycle Management view (Admin: Student/Teacher; Super Admin: all roles)."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusButton,
    CampusCheckbox,
    CampusConfirmDialog,
    CampusDialog,
    CampusEmptyState,
    CampusErrorBanner,
    CampusField,
    CampusInput,
    CampusLoadingState,
    CampusPaginationBar,
    CampusSelect,
    CampusTable,
)
from app.state import SessionState


class _UserFormDialog(CampusDialog):
    def __init__(
        self,
        session: SessionState,
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        existing: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        self.existing = existing
        is_edit = existing is not None
        super().__init__(
            title="Edit User Account" if is_edit else "Create User Account",
            subtitle="Provision or update user identity, role assignment, and status.",
            submit_text="Save Changes" if is_edit else "Create User",
            min_width=480,
            parent=parent,
        )
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb

        self.inst_input = CampusInput(placeholder="STU-2026-001")
        self.name_input = CampusInput(placeholder="Full Name")
        self.email_input = CampusInput(placeholder="user@campusone.local")
        self.phone_input = CampusInput(placeholder="+1 555 0100")
        self.role_select = CampusSelect()
        roles = [("Student", "student"), ("Teacher", "teacher")]
        if session.is_super_admin:
            roles.extend([("Administrator", "admin"), ("Super Administrator", "super_admin")])
        self.role_select.set_items(roles)

        self.status_select = CampusSelect()
        self.status_select.set_items(
            [
                ("Active", "active"),
                ("Pending Activation", "pending_activation"),
                ("Suspended", "suspended"),
            ]
        )

        self.pw_input = CampusInput(placeholder="Min 8 chars, mixed case + digit")
        self.pw_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.must_change_chk = CampusCheckbox("Require password change on next login", checked=not is_edit)

        self.inst_field = CampusField("Institutional ID", control=self.inst_input)
        self.name_field = CampusField("Full Name", control=self.name_input)
        self.email_field = CampusField("Email", control=self.email_input)
        self.pw_field = CampusField("Initial Password", control=self.pw_input)

        if existing is not None:
            self.inst_input.setText(str(existing.get("institutional_id", "")))
            self.inst_input.setReadOnly(True)
            self.name_input.setText(str(existing.get("full_name", "")))
            self.email_input.setText(str(existing.get("email", "")))
            self.phone_input.setText(str(existing.get("phone") or ""))
            self.role_select.set_current_data(str(existing.get("role", "student")))
            self.status_select.set_current_data(str(existing.get("status", "active")))
            self.must_change_chk.setChecked(bool(existing.get("must_change_password", False)))

        self.body_layout.addWidget(self.inst_field)
        self.body_layout.addWidget(self.name_field)
        self.body_layout.addWidget(self.email_field)
        self.body_layout.addWidget(CampusField("Phone", control=self.phone_input))
        self.body_layout.addWidget(CampusField("Role", control=self.role_select))
        self.body_layout.addWidget(CampusField("Account Status", control=self.status_select))
        if not is_edit:
            self.body_layout.addWidget(self.pw_field)
        self.body_layout.addWidget(self.must_change_chk)

        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_submit)

    def _on_submit(self) -> None:
        self.error_banner.clear()
        name = self.name_input.text().strip()
        email = self.email_input.text().strip()
        inst = self.inst_input.text().strip()
        pw = self.pw_input.text()
        valid = True
        if len(name) < 2:
            self.name_field.set_error("Enter at least 2 characters.")
            valid = False
        else:
            self.name_field.set_error(None)
        if "@" not in email:
            self.email_field.set_error("Enter a valid institutional email.")
            valid = False
        else:
            self.email_field.set_error(None)
        if self.existing is None:
            if len(inst) < 2:
                self.inst_field.set_error("Institutional ID is required.")
                valid = False
            else:
                self.inst_field.set_error(None)
            if len(pw) < 8:
                self.pw_field.set_error("Password must be at least 8 characters.")
                valid = False
            else:
                self.pw_field.set_error(None)
        if not valid:
            return

        self.submit_btn.setEnabled(False)
        if self.existing is None:
            payload = {
                "institutional_id": inst,
                "email": email,
                "full_name": name,
                "role": str(self.role_select.currentData()),
                "password": pw,
                "status": str(self.status_select.currentData()),
                "must_change_password": self.must_change_chk.isChecked(),
                "phone": self.phone_input.text().strip() or None,
            }

            def _do():
                return self.api_client.create_user(payload)
        else:
            uid = str(self.existing["id"])
            payload = {
                "email": email,
                "full_name": name,
                "role": str(self.role_select.currentData()),
                "status": str(self.status_select.currentData()),
                "must_change_password": self.must_change_chk.isChecked(),
                "phone": self.phone_input.text().strip() or None,
            }

            def _do():
                return self.api_client.update_user(uid, payload)

        def _ok(_res: dict[str, Any]) -> None:
            self.submit_btn.setEnabled(True)
            self.toast_cb("User saved.", "success")
            self.accept()

        def _err(exc: Exception) -> None:
            self.submit_btn.setEnabled(True)
            self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=False)

        self.runner.submit(_do, _ok, _err)


class UsersView(QWidget):
    """Searchable, filterable, paginated user management workspace."""

    def __init__(
        self,
        session: SessionState,
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.session = session
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb
        self._page = 1

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        title = QLabel("User Management")
        title.setProperty("role", "title")
        sub = QLabel("Create, search, activate/deactivate, revoke sessions, and manage accounts.")
        sub.setProperty("role", "muted")
        tc.addWidget(title)
        tc.addWidget(sub)
        head.addLayout(tc, 1)

        self.create_btn = CampusButton("New User", variant="solid")
        self.create_btn.clicked.connect(self._on_create)
        self.refresh_btn = CampusButton("Refresh", variant="default")
        self.refresh_btn.clicked.connect(self.refresh)
        head.addWidget(self.refresh_btn)
        head.addWidget(self.create_btn)
        root.addLayout(head)

        filters = QHBoxLayout()
        filters.setSpacing(8)
        self.search_input = CampusInput(placeholder="Search name, ID, or email...")
        self.search_input.returnPressed.connect(self._apply_filters)
        self.role_filter = CampusSelect()
        self.status_filter = CampusSelect()
        self.status_filter.set_items(
            [
                ("All Statuses", ""),
                ("Active", "active"),
                ("Pending Activation", "pending_activation"),
                ("Suspended", "suspended"),
                ("Locked", "locked"),
            ]
        )
        self.filter_btn = CampusButton("Filter", variant="default")
        self.filter_btn.clicked.connect(self._apply_filters)
        filters.addWidget(self.search_input, 2)
        filters.addWidget(self.role_filter, 1)
        filters.addWidget(self.status_filter, 1)
        filters.addWidget(self.filter_btn)
        root.addLayout(filters)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh)
        root.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Loading user directory...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        self.empty = CampusEmptyState("No matching users", "Adjust filters or create a new user account.")
        self.empty.setVisible(False)
        root.addWidget(self.empty)

        self.table = CampusTable(["ID", "Full Name", "Email", "Role", "Status", "Last Login"])
        self.table.itemSelectionChanged.connect(self._sync_action_buttons)
        self.table.row_activated.connect(lambda _: self._on_edit())
        root.addWidget(self.table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.edit_btn = CampusButton("Edit User", variant="default")
        self.activate_btn = CampusButton("Activate", variant="default")
        self.deactivate_btn = CampusButton("Deactivate", variant="default")
        self.revoke_btn = CampusButton("Revoke Sessions", variant="default")
        self.delete_btn = CampusButton("Delete User", variant="destructive")
        self.edit_btn.clicked.connect(self._on_edit)
        self.activate_btn.clicked.connect(lambda: self._on_set_active(True))
        self.deactivate_btn.clicked.connect(lambda: self._on_set_active(False))
        self.revoke_btn.clicked.connect(self._on_revoke_sessions)
        self.delete_btn.clicked.connect(self._on_delete)
        for b in (self.edit_btn, self.activate_btn, self.deactivate_btn, self.revoke_btn, self.delete_btn):
            actions.addWidget(b)
        actions.addStretch(1)
        root.addLayout(actions)

        self.pagination = CampusPaginationBar()
        self.pagination.page_changed.connect(self._on_page_changed)
        root.addWidget(self.pagination)
        self._sync_action_buttons()

    def _populate_role_filter(self) -> None:
        current = self.role_filter.currentData()
        opts = [("All Roles", ""), ("Student", "student"), ("Teacher", "teacher")]
        if self.session.is_super_admin:
            opts.extend([("Administrator", "admin"), ("Super Administrator", "super_admin")])
        self.role_filter.set_items(opts)
        if current:
            self.role_filter.set_current_data(current)

    def _apply_filters(self) -> None:
        self._page = 1
        self.refresh()

    def _on_page_changed(self, page: int) -> None:
        self._page = page
        self.refresh()

    def refresh(self) -> None:
        if not self.session.is_authenticated:
            return
        self._populate_role_filter()
        self.error_banner.clear()
        self.loading.setVisible(True)
        q = self.search_input.text().strip() or None
        role = str(self.role_filter.currentData() or "") or None
        status_val = str(self.status_filter.currentData() or "") or None

        self.runner.submit(
            lambda: self.api_client.list_users(q=q, role=role, status=status_val, page=self._page, page_size=25),
            self._on_loaded,
            self._on_error,
        )

    def _on_loaded(self, data: dict[str, Any]) -> None:
        self.loading.setVisible(False)
        items: list[dict[str, Any]] = list(data.get("items") or [])
        total = int(data.get("total", 0))
        total_pages = int(data.get("total_pages", 1))
        self.pagination.update_state(int(data.get("page", 1)), total_pages, total)

        if not items:
            self.empty.setVisible(True)
            self.table.set_rows(["ID", "Full Name", "Email", "Role", "Status", "Last Login"], [], [])
        else:
            self.empty.setVisible(False)
            rows = [
                [
                    str(u.get("institutional_id", "")),
                    str(u.get("full_name", "")),
                    str(u.get("email", "")),
                    str(u.get("role", "")),
                    str(u.get("status", "")),
                    str(u.get("last_login_at") or "Never")[:19].replace("T", " "),
                ]
                for u in items
            ]
            self.table.set_rows(["ID", "Full Name", "Email", "Role", "Status", "Last Login"], rows, items)
        self._sync_action_buttons()

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

    def _sync_action_buttons(self) -> None:
        selected = self.table.selected_row_data() is not None
        for b in (self.edit_btn, self.activate_btn, self.deactivate_btn, self.revoke_btn, self.delete_btn):
            b.setEnabled(selected)

    def _on_create(self) -> None:
        dlg = _UserFormDialog(self.session, self.api_client, self.runner, self.toast_cb, parent=self)
        if dlg.exec():
            self.refresh()

    def _on_edit(self) -> None:
        user = self.table.selected_row_data()
        if not user:
            return
        dlg = _UserFormDialog(self.session, self.api_client, self.runner, self.toast_cb, existing=user, parent=self)
        if dlg.exec():
            self.refresh()

    def _on_set_active(self, active: bool) -> None:
        user = self.table.selected_row_data()
        if not user:
            return
        uid = str(user["id"])

        def _do():
            return self.api_client.activate_user(uid) if active else self.api_client.deactivate_user(uid)

        self.runner.submit(
            _do,
            lambda _: (self.toast_cb("Account status updated.", "success"), self.refresh()),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), show_retry=False),
        )

    def _on_revoke_sessions(self) -> None:
        user = self.table.selected_row_data()
        if not user:
            return
        uid = str(user["id"])
        self.runner.submit(
            lambda: self.api_client.revoke_user_sessions(uid),
            lambda _: self.toast_cb("All user refresh sessions revoked.", "info"),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), show_retry=False),
        )

    def _on_delete(self) -> None:
        user = self.table.selected_row_data()
        if not user:
            return
        cfm = CampusConfirmDialog(
            "Delete User Account",
            f"Permanently delete {user.get('full_name')} ({user.get('institutional_id')})?",
            confirm_text="Delete",
            destructive=True,
            parent=self,
        )
        if not cfm.exec():
            return
        uid = str(user["id"])
        self.runner.submit(
            lambda: self.api_client.delete_user(uid),
            lambda _: (self.toast_cb("User deleted.", "success"), self.refresh()),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), show_retry=False),
        )
