"""Explicit Loading, Empty, and Error UI states."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from app.components.buttons import CampusButton


class CampusLoadingState(QFrame):
    """Indeterminate loading indicator with clear descriptive status."""

    def __init__(self, message: str = "Loading...", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "muted-card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)
        self.label = QLabel(message)
        self.label.setProperty("role", "muted")
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        layout.addWidget(self.label)
        layout.addWidget(self.bar)


class CampusEmptyState(QFrame):
    """Explicit empty state panel with guidance."""

    def __init__(self, title: str, description: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "muted-card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(6)
        t = QLabel(title)
        t.setProperty("role", "heading")
        t.setAlignment(Qt.AlignmentFlag.AlignLeft)
        d = QLabel(description)
        d.setProperty("role", "muted")
        d.setWordWrap(True)
        layout.addWidget(t)
        layout.addWidget(d)


class CampusErrorBanner(QFrame):
    """Actionable inline error banner (never swallows errors silently)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "error-banner")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)

        self.message_label = QLabel("")
        self.message_label.setProperty("role", "error")
        self.message_label.setWordWrap(True)
        layout.addWidget(self.message_label, 1)

        self.retry_button = CampusButton("Retry", variant="default")
        self.retry_button.setVisible(False)
        layout.addWidget(self.retry_button)
        self.setVisible(False)

    def show_error(self, message: str, show_retry: bool = True) -> None:
        self.message_label.setText(message)
        self.retry_button.setVisible(show_retry)
        self.setVisible(True)

    def clear(self) -> None:
        self.message_label.setText("")
        self.setVisible(False)
