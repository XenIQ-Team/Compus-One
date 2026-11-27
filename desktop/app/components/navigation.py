"""Native sidebar navigation rail mapped to ui-sdk navigation tokens."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget


class CampusSidebar(QFrame):
    """Fixed-width left navigation rail emitting route keys."""

    route_selected = Signal(str)

    def __init__(self, width_px: int = 240, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "sidebar")
        self.setFixedWidth(width_px)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(12, 16, 12, 16)
        self._layout.setSpacing(4)

        brand = QLabel("CAMPUS ONE")
        brand.setProperty("role", "heading")
        self._layout.addWidget(brand)

        subtitle = QLabel("Institutional Console")
        subtitle.setProperty("role", "muted")
        self._layout.addWidget(subtitle)
        self._layout.addSpacing(12)

        self._buttons: dict[str, QPushButton] = {}
        self._nav_items: list[QWidget] = []
        self._stretch_added = False

    def clear_items(self) -> None:
        """Remove all dynamic section labels, nav buttons, and trailing spacer cleanly."""
        while self._layout.count() > 3:
            item = self._layout.takeAt(3)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
        self._buttons.clear()
        self._nav_items.clear()
        self._stretch_added = False

    def add_section_label(self, text: str) -> None:
        if self._nav_items:
            self._layout.addSpacing(8)
        lbl = QLabel(text)
        lbl.setProperty("role", "muted")
        self._nav_items.append(lbl)
        self._layout.addWidget(lbl)

    def add_item(self, route_key: str, label: str) -> None:
        btn = QPushButton(label)
        btn.setProperty("data-slot", "nav-item")
        btn.setProperty("active", "false")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda: self._handle_click(route_key))
        self._buttons[route_key] = btn
        self._nav_items.append(btn)
        self._layout.addWidget(btn)

    def finish(self) -> None:
        if not self._stretch_added:
            self._layout.addStretch(1)
            self._stretch_added = True

    def set_active(self, route_key: str) -> None:
        for key, btn in self._buttons.items():
            btn.setProperty("active", "true" if key == route_key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _handle_click(self, route_key: str) -> None:
        self.set_active(route_key)
        self.route_selected.emit(route_key)
