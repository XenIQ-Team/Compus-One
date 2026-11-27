"""Native PySide6 desktop entry point."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app import __version__
from app.config import DesktopConfig
from app.logging_setup import configure_desktop_logging
from app.main_window import CampusMainWindow
from app.resources import app_icon_path


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if "--version" in args:
        print(f"CAMPUS ONE Desktop {__version__}")
        return 0

    config = DesktopConfig.load()
    log_dir = Path(config.server_data_dir) / "logs"
    configure_desktop_logging(log_dir)

    qt_app = QApplication(argv if argv is not None else sys.argv)
    qt_app.setApplicationName("CAMPUS ONE")
    qt_app.setOrganizationName("CAMPUS ONE")
    qt_app.setApplicationVersion(__version__)
    icon_file = app_icon_path()
    if icon_file is not None:
        qt_app.setWindowIcon(QIcon(str(icon_file)))

    window = CampusMainWindow(config=config)
    window.show()

    if os.getenv("CAMPUSONE_SMOKE_EXIT") == "1":
        qt_app.processEvents()
        window.close()
        return 0

    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
