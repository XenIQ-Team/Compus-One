"""Native PySide6 button translated from ui-sdk Button."""

from __future__ import annotations

from typing import Literal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QWidget


class CampusButton(QPushButton):
    """ui-sdk styled button with outline (default), solid, and destructive variants."""

    def __init__(
        self,
        text: str,
        variant: Literal["default", "solid", "destructive"] = "default",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setProperty("data-slot", "button")
        self.setProperty("variant", variant)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_variant(self, variant: Literal["default", "solid", "destructive"]) -> None:
        self.setProperty("variant", variant)
        self.style().unpolish(self)
        self.style().polish(self)
