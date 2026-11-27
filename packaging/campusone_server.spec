# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for CAMPUS ONE headless backend server (campusone-server.exe)."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

REPO_ROOT = Path(SPECPATH).parent
BACKEND_DIR = REPO_ROOT / "backend"
ICON_PATH = REPO_ROOT / "desktop" / "assets" / "campusone.ico"

hiddenimports = (
    collect_submodules("uvicorn")
    + collect_submodules("cryptography")
    + collect_submodules("reportlab.graphics.barcode")
    + collect_submodules("sklearn.utils")
    + [
        "app.demo",
        "app.demo.dataset",
        "app.demo.seeder",
        "sqlalchemy.dialects.sqlite",
        "sqlalchemy.sql.default_comparator",
        "alembic",
        "alembic.config",
        "alembic.runtime.migration",
        "alembic.operations.ops",
        "argon2",
        "_argon2_cffi_bindings",
        "cffi",
        "multipart",
        "python_multipart",
        "email_validator",
        "pydantic_settings",
        "aiofiles",
        "pymupdf",
        "fitz",
        "sklearn.feature_extraction.text",
        "sklearn.linear_model",
        "sklearn.pipeline",
        "sklearn.model_selection",
        "sklearn.metrics",
        "scipy.special._cdflib",
        "scipy.sparse.csgraph._validation",
        "joblib",
        "psutil",
        "httpx",
    ]
)

excludes = [
    "PySide6",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineQuick",
    "PyQt6",
    "PyQt5",
    "tkinter",
    "matplotlib",
    "pytest",
    "IPython",
]

a = Analysis(
    [str(BACKEND_DIR / "app" / "server.py")],
    pathex=[str(BACKEND_DIR)],
    binaries=[],
    datas=[
        (str(BACKEND_DIR / "alembic.ini"), "."),
        (str(BACKEND_DIR / "alembic"), "alembic"),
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
    name="campusone-server",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    icon=str(ICON_PATH) if ICON_PATH.exists() else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="campusone-server",
)

