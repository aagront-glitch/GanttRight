"""Full-page File Backstage view with colored left navigation rail and About attribution."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_VERSION


class BackstageView(QWidget):
    """Office-style full File backstage overlay."""

    close_requested = pyqtSignal()
    action_triggered = pyqtSignal(str)

    NAV_ITEMS = [
        ("new", "New"),
        ("open", "Open"),
        ("save", "Save"),
        ("save_as", "Save As"),
        ("info", "Info"),
        ("print", "Print"),
        ("export", "Export"),
        ("options", "Options"),
        ("about", "About"),
    ]

    def __init__(self) -> None:
        super().__init__()
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        rail = QFrame()
        rail.setObjectName("backstageRail")
        rail.setFixedWidth(220)
        rail_layout = QVBoxLayout(rail)
        rail_layout.setContentsMargins(0, 12, 0, 12)
        rail_layout.setSpacing(2)

        back_btn = QPushButton("←  Back")
        back_btn.setObjectName("backstageNavBtn")
        back_btn.clicked.connect(self.close_requested.emit)
        rail_layout.addWidget(back_btn)
        rail_layout.addSpacing(8)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.stack = QStackedWidget()

        for idx, (key, label) in enumerate(self.NAV_ITEMS):
            btn = QPushButton(label)
            btn.setObjectName("backstageNavBtn")
            btn.setCheckable(True)
            btn.setChecked(key == "info")
            btn.clicked.connect(lambda _=False, i=idx, k=key: self._on_nav(i, k))
            self.nav_group.addButton(btn)
            rail_layout.addWidget(btn)
            self.stack.addWidget(self._build_page(key, label))

        rail_layout.addStretch()
        root.addWidget(rail)
        root.addWidget(self.stack, 1)
        self.stack.setCurrentIndex(4)  # Info default

    def _on_nav(self, index: int, key: str) -> None:
        if key in ("save", "save_as", "open", "new", "print", "options"):
            self.action_triggered.emit(key)
            return
        self.stack.setCurrentIndex(index)

    def _build_page(self, key: str, label: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 32, 36, 32)
        layout.setSpacing(14)

        heading = QLabel(label)
        heading.setStyleSheet("font-size: 24px; font-weight: 600;")
        layout.addWidget(heading)

        if key == "export":
            for act, desc in [
                ("export_xml", "Export MS Project XML (MSPDI compatible)"),
                ("export_csv", "Export Tasks & Resources as CSV"),
                ("export_pdf", "Render Schedule Report to PDF"),
            ]:
                btn = QPushButton(desc)
                btn.clicked.connect(lambda _=False, a=act: self.action_triggered.emit(a))
                btn.setMaximumWidth(420)
                layout.addWidget(btn)
        elif key == "about":
            about_lbl = QLabel(
                f"{APP_NAME} {APP_VERSION}\n\n"
                "An original, clean-room desktop project management suite for Linux.\n\n"
                "Attribution: The scheduling engine is a clean-room re-implementation\n"
                "inspired by the documented CPM behavior of open-source ProjectLibre.\n"
                "No Microsoft code, icons, fonts, or trademarks are included, and zero\n"
                "telemetry or cloud sign-in services are used."
            )
            about_lbl.setWordWrap(True)
            layout.addWidget(about_lbl)
        else:
            info = QLabel("Manage your local project file, schedule statistics, and exports.")
            info.setWordWrap(True)
            layout.addWidget(info)

        layout.addStretch()
        return page
