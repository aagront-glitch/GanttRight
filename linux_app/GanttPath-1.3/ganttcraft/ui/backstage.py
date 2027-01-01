"""Full-page File Backstage view with colored left navigation rail, Save Area, and About attribution."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Optional

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_VERSION


class BackstageView(QWidget):
    """Office-style full File backstage overlay with a dedicated Save Area."""

    close_requested = pyqtSignal()
    action_triggered = pyqtSignal(str)
    open_recent_requested = pyqtSignal(str)
    project_title_changed = pyqtSignal(str)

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
        self._save_path_label: Optional[QLabel] = None
        self._save_time_label: Optional[QLabel] = None
        self._save_title_edit: Optional[QLineEdit] = None
        self._recent_list: Optional[QListWidget] = None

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

    def update_save_info(
        self,
        title: str,
        current_file: Optional[Path],
        last_saved_at: Optional[datetime],
        recent_files: List[str],
    ) -> None:
        if self._save_title_edit is not None and not self._save_title_edit.hasFocus():
            self._save_title_edit.setText(title)
        if self._save_path_label is not None:
            self._save_path_label.setText(
                f"File: {current_file}" if current_file else "File: Unsaved project"
            )
        if self._save_time_label is not None:
            self._save_time_label.setText(
                f"Last saved: {last_saved_at.strftime('%b %d, %Y %I:%M %p')}"
                if last_saved_at
                else "Last saved: Not yet saved"
            )
        if self._recent_list is not None:
            self._recent_list.clear()
            for p in recent_files:
                self._recent_list.addItem(p)

    def _on_nav(self, index: int, key: str) -> None:
        if key in ("save_as", "open", "new", "print", "options"):
            self.action_triggered.emit(key)
            return
        self.stack.setCurrentIndex(index)

    def _on_save_clicked(self, action: str) -> None:
        if self._save_title_edit is not None:
            clean = self._save_title_edit.text().strip()
            if clean:
                self.project_title_changed.emit(clean)
        self.action_triggered.emit(action)

    def _build_page(self, key: str, label: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 32, 36, 32)
        layout.setSpacing(14)

        heading = QLabel(label)
        heading.setStyleSheet("font-size: 24px; font-weight: 600;")
        layout.addWidget(heading)

        if key == "save":
            self._save_path_label = QLabel("File: Unsaved project")
            self._save_time_label = QLabel("Last saved: Not yet saved")
            layout.addWidget(self._save_path_label)
            layout.addWidget(self._save_time_label)

            name_lbl = QLabel("Project Name:")
            name_lbl.setStyleSheet("font-weight: 600; margin-top: 8px;")
            self._save_title_edit = QLineEdit()
            self._save_title_edit.setMaximumWidth(420)
            layout.addWidget(name_lbl)
            layout.addWidget(self._save_title_edit)

            btn_row = QHBoxLayout()
            for act, text in [
                ("save", "Save (Ctrl+S)"),
                ("save_as", "Save As…"),
                ("export_csv", "Save as CSV"),
                ("export_pdf", "Save as PDF"),
            ]:
                btn = QPushButton(text)
                btn.clicked.connect(lambda _=False, a=act: self._on_save_clicked(a))
                btn_row.addWidget(btn)
            btn_row.addStretch()
            layout.addLayout(btn_row)

            rec_lbl = QLabel("Recent Files:")
            rec_lbl.setStyleSheet("font-weight: 600; margin-top: 12px;")
            layout.addWidget(rec_lbl)
            self._recent_list = QListWidget()
            self._recent_list.setMaximumWidth(520)
            self._recent_list.setMaximumHeight(160)
            self._recent_list.itemDoubleClicked.connect(
                lambda item: self.open_recent_requested.emit(item.text())
            )
            layout.addWidget(self._recent_list)
        elif key == "export":
            for act, desc in [
                ("export_xml", "Export MS Project 2007 XML (mspdi_pj12.xsd)"),
                ("export_csv", "Export Task Sheet CSV (all populated columns)"),
                ("export_pdf", "Render Schedule Report to PDF"),
            ]:
                btn = QPushButton(desc)
                btn.clicked.connect(lambda _=False, a=act: self.action_triggered.emit(a))
                btn.setMaximumWidth(420)
                layout.addWidget(btn)
        elif key == "about":
            about_lbl = QLabel(
                f"{APP_NAME} {APP_VERSION}\n\n"
                "An original, clean-room desktop project management suite for Linux and macOS.\n\n"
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
