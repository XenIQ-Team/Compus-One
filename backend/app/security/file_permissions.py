"""Filesystem boundary checks and OS-aware permission hardening for SQLite, vault, logs, and backups."""

from __future__ import annotations

import getpass
import os
import subprocess
from pathlib import Path

from app.core.errors import ValidationAppError

_FILE_ATTRIBUTE_NOT_CONTENT_INDEXED = 0x2000


def assert_path_within(base_dir: Path, target: Path) -> Path:
    """Resolve both paths and ensure target does not escape base_dir."""
    resolved_base = base_dir.resolve()
    resolved_target = target.resolve()
    if not resolved_target.is_relative_to(resolved_base):
        raise ValidationAppError("Resolved storage path escapes the authorized directory.")
    return resolved_target


def harden_private_path(
    path: Path,
    *,
    is_dir: bool = False,
    apply_windows_acl: bool = False,
) -> None:
    """Apply restrictive OS permissions (0700/0600 POSIX; disable indexing & optional ACL on Windows)."""
    if not path.exists():
        return

    if os.name != "nt":
        try:
            os.chmod(path, 0o700 if is_dir else 0o600)
        except OSError:
            pass
        return

    # Windows: exclude sensitive storage from Windows Search content indexing.
    try:
        import ctypes

        attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
        if attrs != -1 and not (attrs & _FILE_ATTRIBUTE_NOT_CONTENT_INDEXED):
            ctypes.windll.kernel32.SetFileAttributesW(
                str(path), attrs | _FILE_ATTRIBUTE_NOT_CONTENT_INDEXED
            )
    except Exception:
        pass

    if apply_windows_acl:
        try:
            username = getpass.getuser()
            subprocess.run(
                [
                    "icacls",
                    str(path),
                    "/inheritance:r",
                    "/grant:r",
                    f"{username}:(OI)(CI)F" if is_dir else f"{username}:F",
                ],
                capture_output=True,
                check=False,
                timeout=5,
            )
        except Exception:
            pass
