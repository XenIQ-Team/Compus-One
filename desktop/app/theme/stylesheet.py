"""Generates QPalette and QSS stylesheets from Vercel ui-sdk ThemeTokens."""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

from app.theme.tokens import ThemeTokens


def build_palette(tokens: ThemeTokens) -> QPalette:
    """Build native Qt QPalette aligned with ui-sdk color tokens."""
    c = tokens.colors
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(c.background))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(c.foreground))
    palette.setColor(QPalette.ColorRole.Base, QColor(c.background))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(c.muted))
    palette.setColor(QPalette.ColorRole.Text, QColor(c.foreground))
    palette.setColor(QPalette.ColorRole.Button, QColor(c.background))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(c.foreground))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(c.primary))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(c.primary_foreground))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(c.muted_foreground))
    return palette


def build_qss(tokens: ThemeTokens) -> str:
    """Build deterministic QSS matching ui-sdk web.css rules."""
    c = tokens.colors
    h = tokens.control_height_px
    r_md = tokens.radius_md
    r_lg = tokens.radius_lg
    return f"""
    QMainWindow, QWidget {{
        background-color: {c.background};
        color: {c.foreground};
        font-family: "{tokens.font_sans}", "Segoe UI", sans-serif;
        font-size: {tokens.control_px}px;
    }}

    QLabel[role="title"] {{
        font-size: {tokens.title_px}px;
        font-weight: 600;
        color: {c.foreground};
        background: transparent;
    }}

    QLabel[role="heading"] {{
        font-size: {tokens.heading_px}px;
        font-weight: 600;
        color: {c.foreground};
        background: transparent;
    }}

    QLabel[role="subtitle"] {{
        font-size: 14px;
        font-weight: 600;
        color: {c.foreground};
        background: transparent;
    }}

    QLabel[role="field-label"] {{
        font-size: {tokens.xs_px}px;
        font-weight: 500;
        color: {c.foreground};
        background: transparent;
    }}

    QLabel[role="muted"] {{
        font-size: {tokens.xs_px}px;
        color: {c.muted_foreground};
        background: transparent;
    }}

    QLabel[role="error"] {{
        font-size: {tokens.xs_px}px;
        color: {c.destructive};
        background: transparent;
    }}

    QLabel[role="mono"] {{
        font-family: "{tokens.font_mono}", "Consolas", monospace;
        font-size: {tokens.xs_px}px;
        color: {c.foreground};
        background: transparent;
    }}

    QFrame[data-slot="card"] {{
        background-color: {c.background};
        border: 1px solid {c.border};
        border-radius: {r_lg}px;
    }}

    QFrame[data-slot="muted-card"] {{
        background-color: {c.muted};
        border: 1px solid {c.border};
        border-radius: {r_lg}px;
    }}

    QFrame[data-slot="error-banner"] {{
        background-color: {c.destructive_subtle_bg};
        border: 1px solid {c.destructive_subtle_border};
        border-radius: {r_md}px;
    }}

    QFrame[data-slot="sidebar"] {{
        background-color: {c.background};
        border-right: 1px solid {c.border};
    }}

    QFrame[data-slot="topbar"] {{
        background-color: {c.background};
        border-bottom: 1px solid {c.border};
    }}

    QFrame[data-slot="separator"] {{
        background-color: {c.border};
        border: none;
        max-height: 1px;
        min-height: 1px;
    }}

    QPushButton[data-slot="button"] {{
        min-height: {h}px;
        max-height: {h}px;
        padding: 0 12px;
        border: 1px solid {c.input_border};
        border-radius: {r_md}px;
        background-color: {c.background};
        color: {c.foreground};
        font-weight: 500;
    }}
    QPushButton[data-slot="button"]:hover:enabled {{
        background-color: {c.muted};
    }}
    QPushButton[data-slot="button"]:pressed:enabled {{
        background-color: {c.border};
    }}
    QPushButton[data-slot="button"]:focus {{
        border: 2px solid {c.ring_border};
    }}
    QPushButton[data-slot="button"]:disabled,
    QPushButton[data-slot="button"][variant="solid"]:disabled,
    QPushButton[data-slot="button"][variant="destructive"]:disabled {{
        background-color: {c.muted};
        color: {c.muted_foreground};
        border-color: {c.border};
    }}

    QPushButton[data-slot="button"][variant="solid"] {{
        border: 1px solid {c.primary};
        background-color: {c.primary};
        color: {c.primary_foreground};
    }}
    QPushButton[data-slot="button"][variant="solid"]:hover:enabled {{
        background-color: {c.primary_hover};
    }}

    QPushButton[data-slot="button"][variant="destructive"] {{
        border: 1px solid {c.destructive_subtle_border};
        background-color: {c.destructive_subtle_bg};
        color: {c.destructive};
    }}
    QPushButton[data-slot="button"][variant="destructive"]:hover:enabled {{
        background-color: {c.destructive_subtle_hover};
    }}

    QPushButton[data-slot="nav-item"] {{
        min-height: {h}px;
        max-height: {h}px;
        padding: 0 10px;
        border: 1px solid transparent;
        border-radius: {r_md}px;
        background-color: transparent;
        color: {c.muted_foreground};
        text-align: left;
        font-weight: 500;
    }}
    QPushButton[data-slot="nav-item"]:hover {{
        background-color: {c.muted};
        color: {c.foreground};
    }}
    QPushButton[data-slot="nav-item"][active="true"] {{
        background-color: {c.primary};
        color: {c.primary_foreground};
    }}

    QLineEdit[data-slot="input"], QComboBox[data-slot="select"] {{
        min-height: {h}px;
        max-height: {h}px;
        padding: 0 10px;
        border: 1px solid {c.input_border};
        border-radius: {r_md}px;
        background-color: {c.background};
        color: {c.foreground};
    }}
    QLineEdit[data-slot="input"]:focus, QComboBox[data-slot="select"]:focus {{
        border: 2px solid {c.ring_border};
    }}
    QLineEdit[data-slot="input"][invalid="true"] {{
        border: 1px solid {c.destructive};
    }}

    QLabel[data-slot="badge"] {{
        padding: 2px 8px;
        border-radius: {r_md}px;
        font-size: {tokens.xs_px}px;
        font-weight: 500;
        border: 1px solid {c.border};
        background-color: {c.muted};
        color: {c.foreground};
    }}
    QLabel[data-slot="badge"][tone="success"] {{
        border-color: {c.success};
        color: {c.success};
        background-color: {c.background};
    }}
    QLabel[data-slot="badge"][tone="warning"] {{
        border-color: {c.warning};
        color: {c.warning};
        background-color: {c.background};
    }}
    QLabel[data-slot="badge"][tone="info"] {{
        border-color: {c.info};
        color: {c.info};
        background-color: {c.background};
    }}
    QLabel[data-slot="badge"][tone="destructive"] {{
        border-color: {c.destructive_subtle_border};
        background-color: {c.destructive_subtle_bg};
        color: {c.destructive};
    }}

    QFrame[data-slot="toast"] {{
        background-color: {c.background};
        border: 1px solid {c.border};
        border-radius: {r_lg}px;
    }}
    QFrame[data-slot="toast"][tone="success"] {{
        border-color: {c.success};
    }}
    QFrame[data-slot="toast"][tone="warning"] {{
        border-color: {c.warning};
    }}
    QFrame[data-slot="toast"][tone="info"] {{
        border-color: {c.info};
    }}
    QFrame[data-slot="toast"][tone="error"] {{
        border-color: {c.destructive_subtle_border};
    }}

    QScrollArea {{
        border: none;
        background: transparent;
    }}

    QTableWidget[data-slot="table"], QTableView[data-slot="table"] {{
        background-color: {c.background};
        alternate-background-color: {c.background};
        color: {c.foreground};
        border: 1px solid {c.border};
        border-radius: {r_lg}px;
        gridline-color: {c.border};
        selection-background-color: {c.muted};
        selection-color: {c.foreground};
        outline: none;
    }}
    QTableWidget[data-slot="table"]::item, QTableView[data-slot="table"]::item {{
        padding: 6px 10px;
        border-bottom: 1px solid {c.border};
    }}
    QHeaderView::section {{
        background-color: {c.muted};
        color: {c.muted_foreground};
        border: none;
        border-bottom: 1px solid {c.border};
        border-right: 1px solid {c.border};
        padding: 7px 10px;
        font-size: {tokens.xs_px}px;
        font-weight: 600;
        text-align: left;
    }}

    QTabWidget[data-slot="tabs"]::pane {{
        border: 1px solid {c.border};
        border-radius: {r_lg}px;
        background-color: {c.background};
        top: -1px;
        padding: 12px;
    }}
    QTabBar::tab {{
        background-color: {c.muted};
        color: {c.muted_foreground};
        border: 1px solid {c.border};
        border-bottom: none;
        border-top-left-radius: {r_md}px;
        border-top-right-radius: {r_md}px;
        padding: 7px 14px;
        margin-right: 4px;
        font-weight: 500;
    }}
    QTabBar::tab:selected {{
        background-color: {c.background};
        color: {c.foreground};
        font-weight: 600;
    }}
    QTabBar::tab:hover:!selected {{
        color: {c.foreground};
    }}

    QPlainTextEdit[data-slot="textarea"], QTextEdit[data-slot="textarea"] {{
        padding: 8px 10px;
        border: 1px solid {c.input_border};
        border-radius: {r_md}px;
        background-color: {c.background};
        color: {c.foreground};
    }}
    QPlainTextEdit[data-slot="textarea"]:focus, QTextEdit[data-slot="textarea"]:focus {{
        border: 2px solid {c.ring_border};
    }}
    QPlainTextEdit[role="log-viewer"] {{
        font-family: "{tokens.font_mono}", "Consolas", monospace;
        font-size: {tokens.xs_px}px;
        padding: 10px;
        border: 1px solid {c.border};
        border-radius: {r_lg}px;
        background-color: {c.muted};
        color: {c.foreground};
    }}

    QSpinBox[data-slot="input"], QDateEdit[data-slot="input"] {{
        min-height: {h}px;
        max-height: {h}px;
        padding: 0 8px;
        border: 1px solid {c.input_border};
        border-radius: {r_md}px;
        background-color: {c.background};
        color: {c.foreground};
    }}

    QDialog[data-slot="dialog"] {{
        background-color: {c.background};
        border: 1px solid {c.border};
        border-radius: {r_lg}px;
    }}

    QMenu {{
        background-color: {c.background};
        color: {c.foreground};
        border: 1px solid {c.border};
        border-radius: {r_md}px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 14px;
        border-radius: 4px;
    }}
    QMenu::item:selected {{
        background-color: {c.muted};
        color: {c.foreground};
    }}
    QMenu::separator {{
        height: 1px;
        background: {c.border};
        margin: 4px 0;
    }}

    QCheckBox[data-slot="checkbox"] {{
        spacing: 8px;
        color: {c.foreground};
    }}
    QCheckBox[data-slot="checkbox"]::indicator {{
        width: 16px;
        height: 16px;
        border: 1px solid {c.input_border};
        border-radius: {tokens.radius_sm}px;
        background-color: {c.background};
    }}
    QCheckBox[data-slot="checkbox"]:focus::indicator {{
        border: 2px solid {c.ring_border};
    }}
    QCheckBox[data-slot="checkbox"]::indicator:checked {{
        background-color: {c.primary};
        border-color: {c.primary};
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {c.border};
        border-radius: 4px;
        min-height: 24px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {c.border};
        border-radius: 4px;
        min-width: 24px;
    }}
    """


def apply_theme(app: QApplication, tokens: ThemeTokens) -> None:
    """Apply ui-sdk font, QPalette, and QSS to a QApplication."""
    app.setFont(QFont(tokens.font_sans, pointSize=10))
    app.setPalette(build_palette(tokens))
    app.setStyleSheet(build_qss(tokens))
