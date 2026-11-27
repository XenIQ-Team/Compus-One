"""Immutable Audit Logs viewer and Super Admin CSV export."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusButton,
    CampusDialog,
    CampusEmptyState,
    CampusErrorBanner,
    CampusInput,
    CampusLoadingState,
    CampusPaginationBar,
    CampusTable,
)
from app.state import SessionState


class AuditLogsView(QWidget):
    """Filterable, paginated audit ledger with Super Admin CSV export."""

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
        title = QLabel("Immutable Audit Logs")
        title.setProperty("role", "title")
        sub = QLabel("Inspect security, administrative, and database audit records.")
        sub.setProperty("role", "muted")
        tc.addWidget(title)
        tc.addWidget(sub)
        head.addLayout(tc, 1)

        self.refresh_btn = CampusButton("Refresh", variant="default")
        self.refresh_btn.clicked.connect(self.refresh)
        self.export_btn = CampusButton("Export CSV", variant="solid")
        self.export_btn.clicked.connect(self._on_export)
        head.addWidget(self.refresh_btn)
        head.addWidget(self.export_btn)
        root.addLayout(head)

        filters = QHBoxLayout()
        filters.setSpacing(8)
        self.action_input = CampusInput(placeholder="Exact action filter (e.g. user.created)")
        self.resource_input = CampusInput(placeholder="Resource type (e.g. user, administrative_request)")
        self.apply_btn = CampusButton("Apply Filters", variant="default")
        self.apply_btn.clicked.connect(self._apply)
        filters.addWidget(self.action_input, 1)
        filters.addWidget(self.resource_input, 1)
        filters.addWidget(self.apply_btn)
        root.addLayout(filters)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh)
        root.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Loading audit ledger...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        self.empty = CampusEmptyState("No matching audit entries", "Try clearing filters or refresh.")
        self.empty.setVisible(False)
        root.addWidget(self.empty)

        self.table = CampusTable(["Timestamp", "Action", "Resource", "Resource ID", "Actor ID", "IP"])
        self.table.row_activated.connect(self._on_inspect)
        root.addWidget(self.table, 1)

        self.pagination = CampusPaginationBar()
        self.pagination.page_changed.connect(self._on_page_changed)
        root.addWidget(self.pagination)

    def _apply(self) -> None:
        self._page = 1
        self.refresh()

    def _on_page_changed(self, page: int) -> None:
        self._page = page
        self.refresh()

    def refresh(self) -> None:
        if not self.session.is_authenticated or not self.session.is_admin_or_above:
            return
        self.export_btn.setVisible(self.session.is_super_admin)
        self.error_banner.clear()
        self.loading.setVisible(True)
        action = self.action_input.text().strip() or None
        res_type = self.resource_input.text().strip() or None

        self.runner.submit(
            lambda: self.api_client.list_audit_logs(action=action, resource_type=res_type, page=self._page, page_size=50),
            self._on_loaded,
            self._on_error,
        )

    def _on_loaded(self, data: dict[str, Any]) -> None:
        self.loading.setVisible(False)
        items = list(data.get("items") or [])
        self.pagination.update_state(int(data.get("page", 1)), int(data.get("total_pages", 1)), int(data.get("total", 0)))
        if not items:
            self.empty.setVisible(True)
            self.table.set_rows(["Timestamp", "Action", "Resource", "Resource ID", "Actor ID", "IP"], [], [])
        else:
            self.empty.setVisible(False)
            self.table.set_rows(
                ["Timestamp", "Action", "Resource", "Resource ID", "Actor ID", "IP"],
                [
                    [
                        str(r.get("created_at", ""))[:19].replace("T", " "),
                        str(r.get("action", "")),
                        str(r.get("resource_type", "")),
                        str(r.get("resource_id") or "—"),
                        str(r.get("actor_id") or "System"),
                        str(r.get("ip_address") or "—"),
                    ]
                    for r in items
                ],
                items,
            )

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

    def _on_inspect(self, item: Any) -> None:
        if not isinstance(item, dict):
            return
        dlg = CampusDialog(
            title=f"Audit Event — {item.get('action')}",
            subtitle=f"{item.get('created_at')} · Actor: {item.get('actor_id') or 'System'}",
            show_submit=False,
            cancel_text="Close",
            parent=self,
        )
        lbl = QLabel(json.dumps(item.get("metadata") or {}, indent=2))
        lbl.setProperty("role", "mono")
        lbl.setWordWrap(True)
        dlg.body_layout.addWidget(lbl)
        dlg.exec()

    def _on_export(self) -> None:
        target, _ = QFileDialog.getSaveFileName(self, "Save Audit Logs CSV", "campus_one_audit_logs.csv", "CSV Files (*.csv)")
        if not target:
            return

        def _do():
            csv_body = self.api_client.export_audit_logs_csv()
            Path(target).write_text(csv_body, encoding="utf-8")
            return target

        self.runner.submit(
            _do,
            lambda p: self.toast_cb(f"Audit logs exported to {Path(p).name}.", "success"),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )
