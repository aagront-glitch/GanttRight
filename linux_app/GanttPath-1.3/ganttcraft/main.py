"""Application entrypoint for GanttPath (Linux & macOS High-DPI ready)."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from . import APP_ID, APP_NAME, APP_ORG, APP_VERSION
from .cli import run_cli, should_run_cli


def _resolve_icon_path() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "assets" / f"{APP_ID}.svg"
        if bundled.exists():
            return bundled
    return Path(__file__).resolve().parent.parent / "assets" / f"{APP_ID}.svg"


def _extract_gui_lang(argv: list[str]) -> tuple[str | None, list[str]]:
    lang: str | None = None
    cleaned: list[str] = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok == "--lang" and i + 1 < len(argv):
            lang = argv[i + 1]
            i += 2
            continue
        if tok.startswith("--lang="):
            lang = tok.split("=", 1)[1]
            i += 1
            continue
        cleaned.append(tok)
        i += 1
    return lang, cleaned


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if should_run_cli(raw_argv):
        return run_cli(raw_argv)

    lang_override, raw_argv = _extract_gui_lang(raw_argv)

    # Allow explicit `ganttpath gui [file]`
    if raw_argv and raw_argv[0] == "gui":
        raw_argv = raw_argv[1:]

    from .core.i18n import set_language
    from .io.config_store import load_config

    if lang_override:
        set_language(lang_override)
    else:
        set_language(load_config().language)

    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import QApplication

    from .ui.main_window import MainWindow
    from .ui.splash import SPLASH_DURATION_MS, GanttPathSplash

    os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication([sys.argv[0], *raw_argv])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(APP_ORG)
    if sys.platform.startswith("linux"):
        app.setDesktopFileName(APP_ID)
    app.setStyle("Fusion")

    icon_path = _resolve_icon_path()
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    splash = GanttPathSplash(icon_path if icon_path.exists() else None)
    splash.show()
    app.processEvents()
    started = time.monotonic()

    window = MainWindow()
    if raw_argv:
        candidate = Path(raw_argv[0]).expanduser()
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
