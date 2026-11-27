"""Global Ctrl+K scoped search dialog backed by GET /api/v1/search."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components.buttons import CampusButton
from app.components.dialogs import CampusDialog
from app.components.inputs import CampusInput
from app.components.states import CampusEmptyState, CampusLoadingState
from app.components.tables import CampusTable


class CampusSearchDialog(CampusDialog):
    """Role-scoped search modal querying backend users, courses, requests, and announcements."""

    navigate_requested = Signal(str)

    def __init__(
        self,
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title="Global Search",
            subtitle="Search across institutional records, courses, requests, and announcements.",
            submit_text="Open Module",
            cancel_text="Close",
            show_submit=True,
            min_width=640,
            parent=parent,
        )
        self.api_client = api_client
        self.runner = runner
        self.resize(680, 480)
        self.submit_btn.setEnabled(False)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.query_input = CampusInput(placeholder="Type student name, ID, course code, REQ-..., or title...")
        self.query_input.returnPressed.connect(self._run_search)
        self.search_btn = CampusButton("Search", variant="solid")
        self.search_btn.clicked.connect(self._run_search)
        search_row.addWidget(self.query_input, 1)
        search_row.addWidget(self.search_btn)
        self.body_layout.addLayout(search_row)

        self.loading = CampusLoadingState("Searching backend...")
        self.loading.setVisible(False)
        self.body_layout.addWidget(self.loading)

        self.empty = CampusEmptyState(
            "No search executed yet",
            "Enter at least one character to query records within your authorized scope.",
        )
        self.body_layout.addWidget(self.empty)

        self.results_table = CampusTable(["Category", "Title", "Details", "Module"])
        self.results_table.setVisible(False)
        self.results_table.itemSelectionChanged.connect(self._on_selection_changed)
        self.results_table.row_activated.connect(self._open_selected)
        self.body_layout.addWidget(self.results_table, 1)

        self.hint_label = QLabel("")
        self.hint_label.setProperty("role", "muted")
        self.body_layout.addWidget(self.hint_label)

        self.submit_btn.clicked.disconnect()
        self.submit_btn.clicked.connect(self._on_open_clicked)

    def _run_search(self) -> None:
        q = self.query_input.text().strip()
        if not q:
            self.error_banner.show_error("Enter a search query.", show_retry=False)
            return
        self.error_banner.clear()
        self.search_btn.setEnabled(False)
        self.loading.setVisible(True)
        self.empty.setVisible(False)
        self.results_table.setVisible(False)
        self.submit_btn.setEnabled(False)

        self.runner.submit(
            lambda: self.api_client.global_search(q, limit=15),
            self._on_results,
            self._on_error,
        )

    def _on_results(self, data: dict[str, Any]) -> None:
        self.loading.setVisible(False)
        self.search_btn.setEnabled(True)

        rows: list[list[str]] = []
        row_data: list[dict[str, Any]] = []
        for bucket, label in (
            ("users", "User"),
            ("courses", "Course"),
            ("requests", "Request"),
            ("announcements", "Announcement"),
        ):
            for hit in data.get(bucket, []):
                rows.append(
                    [
                        label,
                        str(hit.get("title", "")),
                        str(hit.get("subtitle", "")),
                        str(hit.get("route_hint", "")),
                    ]
                )
                row_data.append(hit)

        if not rows:
            self.empty.setVisible(True)
            self.results_table.setVisible(False)
            self.hint_label.setText(f"0 matches for '{data.get('query', '')}'.")
            return

        self.results_table.set_rows(["Category", "Title", "Details", "Module"], rows, row_data)
        self.results_table.setVisible(True)
        self.results_table.selectRow(0)
        self.hint_label.setText(f"{len(rows)} match(es) found.")

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.search_btn.setEnabled(True)
        msg = exc.message if isinstance(exc, ApiError) else str(exc)
        self.error_banner.show_error(msg, show_retry=False)

    def _on_selection_changed(self) -> None:
        self.submit_btn.setEnabled(self.results_table.selected_row_data() is not None)

    def _on_open_clicked(self) -> None:
        hit = self.results_table.selected_row_data()
        if hit is not None:
            self._open_selected(hit)

    def _open_selected(self, hit: Any) -> None:
        if isinstance(hit, dict) and hit.get("route_hint"):
            self.navigate_requested.emit(str(hit["route_hint"]))
            self.accept()
