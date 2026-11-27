"""Student records view (scoped read for Teachers; full CRUD + Academic Profile for Admins)."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QSpinBox, QVBoxLayout, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusBadge,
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


class _StudentProfileDialog(CampusDialog):
    def __init__(
        self,
        student: dict[str, Any],
        programs: list[dict[str, Any]],
        teachers: list[dict[str, Any]],
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        u = student["user"]
        super().__init__(
            title=f"Academic Profile — {u.get('full_name')}",
            subtitle=f"Institutional ID: {u.get('institutional_id')}",
            submit_text="Save Profile",
            min_width=460,
            parent=parent,
        )
        self.student_id = str(u["id"])
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb

        self.num_input = CampusInput(placeholder="STU-NUM-2026-001")
        self.num_input.setText(str(student.get("student_number") or u.get("institutional_id") or ""))
        self.num_field = CampusField("Student Number", control=self.num_input)

        self.program_select = CampusSelect()
        self.program_select.set_items([(f"{p['code']} — {p['name']}", p["id"]) for p in programs])
        if student.get("program_id"):
            self.program_select.set_current_data(student["program_id"])

        self.year_spin = QSpinBox()
        self.year_spin.setProperty("data-slot", "input")
        self.year_spin.setRange(1980, 2100)
        self.year_spin.setValue(int(student.get("admission_year") or 2026))

        self.standing_select = CampusSelect()
        self.standing_select.set_items(
            [
                ("Good Standing", "good"),
                ("Dean's List", "honors"),
                ("Academic Probation", "probation"),
                ("Graduated", "graduated"),
            ]
        )
        if student.get("academic_standing"):
            self.standing_select.set_current_data(student["academic_standing"])

        self.advisor_select = CampusSelect()
        advisor_opts: list[tuple[str, Any]] = [("None Assigned", None)]
        for t in teachers:
            tu = t["user"]
            advisor_opts.append((f"{tu['full_name']} ({tu['institutional_id']})", tu["id"]))
        self.advisor_select.set_items(advisor_opts)
        if student.get("advisor_id"):
            self.advisor_select.set_current_data(student["advisor_id"])

        self.body_layout.addWidget(self.num_field)
        self.body_layout.addWidget(CampusField("Academic Program", control=self.program_select))
        self.body_layout.addWidget(CampusField("Admission Year", control=self.year_spin))
        self.body_layout.addWidget(CampusField("Academic Standing", control=self.standing_select))
        self.body_layout.addWidget(CampusField("Faculty Advisor", control=self.advisor_select))

        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_save)

    def _on_save(self) -> None:
        self.error_banner.clear()
        num = self.num_input.text().strip()
        prog_id = self.program_select.currentData()
        if len(num) < 2:
            self.num_field.set_error("Student number must be at least 2 characters.")
            return
        if not prog_id:
            self.error_banner.show_error("Create an Academic Program in Academic Records first.", show_retry=False)
            return
        self.num_field.set_error(None)
        self.submit_btn.setEnabled(False)

        payload = {
            "student_number": num,
            "program_id": str(prog_id),
            "admission_year": int(self.year_spin.value()),
            "academic_standing": str(self.standing_select.currentData()),
            "advisor_id": self.advisor_select.currentData(),
        }

        def _ok(_res: dict[str, Any]) -> None:
            self.submit_btn.setEnabled(True)
            self.toast_cb("Student academic profile saved.", "success")
            self.accept()

        def _err(exc: Exception) -> None:
            self.submit_btn.setEnabled(True)
            self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=False)

        self.runner.submit(lambda: self.api_client.upsert_student_profile(self.student_id, payload), _ok, _err)


class _NewStudentDialog(CampusDialog):
    def __init__(
        self,
        programs: list[dict[str, Any]],
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title="Register New Student",
            subtitle="Creates a student account and optionally assigns an academic program.",
            submit_text="Create Student",
            min_width=460,
            parent=parent,
        )
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb

        self.inst_input = CampusInput(placeholder="STU-2026-001")
        self.name_input = CampusInput(placeholder="Student Full Name")
        self.email_input = CampusInput(placeholder="student@campusone.local")
        self.pw_input = CampusInput(placeholder="Initial Password (min 8 chars)")
        self.pw_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.program_select = CampusSelect()
        prog_items: list[tuple[str, Any]] = [("Assign Later", None)] + [
            (f"{p['code']} — {p['name']}", p["id"]) for p in programs
        ]
        self.program_select.set_items(prog_items)

        self.inst_field = CampusField("Institutional ID", control=self.inst_input)
        self.name_field = CampusField("Full Name", control=self.name_input)
        self.email_field = CampusField("Email", control=self.email_input)
        self.pw_field = CampusField("Initial Password", control=self.pw_input)
        self.body_layout.addWidget(self.inst_field)
        self.body_layout.addWidget(self.name_field)
        self.body_layout.addWidget(self.email_field)
        self.body_layout.addWidget(self.pw_field)
        self.body_layout.addWidget(CampusField("Program", control=self.program_select))

        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_submit)

    def _on_submit(self) -> None:
        self.error_banner.clear()
        inst = self.inst_input.text().strip()
        name = self.name_input.text().strip()
        email = self.email_input.text().strip()
        pw = self.pw_input.text()
        if len(inst) < 2 or len(name) < 2 or "@" not in email or len(pw) < 8:
            self.error_banner.show_error("Fill all fields with a valid email and >=8 char password.", show_retry=False)
            return

        payload: dict[str, Any] = {
            "institutional_id": inst,
            "full_name": name,
            "email": email,
            "role": "student",
            "password": pw,
            "status": "active",
            "must_change_password": True,
        }
        prog_id = self.program_select.currentData()
        if prog_id:
            payload["student_profile"] = {
                "student_number": inst,
                "program_id": str(prog_id),
                "admission_year": 2026,
                "academic_standing": "good",
            }
        self.submit_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.create_user(payload),
            lambda _: (self.submit_btn.setEnabled(True), self.toast_cb("Student created.", "success"), self.accept()),
            lambda e: (
                self.submit_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), show_retry=False),
            ),
        )


class StudentsView(QWidget):
    """Student directory with live academic profile editing for Admin/Super Admin."""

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
        self._programs: list[dict[str, Any]] = []
        self._teachers: list[dict[str, Any]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        title = QLabel("Student Management")
        title.setProperty("role", "title")
        self.subtitle = QLabel("Inspect student academic records, programs, and course enrollments.")
        self.subtitle.setProperty("role", "muted")
        tc.addWidget(title)
        tc.addWidget(self.subtitle)
        head.addLayout(tc, 1)

        self.scope_badge = CampusBadge("Scoped", tone="neutral")
        self.refresh_btn = CampusButton("Refresh", variant="default")
        self.refresh_btn.clicked.connect(self.refresh)
        self.new_btn = CampusButton("New Student", variant="solid")
        self.new_btn.clicked.connect(self._on_create)
        head.addWidget(self.scope_badge)
        head.addWidget(self.refresh_btn)
        head.addWidget(self.new_btn)
        root.addLayout(head)

        filter_row = QHBoxLayout()
        self.search_input = CampusInput(placeholder="Filter loaded students by name, ID, student number, or program...")
        self.search_input.textChanged.connect(self._render_filtered)
        filter_row.addWidget(self.search_input)
        root.addLayout(filter_row)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh)
        root.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Loading student records...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        self.empty = CampusEmptyState("No student records found", "Enroll or create students to manage them here.")
        self.empty.setVisible(False)
        root.addWidget(self.empty)

        self.table = CampusTable(["Inst. ID", "Full Name", "Student No.", "Program", "Standing", "Enrollments"])
        self.table.itemSelectionChanged.connect(self._sync_buttons)
        self.table.row_activated.connect(lambda _: self._on_edit_profile())
        root.addWidget(self.table, 1)

        footer = QHBoxLayout()
        self.edit_profile_btn = CampusButton("Edit Academic Profile", variant="solid")
        self.edit_profile_btn.clicked.connect(self._on_edit_profile)
        self.inspect_btn = CampusButton("Inspect Enrollments", variant="default")
        self.inspect_btn.clicked.connect(self._on_inspect)
        footer.addWidget(self.edit_profile_btn)
        footer.addWidget(self.inspect_btn)
        footer.addStretch(1)
        root.addLayout(footer)

    def refresh(self) -> None:
        if not self.session.is_authenticated:
            return
        is_admin = self.session.is_admin_or_above
        self.new_btn.setVisible(is_admin)
        self.edit_profile_btn.setVisible(is_admin)
        self.scope_badge.set_tone(
            "All Students" if is_admin else "Assigned Courses Only",
            "info" if is_admin else "neutral",
        )
        self.error_banner.clear()
        self.loading.setVisible(True)

        def _fetch():
            students = self.api_client.list_students()
            programs = self.api_client.list_programs() if is_admin else []
            teachers = self.api_client.list_teachers() if is_admin else []
            return students, programs, teachers

        self.runner.submit(_fetch, self._on_loaded, self._on_error)

    def _on_loaded(self, result: tuple[list, list, list]) -> None:
        self._records, self._programs, self._teachers = result
        self.loading.setVisible(False)
        self._render_filtered()

    def _render_filtered(self) -> None:
        q = self.search_input.text().strip().lower()
        filtered = []
        for rec in self._records:
            u = rec.get("user") or {}
            haystack = " ".join(
                [
                    str(u.get("institutional_id", "")),
                    str(u.get("full_name", "")),
                    str(rec.get("student_number") or ""),
                    str(rec.get("program_name") or ""),
                ]
            ).lower()
            if not q or q in haystack:
                filtered.append(rec)

        if not filtered:
            self.empty.setVisible(True)
            self.table.set_rows(["Inst. ID", "Full Name", "Student No.", "Program", "Standing", "Enrollments"], [], [])
        else:
            self.empty.setVisible(False)
            rows = [
                [
                    str(r["user"].get("institutional_id", "")),
                    str(r["user"].get("full_name", "")),
                    str(r.get("student_number") or "—"),
                    str(r.get("program_name") or "Unassigned"),
                    str(r.get("academic_standing") or "—"),
                    str(len(r.get("enrollments") or [])),
                ]
                for r in filtered
            ]
            self.table.set_rows(["Inst. ID", "Full Name", "Student No.", "Program", "Standing", "Enrollments"], rows, filtered)
        self._sync_buttons()

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

    def _sync_buttons(self) -> None:
        has_sel = self.table.selected_row_data() is not None
        self.edit_profile_btn.setEnabled(has_sel and self.session.is_admin_or_above)
        self.inspect_btn.setEnabled(has_sel)

    def _on_create(self) -> None:
        dlg = _NewStudentDialog(self._programs, self.api_client, self.runner, self.toast_cb, parent=self)
        if dlg.exec():
            self.refresh()

    def _on_edit_profile(self) -> None:
        if not self.session.is_admin_or_above:
            return
        rec = self.table.selected_row_data()
        if not rec:
            return
        dlg = _StudentProfileDialog(
            rec, self._programs, self._teachers, self.api_client, self.runner, self.toast_cb, parent=self
        )
        if dlg.exec():
            self.refresh()

    def _on_inspect(self) -> None:
        rec = self.table.selected_row_data()
        if not rec:
            return
        u = rec["user"]
        dlg = CampusDialog(
            title=f"Enrollments — {u.get('full_name')}",
            subtitle=f"{u.get('institutional_id')} · {u.get('email')}",
            show_submit=False,
            cancel_text="Close",
            min_width=520,
            parent=self,
        )
        enrs = rec.get("enrollments") or []
        if not enrs:
            dlg.body_layout.addWidget(CampusEmptyState("No enrollments", "This student is not enrolled in any courses yet."))
        else:
            t = CampusTable(["Course Code", "Course Title", "Status"])
            t.set_rows(
                ["Course Code", "Course Title", "Status"],
                [[str(e.get("course_code", "")), str(e.get("course_title", "")), str(e.get("status", ""))] for e in enrs],
            )
            dlg.body_layout.addWidget(t)
        dlg.exec()
