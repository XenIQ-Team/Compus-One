"""Local CPU AI Assistant: Intelligent Search, Policy Corpus, and Model / Resource Governance (M13)."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QHBoxLayout, QLabel, QTabWidget, QVBoxLayout, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusBadge,
    CampusButton,
    CampusCard,
    CampusConfirmDialog,
    CampusDialog,
    CampusEmptyState,
    CampusErrorBanner,
    CampusField,
    CampusInput,
    CampusLoadingState,
    CampusTable,
    CampusTextarea,
)
from app.state import SessionState


class AiAssistantView(QWidget):
    """Native PySide6 workspace for local TF-IDF search, policies, and CPU AI model telemetry."""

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
        self._policies: list[dict[str, Any]] = []
        self._runs: list[dict[str, Any]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        title = QLabel("Local AI Assistant & Policies")
        title.setProperty("role", "title")
        sub = QLabel(
            "100% offline CPU inference (scikit-learn & PyMuPDF). Outputs are advisory only and never replace human approval."
        )
        sub.setProperty("role", "muted")
        sub.setWordWrap(True)
        tc.addWidget(title)
        tc.addWidget(sub)
        head.addLayout(tc, 1)
        self.advisory_badge = CampusBadge("Advisory Only · CPU Local", "info")
        self.refresh_btn = CampusButton("Refresh", variant="default")
        self.refresh_btn.clicked.connect(self.refresh)
        head.addWidget(self.advisory_badge)
        head.addWidget(self.refresh_btn)
        root.addLayout(head)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh)
        root.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Loading local AI workspace...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        self.tabs = QTabWidget()
        self.tabs.setProperty("data-slot", "tabs")

        # Tab 1: Intelligent Administrative & Policy Search (TF-IDF)
        s_tab = QWidget()
        sl = QVBoxLayout(s_tab)
        sl.setSpacing(10)
        s_row = QHBoxLayout()
        self.search_input = CampusInput(
            placeholder="Ask or search policies, services, and scoped requests (e.g. transcript deadline, visa attestation)..."
        )
        self.search_input.returnPressed.connect(self._on_run_search)
        self.search_btn = CampusButton("Search (Local TF-IDF)", variant="solid")
        self.search_btn.clicked.connect(self._on_run_search)
        s_row.addWidget(self.search_input, 1)
        s_row.addWidget(self.search_btn)
        sl.addLayout(s_row)

        self.search_meta_lbl = QLabel("Enter a query above to rank matching policies, services, notices, and scoped requests.")
        self.search_meta_lbl.setProperty("role", "muted")
        sl.addWidget(self.search_meta_lbl)

        self.search_empty = CampusEmptyState(
            "No ranked matches yet",
            "Run a natural-language or keyword query using the local TF-IDF engine.",
        )
        sl.addWidget(self.search_empty)
        self.search_table = CampusTable(["Score", "Type", "Title", "Category", "Matched Excerpt"])
        self.search_table.setVisible(False)
        sl.addWidget(self.search_table, 1)
        self.tabs.addTab(s_tab, "Intelligent Search")

        # Tab 2: Institutional Policies Corpus (Admin/Super Admin edit; all read)
        p_tab = QWidget()
        pl = QVBoxLayout(p_tab)
        pb = QHBoxLayout()
        self.new_policy_btn = CampusButton("Add Policy Document", variant="solid")
        self.new_policy_btn.clicked.connect(self._on_new_policy)
        self.del_policy_btn = CampusButton("Delete Selected", variant="destructive")
        self.del_policy_btn.setEnabled(False)
        self.del_policy_btn.clicked.connect(self._on_delete_policy)
        pb.addWidget(self.new_policy_btn)
        pb.addWidget(self.del_policy_btn)
        pb.addStretch(1)
        pl.addLayout(pb)

        self.policies_empty = CampusEmptyState(
            "No policy documents indexed yet",
            "Add an institutional policy above to enable local TF-IDF semantic policy retrieval.",
        )
        self.policies_empty.setVisible(False)
        pl.addWidget(self.policies_empty)

        self.policies_table = CampusTable(["Title", "Category", "Active", "Updated", "Excerpt"])
        self.policies_table.itemSelectionChanged.connect(self._sync_policy_buttons)
        pl.addWidget(self.policies_table, 1)
        self.tabs.addTab(p_tab, "Policy Corpus")

        # Tab 3: Local CPU Models & Resource Telemetry (Admin/Super Admin)
        m_tab = QWidget()
        ml = QVBoxLayout(m_tab)
        ml.setSpacing(10)

        res_card = CampusCard(muted=True)
        res_title = QLabel("CPU Resource Monitor & Active Policy Guards")
        res_title.setProperty("role", "subtitle")
        res_card.body_layout.addWidget(res_title)
        self.resource_lbl = QLabel("Loading local CPU/RAM telemetry...")
        self.resource_lbl.setProperty("role", "mono")
        self.resource_lbl.setWordWrap(True)
        self.limitations_lbl = QLabel("")
        self.limitations_lbl.setProperty("role", "muted")
        self.limitations_lbl.setWordWrap(True)
        res_card.body_layout.addWidget(self.resource_lbl)
        res_card.body_layout.addWidget(self.limitations_lbl)
        ml.addWidget(res_card)

        mb = QHBoxLayout()
        self.retrain_btn = CampusButton("Retrain Local Models (CPU)", variant="solid")
        self.retrain_btn.clicked.connect(self._on_retrain)
        self.activate_btn = CampusButton("Activate Selected Run", variant="default")
        self.activate_btn.setEnabled(False)
        self.activate_btn.clicked.connect(self._on_activate_run)
        mb.addWidget(self.retrain_btn)
        mb.addWidget(self.activate_btn)
        mb.addStretch(1)
        ml.addLayout(mb)

        self.runs_empty = CampusEmptyState(
            "No training runs recorded yet",
            "Super Administrators can train or retrain local scikit-learn CPU models above.",
        )
        self.runs_empty.setVisible(False)
        ml.addWidget(self.runs_empty)

        self.runs_table = CampusTable(
            ["Model", "Version", "Status", "Samples", "Classes", "Accuracy", "Macro F1", "Active", "Created"]
        )
        self.runs_table.itemSelectionChanged.connect(self._sync_run_buttons)
        ml.addWidget(self.runs_table, 1)
        self.tabs.addTab(m_tab, "Models & CPU Monitor")

        root.addWidget(self.tabs, 1)

    def refresh(self) -> None:
        if not self.session.is_authenticated:
            return
        is_admin = self.session.is_admin_or_above
        is_super = self.session.is_super_admin
        self.new_policy_btn.setVisible(is_admin)
        self.del_policy_btn.setVisible(is_admin)
        self.retrain_btn.setVisible(is_super)
        self.activate_btn.setVisible(is_super)
        self.tabs.setTabVisible(2, is_admin)

        self.error_banner.clear()
        self.loading.setVisible(True)

        def _fetch():
            policies = self.api_client.list_policy_documents()
            status = self.api_client.get_ai_status() if is_admin else None
            runs = self.api_client.list_ai_model_runs() if is_admin else []
            return policies, status, runs

        self.runner.submit(_fetch, self._on_loaded, self._on_error)

    def _on_loaded(self, result: tuple) -> None:
        self._policies, status, self._runs = result
        self.loading.setVisible(False)

        self.policies_empty.setVisible(not self._policies)
        self.policies_table.set_rows(
            ["Title", "Category", "Active", "Updated", "Excerpt"],
            [
                [
                    str(p.get("title", "")),
                    str(p.get("category", "")),
                    "Yes" if p.get("is_active") else "No",
                    str(p.get("updated_at", ""))[:19].replace("T", " "),
                    str(p.get("content_text", ""))[:90],
                ]
                for p in self._policies
            ],
            self._policies,
        )

        if status is not None:
            res = dict(status.get("resources") or {})
            self.resource_lbl.setText(
                f"Enabled: {status.get('enabled')} · Auto-Decision Prohibited: {status.get('auto_decision_prohibited')} · "
                f"RSS: {res.get('process_rss_mb')} MB / {status.get('max_memory_mb')} MB · "
                f"CPU Cores: {res.get('cpu_logical_cores')} · Models Disk: {res.get('models_disk_kb')} KB · "
                f"Inferences: {res.get('total_inferences')} (Fallbacks: {res.get('fallback_inferences')}) · "
                f"Avg Latency: {res.get('avg_latency_ms')} ms"
            )
            lims = list(status.get("known_limitations") or [])
            self.limitations_lbl.setText("Known Limitations: " + " | ".join(str(x) for x in lims))

        self.runs_empty.setVisible(not self._runs)
        self.runs_table.set_rows(
            ["Model", "Version", "Status", "Samples", "Classes", "Accuracy", "Macro F1", "Active", "Created"],
            [
                [
                    str(r.get("model_name", "")),
                    f"v{r.get('version', 1)}",
                    str(r.get("status", "")),
                    str(r.get("sample_count", 0)),
                    str(r.get("class_count", 0)),
                    str((r.get("metrics") or {}).get("accuracy", "N/A")),
                    str((r.get("metrics") or {}).get("macro_f1", "N/A")),
                    "Active" if r.get("is_active") else "No",
                    str(r.get("created_at", ""))[:19].replace("T", " "),
                ]
                for r in self._runs
            ],
            self._runs,
        )
        self._sync_policy_buttons()
        self._sync_run_buttons()

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

    def _sync_policy_buttons(self) -> None:
        has_sel = self.policies_table.selected_row_data() is not None
        self.del_policy_btn.setEnabled(self.session.is_admin_or_above and has_sel)

    def _sync_run_buttons(self) -> None:
        row = self.runs_table.selected_row_data()
        can_act = self.session.is_super_admin and row is not None and row.get("status") == "ready"
        self.activate_btn.setEnabled(bool(can_act))

    def _on_run_search(self) -> None:
        q = self.search_input.text().strip()
        if not q:
            return
        self.error_banner.clear()
        self.search_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.ai_intelligent_search(q, limit=15),
            self._on_search_loaded,
            lambda e: (
                self.search_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )

    def _on_search_loaded(self, res: dict[str, Any]) -> None:
        self.search_btn.setEnabled(True)
        hits = list(res.get("hits") or [])
        self.search_meta_lbl.setText(
            f"Found {res.get('total', 0)} ranked result(s) in {res.get('latency_ms', 0)} ms "
            f"(Advisory TF-IDF ranking · strictly RBAC-scoped)."
        )
        if not hits:
            self.search_empty.setVisible(True)
            self.search_table.setVisible(False)
            return
        self.search_empty.setVisible(False)
        self.search_table.setVisible(True)
        self.search_table.set_rows(
            ["Score", "Type", "Title", "Category", "Matched Excerpt"],
            [
                [
                    f"{float(h.get('score', 0.0)) * 100:.1f}%",
                    str(h.get("entity_type", "")),
                    str(h.get("title", "")),
                    str(h.get("category", "")),
                    str(h.get("snippet", "")),
                ]
                for h in hits
            ],
            hits,
        )

    def _on_new_policy(self) -> None:
        dlg = CampusDialog("Add Institutional Policy Document", submit_text="Save Policy", min_width=520, parent=self)
        title_in = CampusInput(placeholder="e.g. Official Transcript Eligibility & SLA")
        cat_in = CampusInput(placeholder="Academic Records")
        body_in = CampusTextarea(placeholder="Enter institutional rules, required attachments, and SLA expectations...")
        dlg.body_layout.addWidget(CampusField("Policy Title", control=title_in))
        dlg.body_layout.addWidget(CampusField("Category", control=cat_in))
        dlg.body_layout.addWidget(CampusField("Policy Content", control=body_in))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            t = title_in.text().strip()
            body = body_in.toPlainText().strip()
            if len(t) < 2 or len(body) < 10:
                dlg.error_banner.show_error("Policy title (>=2 chars) and content (>=10 chars) are required.", False)
                return
            payload = {
                "title": t,
                "category": cat_in.text().strip() or "Academic Policy",
                "content_text": body,
            }
            dlg.submit_btn.setEnabled(False)
            self.runner.submit(
                lambda: self.api_client.create_policy_document(payload),
                lambda _: (
                    dlg.submit_btn.setEnabled(True),
                    self.toast_cb("Policy saved to local AI corpus.", "success"),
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

    def _on_delete_policy(self) -> None:
        row = self.policies_table.selected_row_data()
        if not row:
            return
        if not CampusConfirmDialog.ask(
            "Delete Policy Document",
            f"Remove '{row.get('title')}' from the local AI search corpus?",
            confirm_text="Delete",
            destructive=True,
            parent=self,
        ):
            return
        self.runner.submit(
            lambda: self.api_client.delete_policy_document(str(row["id"])),
            lambda _: (self.toast_cb("Policy deleted.", "success"), self.refresh()),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_retrain(self) -> None:
        self.retrain_btn.setEnabled(False)
        self.runner.submit(
            self.api_client.retrain_ai_models,
            lambda res: (
                self.retrain_btn.setEnabled(True),
                self.toast_cb(
                    f"Completed local CPU training ({len(res.get('runs') or [])} model run(s) recorded).",
                    "info",
                ),
                self.refresh(),
            ),
            lambda e: (
                self.retrain_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )

    def _on_activate_run(self) -> None:
        row = self.runs_table.selected_row_data()
        if not row:
            return
        self.activate_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.activate_ai_model_run(str(row["id"])),
            lambda run: (
                self.activate_btn.setEnabled(True),
                self.toast_cb(f"Activated {run.get('model_name')} v{run.get('version')}.", "success"),
                self.refresh(),
            ),
            lambda e: (
                self.activate_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )
