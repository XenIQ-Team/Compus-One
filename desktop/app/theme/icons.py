"""Renders the 10 canonical ui-sdk SVG icons tinted for the active theme."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from app.resources import shared_dir


def load_svg_pixmap(name: str, color_hex: str, size: int = 16) -> QPixmap:
    """Load an SVG icon from shared/icons and render it tinted with color_hex."""
    svg_path = shared_dir() / "icons" / f"{name}.svg"
    if not svg_path.exists():
        raise FileNotFoundError(f"Canonical icon not found: {svg_path}")

    svg_text = svg_path.read_text(encoding="utf-8").replace("currentColor", color_hex)
    renderer = QSvgRenderer(QByteArray(svg_text.encode("utf-8")))
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    return pixmap


def load_svg_icon(name: str, color_hex: str, size: int = 16) -> QIcon:
    """Return a QIcon rendered from a canonical ui-sdk SVG."""
    return QIcon(load_svg_pixmap(name, color_hex, size=size))
