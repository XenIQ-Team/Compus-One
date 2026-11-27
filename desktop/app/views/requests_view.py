"""Document Requests Queue, Administrative Services, Templates, and Document Engine Vault Console."""

from __future__ import annotations

import json
import mimetypes
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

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
    CampusPaginationBar,
    CampusSelect,
    CampusTable,
    CampusTextarea,
)
from app.state import SessionState


class _TransitionDialog(CampusDialog):
    def __init__(
        self,
        req: dict[str, Any],
        role: str,
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title=f"Process Request — {req.get('reference_code')}",
            subtitle=f"{req.get('service_title')} · Current status: {req.get('status')}",
            submit_text="Apply Transition",
            min_width=460,
            parent=parent,
        )
        self.req_id = str(req["id"])
        self.expected_updated_at = req.get("updated_at")
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb

        cur = str(req.get("status", "submitted"))
        if role == "teacher":
            options_map = {
                "submitted": [("Endorse (Move to In Review)", "in_review"), ("Return for Action", "action_required")],
                "action_required": [("Endorse (Move to In Review)", "in_review")],
            }
        else:
            options_map = {
                "submitted": [
                    ("Move to In Review", "in_review"),
                    ("Request Action", "action_required"),
                    ("Approve", "approved"),
                    ("Reject", "rejected"),
                    ("Cancel Request", "cancelled"),
                ],
                "in_review": [
                    ("Approve", "approved"),
                    ("Request Action", "action_required"),
                    ("Reject", "rejected"),
                    ("Cancel Request", "cancelled"),
                ],
                "action_required": [
                    ("Move to In Review", "in_review"),
                    ("Approve", "approved"),
                    ("Reject", "rejected"),
                    ("Cancel Request", "cancelled"),
                ],
                "approved": [
                    ("Mark Issued", "issued"),
                    ("Reject", "rejected"),
                    ("Cancel Request", "cancelled"),
                ],
                "issued": [
                    ("Mark Completed", "completed"),
                ],
            }
        opts = options_map.get(cur, [])
        self.status_select = CampusSelect()
        self.status_select.set_items(opts)
        self.rationale_edit = CampusTextarea(
            placeholder="Enter processing notes or required rationale (mandatory for Reject / Action Required / Cancel)..."
        )

        if not opts:
            self.error_banner.show_error(f"Request is already in terminal state '{cur}'.", show_retry=False)
            self.submit_btn.setEnabled(False)

        self.body_layout.addWidget(CampusField("Next Status", control=self.status_select))
        self.body_layout.addWidget(CampusField("Rationale / Notes", control=self.rationale_edit))
        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_submit)

    def _on_submit(self) -> None:
        self.error_banner.clear()
        to_st = str(self.status_select.currentData() or "")
        rationale = self.rationale_edit.toPlainText().strip()
        if to_st in {"rejected", "action_required", "cancelled"} and not rationale:
            self.error_banner.show_error(
                "Rationale is required for Reject, Action Required, or Cancel.",
                show_retry=False,
            )
            return
        self.submit_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.transition_request(
                self.req_id,
                {
                    "to_status": to_st,
                    "rationale": rationale,
                    "expected_updated_at": self.expected_updated_at,
                },
            ),
            lambda _: (
                self.submit_btn.setEnabled(True),
                self.toast_cb(f"Request moved to '{to_st}'.", "success"),
                self.accept(),
            ),
            lambda e: (
                self.submit_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )


class _PdfPreviewDialog(CampusDialog):
    """Native PySide6 PNG document page viewer backed by PyMuPDF server rendering."""

    def __init__(
        self,
        doc: dict[str, Any],
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title=f"Document Preview — {doc.get('original_filename')}",
            subtitle=f"Kind: {doc.get('kind')} · MIME: {doc.get('mime_type')}",
            show_submit=False,
            cancel_text="Close",
            min_width=760,
            parent=parent,
        )
        self.doc = doc
        self.doc_id = str(doc["id"])
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb
        self._page = 1
        self._total_pages = 1

        meta_bar = QHBoxLayout()
        self.integrity_badge = CampusBadge("Inspecting...", "neutral")
        self.meta_lbl = QLabel("Loading vault SHA-256 and PDF metadata...")
        self.meta_lbl.setProperty("role", "muted")
        self.meta_lbl.setWordWrap(True)
        meta_bar.addWidget(self.integrity_badge)
        meta_bar.addWidget(self.meta_lbl, 1)
        self.body_layout.addLayout(meta_bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setMinimumHeight(440)
        self.preview_lbl = QLabel("Rendering page preview via PyMuPDF...")
        self.preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setWidget(self.preview_lbl)
        self.body_layout.addWidget(self.scroll, 1)

        nav = QHBoxLayout()
        self.prev_btn = CampusButton("Prev Page", variant="default")
        self.prev_btn.clicked.connect(lambda: self._load_page(self._page - 1))
        self.page_lbl = QLabel("Page 1 / 1")
        self.page_lbl.setProperty("role", "mono")
        self.next_btn = CampusButton("Next Page", variant="default")
        self.next_btn.clicked.connect(lambda: self._load_page(self._page + 1))
        self.save_btn = CampusButton("Save Copy", variant="solid")
        self.save_btn.clicked.connect(self._on_save_copy)
        nav.addWidget(self.prev_btn)
        nav.addWidget(self.page_lbl)
        nav.addWidget(self.next_btn)
        nav.addStretch(1)
        nav.addWidget(self.save_btn)
        self.body_layout.addLayout(nav)

        self._load_inspect_and_first_page()

    def _load_inspect_and_first_page(self) -> None:
        self.error_banner.clear()

        def _fetch():
            insp = self.api_client.inspect_document(self.doc_id)
            img_bytes, total = self.api_client.preview_document_page(self.doc_id, page_number=1, dpi=144)
            return insp, img_bytes, total

        self.runner.submit(
            _fetch,
            self._on_initial_loaded,
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_initial_loaded(self, result: tuple) -> None:
        insp, img_bytes, total = result
        self._page = 1
        self._total_pages = max(1, int(total))

        verified = bool(insp.get("integrity_verified")) and bool(insp.get("pdf_valid"))
        if verified:
            self.integrity_badge.set_tone("Integrity Verified", "success")
        else:
            self.integrity_badge.set_tone("Validation Alert", "destructive")

        sha_prefix = str(insp.get("sha256_hex", ""))[:16]
        retention = str(insp.get("retention_until", ""))[:10]
        ver_code = insp.get("verification_code") or "N/A"
        err = insp.get("validation_error")
        summary = f"SHA-256: {sha_prefix}... · Verify: {ver_code} · Retention Until: {retention}"
        if err:
            summary += f" · Error: {err}"
        self.meta_lbl.setText(summary)
        self._display_image(img_bytes)

    def _load_page(self, target_page: int) -> None:
        if target_page < 1 or target_page > self._total_pages:
            return
        self._page = target_page
        self.preview_lbl.setText(f"Rendering page {target_page}...")
        self.runner.submit(
            lambda: self.api_client.preview_document_page(self.doc_id, page_number=target_page, dpi=144),
            lambda res: self._on_page_loaded(res),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_page_loaded(self, res: tuple) -> None:
        img_bytes, total = res
        self._total_pages = max(1, int(total))
        self._display_image(img_bytes)

    def _display_image(self, img_bytes: bytes) -> None:
        pix = QPixmap()
        if not pix.loadFromData(img_bytes):
            self.preview_lbl.setText("Unable to decode rendered page image.")
        else:
            if pix.width() > 700:
                pix = pix.scaledToWidth(700, Qt.TransformationMode.SmoothTransformation)
            self.preview_lbl.setPixmap(pix)
        self.page_lbl.setText(f"Page {self._page} / {self._total_pages}")
        self.prev_btn.setEnabled(self._page > 1)
        self.next_btn.setEnabled(self._page < self._total_pages)

    def _on_save_copy(self) -> None:
        default_name = str(self.doc.get("original_filename") or f"{self.doc_id}.pdf")
        save_path, _ = QFileDialog.getSaveFileName(self, "Save Document Copy", default_name)
        if not save_path:
            return
        self.save_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.download_document_bytes(self.doc_id),
            lambda raw: (
                Path(save_path).write_bytes(raw),
                self.save_btn.setEnabled(True),
                self.toast_cb(f"Saved copy to {Path(save_path).name}.", "success"),
            ),
            lambda e: (
                self.save_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )


class RequestsView(QWidget):
    """Paperwork workflow queue, services catalog, templates, and document verification vault."""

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
        self._services: list[dict[str, Any]] = []
        self._templates: list[dict[str, Any]] = []
        self._students: list[dict[str, Any]] = []
        self._courses: list[dict[str, Any]] = []
        self._teachers: list[dict[str, Any]] = []
        self._documents: list[dict[str, Any]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        title = QLabel("Document Requests & Services")
        title.setProperty("role", "title")
        sub = QLabel("Review requests, issue ReportLab PDFs, inspect with PyMuPDF, and verify vault integrity.")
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

        self.loading = CampusLoadingState("Loading paperwork workflows & document vault...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        self.tabs = QTabWidget()
        self.tabs.setProperty("data-slot", "tabs")

        # Tab 1: Queue
        q_tab = QWidget()
        ql = QVBoxLayout(q_tab)
        ql.setSpacing(10)

        filters = QHBoxLayout()
        filters.setSpacing(8)
        self.search_input = CampusInput(placeholder="Search REQ-..., student name/ID, or service...")
        self.search_input.returnPressed.connect(lambda: self._reset_page_and_refresh())
        self.status_filter = CampusSelect()
        self.status_filter.set_items(
            [
                ("All Statuses", ""),
                ("Submitted", "submitted"),
                ("In Review", "in_review"),
                ("Action Required", "action_required"),
                ("Approved", "approved"),
                ("Issued", "issued"),
                ("Completed", "completed"),
                ("Rejected", "rejected"),
                ("Cancelled", "cancelled"),
            ]
        )
        self.prio_filter = CampusSelect()
        self.prio_filter.set_items(
            [("All Priorities", ""), ("Urgent", "urgent"), ("High", "high"), ("Normal", "normal"), ("Low", "low")]
        )
        self.filter_btn = CampusButton("Filter", variant="default")
        self.filter_btn.clicked.connect(self._reset_page_and_refresh)
        self.new_req_btn = CampusButton("Submit Request", variant="solid")
        self.new_req_btn.clicked.connect(self._on_new_request)
        filters.addWidget(self.search_input, 2)
        filters.addWidget(self.status_filter, 1)
        filters.addWidget(self.prio_filter, 1)
        filters.addWidget(self.filter_btn)
        filters.addWidget(self.new_req_btn)
        ql.addLayout(filters)

        self.req_empty = CampusEmptyState("No matching requests", "Submitted student paperwork requests will appear here.")
        self.req_empty.setVisible(False)
        ql.addWidget(self.req_empty)

        self.req_table = CampusTable(["Reference", "Service", "Student", "Course", "Priority", "Status", "Submitted"])
        self.req_table.itemSelectionChanged.connect(self._sync_req_buttons)
        self.req_table.row_activated.connect(lambda _: self._on_inspect())
        ql.addWidget(self.req_table, 1)

        req_actions = QHBoxLayout()
        self.inspect_btn = CampusButton("Inspect & Documents", variant="default")
        self.inspect_btn.clicked.connect(self._on_inspect)
        self.process_btn = CampusButton("Process / Transition", variant="solid")
        self.process_btn.clicked.connect(self._on_transition)
        self.generate_pdf_btn = CampusButton("Generate Official PDF", variant="default")
        self.generate_pdf_btn.clicked.connect(self._on_generate_pdf)
        req_actions.addWidget(self.inspect_btn)
        req_actions.addWidget(self.process_btn)
        req_actions.addWidget(self.generate_pdf_btn)
        req_actions.addStretch(1)
        ql.addLayout(req_actions)

        self.pagination = CampusPaginationBar()
        self.pagination.page_changed.connect(self._on_page_changed)
        ql.addWidget(self.pagination)
        self.tabs.addTab(q_tab, "Requests Queue")

        # Tab 2: Services
        s_tab = QWidget()
        sl = QVBoxLayout(s_tab)
        sb = QHBoxLayout()
        self.new_svc_btn = CampusButton("New Service", variant="solid")
        self.new_svc_btn.clicked.connect(self._on_new_service)
        self.toggle_svc_btn = CampusButton("Toggle Active", variant="default")
        self.toggle_svc_btn.setEnabled(False)
        self.toggle_svc_btn.clicked.connect(self._on_toggle_service)
        sb.addWidget(self.new_svc_btn)
        sb.addWidget(self.toggle_svc_btn)
        sb.addStretch(1)
        sl.addLayout(sb)
        self.svc_empty = CampusEmptyState(
            "No administrative services configured",
            "Create a service above to accept document requests.",
        )
        self.svc_empty.setVisible(False)
        sl.addWidget(self.svc_empty)
        self.svc_table = CampusTable(["Code", "Title", "Category", "Template", "Endorsement", "SLA (h)", "Active"])
        self.svc_table.itemSelectionChanged.connect(
            lambda: self.toggle_svc_btn.setEnabled(self.svc_table.selected_row_data() is not None)
        )
        sl.addWidget(self.svc_table, 1)
        self.tabs.addTab(s_tab, "Administrative Services")

        # Tab 3: Templates
        t_tab = QWidget()
        tl = QVBoxLayout(t_tab)
        tb = QHBoxLayout()
        self.new_tpl_btn = CampusButton("New Template", variant="solid")
        self.new_tpl_btn.clicked.connect(self._on_new_template)
        self.edit_tpl_btn = CampusButton("Edit Template", variant="default")
        self.edit_tpl_btn.setEnabled(False)
        self.edit_tpl_btn.clicked.connect(self._on_edit_template)
        tb.addWidget(self.new_tpl_btn)
        tb.addWidget(self.edit_tpl_btn)
        tb.addStretch(1)
        tl.addLayout(tb)
        self.tpl_empty = CampusEmptyState(
            "No document templates configured",
            "Create a document template above before publishing services.",
        )
        self.tpl_empty.setVisible(False)
        tl.addWidget(self.tpl_empty)
        self.tpl_table = CampusTable(["Slug", "Title", "Version", "Active", "Created"])
        self.tpl_table.itemSelectionChanged.connect(
            lambda: self.edit_tpl_btn.setEnabled(self.tpl_table.selected_row_data() is not None)
        )
        self.tpl_table.row_activated.connect(lambda _: self._on_edit_template())
        tl.addWidget(self.tpl_table, 1)
        self.tabs.addTab(t_tab, "Document Templates")

        # Tab 4: Document Vault & Offline Verification
        v_tab = QWidget()
        vl = QVBoxLayout(v_tab)
        vl.setSpacing(10)

        top_cards = QHBoxLayout()
        top_cards.setSpacing(12)

        ver_card = CampusCard()
        ver_title = QLabel("Offline Document Verification (Privacy-Preserving)")
        ver_title.setProperty("role", "subtitle")
        ver_card.body_layout.addWidget(ver_title)
        ver_row = QHBoxLayout()
        self.verify_input = CampusInput(placeholder="Enter verification code (VER-XXXXXXXXXXXX)...")
        self.verify_input.returnPressed.connect(self._on_verify_code)
        self.verify_btn = CampusButton("Verify Code", variant="solid")
        self.verify_btn.clicked.connect(self._on_verify_code)
        ver_row.addWidget(self.verify_input, 1)
        ver_row.addWidget(self.verify_btn)
        ver_card.body_layout.addLayout(ver_row)
        ver_status = QHBoxLayout()
        self.verify_badge = CampusBadge("Not Checked", "neutral")
        self.verify_result_lbl = QLabel("Enter any QR verification code to validate vault SHA-256 without exposing PII.")
        self.verify_result_lbl.setProperty("role", "muted")
        self.verify_result_lbl.setWordWrap(True)
        ver_status.addWidget(self.verify_badge)
        ver_status.addWidget(self.verify_result_lbl, 1)
        ver_card.body_layout.addLayout(ver_status)
        top_cards.addWidget(ver_card, 1)

        pol_card = CampusCard(muted=True)
        pol_title = QLabel("Vault Storage Governance & Integrity")
        pol_title.setProperty("role", "subtitle")
        pol_card.body_layout.addWidget(pol_title)
        self.policy_lbl = QLabel("Loading vault storage policy...")
        self.policy_lbl.setProperty("role", "muted")
        self.policy_lbl.setWordWrap(True)
        pol_card.body_layout.addWidget(self.policy_lbl)
        pol_btn_row = QHBoxLayout()
        self.integrity_scan_btn = CampusButton("Scan Vault Integrity", variant="default")
        self.integrity_scan_btn.clicked.connect(self._on_scan_vault)
        self.integrity_result_lbl = QLabel("")
        self.integrity_result_lbl.setProperty("role", "mono")
        pol_btn_row.addWidget(self.integrity_scan_btn)
        pol_btn_row.addWidget(self.integrity_result_lbl, 1)
        pol_card.body_layout.addLayout(pol_btn_row)
        top_cards.addWidget(pol_card, 1)

        vl.addLayout(top_cards)

        self.vault_empty = CampusEmptyState(
            "No documents in vault yet",
            "Uploaded attachments and issued official PDFs will appear here.",
        )
        self.vault_empty.setVisible(False)
        vl.addWidget(self.vault_empty)
        self.vault_table = CampusTable(
            ["Kind", "Filename", "MIME", "Size (B)", "Verification Code", "SHA-256 Prefix", "Created"]
        )
        self.vault_table.itemSelectionChanged.connect(self._sync_vault_buttons)
        self.vault_table.row_activated.connect(lambda _: self._on_preview_vault_doc())
        vl.addWidget(self.vault_table, 1)

        vault_actions = QHBoxLayout()
        self.vault_preview_btn = CampusButton("Preview (PyMuPDF)", variant="solid")
        self.vault_preview_btn.setEnabled(False)
        self.vault_preview_btn.clicked.connect(self._on_preview_vault_doc)
        self.vault_save_btn = CampusButton("Download Copy", variant="default")
        self.vault_save_btn.setEnabled(False)
        self.vault_save_btn.clicked.connect(self._on_save_vault_doc)
        vault_actions.addWidget(self.vault_preview_btn)
        vault_actions.addWidget(self.vault_save_btn)
        vault_actions.addStretch(1)
        vl.addLayout(vault_actions)

        self.tabs.addTab(v_tab, "Document Vault & Verification")

        root.addWidget(self.tabs, 1)
        self._sync_req_buttons()
        self._sync_vault_buttons()

    def _reset_page_and_refresh(self) -> None:
        self._page = 1
        self.refresh()

    def _on_page_changed(self, page: int) -> None:
        self._page = page
        self.refresh()

    def refresh(self) -> None:
        if not self.session.is_authenticated:
            return
        is_admin = self.session.is_admin_or_above
        self.new_req_btn.setVisible(is_admin)
        self.generate_pdf_btn.setVisible(is_admin)
        self.integrity_scan_btn.setVisible(is_admin)
        self.tabs.setTabVisible(1, is_admin)
        self.tabs.setTabVisible(2, is_admin)

        self.error_banner.clear()
        self.loading.setVisible(True)
        q = self.search_input.text().strip() or None
        st = str(self.status_filter.currentData() or "") or None
        pr = str(self.prio_filter.currentData() or "") or None

        def _fetch():
            reqs = self.api_client.list_requests(status=st, priority=pr, q=q, page=self._page, page_size=25)
            services = self.api_client.list_services()
            templates = self.api_client.list_templates() if is_admin else []
            students = self.api_client.list_students() if is_admin else []
            courses = self.api_client.list_courses() if is_admin else []
            teachers = self.api_client.list_teachers() if is_admin else []
            docs = self.api_client.list_documents()
            policy = self.api_client.get_storage_policy()
            return reqs, services, templates, students, courses, teachers, docs, policy

        self.runner.submit(_fetch, self._on_loaded, self._on_error)

    def _on_loaded(self, data: tuple) -> None:
        (
            reqs_page,
            self._services,
            self._templates,
            self._students,
            self._courses,
            self._teachers,
            self._documents,
            policy,
        ) = data
        self.loading.setVisible(False)
        items: list[dict[str, Any]] = list(reqs_page.get("items") or [])
        self.pagination.update_state(
            int(reqs_page.get("page", 1)),
            int(reqs_page.get("total_pages", 1)),
            int(reqs_page.get("total", 0)),
        )

        if not items:
            self.req_empty.setVisible(True)
            self.req_table.set_rows(["Reference", "Service", "Student", "Course", "Priority", "Status", "Submitted"], [], [])
        else:
            self.req_empty.setVisible(False)
            self.req_table.set_rows(
                ["Reference", "Service", "Student", "Course", "Priority", "Status", "Submitted"],
                [
                    [
                        str(r.get("reference_code", "")),
                        f"{r.get('service_code', '')} — {r.get('service_title', '')}",
                        f"{r.get('student_name', '')} ({r.get('student_institutional_id', '')})",
                        str(r.get("course_code") or "—"),
                        str(r.get("priority", "")),
                        str(r.get("status", "")),
                        str(r.get("submitted_at", ""))[:19].replace("T", " "),
                    ]
                    for r in items
                ],
                items,
            )

        self.svc_empty.setVisible(not self._services)
        self.svc_table.set_rows(
            ["Code", "Title", "Category", "Template", "Endorsement", "SLA (h)", "Active"],
            [
                [
                    str(s["code"]),
                    str(s["title"]),
                    str(s["category"]),
                    str(s["template_title"]),
                    "Required" if s["requires_teacher_endorsement"] else "No",
                    str(s["sla_hours"]),
                    "Active" if s["is_active"] else "Inactive",
                ]
                for s in self._services
            ],
            self._services,
        )
        self.tpl_empty.setVisible(not self._templates)
        self.tpl_table.set_rows(
            ["Slug", "Title", "Version", "Active", "Created"],
            [
                [
                    str(t["slug"]),
                    str(t["title"]),
                    str(t["version"]),
                    "Yes" if t["is_active"] else "No",
                    str(t["created_at"])[:10],
                ]
                for t in self._templates
            ],
            self._templates,
        )
        self.vault_empty.setVisible(not self._documents)
        self.vault_table.set_rows(
            ["Kind", "Filename", "MIME", "Size (B)", "Verification Code", "SHA-256 Prefix", "Created"],
            [
                [
                    str(d.get("kind", "")),
                    str(d.get("original_filename", "")),
                    str(d.get("mime_type", "")),
                    str(d.get("size_bytes", 0)),
                    str(d.get("verification_code") or "—"),
                    str(d.get("sha256_hex", ""))[:14],
                    str(d.get("created_at", ""))[:19].replace("T", " "),
                ]
                for d in self._documents
            ],
            self._documents,
        )
        total_kb = max(1, int(policy.get("vault_total_bytes", 0)) // 1024) if policy.get("vault_total_bytes") else 0
        self.policy_lbl.setText(
            f"Max Upload: {policy.get('max_upload_mb')} MB · Retention: {policy.get('retention_days')} days · "
            f"Student Cancel: {'Enabled' if policy.get('student_cancellation_allowed') else 'Disabled'} · "
            f"Vault Files: {policy.get('vault_document_count')} ({total_kb} KB)"
        )
        self._sync_req_buttons()
        self._sync_vault_buttons()

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

    def _sync_req_buttons(self) -> None:
        row = self.req_table.selected_row_data()
        has_sel = row is not None
        self.inspect_btn.setEnabled(has_sel)
        self.process_btn.setEnabled(has_sel)
        can_gen = (
            self.session.is_admin_or_above
            and row is not None
            and str(row.get("status", "")) in {"approved", "issued", "completed"}
        )
        self.generate_pdf_btn.setEnabled(can_gen)

    def _sync_vault_buttons(self) -> None:
        has_doc = self.vault_table.selected_row_data() is not None
        self.vault_preview_btn.setEnabled(has_doc)
        self.vault_save_btn.setEnabled(has_doc)

    def _on_generate_pdf(self) -> None:
        row = self.req_table.selected_row_data()
        if not row:
            return
        self.generate_pdf_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.generate_official_pdf(str(row["id"])),
            lambda doc: (
                self.toast_cb(
                    f"Official PDF issued ({doc.get('verification_code') or doc.get('original_filename')}).",
                    "success",
                ),
                self.refresh(),
            ),
            lambda e: (
                self._sync_req_buttons(),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )

    def _on_inspect(self) -> None:
        row = self.req_table.selected_row_data()
        if not row:
            return
        self.runner.submit(
            lambda: self.api_client.get_request(str(row["id"])),
            self._show_detail_dialog,
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _show_detail_dialog(self, detail: dict[str, Any]) -> None:
        req_id = str(detail["id"])
        dlg = CampusDialog(
            title=f"Request {detail.get('reference_code')}",
            subtitle=f"{detail.get('service_title')} · Student: {detail.get('student_name')} · Status: {detail.get('status')}",
            show_submit=False,
            cancel_text="Close",
            min_width=660,
            parent=self,
        )

        inner_tabs = QTabWidget()
        inner_tabs.setProperty("data-slot", "tabs")

        # Sub-tab 1: Overview & History
        ov_tab = QWidget()
        ov_l = QVBoxLayout(ov_tab)
        payload_lbl = QLabel(f"Submitted Payload: {json.dumps(detail.get('payload') or {})}")
        payload_lbl.setProperty("role", "mono")
        payload_lbl.setWordWrap(True)
        ov_l.addWidget(payload_lbl)

        hist = list(detail.get("history") or [])
        hist_table = CampusTable(["Timestamp", "From", "To", "Actor", "Rationale"])
        hist_table.set_rows(
            ["Timestamp", "From", "To", "Actor", "Rationale"],
            [
                [
                    str(h.get("created_at", ""))[:19].replace("T", " "),
                    str(h.get("from_status") or "—"),
                    str(h.get("to_status", "")),
                    str(h.get("actor_name") or "System"),
                    str(h.get("rationale", "")),
                ]
                for h in hist
            ],
        )
        ov_l.addWidget(hist_table, 1)

        if self.session.is_admin_or_above and str(detail.get("status", "")) in {
            "submitted",
            "in_review",
            "action_required",
            "approved",
        }:
            cancel_row = QHBoxLayout()
            cancel_reason_in = CampusInput(placeholder="Cancellation reason (admin override)...")
            cancel_btn = CampusButton("Cancel Request", variant="destructive")

            def _do_cancel() -> None:
                reason = cancel_reason_in.text().strip() or "Cancelled by administrator"
                cancel_btn.setEnabled(False)
                self.runner.submit(
                    lambda: self.api_client.cancel_request(req_id, reason),
                    lambda _: (
                        self.toast_cb("Request cancelled.", "success"),
                        dlg.accept(),
                        self.refresh(),
                    ),
                    lambda e: (
                        cancel_btn.setEnabled(True),
                        dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                    ),
                )

            cancel_btn.clicked.connect(_do_cancel)
            cancel_row.addWidget(cancel_reason_in, 1)
            cancel_row.addWidget(cancel_btn)
            ov_l.addLayout(cancel_row)

        inner_tabs.addTab(ov_tab, "Overview & History")

        # Sub-tab 2: Documents & Attachments
        docs_tab = QWidget()
        dl = QVBoxLayout(docs_tab)
        docs_state: list[dict[str, Any]] = list(detail.get("documents") or [])
        docs_table = CampusTable(["Kind", "Filename", "Size (B)", "Verification Code", "Created"])

        def _populate_docs(doc_rows: list[dict[str, Any]]) -> None:
            docs_state.clear()
            docs_state.extend(doc_rows)
            docs_table.set_rows(
                ["Kind", "Filename", "Size (B)", "Verification Code", "Created"],
                [
                    [
                        str(d.get("kind", "")),
                        str(d.get("original_filename", "")),
                        str(d.get("size_bytes", 0)),
                        str(d.get("verification_code") or "—"),
                        str(d.get("created_at", ""))[:19].replace("T", " "),
                    ]
                    for d in docs_state
                ],
                docs_state,
            )

        _populate_docs(docs_state)
        dl.addWidget(docs_table, 1)

        doc_btns = QHBoxLayout()
        preview_btn = CampusButton("Preview (PyMuPDF)", variant="solid")
        analyze_doc_btn = CampusButton("Analyze PDF (AI)", variant="default")
        save_btn = CampusButton("Save Copy", variant="default")
        attach_btn = CampusButton("Attach File", variant="default")
        preview_btn.setEnabled(False)
        analyze_doc_btn.setEnabled(False)
        save_btn.setEnabled(False)

        def _sync_doc_btns() -> None:
            sel = docs_table.selected_row_data() is not None
            preview_btn.setEnabled(sel)
            analyze_doc_btn.setEnabled(sel)
            save_btn.setEnabled(sel)

        docs_table.itemSelectionChanged.connect(_sync_doc_btns)
        docs_table.row_activated.connect(
            lambda d: _PdfPreviewDialog(d, self.api_client, self.runner, self.toast_cb, dlg).exec()
        )

        def _open_preview() -> None:
            d = docs_table.selected_row_data()
            if d:
                _PdfPreviewDialog(d, self.api_client, self.runner, self.toast_cb, dlg).exec()

        def _analyze_doc() -> None:
            d = docs_table.selected_row_data()
            if not d:
                return
            analyze_doc_btn.setEnabled(False)

            def _show_doc_analysis(res: dict[str, Any]) -> None:
                analyze_doc_btn.setEnabled(True)
                adlg = CampusDialog(
                    title=f"AI Document Analysis — {res.get('original_filename')}",
                    subtitle=str(res.get("disclaimer", "")),
                    show_submit=False,
                    cancel_text="Close",
                    min_width=560,
                    parent=dlg,
                )
                badge = CampusBadge(
                    f"Advisory: {res.get('predicted_document_type')} ({float(res.get('confidence', 0)) * 100:.1f}%)",
                    "info",
                )
                adlg.body_layout.addWidget(badge)
                summary = (
                    f"Mode: {res.get('inference_mode')} · Pages: {res.get('page_count')} · "
                    f"Words: {res.get('word_count')} · Needs OCR: {res.get('needs_ocr')}\n\n"
                    f"Extracted Metadata:\n{json.dumps(res.get('extracted_metadata') or {}, indent=2)}\n\n"
                    f"Text Excerpt:\n{res.get('text_excerpt') or '(no embedded text extracted)'}"
                )
                if res.get("limitations"):
                    summary += "\n\nLimitations:\n- " + "\n- ".join(str(x) for x in res["limitations"])
                info_lbl = QLabel(summary)
                info_lbl.setWordWrap(True)
                info_lbl.setProperty("role", "mono")
                adlg.body_layout.addWidget(info_lbl)
                adlg.exec()

            self.runner.submit(
                lambda: self.api_client.analyze_document(str(d["id"])),
                _show_doc_analysis,
                lambda e: (
                    analyze_doc_btn.setEnabled(True),
                    dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                ),
            )

        def _save_doc() -> None:
            d = docs_table.selected_row_data()
            if not d:
                return
            path_str, _ = QFileDialog.getSaveFileName(dlg, "Save Document Copy", str(d.get("original_filename", "doc.pdf")))
            if not path_str:
                return
            self.runner.submit(
                lambda: self.api_client.download_document_bytes(str(d["id"])),
                lambda raw: (
                    Path(path_str).write_bytes(raw),
                    self.toast_cb(f"Saved {Path(path_str).name}.", "success"),
                ),
                lambda e: dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            )

        def _attach_file() -> None:
            file_path_str, _ = QFileDialog.getOpenFileName(
                dlg,
                "Attach PDF or Image",
                "",
                "Documents (*.pdf *.png *.jpg *.jpeg)",
            )
            if not file_path_str:
                return
            p = Path(file_path_str)
            mime, _ = mimetypes.guess_type(p.name)
            raw = p.read_bytes()
            attach_btn.setEnabled(False)
            self.runner.submit(
                lambda: self.api_client.upload_request_attachment(
                    req_id,
                    p.name,
                    raw,
                    mime or "application/octet-stream",
                ),
                lambda new_doc: (
                    attach_btn.setEnabled(True),
                    _populate_docs(docs_state + [new_doc]),
                    self.toast_cb(f"Attached {new_doc.get('original_filename')}.", "success"),
                    self.refresh(),
                ),
                lambda e: (
                    attach_btn.setEnabled(True),
                    dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                ),
            )

        preview_btn.clicked.connect(_open_preview)
        analyze_doc_btn.clicked.connect(_analyze_doc)
        save_btn.clicked.connect(_save_doc)
        attach_btn.clicked.connect(_attach_file)
        can_attach = self.session.is_admin_or_above or str(detail.get("status", "")) in {
            "submitted",
            "in_review",
            "action_required",
        }
        attach_btn.setVisible(can_attach)
        doc_btns.addWidget(preview_btn)
        doc_btns.addWidget(analyze_doc_btn)
        doc_btns.addWidget(save_btn)
        doc_btns.addWidget(attach_btn)
        doc_btns.addStretch(1)
        dl.addLayout(doc_btns)

        inner_tabs.addTab(docs_tab, f"Documents & Attachments ({len(docs_state)})")

        # Sub-tab 3: AI Assistance (Strictly Advisory)
        ai_tab = QWidget()
        ail = QVBoxLayout(ai_tab)
        ai_top = QHBoxLayout()
        ai_badge = CampusBadge("AI Advisory Only — Human Approval Required", "info")
        run_ai_btn = CampusButton("Run AI Triage & Completeness (CPU)", variant="solid")
        ai_top.addWidget(ai_badge)
        ai_top.addStretch(1)
        ai_top.addWidget(run_ai_btn)
        ail.addLayout(ai_top)

        ai_out_lbl = QLabel(
            "Click 'Run AI Triage & Completeness' to compute local CPU category/priority suggestions, "
            "similar requests, and template completeness checks. Request status is never modified automatically."
        )
        ai_out_lbl.setWordWrap(True)
        ai_out_lbl.setProperty("role", "mono")
        ail.addWidget(ai_out_lbl, 1)

        def _run_ai_assist() -> None:
            run_ai_btn.setEnabled(False)
            ai_out_lbl.setText("Running local CPU triage & completeness inspection...")

            def _fetch_ai():
                triage = self.api_client.triage_request(req_id)
                comp = self.api_client.check_request_completeness(req_id)
                return triage, comp

            def _ok_ai(res: tuple) -> None:
                run_ai_btn.setEnabled(True)
                triage, comp = res
                sim_lines = [
                    f"  - {s.get('reference_code')} ({s.get('service_title')}, {float(s.get('similarity_score', 0))*100:.0f}%)"
                    for s in (triage.get("similar_requests") or [])
                ]
                check_lines = [
                    f"  [{'OK' if c.get('passed') else 'MISS'}] {c.get('check')}: {c.get('detail')}"
                    for c in (comp.get("checks") or [])
                ]
                text = (
                    f"Advisory Category: {triage.get('predicted_category')} "
                    f"({float(triage.get('confidence', 0))*100:.1f}% · mode={triage.get('inference_mode')})\n"
                    f"Suggested Priority Cue: {triage.get('suggested_priority')} · Latency: {triage.get('latency_ms')} ms\n"
                    f"Completeness Score: {float(comp.get('completeness_score', 0))*100:.0f}% "
                    f"(Complete={comp.get('is_complete')})\n\n"
                    "Completeness Checks:\n"
                    + ("\n".join(check_lines) if check_lines else "  (none)")
                    + "\n\nSimilar Requests:\n"
                    + ("\n".join(sim_lines) if sim_lines else "  (no close historical matches)")
                )
                if triage.get("limitations") or comp.get("warnings"):
                    notes = list(triage.get("limitations") or []) + list(comp.get("warnings") or [])
                    text += "\n\nNotices & Limitations:\n- " + "\n- ".join(str(x) for x in notes)
                ai_out_lbl.setText(text)

            self.runner.submit(
                _fetch_ai,
                _ok_ai,
                lambda e: (
                    run_ai_btn.setEnabled(True),
                    dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                ),
            )

        run_ai_btn.clicked.connect(_run_ai_assist)
        inner_tabs.addTab(ai_tab, "AI Assistance (Advisory)")

        dlg.body_layout.addWidget(inner_tabs, 1)
        dlg.exec()

    def _on_transition(self) -> None:
        row = self.req_table.selected_row_data()
        if not row:
            return
        dlg = _TransitionDialog(row, self.session.role or "admin", self.api_client, self.runner, self.toast_cb, self)
        if dlg.exec():
            self.refresh()

    def _on_new_request(self) -> None:
        active_svcs = [s for s in self._services if s.get("is_active")]
        if not active_svcs or not self._students:
            self.error_banner.show_error("Create an Active Service and at least one Student first.", show_retry=False)
            return
        dlg = CampusDialog("Submit Request on Behalf of Student", submit_text="Submit Request", parent=self)
        svc_sel = CampusSelect()
        svc_sel.set_items([(f"{s['code']} — {s['title']}", s["id"]) for s in active_svcs])
        stu_sel = CampusSelect()
        stu_sel.set_items(
            [(f"{s['user']['institutional_id']} — {s['user']['full_name']}", s["user"]["id"]) for s in self._students]
        )
        crs_sel = CampusSelect()
        crs_sel.set_items([("None", None)] + [(f"{c['code']} — {c['title']}", c["id"]) for c in self._courses])
        tch_sel = CampusSelect()
        tch_sel.set_items([("None", None)] + [(f"{t['user']['full_name']}", t["user"]["id"]) for t in self._teachers])
        prio_sel = CampusSelect()
        prio_sel.set_items([("Normal", "normal"), ("High", "high"), ("Urgent", "urgent"), ("Low", "low")])
        note_in = CampusInput(placeholder="Purpose / reason for request")

        for lbl, ctrl in (
            ("Service", svc_sel),
            ("Student", stu_sel),
            ("Related Course", crs_sel),
            ("Assigned Teacher", tch_sel),
            ("Priority", prio_sel),
            ("Reason", note_in),
        ):
            dlg.body_layout.addWidget(CampusField(lbl, control=ctrl))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            dlg.submit_btn.setEnabled(False)
            payload = {
                "service_id": str(svc_sel.currentData()),
                "student_id": str(stu_sel.currentData()),
                "course_id": crs_sel.currentData(),
                "assigned_teacher_id": tch_sel.currentData(),
                "priority": str(prio_sel.currentData()),
                "payload": {"reason": note_in.text().strip()},
            }
            self.runner.submit(
                lambda: self.api_client.create_request(payload),
                lambda _: (
                    dlg.submit_btn.setEnabled(True),
                    self.toast_cb("Request created.", "success"),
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

    def _on_new_template(self) -> None:
        dlg = CampusDialog("New Document Template", submit_text="Create Template", min_width=520, parent=self)
        slug_in = CampusInput(placeholder="enrollment-cert")
        title_in = CampusInput(placeholder="Enrollment Certificate")
        schema_edit = CampusTextarea()
        schema_edit.setPlainText(json.dumps({"fields": ["reason"]}, indent=2))
        layout_edit = CampusTextarea()
        layout_edit.setPlainText(
            json.dumps(
                {
                    "document_heading": "Official Certificate",
                    "signatory_title": "Authorized Institutional Signatory",
                    "include_courses_table": True,
                },
                indent=2,
            )
        )
        dlg.body_layout.addWidget(CampusField("Slug", control=slug_in))
        dlg.body_layout.addWidget(CampusField("Title", control=title_in))
        dlg.body_layout.addWidget(CampusField("Form Schema (JSON)", control=schema_edit))
        dlg.body_layout.addWidget(CampusField("PDF Layout Config (JSON)", control=layout_edit))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            try:
                form_schema = json.loads(schema_edit.toPlainText().strip() or "{}")
                pdf_layout = json.loads(layout_edit.toPlainText().strip() or "{}")
            except ValueError as exc:
                dlg.error_banner.show_error(f"Invalid JSON: {exc}", show_retry=False)
                return
            payload = {
                "slug": slug_in.text().strip(),
                "title": title_in.text().strip(),
                "form_schema": form_schema,
                "pdf_layout_config": pdf_layout,
            }
            self.runner.submit(
                lambda: self.api_client.create_template(payload),
                lambda _: (self.toast_cb("Template created.", "success"), dlg.accept(), self.refresh()),
                lambda e: dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _on_edit_template(self) -> None:
        tpl = self.tpl_table.selected_row_data()
        if not tpl:
            return
        dlg = CampusDialog(
            f"Edit Template — {tpl.get('slug')}",
            subtitle=f"Current Version: v{tpl.get('version')}",
            submit_text="Save Template Changes",
            min_width=520,
            parent=self,
        )
        title_in = CampusInput()
        title_in.setText(str(tpl.get("title", "")))
        active_chk = CampusCheckbox("Template Active", checked=bool(tpl.get("is_active", True)))
        schema_edit = CampusTextarea()
        schema_edit.setPlainText(json.dumps(tpl.get("form_schema") or {}, indent=2))
        layout_edit = CampusTextarea()
        layout_edit.setPlainText(json.dumps(tpl.get("pdf_layout_config") or {}, indent=2))

        dlg.body_layout.addWidget(CampusField("Title", control=title_in))
        dlg.body_layout.addWidget(active_chk)
        dlg.body_layout.addWidget(CampusField("Form Schema (JSON)", control=schema_edit))
        dlg.body_layout.addWidget(CampusField("PDF Layout Config (JSON)", control=layout_edit))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            try:
                form_schema = json.loads(schema_edit.toPlainText().strip() or "{}")
                pdf_layout = json.loads(layout_edit.toPlainText().strip() or "{}")
            except ValueError as exc:
                dlg.error_banner.show_error(f"Invalid JSON: {exc}", show_retry=False)
                return
            payload = {
                "title": title_in.text().strip(),
                "is_active": active_chk.isChecked(),
                "form_schema": form_schema,
                "pdf_layout_config": pdf_layout,
            }
            self.runner.submit(
                lambda: self.api_client.update_template(str(tpl["id"]), payload),
                lambda updated: (
                    self.toast_cb(f"Template updated to v{updated.get('version')}.", "success"),
                    dlg.accept(),
                    self.refresh(),
                ),
                lambda e: dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _on_new_service(self) -> None:
        if not self._templates:
            self.error_banner.show_error("Create a Document Template first.", show_retry=False)
            return
        dlg = CampusDialog("New Administrative Service", submit_text="Create Service", parent=self)
        code_in = CampusInput(placeholder="CERT-ENR")
        title_in = CampusInput(placeholder="Certificate of Enrollment")
        cat_in = CampusInput(placeholder="Certificates")
        tpl_sel = CampusSelect()
        tpl_sel.set_items([(f"{t['slug']} — {t['title']}", t["id"]) for t in self._templates])
        end_chk = CampusCheckbox("Requires Teacher Endorsement", checked=False)
        sla_spin = QSpinBox()
        sla_spin.setProperty("data-slot", "input")
        sla_spin.setRange(1, 720)
        sla_spin.setValue(48)
        for lbl, ctrl in (
            ("Code", code_in),
            ("Title", title_in),
            ("Category", cat_in),
            ("Document Template", tpl_sel),
            ("SLA (Hours)", sla_spin),
        ):
            dlg.body_layout.addWidget(CampusField(lbl, control=ctrl))
        dlg.body_layout.addWidget(end_chk)
        dlg.submit_btn.clicked.disconnect()

        def _do():
            payload = {
                "code": code_in.text().strip(),
                "title": title_in.text().strip(),
                "category": cat_in.text().strip() or "General",
                "template_id": str(tpl_sel.currentData()),
                "requires_teacher_endorsement": end_chk.isChecked(),
                "sla_hours": int(sla_spin.value()),
            }
            self.runner.submit(
                lambda: self.api_client.create_service(payload),
                lambda _: (self.toast_cb("Service created.", "success"), dlg.accept(), self.refresh()),
                lambda e: dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _on_toggle_service(self) -> None:
        svc = self.svc_table.selected_row_data()
        if not svc:
            return
        new_state = not bool(svc.get("is_active", True))
        self.runner.submit(
            lambda: self.api_client.update_service(str(svc["id"]), {"is_active": new_state}),
            lambda _: (self.toast_cb("Service status updated.", "success"), self.refresh()),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_verify_code(self) -> None:
        code = self.verify_input.text().strip()
        if not code:
            return
        self.verify_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.verify_document_code(code),
            self._on_verify_loaded,
            lambda e: (
                self.verify_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )

    def _on_verify_loaded(self, res: dict[str, Any]) -> None:
        self.verify_btn.setEnabled(True)
        status_str = str(res.get("document_status", "not_found"))
        if res.get("valid"):
            self.verify_badge.set_tone("Authentic", "success")
        elif status_str in {"revoked", "tampered"}:
            self.verify_badge.set_tone(status_str.title(), "destructive")
        else:
            self.verify_badge.set_tone("Not Found", "warning")
        self.verify_result_lbl.setText(
            f"Institution: {res.get('institution_name') or '—'} · "
            f"Service: {res.get('service_title') or '—'} · "
            f"Ref: {res.get('reference_code') or '—'} · "
            f"SHA-256: {res.get('sha256_prefix') or '—'} · "
            f"Issued: {str(res.get('issued_at') or '—')[:19].replace('T', ' ')}"
        )

    def _on_scan_vault(self) -> None:
        self.integrity_scan_btn.setEnabled(False)
        self.runner.submit(
            self.api_client.verify_vault_integrity,
            self._on_scan_loaded,
            lambda e: (
                self.integrity_scan_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )

    def _on_scan_loaded(self, report: dict[str, Any]) -> None:
        self.integrity_scan_btn.setEnabled(True)
        checked = int(report.get("checked_count", 0))
        valid = int(report.get("valid_count", 0))
        issues = int(report.get("issue_count", 0))
        self.integrity_result_lbl.setText(f"Checked: {checked} | Valid: {valid} | Issues: {issues}")
        tone = "success" if issues == 0 else "error"
        self.toast_cb(f"Vault integrity scan: {valid}/{checked} valid ({issues} issues).", tone)

    def _on_preview_vault_doc(self) -> None:
        doc = self.vault_table.selected_row_data()
        if doc:
            _PdfPreviewDialog(doc, self.api_client, self.runner, self.toast_cb, self).exec()

    def _on_save_vault_doc(self) -> None:
        doc = self.vault_table.selected_row_data()
        if not doc:
            return
        path_str, _ = QFileDialog.getSaveFileName(self, "Save Document Copy", str(doc.get("original_filename", "doc.pdf")))
        if not path_str:
            return
        self.vault_save_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.download_document_bytes(str(doc["id"])),
            lambda raw: (
                Path(path_str).write_bytes(raw),
                self.vault_save_btn.setEnabled(True),
                self.toast_cb(f"Saved {Path(path_str).name}.", "success"),
            ),
            lambda e: (
                self.vault_save_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )
