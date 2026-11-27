"""Administrative account management and RBAC Role/Permission Governance (Super Admin)."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QTabWidget, QVBoxLayout, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusBadge,
    CampusButton,
    CampusCard,
    CampusCheckbox,
    CampusDialog,
    CampusEmptyState,
    CampusErrorBanner,
    CampusField,
    CampusInput,
    CampusLoadingState,
    CampusSelect,
    CampusSeparator,
    CampusTable,
)
from app.state import SessionState


class _AdminProfileDialog(CampusDialog):
    def __init__(
        self,
        admin_rec: dict[str, Any],
        departments: list[dict[str, Any]],
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        u = admin_rec["user"]
        super().__init__(
            title=f"Administrative Profile — {u.get('full_name')}",
            subtitle=f"{u.get('institutional_id')} · Role: {u.get('role')}",
            submit_text="Save Profile",
            min_width=440,
            parent=parent,
        )
        self.user_id = str(u["id"])
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb

        self.staff_input = CampusInput(placeholder="STAFF-100")
        self.staff_input.setText(str(admin_rec.get("staff_number") or u.get("institutional_id") or ""))
        self.unit_input = CampusInput(placeholder="Registrar Office")
        self.unit_input.setText(str(admin_rec.get("office_unit") or "Registrar"))
        self.dept_select = CampusSelect()
        opts: list[tuple[str, Any]] = [("University-Wide (None)", None)] + [
            (f"{d['code']} — {d['name']}", d["id"]) for d in departments
        ]
        self.dept_select.set_items(opts)
        if admin_rec.get("department_id"):
            self.dept_select.set_current_data(admin_rec["department_id"])

        self.body_layout.addWidget(CampusField("Staff Number", control=self.staff_input))
        self.body_layout.addWidget(CampusField("Office Unit", control=self.unit_input))
        self.body_layout.addWidget(CampusField("Department (Optional)", control=self.dept_select))
        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_save)

    def _on_save(self) -> None:
        self.error_banner.clear()
        staff = self.staff_input.text().strip()
        unit = self.unit_input.text().strip()
        if len(staff) < 2 or len(unit) < 2:
            self.error_banner.show_error("Staff number and office unit are required.", show_retry=False)
            return
        payload = {"staff_number": staff, "office_unit": unit, "department_id": self.dept_select.currentData()}
        self.submit_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.upsert_admin_profile(self.user_id, payload),
            lambda _: (self.submit_btn.setEnabled(True), self.toast_cb("Admin profile updated.", "success"), self.accept()),
            lambda e: (
                self.submit_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), show_retry=False),
            ),
        )


class _NewAdminDialog(CampusDialog):
    def __init__(
        self,
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title="Provision Administrative Account",
            subtitle="Create a new Administrator or Super Administrator with linked staff profile.",
            submit_text="Provision Account",
            min_width=460,
            parent=parent,
        )
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb

        self.inst_input = CampusInput(placeholder="ADM-2026-001")
        self.name_input = CampusInput(placeholder="Administrator Full Name")
        self.email_input = CampusInput(placeholder="admin@campusone.local")
        self.role_select = CampusSelect()
        self.role_select.set_items([("Administrator", "admin"), ("Super Administrator", "super_admin")])
        self.staff_input = CampusInput(placeholder="STAFF-200")
        self.unit_input = CampusInput(placeholder="Student Affairs & Registrar")
        self.pw_input = CampusInput(placeholder="Initial Password (min 8 chars)")
        self.pw_input.setEchoMode(QLineEdit.EchoMode.Password)

        for lbl, ctrl in (
            ("Institutional ID", self.inst_input),
            ("Full Name", self.name_input),
            ("Email", self.email_input),
            ("Role", self.role_select),
            ("Staff Number", self.staff_input),
            ("Office Unit", self.unit_input),
            ("Initial Password", self.pw_input),
        ):
            self.body_layout.addWidget(CampusField(lbl, control=ctrl))

        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_submit)

    def _on_submit(self) -> None:
        self.error_banner.clear()
        inst = self.inst_input.text().strip()
        name = self.name_input.text().strip()
        email = self.email_input.text().strip()
        staff = self.staff_input.text().strip() or inst
        unit = self.unit_input.text().strip() or "Central Administration"
        pw = self.pw_input.text()
        if len(inst) < 2 or len(name) < 2 or "@" not in email or len(pw) < 8:
            self.error_banner.show_error("Provide valid ID, name, email, and >=8 char password.", show_retry=False)
            return
        payload = {
            "institutional_id": inst,
            "full_name": name,
            "email": email,
            "role": str(self.role_select.currentData()),
            "password": pw,
            "status": "active",
            "must_change_password": True,
            "admin_profile": {"staff_number": staff, "office_unit": unit},
        }
        self.submit_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.create_user(payload),
            lambda _: (
                self.submit_btn.setEnabled(True),
                self.toast_cb("Administrative account provisioned.", "success"),
                self.accept(),
            ),
            lambda e: (
                self.submit_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), show_retry=False),
            ),
        )


class AdminsRolesView(QWidget):
    """Super Admin workspace for Administrative accounts & RBAC permission matrices."""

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
        self._admins: list[dict[str, Any]] = []
        self._depts: list[dict[str, Any]] = []
        self._roles: list[dict[str, Any]] = []
        self._permissions: list[dict[str, Any]] = []
        self._perm_checkboxes: dict[str, CampusCheckbox] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        title = QLabel("Administrators & RBAC Governance")
        title.setProperty("role", "title")
        sub = QLabel("Provision administrative accounts and manage granular server-enforced role permissions.")
        sub.setProperty("role", "muted")
        tc.addWidget(title)
        tc.addWidget(sub)
        head.addLayout(tc, 1)
        self.refresh_btn = CampusButton("Refresh", variant="default")
        self.refresh_btn.clicked.connect(self.refresh)
        head.addWidget(self.refresh_btn)
        root.addLayout(head)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh)
        root.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Loading governance data...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        self.tabs = QTabWidget()
        self.tabs.setProperty("data-slot", "tabs")

        # Tab 1: Admins
        admins_tab = QWidget()
        al = QVBoxLayout(admins_tab)
        al.setSpacing(10)
        ab = QHBoxLayout()
        self.new_admin_btn = CampusButton("Provision Admin", variant="solid")
        self.new_admin_btn.clicked.connect(self._on_new_admin)
        self.edit_admin_btn = CampusButton("Edit Staff Profile", variant="default")
        self.edit_admin_btn.clicked.connect(self._on_edit_admin)
        self.edit_admin_btn.setEnabled(False)
        ab.addWidget(self.new_admin_btn)
        ab.addWidget(self.edit_admin_btn)
        ab.addStretch(1)
        al.addLayout(ab)

        self.admins_empty = CampusEmptyState("No administrative accounts", "Provision administrators here.")
        self.admins_empty.setVisible(False)
        al.addWidget(self.admins_empty)

        self.admins_table = CampusTable(["Inst. ID", "Full Name", "Email", "Role", "Staff No.", "Office Unit", "Status"])
        self.admins_table.itemSelectionChanged.connect(
            lambda: self.edit_admin_btn.setEnabled(self.admins_table.selected_row_data() is not None)
        )
        al.addWidget(self.admins_table, 1)
        self.tabs.addTab(admins_tab, "Administrative Accounts")

        # Tab 2: Roles & Permissions
        roles_tab = QWidget()
        rl = QVBoxLayout(roles_tab)
        rl.setSpacing(12)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)
        self.role_select = CampusSelect()
        self.role_select.currentIndexChanged.connect(self._on_role_selected)
        self.role_badge = CampusBadge("System Role", tone="neutral")
        self.save_perms_btn = CampusButton("Save Role Permissions", variant="solid")
        self.save_perms_btn.clicked.connect(self._on_save_permissions)
        top_bar.addWidget(QLabel("Target Role:"))
        top_bar.addWidget(self.role_select, 1)
        top_bar.addWidget(self.role_badge)
        top_bar.addWidget(self.save_perms_btn)
        rl.addLayout(top_bar)
        rl.addWidget(CampusSeparator())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.perm_container = CampusCard()
        self.perm_grid = QGridLayout()
        self.perm_grid.setSpacing(8)
        self.perm_container.body_layout.addLayout(self.perm_grid)
        self.perm_container.body_layout.addStretch(1)
        scroll.setWidget(self.perm_container)
        rl.addWidget(scroll, 1)

        self.tabs.addTab(roles_tab, "Roles & Permissions")
        root.addWidget(self.tabs, 1)

    def refresh(self) -> None:
        if not self.session.is_authenticated or not self.session.is_super_admin:
            return
        self.error_banner.clear()
        self.loading.setVisible(True)

        def _fetch():
            return (
                self.api_client.list_admins(),
                self.api_client.list_departments(),
                self.api_client.list_roles(),
                self.api_client.list_permissions(),
            )

        self.runner.submit(_fetch, self._on_loaded, self._on_error)

    def _on_loaded(self, res: tuple[list, list, list, list]) -> None:
        self._admins, self._depts, self._roles, self._permissions = res
        self.loading.setVisible(False)

        if not self._admins:
            self.admins_empty.setVisible(True)
            self.admins_table.set_rows(["Inst. ID", "Full Name", "Email", "Role", "Staff No.", "Office Unit", "Status"], [], [])
        else:
            self.admins_empty.setVisible(False)
            rows = [
                [
                    str(a["user"].get("institutional_id", "")),
                    str(a["user"].get("full_name", "")),
                    str(a["user"].get("email", "")),
                    str(a["user"].get("role", "")),
                    str(a.get("staff_number") or "—"),
                    str(a.get("office_unit") or "—"),
                    str(a["user"].get("status", "")),
                ]
                for a in self._admins
            ]
            self.admins_table.set_rows(
                ["Inst. ID", "Full Name", "Email", "Role", "Staff No.", "Office Unit", "Status"],
                rows,
                self._admins,
            )

        self._rebuild_permissions_grid()
        prev_role = self.role_select.currentData()
        self.role_select.blockSignals(True)
        self.role_select.set_items([(f"{r['display_name']} ({r['slug']})", r["id"]) for r in self._roles])
        if prev_role:
            self.role_select.set_current_data(prev_role)
        self.role_select.blockSignals(False)
        self._on_role_selected()

    def _rebuild_permissions_grid(self) -> None:
        while self.perm_grid.count():
            item = self.perm_grid.takeAt(0)
            w = item.widget() if item else None
            if w:
                w.deleteLater()
        self._perm_checkboxes.clear()

        for idx, perm in enumerate(self._permissions):
            code = str(perm.get("code", ""))
            desc = str(perm.get("description", ""))
            chk = CampusCheckbox(f"{code}  [{perm.get('module_id', '')}]")
            chk.setToolTip(desc)
            self._perm_checkboxes[code] = chk
            self.perm_grid.addWidget(chk, idx // 2, idx % 2)

    def _on_role_selected(self) -> None:
        role_id = self.role_select.currentData()
        role = next((r for r in self._roles if r["id"] == role_id), None)
        if not role:
            return
        is_super = role.get("slug") == "super_admin"
        self.role_badge.set_tone(
            "Super Admin (Core Protected)" if is_super else f"Role: {role.get('slug')}",
            "info" if is_super else "neutral",
        )
        self.save_perms_btn.setEnabled(not is_super)
        granted = set(role.get("permissions") or [])
        for code, chk in self._perm_checkboxes.items():
            chk.setChecked(code in granted)
            chk.setEnabled(not is_super)

    def _on_save_permissions(self) -> None:
        role_id = self.role_select.currentData()
        if not role_id:
            return
        selected = [code for code, chk in self._perm_checkboxes.items() if chk.isChecked()]
        self.save_perms_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.update_role_permissions(str(role_id), selected),
            lambda _: (
                self.save_perms_btn.setEnabled(True),
                self.toast_cb("Role permissions updated.", "success"),
                self.refresh(),
            ),
            lambda e: (
                self.save_perms_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), show_retry=False),
            ),
        )

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

    def _on_new_admin(self) -> None:
        dlg = _NewAdminDialog(self.api_client, self.runner, self.toast_cb, parent=self)
        if dlg.exec():
            self.refresh()

    def _on_edit_admin(self) -> None:
        rec = self.admins_table.selected_row_data()
        if not rec:
            return
        dlg = _AdminProfileDialog(rec, self._depts, self.api_client, self.runner, self.toast_cb, parent=self)
        if dlg.exec():
            self.refresh()
