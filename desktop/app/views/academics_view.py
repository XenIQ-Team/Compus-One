"""Academic Records & Institutional Hierarchy Management view (M06)."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QHBoxLayout, QLabel, QSpinBox, QTabWidget, QVBoxLayout, QWidget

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
    CampusSelect,
    CampusTable,
)
from app.state import SessionState


class _CourseDialog(CampusDialog):
    def __init__(
        self,
        depts: list[dict[str, Any]],
        terms: list[dict[str, Any]],
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        existing: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        self.existing = existing
        super().__init__(
            title="Edit Course" if existing else "New Course",
            submit_text="Save Course",
            parent=parent,
        )
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb

        self.dept_select = CampusSelect()
        self.dept_select.set_items([(f"{d['code']} — {d['name']}", d["id"]) for d in depts])
        self.term_select = CampusSelect()
        self.term_select.set_items([(f"{t['code']} — {t['name']}", t["id"]) for t in terms])
        self.code_input = CampusInput(placeholder="CS101")
        self.title_input = CampusInput(placeholder="Algorithms & Data Structures")
        self.credits_spin = QSpinBox()
        self.credits_spin.setProperty("data-slot", "input")
        self.credits_spin.setRange(1, 30)
        self.credits_spin.setValue(3)

        if existing:
            self.dept_select.set_current_data(existing.get("department_id"))
            self.term_select.set_current_data(existing.get("term_id"))
            self.code_input.setText(str(existing.get("code", "")))
            self.title_input.setText(str(existing.get("title", "")))
            self.credits_spin.setValue(int(existing.get("credits", 3)))

        for lbl, ctrl in (
            ("Department", self.dept_select),
            ("Academic Term", self.term_select),
            ("Course Code", self.code_input),
            ("Course Title", self.title_input),
            ("Credits", self.credits_spin),
        ):
            self.body_layout.addWidget(CampusField(lbl, control=ctrl))
        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_submit)

    def _on_submit(self) -> None:
        self.error_banner.clear()
        dept_id = self.dept_select.currentData()
        term_id = self.term_select.currentData()
        code = self.code_input.text().strip()
        title = self.title_input.text().strip()
        if not dept_id or not term_id or len(code) < 2 or len(title) < 2:
            self.error_banner.show_error("Department, term, code, and title are required.", show_retry=False)
            return
        payload = {
            "department_id": str(dept_id),
            "term_id": str(term_id),
            "code": code,
            "title": title,
            "credits": int(self.credits_spin.value()),
        }
        self.submit_btn.setEnabled(False)
        fn = (
            (lambda: self.api_client.update_course(str(self.existing["id"]), payload))
            if self.existing
            else (lambda: self.api_client.create_course(payload))
        )
        self.runner.submit(
            fn,
            lambda _: (self.submit_btn.setEnabled(True), self.toast_cb("Course saved.", "success"), self.accept()),
            lambda e: (
                self.submit_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), show_retry=False),
            ),
        )


class AcademicsView(QWidget):
    """Tabbed academic hierarchy, courses, enrollments, and teacher assignments console."""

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

        self._faculties: list[dict[str, Any]] = []
        self._departments: list[dict[str, Any]] = []
        self._programs: list[dict[str, Any]] = []
        self._terms: list[dict[str, Any]] = []
        self._courses: list[dict[str, Any]] = []
        self._enrollments: list[dict[str, Any]] = []
        self._assignments: list[dict[str, Any]] = []
        self._students: list[dict[str, Any]] = []
        self._teachers: list[dict[str, Any]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        title = QLabel("Academic Records & Catalog")
        title.setProperty("role", "title")
        sub = QLabel("Manage courses, student enrollments, teacher assignments, and institutional hierarchy.")
        sub.setProperty("role", "muted")
        tc.addWidget(title)
        tc.addWidget(sub)
        head.addLayout(tc, 1)
        self.refresh_btn = CampusButton("Refresh All", variant="default")
        self.refresh_btn.clicked.connect(self.refresh)
        head.addWidget(self.refresh_btn)
        root.addLayout(head)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh)
        root.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Loading academic catalog...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        self.tabs = QTabWidget()
        self.tabs.setProperty("data-slot", "tabs")

        # 1. Courses
        self.courses_empty = CampusEmptyState("No courses configured", "Create a course to schedule classes and enrollments.")
        self.courses_empty.setVisible(False)
        self.courses_table = CampusTable(["Code", "Title", "Credits", "Department", "Term"])
        c_bar, self.courses_new_btn, self.courses_edit_btn = self._build_tab_bar("New Course", "Edit Course")
        self.courses_new_btn.clicked.connect(lambda: self._open_course_dialog(None))
        self.courses_edit_btn.clicked.connect(lambda: self._open_course_dialog(self.courses_table.selected_row_data()))
        self.courses_table.itemSelectionChanged.connect(
            lambda: self.courses_edit_btn.setEnabled(self.courses_table.selected_row_data() is not None)
        )
        self.tabs.addTab(self._wrap_tab(c_bar, self.courses_table, self.courses_empty), "Courses")

        # 2. Enrollments
        self.enr_empty = CampusEmptyState("No enrollments found", "Enroll students in courses above.")
        self.enr_empty.setVisible(False)
        self.enrollments_table = CampusTable(["Student ID", "Student Name", "Course", "Title", "Status"])
        e_bar, self.enr_new_btn, self.enr_del_btn = self._build_tab_bar("Enroll Student", "Remove Enrollment", destructive=True)
        self.enr_new_btn.clicked.connect(self._on_enroll_student)
        self.enr_del_btn.clicked.connect(self._on_remove_enrollment)
        self.enrollments_table.itemSelectionChanged.connect(
            lambda: self.enr_del_btn.setEnabled(self.enrollments_table.selected_row_data() is not None)
        )
        self.tabs.addTab(self._wrap_tab(e_bar, self.enrollments_table, self.enr_empty), "Enrollments")

        # 3. Teacher Assignments
        self.assign_empty = CampusEmptyState("No teacher assignments", "Assign faculty members to courses above.")
        self.assign_empty.setVisible(False)
        self.assign_table = CampusTable(["Teacher ID", "Teacher Name", "Course", "Title", "Role"])
        a_bar, self.assign_new_btn, self.assign_del_btn = self._build_tab_bar("Assign Teacher", "Unassign", destructive=True)
        self.assign_new_btn.clicked.connect(self._on_assign_teacher)
        self.assign_del_btn.clicked.connect(self._on_remove_assignment)
        self.assign_table.itemSelectionChanged.connect(
            lambda: self.assign_del_btn.setEnabled(self.assign_table.selected_row_data() is not None)
        )
        self.tabs.addTab(self._wrap_tab(a_bar, self.assign_table, self.assign_empty), "Teacher Assignments")

        # 4. Faculties
        self.fac_empty = CampusEmptyState("No faculties configured", "Create an institutional faculty above.")
        self.fac_empty.setVisible(False)
        self.faculties_table = CampusTable(["Code", "Name", "Created"])
        f_bar, self.fac_new_btn, self.fac_edit_btn = self._build_tab_bar("New Faculty", "Edit Faculty")
        self.fac_new_btn.clicked.connect(lambda: self._open_faculty_dialog(None))
        self.fac_edit_btn.clicked.connect(lambda: self._open_faculty_dialog(self.faculties_table.selected_row_data()))
        self.faculties_table.itemSelectionChanged.connect(
            lambda: self.fac_edit_btn.setEnabled(self.faculties_table.selected_row_data() is not None)
        )
        self.tabs.addTab(self._wrap_tab(f_bar, self.faculties_table, self.fac_empty), "Faculties")

        # 5. Departments
        self.dept_empty = CampusEmptyState("No departments configured", "Create a department under a faculty above.")
        self.dept_empty.setVisible(False)
        self.depts_table = CampusTable(["Code", "Name", "Faculty"])
        d_bar, self.dept_new_btn, self.dept_edit_btn = self._build_tab_bar("New Department", "Edit Department")
        self.dept_new_btn.clicked.connect(lambda: self._open_dept_dialog(None))
        self.dept_edit_btn.clicked.connect(lambda: self._open_dept_dialog(self.depts_table.selected_row_data()))
        self.depts_table.itemSelectionChanged.connect(
            lambda: self.dept_edit_btn.setEnabled(self.depts_table.selected_row_data() is not None)
        )
        self.tabs.addTab(self._wrap_tab(d_bar, self.depts_table, self.dept_empty), "Departments")

        # 6. Programs
        self.prog_empty = CampusEmptyState("No academic programs configured", "Create an academic program above.")
        self.prog_empty.setVisible(False)
        self.programs_table = CampusTable(["Code", "Name", "Degree Level", "Department"])
        p_bar, self.prog_new_btn, self.prog_edit_btn = self._build_tab_bar("New Program", "Edit Program")
        self.prog_new_btn.clicked.connect(lambda: self._open_program_dialog(None))
        self.prog_edit_btn.clicked.connect(lambda: self._open_program_dialog(self.programs_table.selected_row_data()))
        self.programs_table.itemSelectionChanged.connect(
            lambda: self.prog_edit_btn.setEnabled(self.programs_table.selected_row_data() is not None)
        )
        self.tabs.addTab(self._wrap_tab(p_bar, self.programs_table, self.prog_empty), "Programs")

        # 7. Terms
        self.term_empty = CampusEmptyState("No academic terms configured", "Create an academic term above.")
        self.term_empty.setVisible(False)
        self.terms_table = CampusTable(["Code", "Name", "Start Date", "End Date", "Active"])
        t_bar, self.term_new_btn, self.term_edit_btn = self._build_tab_bar("New Term", "Edit Term")
        self.term_new_btn.clicked.connect(lambda: self._open_term_dialog(None))
        self.term_edit_btn.clicked.connect(lambda: self._open_term_dialog(self.terms_table.selected_row_data()))
        self.terms_table.itemSelectionChanged.connect(
            lambda: self.term_edit_btn.setEnabled(self.terms_table.selected_row_data() is not None)
        )
        self.tabs.addTab(self._wrap_tab(t_bar, self.terms_table, self.term_empty), "Terms")

        root.addWidget(self.tabs, 1)

    @staticmethod
    def _build_tab_bar(
        primary_label: str, secondary_label: str, destructive: bool = False
    ) -> tuple[QHBoxLayout, CampusButton, CampusButton]:
        bar = QHBoxLayout()
        bar.setSpacing(8)
        b1 = CampusButton(primary_label, variant="solid")
        b2 = CampusButton(secondary_label, variant="destructive" if destructive else "default")
        b2.setEnabled(False)
        bar.addWidget(b1)
        bar.addWidget(b2)
        bar.addStretch(1)
        return bar, b1, b2

    @staticmethod
    def _wrap_tab(bar: QHBoxLayout, table: CampusTable, empty: CampusEmptyState | None = None) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(10)
        layout.addLayout(bar)
        if empty is not None:
            layout.addWidget(empty)
        layout.addWidget(table, 1)
        return w

    def refresh(self) -> None:
        if not self.session.is_authenticated:
            return
        is_admin = self.session.is_admin_or_above
        is_super = self.session.is_super_admin
        for b in (
            self.courses_new_btn,
            self.courses_edit_btn,
            self.enr_new_btn,
            self.enr_del_btn,
            self.assign_new_btn,
            self.assign_del_btn,
        ):
            b.setVisible(is_admin)
        for b in (
            self.fac_new_btn,
            self.fac_edit_btn,
            self.dept_new_btn,
            self.dept_edit_btn,
            self.prog_new_btn,
            self.prog_edit_btn,
            self.term_new_btn,
            self.term_edit_btn,
        ):
            b.setVisible(is_super)

        self.error_banner.clear()
        self.loading.setVisible(True)

        def _fetch():
            facs = self.api_client.list_faculties()
            depts = self.api_client.list_departments()
            progs = self.api_client.list_programs()
            terms = self.api_client.list_terms()
            courses = self.api_client.list_courses()
            enrs = self.api_client.list_enrollments()
            assigns = self.api_client.list_teacher_assignments()
            students = self.api_client.list_students() if is_admin else []
            teachers = self.api_client.list_teachers() if is_admin else []
            return facs, depts, progs, terms, courses, enrs, assigns, students, teachers

        self.runner.submit(_fetch, self._on_loaded, self._on_error)

    def _on_loaded(self, data: tuple) -> None:
        (
            self._faculties,
            self._departments,
            self._programs,
            self._terms,
            self._courses,
            self._enrollments,
            self._assignments,
            self._students,
            self._teachers,
        ) = data
        self.loading.setVisible(False)

        fac_map = {f["id"]: f["name"] for f in self._faculties}
        dept_map = {d["id"]: d["name"] for d in self._departments}
        term_map = {t["id"]: t["code"] for t in self._terms}

        self.courses_empty.setVisible(not self._courses)
        self.enr_empty.setVisible(not self._enrollments)
        self.assign_empty.setVisible(not self._assignments)
        self.fac_empty.setVisible(not self._faculties)
        self.dept_empty.setVisible(not self._departments)
        self.prog_empty.setVisible(not self._programs)
        self.term_empty.setVisible(not self._terms)

        self.courses_table.set_rows(
            ["Code", "Title", "Credits", "Department", "Term"],
            [
                [
                    str(c.get("code", "")),
                    str(c.get("title", "")),
                    str(c.get("credits", "")),
                    dept_map.get(c.get("department_id", ""), "—"),
                    term_map.get(c.get("term_id", ""), "—"),
                ]
                for c in self._courses
            ],
            self._courses,
        )
        self.enrollments_table.set_rows(
            ["Student ID", "Student Name", "Course", "Title", "Status"],
            [
                [
                    str(e.get("student_institutional_id", "")),
                    str(e.get("student_name", "")),
                    str(e.get("course_code", "")),
                    str(e.get("course_title", "")),
                    str(e.get("status", "")),
                ]
                for e in self._enrollments
            ],
            self._enrollments,
        )
        self.assign_table.set_rows(
            ["Teacher ID", "Teacher Name", "Course", "Title", "Role"],
            [
                [
                    str(a.get("teacher_institutional_id", "")),
                    str(a.get("teacher_name", "")),
                    str(a.get("course_code", "")),
                    str(a.get("course_title", "")),
                    str(a.get("assignment_role", "")),
                ]
                for a in self._assignments
            ],
            self._assignments,
        )
        self.faculties_table.set_rows(
            ["Code", "Name", "Created"],
            [[str(f["code"]), str(f["name"]), str(f["created_at"])[:10]] for f in self._faculties],
            self._faculties,
        )
        self.depts_table.set_rows(
            ["Code", "Name", "Faculty"],
            [[str(d["code"]), str(d["name"]), fac_map.get(d["faculty_id"], "—")] for d in self._departments],
            self._departments,
        )
        self.programs_table.set_rows(
            ["Code", "Name", "Degree Level", "Department"],
            [
                [str(p["code"]), str(p["name"]), str(p["degree_level"]), dept_map.get(p["department_id"], "—")]
                for p in self._programs
            ],
            self._programs,
        )
        self.terms_table.set_rows(
            ["Code", "Name", "Start Date", "End Date", "Active"],
            [
                [str(t["code"]), str(t["name"]), str(t["start_date"]), str(t["end_date"]), "Yes" if t["is_active"] else "No"]
                for t in self._terms
            ],
            self._terms,
        )

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

    def _open_course_dialog(self, existing: dict[str, Any] | None) -> None:
        if not self._departments or not self._terms:
            self.error_banner.show_error("Create at least one Department and Academic Term first.", show_retry=False)
            return
        dlg = _CourseDialog(self._departments, self._terms, self.api_client, self.runner, self.toast_cb, existing, self)
        if dlg.exec():
            self.refresh()

    def _on_enroll_student(self) -> None:
        if not self._students or not self._courses:
            self.error_banner.show_error("Need at least one Student and one Course to enroll.", show_retry=False)
            return
        dlg = CampusDialog("Enroll Student in Course", submit_text="Enroll", parent=self)
        s_sel = CampusSelect()
        s_sel.set_items(
            [(f"{s['user']['institutional_id']} — {s['user']['full_name']}", s["user"]["id"]) for s in self._students]
        )
        c_sel = CampusSelect()
        c_sel.set_items([(f"{c['code']} — {c['title']}", c["id"]) for c in self._courses])
        st_sel = CampusSelect()
        st_sel.set_items([("Enrolled", "enrolled"), ("Completed", "completed")])
        dlg.body_layout.addWidget(CampusField("Student", control=s_sel))
        dlg.body_layout.addWidget(CampusField("Course", control=c_sel))
        dlg.body_layout.addWidget(CampusField("Status", control=st_sel))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            dlg.submit_btn.setEnabled(False)
            payload = {
                "student_id": str(s_sel.currentData()),
                "course_id": str(c_sel.currentData()),
                "status": str(st_sel.currentData()),
            }
            self.runner.submit(
                lambda: self.api_client.enroll_student(payload),
                lambda _: (
                    dlg.submit_btn.setEnabled(True),
                    self.toast_cb("Student enrolled.", "success"),
                    dlg.accept(),
                    self.refresh(),
                ),
                lambda e: (
                    dlg.submit_btn.setEnabled(True),
                    dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                ),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _on_remove_enrollment(self) -> None:
        enr = self.enrollments_table.selected_row_data()
        if not enr:
            return
        if not CampusConfirmDialog(
            "Remove Enrollment", f"Remove {enr['student_name']} from {enr['course_code']}?", "Remove", True, self
        ).exec():
            return
        self.runner.submit(
            lambda: self.api_client.delete_enrollment(str(enr["id"])),
            lambda _: (self.toast_cb("Enrollment removed.", "info"), self.refresh()),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_assign_teacher(self) -> None:
        if not self._teachers or not self._courses:
            self.error_banner.show_error("Need at least one Teacher and one Course.", show_retry=False)
            return
        dlg = CampusDialog("Assign Teacher to Course", submit_text="Assign", parent=self)
        t_sel = CampusSelect()
        t_sel.set_items(
            [(f"{t['user']['institutional_id']} — {t['user']['full_name']}", t["user"]["id"]) for t in self._teachers]
        )
        c_sel = CampusSelect()
        c_sel.set_items([(f"{c['code']} — {c['title']}", c["id"]) for c in self._courses])
        r_sel = CampusSelect()
        r_sel.set_items([("Lead Instructor", "lead"), ("Assistant", "assistant")])
        dlg.body_layout.addWidget(CampusField("Teacher", control=t_sel))
        dlg.body_layout.addWidget(CampusField("Course", control=c_sel))
        dlg.body_layout.addWidget(CampusField("Assignment Role", control=r_sel))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            dlg.submit_btn.setEnabled(False)
            payload = {
                "teacher_id": str(t_sel.currentData()),
                "course_id": str(c_sel.currentData()),
                "assignment_role": str(r_sel.currentData()),
            }
            self.runner.submit(
                lambda: self.api_client.assign_teacher(payload),
                lambda _: (
                    dlg.submit_btn.setEnabled(True),
                    self.toast_cb("Teacher assigned.", "success"),
                    dlg.accept(),
                    self.refresh(),
                ),
                lambda e: (
                    dlg.submit_btn.setEnabled(True),
                    dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                ),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _on_remove_assignment(self) -> None:
        ta = self.assign_table.selected_row_data()
        if not ta:
            return
        if not CampusConfirmDialog(
            "Unassign Teacher", f"Remove {ta['teacher_name']} from {ta['course_code']}?", "Unassign", True, self
        ).exec():
            return
        self.runner.submit(
            lambda: self.api_client.delete_teacher_assignment(str(ta["id"])),
            lambda _: (self.toast_cb("Teacher unassigned.", "info"), self.refresh()),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _open_faculty_dialog(self, existing: dict[str, Any] | None) -> None:
        dlg = CampusDialog("Edit Faculty" if existing else "New Faculty", submit_text="Save", parent=self)
        code_in = CampusInput(placeholder="ENG")
        name_in = CampusInput(placeholder="Faculty of Engineering")
        if existing:
            code_in.setText(str(existing["code"]))
            name_in.setText(str(existing["name"]))
        dlg.body_layout.addWidget(CampusField("Code", control=code_in))
        dlg.body_layout.addWidget(CampusField("Name", control=name_in))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            code_v = code_in.text().strip()
            name_v = name_in.text().strip()
            if len(code_v) < 2 or len(name_v) < 2:
                dlg.error_banner.show_error("Faculty code and name are required (min 2 chars).", False)
                return
            payload = {"code": code_v, "name": name_v}
            fn = (
                (lambda: self.api_client.update_faculty(str(existing["id"]), payload))
                if existing
                else (lambda: self.api_client.create_faculty(payload))
            )
            dlg.submit_btn.setEnabled(False)
            self.runner.submit(
                fn,
                lambda _: (
                    dlg.submit_btn.setEnabled(True),
                    self.toast_cb("Faculty saved.", "success"),
                    dlg.accept(),
                    self.refresh(),
                ),
                lambda e: (
                    dlg.submit_btn.setEnabled(True),
                    dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                ),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _open_dept_dialog(self, existing: dict[str, Any] | None) -> None:
        if not self._faculties:
            self.error_banner.show_error("Create a Faculty first.", show_retry=False)
            return
        dlg = CampusDialog("Edit Department" if existing else "New Department", submit_text="Save", parent=self)
        f_sel = CampusSelect()
        f_sel.set_items([(f"{f['code']} — {f['name']}", f["id"]) for f in self._faculties])
        code_in = CampusInput(placeholder="CS")
        name_in = CampusInput(placeholder="Computer Science")
        if existing:
            f_sel.set_current_data(existing["faculty_id"])
            code_in.setText(str(existing["code"]))
            name_in.setText(str(existing["name"]))
        dlg.body_layout.addWidget(CampusField("Faculty", control=f_sel))
        dlg.body_layout.addWidget(CampusField("Code", control=code_in))
        dlg.body_layout.addWidget(CampusField("Name", control=name_in))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            payload = {"faculty_id": str(f_sel.currentData()), "code": code_in.text().strip(), "name": name_in.text().strip()}
            fn = (
                (lambda: self.api_client.update_department(str(existing["id"]), payload))
                if existing
                else (lambda: self.api_client.create_department(payload))
            )
            self.runner.submit(
                fn,
                lambda _: (self.toast_cb("Department saved.", "success"), dlg.accept(), self.refresh()),
                lambda e: dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _open_program_dialog(self, existing: dict[str, Any] | None) -> None:
        if not self._departments:
            self.error_banner.show_error("Create a Department first.", show_retry=False)
            return
        dlg = CampusDialog("Edit Program" if existing else "New Academic Program", submit_text="Save", parent=self)
        d_sel = CampusSelect()
        d_sel.set_items([(f"{d['code']} — {d['name']}", d["id"]) for d in self._departments])
        code_in = CampusInput(placeholder="BSCS")
        name_in = CampusInput(placeholder="B.Sc. Computer Science")
        deg_in = CampusInput(placeholder="Bachelor")
        if existing:
            d_sel.set_current_data(existing["department_id"])
            code_in.setText(str(existing["code"]))
            name_in.setText(str(existing["name"]))
            deg_in.setText(str(existing["degree_level"]))
        dlg.body_layout.addWidget(CampusField("Department", control=d_sel))
        dlg.body_layout.addWidget(CampusField("Code", control=code_in))
        dlg.body_layout.addWidget(CampusField("Program Name", control=name_in))
        dlg.body_layout.addWidget(CampusField("Degree Level", control=deg_in))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            payload = {
                "department_id": str(d_sel.currentData()),
                "code": code_in.text().strip(),
                "name": name_in.text().strip(),
                "degree_level": deg_in.text().strip() or "Bachelor",
            }
            fn = (
                (lambda: self.api_client.update_program(str(existing["id"]), payload))
                if existing
                else (lambda: self.api_client.create_program(payload))
            )
            self.runner.submit(
                fn,
                lambda _: (self.toast_cb("Academic program saved.", "success"), dlg.accept(), self.refresh()),
                lambda e: dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _open_term_dialog(self, existing: dict[str, Any] | None) -> None:
        dlg = CampusDialog("Edit Academic Term" if existing else "New Academic Term", submit_text="Save", parent=self)
        code_in = CampusInput(placeholder="2026F")
        name_in = CampusInput(placeholder="Fall 2026")
        start_in = CampusInput(placeholder="YYYY-MM-DD (e.g. 2026-09-01)")
        end_in = CampusInput(placeholder="YYYY-MM-DD (e.g. 2027-01-15)")
        active_chk = CampusCheckbox("Active Academic Term", checked=True)
        if existing:
            code_in.setText(str(existing["code"]))
            name_in.setText(str(existing["name"]))
            start_in.setText(str(existing["start_date"]))
            end_in.setText(str(existing["end_date"]))
            active_chk.setChecked(bool(existing["is_active"]))
        dlg.body_layout.addWidget(CampusField("Term Code", control=code_in))
        dlg.body_layout.addWidget(CampusField("Term Name", control=name_in))
        dlg.body_layout.addWidget(CampusField("Start Date (YYYY-MM-DD)", control=start_in))
        dlg.body_layout.addWidget(CampusField("End Date (YYYY-MM-DD)", control=end_in))
        dlg.body_layout.addWidget(active_chk)
        dlg.submit_btn.clicked.disconnect()

        def _do():
            payload = {
                "code": code_in.text().strip(),
                "name": name_in.text().strip(),
                "start_date": start_in.text().strip(),
                "end_date": end_in.text().strip(),
                "is_active": active_chk.isChecked(),
            }
            fn = (
                (lambda: self.api_client.update_term(str(existing["id"]), payload))
                if existing
                else (lambda: self.api_client.create_term(payload))
            )
            self.runner.submit(
                fn,
                lambda _: (self.toast_cb("Academic term saved.", "success"), dlg.accept(), self.refresh()),
                lambda e: dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()
