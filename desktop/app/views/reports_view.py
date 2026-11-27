"""Operational Reports and CSV Export view backed by real database aggregations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusButton,
    CampusCard,
    CampusEmptyState,
    CampusErrorBanner,
    CampusLoadingState,
    CampusSeparator,
    CampusTable,
)
from app.state import SessionState


class ReportsView(QWidget):
    """Displays persisted service/status/priority reports and exports CSV snapshots."""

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

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        title = QLabel("Operational Reporting & Exports")
        title.setProperty("role", "title")
        sub = QLabel("Real-time administrative workload breakdowns and auditable CSV exports.")
        sub.setProperty("role", "muted")
        tc.addWidget(title)
        tc.addWidget(sub)
        head.addLayout(tc, 1)

        self.refresh_btn = CampusButton("Refresh", variant="default")
        self.refresh_btn.clicked.connect(self.refresh)
        self.export_req_btn = CampusButton("Export Requests CSV", variant="solid")
        self.export_req_btn.clicked.connect(lambda: self._export_csv("requests"))
        self.export_usr_btn = CampusButton("Export Users CSV", variant="default")
        self.export_usr_btn.clicked.connect(lambda: self._export_csv("users"))
        head.addWidget(self.refresh_btn)
        head.addWidget(self.export_usr_btn)
        head.addWidget(self.export_req_btn)
        root.addLayout(head)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh)
        root.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Computing operational reports...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        self.summary_card = CampusCard()
        sh = QLabel("Aggregate Summary")
        sh.setProperty("role", "heading")
        self.summary_lbl = QLabel("—")
        self.summary_lbl.setProperty("role", "mono")
        self.summary_lbl.setWordWrap(True)
        self.summary_card.body_layout.addWidget(sh)
        self.summary_card.body_layout.addWidget(CampusSeparator())
        self.summary_card.body_layout.addWidget(self.summary_lbl)
        root.addWidget(self.summary_card)

        self.empty = CampusEmptyState("No services configured", "Add administrative services to generate breakdowns.")
        self.empty.setVisible(False)
        root.addWidget(self.empty)

        self.svc_table = CampusTable(["Code", "Service", "Category", "Total", "Pending", "Approved/Issued", "Rejected"])
        root.addWidget(self.svc_table, 1)

    def refresh(self) -> None:
        if not self.session.is_authenticated or not self.session.is_admin_or_above:
            return
        self.error_banner.clear()
        self.loading.setVisible(True)
        self.runner.submit(self.api_client.get_requests_report, self._on_loaded, self._on_error)

    def _on_loaded(self, rep: dict[str, Any]) -> None:
        self.loading.setVisible(False)
        total = int(rep.get("total_requests", 0))
        by_status = rep.get("by_status") or {}
        by_prio = rep.get("by_priority") or {}
        self.summary_lbl.setText(
            f"Total Requests: {total}   |   By Status: {by_status or '{}'}   |   By Priority: {by_prio or '{}'}"
        )

        services = list(rep.get("by_service") or [])
        if not services:
            self.empty.setVisible(True)
            self.svc_table.set_rows(["Code", "Service", "Category", "Total", "Pending", "Approved/Issued", "Rejected"], [], [])
        else:
            self.empty.setVisible(False)
            self.svc_table.set_rows(
                ["Code", "Service", "Category", "Total", "Pending", "Approved/Issued", "Rejected"],
                [
                    [
                        str(s["service_code"]),
                        str(s["service_title"]),
                        str(s["category"]),
                        str(s["total"]),
                        str(s["pending"]),
                        str(s["approved_or_issued"]),
                        str(s["rejected"]),
                    ]
                    for s in services
                ],
                services,
            )

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

    def _export_csv(self, kind: str) -> None:
        target, _ = QFileDialog.getSaveFileName(
            self,
            f"Save {kind.title()} CSV Report",
            f"campus_one_{kind}_report.csv",
            "CSV Files (*.csv)",
        )
        if not target:
            return

        def _do():
            text = self.api_client.export_report_csv(kind)
            Path(target).write_text(text, encoding="utf-8")
            return target

        self.runner.submit(
            _do,
            lambda path: self.toast_cb(f"Exported CSV to {Path(path).name}.", "success"),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )
