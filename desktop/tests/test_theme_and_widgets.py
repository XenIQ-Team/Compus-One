"""Verify ui-sdk token loading, PySide6 native widgets, main window, and zero QtWebEngine."""

from __future__ import annotations

import ast
import os
from pathlib import Path

from app.components import CampusButton, CampusField, CampusSwitch
from app.config import DesktopConfig
from app.main_window import CampusMainWindow
from app.theme.icons import load_svg_icon
from app.theme.tokens import load_theme_tokens


def test_design_tokens_and_svg_icons(qtbot) -> None:
    light = load_theme_tokens("light")
    dark = load_theme_tokens("dark")
    assert light.colors.background == "#FFFFFF"
    assert light.colors.foreground == "#0A0A0A"
    assert dark.colors.background == "#0A0A0A"
    assert dark.colors.foreground == "#FAFAFA"

    for icon_name in ("chevron", "check", "minus", "plus", "x", "eye", "eye-off", "calendar", "pipette", "star"):
        icon = load_svg_icon(icon_name, light.colors.foreground, size=16)
        assert not icon.isNull()


def test_native_widgets_and_main_window(qtbot, tmp_path: Path, monkeypatch) -> None:
    cfg_path = tmp_path / "desktop_config.json"
    monkeypatch.setenv("CAMPUSONE_DESKTOP_CONFIG", str(cfg_path))
    cfg = DesktopConfig.load(cfg_path)
    cfg.backend_url = "http://127.0.0.1:59999"

    win = CampusMainWindow(config=cfg)
    qtbot.addWidget(win)
    win.show()

    btn = CampusButton("Save", variant="solid")
    assert btn.text() == "Save"
    field = CampusField("Server URL")
    field.set_error("Invalid URL")
    assert not field.error_label.isHidden()
    field.set_error(None)
    assert field.error_label.isHidden()

    sw = CampusSwitch(checked=False)
    sw.click()
    assert sw.isChecked()

    win.navigate_to("server")
    assert win.route_header.text() == "Server Control Center"
    win.set_theme_mode("dark")
    assert win.tokens.colors.background == "#0A0A0A"
    win.toast_host.show_toast("Theme switched", "info", duration_ms=0)
    assert win.toast_host.isVisible()
    win.close()


def test_zero_qtwebengine_imports_in_desktop() -> None:
    desktop_root = Path(__file__).resolve().parents[1] / "app"
    forbidden = ("QtWebEngine", "PySide6_WebEngine", "PyQt6", "QWebEngineView")
    for py_file in desktop_root.rglob("*.py"):
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not any(f in alias.name for f in forbidden), f"Forbidden import in {py_file}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not any(f in node.module for f in forbidden), f"Forbidden import in {py_file}"
        assert not os.path.basename(py_file).endswith(".html")
