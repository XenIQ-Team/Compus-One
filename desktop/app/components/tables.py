"""Native ui-sdk styled tables and pagination controls."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from app.components.buttons import CampusButton


class CampusTable(QTableWidget):
    """Read-only row-selectable table aligned with Vercel ui-sdk table tokens."""

    row_activated = Signal(object)

    def __init__(self, headers: list[str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "table")
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setAlternatingRowColors(False)
        self.setShowGrid(True)
        self.setWordWrap(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(36)
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._row_data: list[Any] = []
        if headers:
            self.set_headers(headers)
        self.cellDoubleClicked.connect(self._on_double_click)

    def set_headers(self, headers: list[str]) -> None:
        self.setColumnCount(len(headers))
        self.setHorizontalHeaderLabels(headers)
        header = self.horizontalHeader()
        for idx in range(len(headers) - 1):
            header.setSectionResizeMode(idx, QHeaderView.ResizeMode.ResizeToContents)
        if headers:
            header.setSectionResizeMode(len(headers) - 1, QHeaderView.ResizeMode.Stretch)

    def set_rows(
        self,
        headers: list[str],
        rows: list[list[str]],
        row_data: list[Any] | None = None,
    ) -> None:
        self.set_headers(headers)
        self.setRowCount(len(rows))
        self._row_data = list(row_data) if row_data is not None else [None] * len(rows)
        for r_idx, row in enumerate(rows):
            for c_idx, val in enumerate(row):
                item = QTableWidgetItem(str(val))
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.setItem(r_idx, c_idx, item)
        self.resizeColumnsToContents()
        if headers:
            self.horizontalHeader().setStretchLastSection(True)

    def selected_row_data(self) -> Any | None:
        row = self.currentRow()
        if 0 <= row < len(self._row_data):
            return self._row_data[row]
        return None

    def _on_double_click(self, row: int, _col: int) -> None:
        if 0 <= row < len(self._row_data):
            self.row_activated.emit(self._row_data[row])


class CampusPaginationBar(QWidget):
    """Consistent table pagination footer."""

    page_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._page = 1
        self._total_pages = 1
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(8)

        self.summary_label = QLabel("0 records")
        self.summary_label.setProperty("role", "muted")
        layout.addWidget(self.summary_label, 1)

        self.prev_btn = CampusButton("Previous", variant="default")
        self.prev_btn.clicked.connect(lambda: self.page_changed.emit(max(1, self._page - 1)))
        self.page_label = QLabel("Page 1 / 1")
        self.page_label.setProperty("role", "mono")
        self.next_btn = CampusButton("Next", variant="default")
        self.next_btn.clicked.connect(lambda: self.page_changed.emit(min(self._total_pages, self._page + 1)))

        layout.addWidget(self.prev_btn)
        layout.addWidget(self.page_label)
        layout.addWidget(self.next_btn)

    def update_state(self, page: int, total_pages: int, total: int) -> None:
        self._page = max(1, page)
        self._total_pages = max(1, total_pages)
        self.summary_label.setText(f"{total} record(s)")
        self.page_label.setText(f"Page {self._page} / {self._total_pages}")
        self.prev_btn.setEnabled(self._page > 1)
        self.next_btn.setEnabled(self._page < self._total_pages and total > 0)
