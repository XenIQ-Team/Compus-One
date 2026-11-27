"""Single root-anchored Sonner-inspired toast manager for PySide6."""

from __future__ import annotations

from typing import Literal

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from shiboken6 import isValid

from app.theme.icons import load_svg_icon


class _ToastItem(QFrame):
    def __init__(
        self,
        title: str,
        tone: Literal["info", "success", "warning", "error"],
        on_close,
        duration_ms: int = 3500,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "toast")
        self.setProperty("tone", tone)
        self._remaining_ms = max(0, duration_ms)
        self._timer: QTimer | None = None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 10, 10)
        layout.setSpacing(10)

        label = QLabel(title)
        label.setWordWrap(True)
        layout.addWidget(label, 1)

        close_btn = QPushButton()
        close_btn.setFixedSize(22, 22)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip("Dismiss notification")
        close_icon_color = "#FFFFFF" if tone == "error" else "#737373"
        try:
            close_btn.setIcon(load_svg_icon("x", close_icon_color, size=12))
            close_btn.setIconSize(QSize(12, 12))
        except FileNotFoundError:
            close_btn.setText("×")
        close_btn.clicked.connect(on_close)
        layout.addWidget(close_btn)

        if self._remaining_ms > 0:
            self._timer = QTimer(self)
            self._timer.setSingleShot(True)
            self._timer.timeout.connect(on_close)
            self._timer.start(self._remaining_ms)

    def enterEvent(self, event) -> None:  # type: ignore[override]
        super().enterEvent(event)
        if self._timer is not None and self._timer.isActive():
            rem = self._timer.remainingTime()
            self._remaining_ms = rem if rem > 0 else self._remaining_ms
            self._timer.stop()

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        super().leaveEvent(event)
        if self._timer is not None and not self._timer.isActive() and self._remaining_ms > 0:
            self._timer.start(self._remaining_ms)


class CampusToastHost(QWidget):
    """Bottom-right floating toast stack mounted once on the main window."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)
        self._layout.addStretch(1)
        self.setFixedWidth(340)
        self.hide()

    def show_toast(
        self,
        message: str,
        tone: Literal["info", "success", "warning", "error"] = "info",
        duration_ms: int = 3500,
    ) -> None:
        if not isValid(self):
            return
        item_holder: list[_ToastItem] = []
        item = _ToastItem(
            message,
            tone,
            lambda: self._remove_item(item_holder[0]) if item_holder else None,
            duration_ms=duration_ms,
            parent=self,
        )
        item_holder.append(item)
        self._layout.addWidget(item)
        self.show()
        self.reposition()

    def _remove_item(self, item: _ToastItem) -> None:
        if not isValid(self) or not isValid(item) or item.parent() is None:
            return
        self._layout.removeWidget(item)
        item.deleteLater()
        if self._layout.count() <= 1:
            self.hide()
        else:
            self.reposition()

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        margin = 16
        x = max(margin, parent.width() - self.width() - margin)
        y = max(margin, parent.height() - self.height() - margin)
        self.move(x, y)
        self.raise_()
