# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for CAMPUS ONE native PySide6 desktop app (CampusOneDesktop.exe)."""

from pathlib import Path

REPO_ROOT = Path(SPECPATH).parent
DESKTOP_DIR = REPO_ROOT / "desktop"
SHARED_DIR = REPO_ROOT / "shared"
ICON_PATH = DESKTOP_DIR / "assets" / "campusone.ico"

hiddenimports = [
    "PySide6.QtSvg",
    "PySide6.QtWidgets",
    "PySide6.QtGui",
    "PySide6.QtCore",
    "httpx",
    "httpcore",
    "psutil",
]

excludes = [
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.Qt3DCore",
    "PySide6.QtMultimedia",
    "PySide6.QtPdf",
    "PyQt6",
    "PyQt5",
    "tkinter",
    "pytest",
    "sklearn",
    "scipy",
    "numpy",
    "reportlab",
    "fitz",
    "pymupdf",
    "fastapi",
    "uvicorn",
    "sqlalchemy",
    "alembic",
]

a = Analysis(
    [str(DESKTOP_DIR / "app" / "main.py")],
    pathex=[str(DESKTOP_DIR)],
    binaries=[],
    datas=[
        (str(SHARED_DIR / "design-tokens.json"), "shared"),
        (str(SHARED_DIR / "icons"), "shared/icons"),
        (str(ICON_PATH), "assets"),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CampusOneDesktop",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ICON_PATH) if ICON_PATH.exists() else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="CampusOneDesktop",
)

