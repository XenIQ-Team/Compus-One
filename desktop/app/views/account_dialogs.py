"""Account profile inspection/editing and password change dialogs."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QGridLayout, QLabel, QLineEdit, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import CampusDialog, CampusField, CampusInput, CampusSelect
from app.state import SessionState


class ProfileDialog(CampusDialog):
    """View and update own profile (phone and theme preference)."""

    def __init__(
        self,
        session: SessionState,
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        on_updated,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title="My Account Profile",
            subtitle="Inspect your institutional account and update contact preferences.",
            submit_text="Save Changes",
            min_width=460,
            parent=parent,
        )
        self.api_client = api_client
        self.runner = runner
        self.on_updated = on_updated
        self.toast_cb = toast_cb

        user = session.user or {}
        grid = QGridLayout()
        grid.setSpacing(8)
        for row_idx, (k, v) in enumerate(
            [
                ("Full Name", str(user.get("full_name", "—"))),
                ("Institutional ID", str(user.get("institutional_id", "—"))),
                ("Email", str(user.get("email", "—"))),
                ("Role", str(user.get("role", "—"))),
                ("Status", str(user.get("status", "—"))),
                ("Last Login", str(user.get("last_login_at") or "—")),
            ]
        ):
            kl = QLabel(k)
            kl.setProperty("role", "muted")
            vl = QLabel(v)
            vl.setProperty("role", "mono")
            grid.addWidget(kl, row_idx, 0)
            grid.addWidget(vl, row_idx, 1)
        self.body_layout.addLayout(grid)

        self.phone_input = CampusInput(placeholder="+1 555 0100")
        self.phone_input.setText(str(user.get("phone") or ""))
        self.body_layout.addWidget(CampusField("Phone", control=self.phone_input))

        self.theme_select = CampusSelect()
        self.theme_select.set_items([("System", "system"), ("Light", "light"), ("Dark", "dark")])
        self.theme_select.set_current_data(str(user.get("preferred_theme") or "system"))
        self.body_layout.addWidget(CampusField("Preferred Theme", control=self.theme_select))

        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_save)

    def _on_save(self) -> None:
        self.error_banner.clear()
        self.submit_btn.setEnabled(False)
        payload = {
            "phone": self.phone_input.text().strip() or None,
            "preferred_theme": str(self.theme_select.currentData()),
        }

        def _ok(updated: dict[str, Any]) -> None:
            self.submit_btn.setEnabled(True)
            self.toast_cb("Profile updated.", "success")
            self.on_updated(updated)
            self.accept()

        def _err(exc: Exception) -> None:
            self.submit_btn.setEnabled(True)
            self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=False)

        self.runner.submit(lambda: self.api_client.update_profile(payload), _ok, _err)


class ChangePasswordDialog(CampusDialog):
    """Change authenticated account password via POST /api/v1/auth/change-password."""

    def __init__(
        self,
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title="Change Password",
            subtitle="Updating your password revokes all existing sessions; you will be asked to sign in again.",
            submit_text="Update Password",
            min_width=420,
            parent=parent,
        )
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb

        self.cur_pw = CampusInput()
        self.cur_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_pw = CampusInput()
        self.new_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.cfm_pw = CampusInput()
        self.cfm_pw.setEchoMode(QLineEdit.EchoMode.Password)

        self.cur_field = CampusField("Current Password", control=self.cur_pw)
        self.new_field = CampusField("New Password", control=self.new_pw)
        self.cfm_field = CampusField("Confirm New Password", control=self.cfm_pw)
        self.body_layout.addWidget(self.cur_field)
        self.body_layout.addWidget(self.new_field)
        self.body_layout.addWidget(self.cfm_field)

        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_submit)

    def _on_submit(self) -> None:
        self.error_banner.clear()
        cur = self.cur_pw.text()
        new = self.new_pw.text()
        cfm = self.cfm_pw.text()
        if not cur:
            self.cur_field.set_error("Enter your current password.")
            return
        self.cur_field.set_error(None)
        if len(new) < 8:
            self.new_field.set_error("New password must be at least 8 characters.")
            return
        self.new_field.set_error(None)
        if new != cfm:
            self.cfm_field.set_error("Passwords do not match.")
            return
        self.cfm_field.set_error(None)

        self.submit_btn.setEnabled(False)

        def _ok(_res: dict[str, Any]) -> None:
            self.submit_btn.setEnabled(True)
            self.toast_cb("Password updated successfully.", "success")
            self.accept()

        def _err(exc: Exception) -> None:
            self.submit_btn.setEnabled(True)
            self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=False)

        self.runner.submit(lambda: self.api_client.change_password(cur, new), _ok, _err)
