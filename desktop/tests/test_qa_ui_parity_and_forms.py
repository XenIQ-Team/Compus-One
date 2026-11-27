"""Prompt 11 QA Audit: Vercel ui-sdk Token/QSS Parity, Form Error Handling & Startup Benchmark."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from app.components import CampusTextarea
from app.config import DesktopConfig
from app.main_window import CampusMainWindow
from app.theme.stylesheet import build_qss
from app.theme.tokens import load_theme_tokens


def test_ui_sdk_token_and_qss_parity(qtbot) -> None:
    """Verify Desktop ThemeTokens, QSS rules & widgets match shared/design-tokens.json strictly."""
    repo_root = Path(__file__).resolve().parents[2]
    spec = json.loads((repo_root / "shared" / "design-tokens.json").read_text(encoding="utf-8"))

    for mode in ("light", "dark"):
        tokens = load_theme_tokens(mode)
        expected_colors = spec["colors"][mode]
        for key, hex_val in expected_colors.items():
            assert getattr(tokens.colors, key) == hex_val, f"{mode}.{key} mismatch"

        assert tokens.radius_sm == spec["radii"]["sm"]
        assert tokens.radius_md == spec["radii"]["md"]
        assert tokens.radius_lg == spec["radii"]["lg"]
        assert tokens.control_height_px == spec["controls"]["desktop_height_px"]
        assert tokens.sidebar_width_px == spec["controls"]["sidebar_width_px"]

        qss = build_qss(tokens)
        assert 'QLabel[role="subtitle"]' in qss
        assert 'QPushButton[data-slot="button"]:focus' in qss
        assert 'QPushButton[data-slot="button"][variant="solid"]:disabled' in qss
        assert 'QFrame[data-slot="toast"][tone="success"]' in qss

    textarea = CampusTextarea()
    assert textarea.minimumHeight() == spec["controls"]["textarea_min_height_px"]

    # Verify legacy hardcoded eye-icon color '#71717A' was replaced with theme token
    for py_file in (repo_root / "desktop" / "app").rglob("*.py"):
        assert "#71717A" not in py_file.read_text(encoding="utf-8"), f"Hardcoded #71717A in {py_file}"


def test_desktop_forms_error_handling_and_theme_switch(qtbot, tmp_path: Path, monkeypatch) -> None:
    """Verify LoginView & SettingsView validation errors, unreachable backend handling & theme-aware icons."""
    cfg_path = tmp_path / "qa_cfg.json"
    monkeypatch.setenv("CAMPUSONE_DESKTOP_CONFIG", str(cfg_path))
    cfg = DesktopConfig.load(cfg_path)
    cfg.backend_url = "http://127.0.0.1:59998"
    cfg.save(cfg_path)

    win = CampusMainWindow(config=cfg)
    qtbot.addWidget(win)
    win.show()

    # Empty login submission shows field-level inline errors
    win.login_view.signin_btn.click()
    assert win.login_view.login_ident_field.error_label.isVisible()
    assert win.login_view.login_pw_field.error_label.isVisible()

    # Invalid URL in SettingsView blocks save & shows inline error
    win.navigate_to("settings")
    win.settings_view.url_input.setText("ftp://bad-host")
    win.settings_view.save_btn.click()
    assert win.settings_view.url_field.error_label.isVisible()
    assert win.config.backend_url == "http://127.0.0.1:59998"

    # Light <-> Dark theme updates LoginView icon color from ui-sdk tokens
    assert win.login_view._icon_color == "#6B6B6B"
    win.set_theme_mode("dark")
    assert win.login_view._icon_color == "#A0A0A0"
    win.set_theme_mode("light")
    assert win.login_view._icon_color == "#6B6B6B"
    win.close()


def test_desktop_real_subprocess_launch_and_shutdown() -> None:
    """Launch desktop app as an independent subprocess and measure cold startup time."""
    repo_root = Path(__file__).resolve().parents[2]
    desktop_dir = repo_root / "desktop"
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["CAMPUSONE_SMOKE_EXIT"] = "1"

    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-m", "app.main"],
        cwd=str(desktop_dir),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    print(f"DESKTOP_STARTUP_MS={elapsed_ms:.2f}")
    assert proc.returncode == 0, proc.stderr


def test_toast_pauses_auto_dismiss_on_hover(qtbot) -> None:
    """AUDIT-04: Sonner-aligned toasts pause auto-dismiss while hovered and resume on leave."""
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QEnterEvent
    from PySide6.QtWidgets import QWidget

    from app.components.toast import CampusToastHost

    parent = QWidget()
    parent.resize(800, 600)
    qtbot.addWidget(parent)
    host = CampusToastHost(parent)
    host.show_toast("Hover pause verification", tone="success", duration_ms=180)
    toast_item = host._layout.itemAt(host._layout.count() - 1).widget()
    assert toast_item is not None and toast_item._timer is not None and toast_item._timer.isActive()

    # Simulate mouse enter -> timer stops cleanly
    enter_ev = QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5))
    toast_item.enterEvent(enter_ev)
    assert not toast_item._timer.isActive()
    qtbot.wait(220)
    assert toast_item.parent() is host  # Did not dismiss while hovered

    # Simulate mouse leave -> resumes remaining duration and dismisses cleanly
    toast_item.leaveEvent(QEvent(QEvent.Type.Leave))
    assert toast_item._timer.isActive()
    qtbot.waitUntil(lambda: host._layout.count() <= 1, timeout=1500)
