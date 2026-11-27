"""Surface containers, badges, and separators."""

from __future__ import annotations

from typing import Literal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class CampusCard(QFrame):
    """1px bordered surface container following ui-sdk card/panel tokens."""

    def __init__(self, muted: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "muted-card" if muted else "card")
        self.body_layout = QVBoxLayout(self)
        self.body_layout.setContentsMargins(16, 16, 16, 16)
        self.body_layout.setSpacing(12)


class CampusBadge(QLabel):
    """Monochrome or restrained status badge."""

    def __init__(
        self,
        text: str,
        tone: Literal["neutral", "success", "warning", "info", "destructive"] = "neutral",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setProperty("data-slot", "badge")
        self.setProperty("tone", tone)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def set_tone(
        self, text: str, tone: Literal["neutral", "success", "warning", "info", "destructive"]
    ) -> None:
        self.setText(text)
        self.setProperty("tone", tone)
        self.style().unpolish(self)
        self.style().polish(self)


class CampusSeparator(QFrame):
    """1px hairline separator."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "separator")
        self.setFrameShape(QFrame.Shape.HLine)
