"""Consistent modal dialog containers mapped to Vercel ui-sdk Dialog tokens."""

from __future__ import annotations

from typing import Literal

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from app.components.buttons import CampusButton
from app.components.states import CampusErrorBanner
from app.components.surfaces import CampusSeparator


class CampusDialog(QDialog):
    """Consistent native modal dialog with header, inline error banner, scrollable body, and footer."""

    def __init__(
        self,
        title: str,
        subtitle: str = "",
        submit_text: str = "Save",
        cancel_text: str = "Cancel",
        submit_variant: Literal["default", "solid", "destructive"] = "solid",
        show_submit: bool = True,
        min_width: int = 460,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("data-slot", "dialog")
        self.setWindowTitle(title)
        self.setMinimumWidth(min_width)
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        title_lbl = QLabel(title)
        title_lbl.setProperty("role", "heading")
        root.addWidget(title_lbl)

        if subtitle:
            sub_lbl = QLabel(subtitle)
            sub_lbl.setProperty("role", "muted")
            sub_lbl.setWordWrap(True)
            root.addWidget(sub_lbl)

        root.addWidget(CampusSeparator())

        self.error_banner = CampusErrorBanner()
        root.addWidget(self.error_banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body_container = QWidget()
        self.body_layout = QVBoxLayout(body_container)
        self.body_layout.setContentsMargins(0, 0, 4, 0)
        self.body_layout.setSpacing(12)
        scroll.setWidget(body_container)
        root.addWidget(scroll, 1)

        root.addWidget(CampusSeparator())

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        self.cancel_btn = CampusButton(cancel_text, variant="default")
        self.cancel_btn.clicked.connect(self.reject)
        footer.addWidget(self.cancel_btn)

        self.submit_btn = CampusButton(submit_text, variant=submit_variant)
        self.submit_btn.clicked.connect(self.accept)
        self.submit_btn.setVisible(show_submit)
        footer.addWidget(self.submit_btn)
        root.addLayout(footer)


class CampusConfirmDialog(CampusDialog):
    """Standard or destructive confirmation modal."""

    def __init__(
        self,
        title: str,
        message: str,
        confirm_text: str = "Confirm",
        destructive: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            title=title,
            submit_text=confirm_text,
            submit_variant="destructive" if destructive else "solid",
            min_width=400,
            parent=parent,
        )
        msg_lbl = QLabel(message)
        msg_lbl.setWordWrap(True)
        self.body_layout.addWidget(msg_lbl)

    @classmethod
    def ask(
        cls,
        title: str,
        message: str,
        *,
        confirm_text: str = "Confirm",
        destructive: bool = False,
        parent: QWidget | None = None,
    ) -> bool:
        """Open a modal confirmation dialog and return True if confirmed."""
        dlg = cls(
            title=title,
            message=message,
            confirm_text=confirm_text,
            destructive=destructive,
            parent=parent,
        )
        return bool(dlg.exec())
