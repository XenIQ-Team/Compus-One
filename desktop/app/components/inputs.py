"""Native PySide6 Input, Field, and Switch translated from Vercel ui-sdk."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QComboBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)


class CampusInput(QLineEdit):
    """ui-sdk 32px text input with explicit invalid state."""

    def __init__(self, placeholder: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "input")
        self.setProperty("invalid", "false")
        if placeholder:
            self.setPlaceholderText(placeholder)

    def set_invalid(self, invalid: bool) -> None:
        self.setProperty("invalid", "true" if invalid else "false")
        self.style().unpolish(self)
        self.style().polish(self)


class CampusSelect(QComboBox):
    """ui-sdk 32px native select box."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "select")

    def set_items(self, items: list[tuple[str, Any]]) -> None:
        self.clear()
        for label, data in items:
            self.addItem(label, data)

    def set_current_data(self, value: Any) -> None:
        idx = self.findData(value)
        if idx >= 0:
            self.setCurrentIndex(idx)


class CampusTextarea(QPlainTextEdit):
    """ui-sdk multi-line text area."""

    def __init__(self, placeholder: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "textarea")
        self.setMinimumHeight(80)
        if placeholder:
            self.setPlaceholderText(placeholder)


class CampusCheckbox(QCheckBox):
    """ui-sdk styled checkbox."""

    def __init__(self, text: str = "", checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setProperty("data-slot", "checkbox")
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class CampusField(QWidget):
    """ui-sdk Field wrapper pairing label, input, description, and error text."""

    def __init__(
        self,
        label: str,
        control: QWidget | None = None,
        description: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.label_widget = QLabel(label)
        self.label_widget.setProperty("role", "field-label")
        layout.addWidget(self.label_widget)

        self.control = control or CampusInput(parent=self)
        layout.addWidget(self.control)

        self.description_label = QLabel(description)
        self.description_label.setProperty("role", "muted")
        self.description_label.setWordWrap(True)
        self.description_label.setVisible(bool(description))
        layout.addWidget(self.description_label)

        self.error_label = QLabel("")
        self.error_label.setProperty("role", "error")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

    def set_error(self, message: str | None) -> None:
        has_err = bool(message)
        self.error_label.setText(message or "")
        self.error_label.setVisible(has_err)
        if isinstance(self.control, CampusInput):
            self.control.set_invalid(has_err)


class CampusSwitch(QAbstractButton):
    """32x18px pill switch matching ui-sdk web.css with smooth ease-out thumb slide."""

    def __init__(self, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(QSize(34, 20))
        self._thumb_pos: float = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"thumbPos", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._colors = {
            "bg_off": "#F4F4F4",
            "border_off": "#8C8C8C",
            "thumb_off": "#0A0A0A",
            "bg_on": "#0A0A0A",
            "thumb_on": "#FFFFFF",
        }
        self.toggled.connect(self._animate_toggle)

    def apply_colors(
        self, bg_off: str, border_off: str, thumb_off: str, bg_on: str, thumb_on: str
    ) -> None:
        self._colors = {
            "bg_off": bg_off,
            "border_off": border_off,
            "thumb_off": thumb_off,
            "bg_on": bg_on,
            "thumb_on": thumb_on,
        }
        self.update()

    def _get_thumb_pos(self) -> float:
        return self._thumb_pos

    def _set_thumb_pos(self, value: float) -> None:
        self._thumb_pos = value
        self.update()

    thumbPos = Property(float, _get_thumb_pos, _set_thumb_pos)

    def _animate_toggle(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._thumb_pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        checked = self.isChecked()

        track_rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        bg = QColor(self._colors["bg_on"] if checked else self._colors["bg_off"])
        border = QColor(self._colors["bg_on"] if checked else self._colors["border_off"])

        painter.setPen(border)
        painter.setBrush(bg)
        painter.drawRoundedRect(track_rect, 9.0, 9.0)

        thumb_d = 12.0
        min_x = 4.0
        max_x = self.width() - thumb_d - 4.0
        x = min_x + (max_x - min_x) * self._thumb_pos
        y = (self.height() - thumb_d) / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._colors["thumb_on"] if checked else self._colors["thumb_off"]))
        painter.drawEllipse(QRectF(x, y, thumb_d, thumb_d))
        painter.end()
