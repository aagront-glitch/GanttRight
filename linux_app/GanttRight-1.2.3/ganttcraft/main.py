"""Application entrypoint for GanttRight (X11/Wayland High-DPI ready)."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from . import APP_ID, APP_NAME, APP_ORG, APP_VERSION
from .ui.main_window import MainWindow
from .ui.splash import SPLASH_DURATION_MS, GanttRightSplash


def _resolve_icon_path() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "assets" / f"{APP_ID}.svg"
        if bundled.exists():
            return bundled
    return Path(__file__).resolve().parent.parent / "assets" / f"{APP_ID}.svg"


def main() -> int:
    os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(APP_ORG)
    app.setDesktopFileName(APP_ID)
    app.setStyle("Fusion")

    icon_path = _resolve_icon_path()
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    splash = GanttRightSplash(icon_path if icon_path.exists() else None)
    splash.show()
    app.processEvents()
    started = time.monotonic()

    window = MainWindow()
    if len(sys.argv) > 1:
        candidate = Path(sys.argv[1]).expanduser()
        if candidate.is_file() and candidate.suffix.lower() in (".xml", ".mpp", ".mpx"):
            window._load_project_path(candidate)  # noqa: SLF001

    elapsed_ms = int((time.monotonic() - started) * 1000)
    remaining_ms = max(0, SPLASH_DURATION_MS - elapsed_ms)

    def _finish_splash() -> None:
        window.show()
        window.raise_()
        window.activateWindow()
        splash.close()

    QTimer.singleShot(remaining_ms, _finish_splash)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
