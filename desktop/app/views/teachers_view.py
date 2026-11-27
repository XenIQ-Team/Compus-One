"""Teacher management view (full CRUD for Admins; personal faculty profile + courses for Teachers)."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusButton,
    CampusDialog,
    CampusEmptyState,
    CampusErrorBanner,
    CampusField,
    CampusInput,
    CampusLoadingState,
    CampusSelect,
    CampusTable,
)
from app.state import SessionState


class _TeacherProfileDialog(CampusDialog):
    def __init__(
        self,
        teacher: dict[str, Any],
        departments: list[dict[str, Any]],
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        u = teacher["user"]
        super().__init__(
            title=f"Faculty Profile — {u.get('full_name')}",
            subtitle=f"Institutional ID: {u.get('institutional_id')}",
            submit_text="Save Profile",
            min_width=450,
            parent=parent,
        )
        self.teacher_id = str(u["id"])
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb

        self.emp_input = CampusInput(placeholder="EMP-2026-001")
        self.emp_input.setText(str(teacher.get("employee_number") or u.get("institutional_id") or ""))
        self.emp_field = CampusField("Employee Number", control=self.emp_input)

        self.dept_select = CampusSelect()
        self.dept_select.set_items([(f"{d['code']} — {d['name']}", d["id"]) for d in departments])
        if teacher.get("department_id"):
            self.dept_select.set_current_data(teacher["department_id"])

        self.rank_input = CampusInput(placeholder="Associate Professor")
        self.rank_input.setText(str(teacher.get("academic_rank") or "lecturer"))
        self.office_input = CampusInput(placeholder="Building A, Room 304")
        self.office_input.setText(str(teacher.get("office_location") or ""))

        self.body_layout.addWidget(self.emp_field)
        self.body_layout.addWidget(CampusField("Department", control=self.dept_select))
        self.body_layout.addWidget(CampusField("Academic Rank", control=self.rank_input))
        self.body_layout.addWidget(CampusField("Office Location", control=self.office_input))

        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_save)

    def _on_save(self) -> None:
        self.error_banner.clear()
        emp = self.emp_input.text().strip()
        dept_id = self.dept_select.currentData()
        if len(emp) < 2:
            self.emp_field.set_error("Employee number must be at least 2 characters.")
            return
        if not dept_id:
            self.error_banner.show_error("Create a Department in Academic Records first.", show_retry=False)
            return
        self.emp_field.set_error(None)
        self.submit_btn.setEnabled(False)
        payload = {
            "employee_number": emp,
            "department_id": str(dept_id),
            "academic_rank": self.rank_input.text().strip() or "lecturer",
            "office_location": self.office_input.text().strip() or None,
        }
        self.runner.submit(
            lambda: self.api_client.upsert_teacher_profile(self.teacher_id, payload),
            lambda _: (self.submit_btn.setEnabled(True), self.toast_cb("Faculty profile saved.", "success"), self.accept()),
            lambda e: (
                self.submit_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), show_retry=False),
            ),
        )


class _NewTeacherDialog(CampusDialog):
    def __init__(
        self,
        departments: list[dict[str, Any]],
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title="Register New Teacher",
            subtitle="Creates a faculty user account and optional department profile.",
            submit_text="Create Teacher",
            min_width=460,
            parent=parent,
        )
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb

        self.inst_input = CampusInput(placeholder="TCH-2026-001")
        self.name_input = CampusInput(placeholder="Prof. Full Name")
        self.email_input = CampusInput(placeholder="teacher@campusone.local")
        self.pw_input = CampusInput(placeholder="Initial Password (min 8 chars)")
        self.pw_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.dept_select = CampusSelect()
        opts: list[tuple[str, Any]] = [("Assign Later", None)] + [
            (f"{d['code']} — {d['name']}", d["id"]) for d in departments
        ]
        self.dept_select.set_items(opts)

        self.body_layout.addWidget(CampusField("Institutional ID", control=self.inst_input))
        self.body_layout.addWidget(CampusField("Full Name", control=self.name_input))
        self.body_layout.addWidget(CampusField("Email", control=self.email_input))
        self.body_layout.addWidget(CampusField("Initial Password", control=self.pw_input))
        self.body_layout.addWidget(CampusField("Department", control=self.dept_select))

        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_submit)

    def _on_submit(self) -> None:
        self.error_banner.clear()
        inst = self.inst_input.text().strip()
        name = self.name_input.text().strip()
        email = self.email_input.text().strip()
        pw = self.pw_input.text()
        if len(inst) < 2 or len(name) < 2 or "@" not in email or len(pw) < 8:
            self.error_banner.show_error("Provide valid ID, name, email, and >=8 char password.", show_retry=False)
            return
        payload: dict[str, Any] = {
            "institutional_id": inst,
            "full_name": name,
            "email": email,
            "role": "teacher",
            "password": pw,
            "status": "active",
            "must_change_password": True,
        }
        dept_id = self.dept_select.currentData()
        if dept_id:
            payload["teacher_profile"] = {
                "employee_number": inst,
                "department_id": str(dept_id),
                "academic_rank": "lecturer",
            }
        self.submit_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.create_user(payload),
            lambda _: (self.submit_btn.setEnabled(True), self.toast_cb("Teacher account created.", "success"), self.accept()),
            lambda e: (
                self.submit_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), show_retry=False),
            ),
        )


class TeachersView(QWidget):
    """Faculty directory for Admins; personal faculty record & assignments for Teachers."""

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
        self._records: list[dict[str, Any]] = []
        self._depts: list[dict[str, Any]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        self.title_lbl = QLabel("Teacher Management")
        self.title_lbl.setProperty("role", "title")
        self.sub_lbl = QLabel("Manage faculty records, department affiliations, and course teaching loads.")
        self.sub_lbl.setProperty("role", "muted")
        tc.addWidget(self.title_lbl)
        tc.addWidget(self.sub_lbl)
        head.addLayout(tc, 1)

        self.refresh_btn = CampusButton("Refresh", variant="default")
        self.refresh_btn.clicked.connect(self.refresh)
        self.new_btn = CampusButton("New Teacher", variant="solid")
        self.new_btn.clicked.connect(self._on_create)
        head.addWidget(self.refresh_btn)
        head.addWidget(self.new_btn)
        root.addLayout(head)

        self.search_input = CampusInput(placeholder="Filter loaded faculty by name, ID, employee number, or department...")
        self.search_input.textChanged.connect(self._render)
        root.addWidget(self.search_input)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh)
        root.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Loading faculty records...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        self.empty = CampusEmptyState("No teacher records found", "Create a faculty user to manage profiles here.")
        self.empty.setVisible(False)
        root.addWidget(self.empty)

        self.table = CampusTable(["Inst. ID", "Full Name", "Employee No.", "Department", "Rank", "Courses"])
        self.table.itemSelectionChanged.connect(self._sync_buttons)
        self.table.row_activated.connect(lambda _: self._on_edit_profile())
        root.addWidget(self.table, 1)

        footer = QHBoxLayout()
        self.edit_btn = CampusButton("Edit Faculty Profile", variant="solid")
        self.edit_btn.clicked.connect(self._on_edit_profile)
        self.inspect_btn = CampusButton("View Course Assignments", variant="default")
        self.inspect_btn.clicked.connect(self._on_inspect)
        footer.addWidget(self.edit_btn)
        footer.addWidget(self.inspect_btn)
        footer.addStretch(1)
        root.addLayout(footer)

    def refresh(self) -> None:
        if not self.session.is_authenticated:
            return
        is_admin = self.session.is_admin_or_above
        self.new_btn.setVisible(is_admin)
        self.edit_btn.setVisible(is_admin)
        self.title_lbl.setText("Teacher Management" if is_admin else "My Faculty Profile")
        self.error_banner.clear()
        self.loading.setVisible(True)

        def _fetch():
            if is_admin:
                teachers = self.api_client.list_teachers()
                depts = self.api_client.list_departments()
                return teachers, depts
            me = self.api_client.get_my_teacher_record()
            return [me], []

        self.runner.submit(_fetch, self._on_loaded, self._on_error)

    def _on_loaded(self, result: tuple[list, list]) -> None:
        self._records, self._depts = result
        self.loading.setVisible(False)
        self._render()

    def _render(self) -> None:
        q = self.search_input.text().strip().lower()
        filtered = []
        for r in self._records:
            u = r.get("user") or {}
            hay = " ".join(
                [
                    str(u.get("institutional_id", "")),
                    str(u.get("full_name", "")),
                    str(r.get("employee_number") or ""),
                    str(r.get("department_name") or ""),
                ]
            ).lower()
            if not q or q in hay:
                filtered.append(r)

        if not filtered:
            self.empty.setVisible(True)
            self.table.set_rows(["Inst. ID", "Full Name", "Employee No.", "Department", "Rank", "Courses"], [], [])
        else:
            self.empty.setVisible(False)
            rows = [
                [
                    str(r["user"].get("institutional_id", "")),
                    str(r["user"].get("full_name", "")),
                    str(r.get("employee_number") or "—"),
                    str(r.get("department_name") or "Unassigned"),
                    str(r.get("academic_rank") or "—"),
                    str(len(r.get("assignments") or [])),
                ]
                for r in filtered
            ]
            self.table.set_rows(["Inst. ID", "Full Name", "Employee No.", "Department", "Rank", "Courses"], rows, filtered)
        self._sync_buttons()

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

    def _sync_buttons(self) -> None:
        has_sel = self.table.selected_row_data() is not None
        self.edit_btn.setEnabled(has_sel and self.session.is_admin_or_above)
        self.inspect_btn.setEnabled(has_sel)

    def _on_create(self) -> None:
        dlg = _NewTeacherDialog(self._depts, self.api_client, self.runner, self.toast_cb, parent=self)
        if dlg.exec():
            self.refresh()

    def _on_edit_profile(self) -> None:
        if not self.session.is_admin_or_above:
            return
        rec = self.table.selected_row_data()
        if not rec:
            return
        dlg = _TeacherProfileDialog(rec, self._depts, self.api_client, self.runner, self.toast_cb, parent=self)
        if dlg.exec():
            self.refresh()

    def _on_inspect(self) -> None:
        rec = self.table.selected_row_data()
        if not rec:
            return
        u = rec["user"]
        dlg = CampusDialog(
            title=f"Course Assignments — {u.get('full_name')}",
            subtitle=f"{u.get('institutional_id')} · Office: {rec.get('office_location') or '—'}",
            show_submit=False,
            cancel_text="Close",
            min_width=520,
            parent=self,
        )
        assigns = rec.get("assignments") or []
        if not assigns:
            dlg.body_layout.addWidget(CampusEmptyState("No assignments", "No courses are assigned to this teacher yet."))
        else:
            t = CampusTable(["Course Code", "Course Title", "Role"])
            t.set_rows(
                ["Course Code", "Course Title", "Role"],
                [
                    [str(a.get("course_code", "")), str(a.get("course_title", "")), str(a.get("assignment_role", ""))]
                    for a in assigns
                ],
            )
            dlg.body_layout.addWidget(t)
        dlg.exec()
