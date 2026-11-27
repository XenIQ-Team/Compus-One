"""Runtime path resolution for both source development and PyInstaller frozen builds."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """Return True when executing from a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False))


def bundle_root() -> Path:
    """Return the root directory containing bundled read-only resources."""
    meipass = getattr(sys, "_MEIPASS", None)
    if is_frozen() and meipass:
        return Path(str(meipass)).resolve()
    return Path(__file__).resolve().parents[2]


def install_root() -> Path:
    """Return the executable directory when frozen, or repository root in source mode."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def shared_dir() -> Path:
    """Return the shared assets directory (design-tokens.json, icons/)."""
    candidates = [
        bundle_root() / "shared",
        install_root() / "shared",
        Path(__file__).resolve().parents[2] / "shared",
    ]
    for candidate in candidates:
        if (candidate / "design-tokens.json").exists():
            return candidate
    return candidates[0]


def app_icon_path() -> Path | None:
    """Return path to the CAMPUS ONE application icon (.ico/.png) if present."""
    candidates = [
        bundle_root() / "assets" / "campusone.ico",
        install_root() / "assets" / "campusone.ico",
        Path(__file__).resolve().parents[1] / "assets" / "campusone.ico",
        bundle_root() / "assets" / "campusone.png",
        Path(__file__).resolve().parents[1] / "assets" / "campusone.png",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def config_template_path() -> Path | None:
    """Return the default Desktop config template path if bundled."""
    candidates = [
        install_root() / "config" / "desktop_config.template.json",
        bundle_root() / "config" / "desktop_config.template.json",
        Path(__file__).resolve().parents[2] / "deploy" / "desktop_config.template.json",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def default_data_dir() -> Path:
    """Return writable default server data directory for frozen or source mode."""
    if is_frozen():
        local_app_data = os.getenv("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else (Path.home() / ".campusone")
        return (base / "CampusOne" / "data").resolve()
    return (Path(__file__).resolve().parents[2] / "data").resolve()


def find_bundled_server_exe() -> Path | None:
    """Locate standalone campusone-server.exe when packaged alongside Desktop."""
    override = os.getenv("CAMPUSONE_SERVER_EXE")
    if override:
        cand = Path(override).expanduser().resolve()
        if cand.exists():
            return cand
    if is_frozen():
        for rel in (
            install_root() / "server" / "campusone-server.exe",
            install_root() / "campusone-server.exe",
            install_root().parent / "server" / "campusone-server.exe",
        ):
            if rel.exists():
                return rel
    return None
