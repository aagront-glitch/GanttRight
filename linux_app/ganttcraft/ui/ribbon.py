"""Custom PyQt6 Fluent Ribbon, Quick Access Toolbar, group layout, and KeyTip support."""

from __future__ import annotations

from typing import Callable, Dict, List

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..io.config_store import RibbonConfig, RibbonGroupConfig, RibbonTabConfig
from .icons import make_icon

COMMAND_LABELS: Dict[str, str] = {
    "save": "Save",
    "undo": "Undo",
    "redo": "Redo",
    "view_gantt": "Gantt Chart",
    "view_network": "Network",
    "view_wbs": "WBS View",
    "view_task_usage": "Task Usage",
    "view_resources": "Resource Sheet",
    "view_resource_usage": "Resource Usage",
    "view_report": "Reports",
    "paste": "Paste",
    "cut": "Cut",
    "copy": "Copy",
    "toggle_bold": "Bold",
    "toggle_italic": "Italic",
    "highlight_bar": "Highlight",
    "mark_on_track": "On Track",
    "indent": "Indent",
    "outdent": "Outdent",
    "link_tasks": "Link Tasks",
    "unlink_tasks": "Unlink",
    "insert_task": "Task",
    "insert_summary": "Summary",
    "insert_milestone": "Milestone",
    "delete_task": "Delete",
    "inspect_task": "Information",
    "add_resource": "Add Resource",
    "resource_info": "Details",
    "resource_calendar": "Work Time",
    "level_all": "Level All",
    "clear_leveling": "Clear Level",
    "assign_resource": "Assign",
    "set_baseline": "Save Baseline",
    "project_info": "Project Info",
    "edit_calendars": "Change Time",
    "file_settings": "File Settings",
    "recalculate": "Schedule",
    "toggle_critical": "Critical Path",
    "set_status_date": "Status Date",
    "update_project": "Update",
    "filter_critical": "Critical Only",
    "expand_all": "Expand All",
    "collapse_all": "Collapse All",
    "zoom_in": "Zoom In",
    "zoom_out": "Zoom Out",
    "zoom_fit": "Entire Project",
    "toggle_inspector": "Details Pane",
    "toggle_ribbon": "Collapse",
    "open_options": "Options",
    "export_pdf": "Export PDF",
    "export_xml": "Export XML",
    "export_csv": "Export CSV",
    "open_about": "About",
    "open_shortcuts": "Shortcuts",
}


class QuickAccessToolbar(QWidget):
    """QAT row sitting above the ribbon tabs (Save, Undo, Redo + customize menu)."""

    command_triggered = pyqtSignal(str)
    customize_requested = pyqtSignal()

    def __init__(self, commands: List[str], icon_color: str = "#201F1E") -> None:
        super().__init__()
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(8, 2, 8, 2)
        self._layout.setSpacing(2)
        self.rebuild(commands, icon_color)

    def rebuild(self, commands: List[str], icon_color: str = "#201F1E") -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for cid in commands:
            btn = QToolButton()
            btn.setObjectName("ribbonBtn")
            btn.setIcon(make_icon(cid, icon_color, 18))
            btn.setIconSize(QSize(16, 16))
            btn.setToolTip(COMMAND_LABELS.get(cid, cid))
            btn.clicked.connect(lambda _=False, cmd=cid: self.command_triggered.emit(cmd))
            self._layout.addWidget(btn)

        menu_btn = QToolButton()
        menu_btn.setObjectName("ribbonBtn")
        menu_btn.setText("▾")
        menu_btn.setToolTip("Customize Quick Access Toolbar")
        menu = QMenu(menu_btn)
        customize_action = QAction("Customize Ribbon & Toolbar...", menu)
        customize_action.triggered.connect(self.customize_requested.emit)
        menu.addAction(customize_action)
        menu_btn.setMenu(menu)
        menu_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._layout.addWidget(menu_btn)
        self._layout.addStretch()


class FluentRibbon(QFrame):
    """Multi-tab Fluent-style ribbon supporting dynamic customization and KeyTips."""

    command_triggered = pyqtSignal(str)
    file_clicked = pyqtSignal()
    collapse_toggled = pyqtSignal(bool)

    def __init__(self, config: RibbonConfig, icon_color: str = "#201F1E") -> None:
        super().__init__()
        self.setObjectName("ribbonContainer")
        self.config = config
        self.icon_color = icon_color
        self._active_tab_id: str = config.tabs[0].tab_id if config.tabs else "task"
        self._keytips_visible = False
        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.tab_strip = QFrame()
        self.tab_strip.setObjectName("tabStrip")
        self.tab_layout = QHBoxLayout(self.tab_strip)
        self.tab_layout.setContentsMargins(4, 2, 8, 0)
        self.tab_layout.setSpacing(2)
        root.addWidget(self.tab_strip)

        self.body = QWidget()
        self.body.setMinimumHeight(92)
        self.body_layout = QHBoxLayout(self.body)
        self.body_layout.setContentsMargins(8, 6, 8, 4)
        self.body_layout.setSpacing(6)
        root.addWidget(self.body)

        self.rebuild(config, icon_color)

    def toggle_keytips(self) -> None:
        self._keytips_visible = not self._keytips_visible
        self.rebuild(self.config, self.icon_color)

    def rebuild(self, config: RibbonConfig, icon_color: str = "#201F1E") -> None:
        self.config = config
        self.icon_color = icon_color

        # Clear tab strip
        for btn in self._tab_group.buttons():
            self._tab_group.removeButton(btn)
        while self.tab_layout.count():
            item = self.tab_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        file_btn = QPushButton("File [F]" if self._keytips_visible else "File")
        file_btn.setObjectName("fileTabBtn")
        file_btn.clicked.connect(self.file_clicked.emit)
        self.tab_layout.addWidget(file_btn)

        visible_tabs = [t for t in config.tabs if t.visible]
        if visible_tabs and not any(t.tab_id == self._active_tab_id for t in visible_tabs):
            self._active_tab_id = visible_tabs[0].tab_id

        for tab in visible_tabs:
            label = f"{tab.label} [{tab.keytip}]" if self._keytips_visible else tab.label
            btn = QPushButton(label)
            btn.setObjectName("ribbonTabBtn")
            btn.setCheckable(True)
            btn.setChecked(tab.tab_id == self._active_tab_id)
            btn.clicked.connect(lambda _=False, tid=tab.tab_id: self._switch_tab(tid))
            self._tab_group.addButton(btn)
            self.tab_layout.addWidget(btn)

        self.tab_layout.addStretch()

        collapse_btn = QToolButton()
        collapse_btn.setObjectName("ribbonBtn")
        collapse_btn.setText("▾" if config.collapsed else "▴")
        collapse_btn.setToolTip("Expand ribbon" if config.collapsed else "Collapse ribbon")
        collapse_btn.clicked.connect(self._toggle_collapse)
        self.tab_layout.addWidget(collapse_btn)

        self.body.setVisible(not config.collapsed)
        self._render_active_groups(visible_tabs)

    def _switch_tab(self, tab_id: str) -> None:
        self._active_tab_id = tab_id
        if self.config.collapsed:
            self.config.collapsed = False
            self.body.setVisible(True)
            self.collapse_toggled.emit(False)
        self._render_active_groups([t for t in self.config.tabs if t.visible])

    def _toggle_collapse(self) -> None:
        self.config.collapsed = not self.config.collapsed
        self.body.setVisible(not self.config.collapsed)
        self.collapse_toggled.emit(self.config.collapsed)
        self.rebuild(self.config, self.icon_color)

    def _render_active_groups(self, visible_tabs: List[RibbonTabConfig]) -> None:
        while self.body_layout.count():
            item = self.body_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        active = next((t for t in visible_tabs if t.tab_id == self._active_tab_id), None)
        if active is None:
            return

        for idx, group in enumerate(active.groups):
            self.body_layout.addWidget(self._build_group(group))
            if idx < len(active.groups) - 1:
                sep = QFrame()
                sep.setObjectName("groupSeparator")
                sep.setFixedWidth(1)
                sep.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
                self.body_layout.addWidget(sep)
        self.body_layout.addStretch()

    def _build_group(self, group: RibbonGroupConfig) -> QWidget:
        wrap = QWidget()
        v = QVBoxLayout(wrap)
        v.setContentsMargins(4, 0, 4, 0)
        v.setSpacing(2)

        controls = QHBoxLayout()
        controls.setSpacing(2)
        small_bucket: List[str] = []

        def flush_small() -> None:
            if not small_bucket:
                return
            col = QWidget()
            grid = QGridLayout(col)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setSpacing(1)
            for row, cmd_id in enumerate(small_bucket):
                btn = QToolButton()
                btn.setObjectName("ribbonBtn")
                btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                btn.setIcon(make_icon(cmd_id, self.icon_color, 18))
                btn.setIconSize(QSize(15, 15))
                btn.setText(COMMAND_LABELS.get(cmd_id, cmd_id))
                btn.clicked.connect(lambda _=False, c=cmd_id: self.command_triggered.emit(c))
                grid.addWidget(btn, row, 0)
            controls.addWidget(col)
            small_bucket.clear()

        for item in group.items:
            if item.size == "large":
                flush_small()
                btn = QToolButton()
                btn.setObjectName("ribbonBtn")
                btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                btn.setIcon(make_icon(item.command_id, self.icon_color, 28))
                btn.setIconSize(QSize(26, 26))
                btn.setText(COMMAND_LABELS.get(item.command_id, item.command_id))
                btn.setMinimumWidth(56)
                btn.clicked.connect(lambda _=False, c=item.command_id: self.command_triggered.emit(c))
                controls.addWidget(btn)
            else:
                small_bucket.append(item.command_id)
                if len(small_bucket) == 3:
                    flush_small()
        flush_small()

        v.addLayout(controls, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(2, 0, 2, 0)
        caption = QLabel(group.label)
        caption.setObjectName("groupCaption")
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.addWidget(caption, 1)

        if group.dialog_launcher:
            launcher = QToolButton()
            launcher.setObjectName("ribbonBtn")
            launcher.setText("↘")
            launcher.setFixedSize(16, 16)
            launcher.setToolTip(f"Open {group.label} settings")
            cmd = group.dialog_launcher
            launcher.clicked.connect(lambda _=False, c=cmd: self.command_triggered.emit(c))
            footer.addWidget(launcher)

        v.addLayout(footer)
        return wrap
