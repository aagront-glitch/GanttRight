"""Custom PyQt6 Fluent Ribbon, Quick Access Toolbar, group layout, and KeyTip support."""

from __future__ import annotations

from typing import Dict, List, Optional

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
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
    "open_help": "Help Center",
    "open_customizations_help": "Customizations",
    "open_history": "Undo History",
    "open_about": "About",
    "open_shortcuts": "Shortcuts",
}

TOGGLEABLE_COMMANDS = {"toggle_critical", "toggle_inspector", "inspect_task"}


class QuickAccessToolbar(QFrame):
    """Colored top QAT/title strip matching the Fluent header bar."""

    command_triggered = pyqtSignal(str)
    customize_requested = pyqtSignal()

    def __init__(
        self,
        commands: List[str],
        icon_color: str = "#FFFFFF",
        title: str = "GanttRight",
    ) -> None:
        super().__init__()
        self.setObjectName("qatBar")
        self.setFixedHeight(36)
        self._title_text = title
        self._left_host = QWidget()
        self._left_host.setStyleSheet("background: transparent;")
        self._left_layout = QHBoxLayout(self._left_host)
        self._left_layout.setContentsMargins(0, 0, 0, 0)
        self._left_layout.setSpacing(2)

        self._title_label = QLabel(title)
        self._title_label.setObjectName("qatTitle")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._right_spacer = QWidget()
        self._right_spacer.setStyleSheet("background: transparent;")
        self._right_spacer.setFixedWidth(120)

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 0, 10, 0)
        root.setSpacing(8)
        root.addWidget(self._left_host, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        root.addWidget(self._title_label, 1)
        root.addWidget(self._right_spacer, 0, Qt.AlignmentFlag.AlignRight)

        self.rebuild(commands, icon_color)

    def set_title(self, title: str) -> None:
        self._title_text = title
        self._title_label.setText(f"GanttRight — {title}" if title else "GanttRight")

    def rebuild(self, commands: List[str], icon_color: str = "#FFFFFF") -> None:
        while self._left_layout.count():
            item = self._left_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for cid in commands:
            btn = QToolButton()
            btn.setObjectName("qatBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setIcon(make_icon(cid, icon_color, 18))
            btn.setIconSize(QSize(15, 15))
            btn.setFixedSize(28, 26)
            btn.setToolTip(COMMAND_LABELS.get(cid, cid))
            btn.clicked.connect(lambda _=False, cmd=cid: self.command_triggered.emit(cmd))
            self._left_layout.addWidget(btn)

        menu_btn = QToolButton()
        menu_btn.setObjectName("qatBtn")
        menu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        menu_btn.setText("▾")
        menu_btn.setFixedSize(22, 26)
        menu_btn.setToolTip("Customize Quick Access Toolbar")
        menu = QMenu(menu_btn)
        customize_action = QAction("Customize Ribbon & Toolbar...", menu)
        customize_action.triggered.connect(self.customize_requested.emit)
        menu.addAction(customize_action)
        menu_btn.setMenu(menu)
        menu_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._left_layout.addWidget(menu_btn)

        est_width = max(84, len(commands) * 30 + 24)
        self._right_spacer.setFixedWidth(est_width)


class FluentRibbon(QFrame):
    """Multi-tab Fluent-style ribbon supporting dynamic customization and KeyTips."""

    command_triggered = pyqtSignal(str)
    file_clicked = pyqtSignal()
    collapse_toggled = pyqtSignal(bool)

    def __init__(
        self,
        config: RibbonConfig,
        icon_color: str = "#1C2420",
        accent_color: str = "#1D6F42",
    ) -> None:
        super().__init__()
        self.setObjectName("ribbonContainer")
        self.config = config
        self.icon_color = icon_color
        self.accent_color = accent_color
        self._active_tab_id: str = config.tabs[0].tab_id if config.tabs else "task"
        self._keytips_visible = False
        self._toggled_states: Dict[str, bool] = {
            "toggle_critical": True,
            "toggle_inspector": True,
            "inspect_task": True,
        }
        self._cmd_buttons: Dict[str, List[QToolButton]] = {}
        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.tab_strip = QFrame()
        self.tab_strip.setObjectName("tabStrip")
        self.tab_strip.setFixedHeight(32)
        self.tab_layout = QHBoxLayout(self.tab_strip)
        self.tab_layout.setContentsMargins(8, 2, 10, 0)
        self.tab_layout.setSpacing(2)
        root.addWidget(self.tab_strip)

        self.body = QWidget()
        self.body.setObjectName("ribbonBody")
        self.body.setFixedHeight(90)
        self.body_layout = QHBoxLayout(self.body)
        self.body_layout.setContentsMargins(8, 4, 8, 2)
        self.body_layout.setSpacing(0)
        root.addWidget(self.body)

        self.rebuild(config, icon_color, accent_color)

    def set_toggled(self, command_id: str, checked: bool) -> None:
        self._toggled_states[command_id] = checked
        for btn in self._cmd_buttons.get(command_id, []):
            btn.blockSignals(True)
            btn.setChecked(checked)
            btn.blockSignals(False)
            color = self.accent_color if checked else self.icon_color
            is_large = btn.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextUnderIcon
            btn.setIcon(make_icon(command_id, color, 22 if is_large else 16))

    def toggle_keytips(self) -> None:
        self._keytips_visible = not self._keytips_visible
        self.rebuild(self.config, self.icon_color, self.accent_color)

    def rebuild(
        self,
        config: RibbonConfig,
        icon_color: str = "#1C2420",
        accent_color: Optional[str] = None,
    ) -> None:
        self.config = config
        self.icon_color = icon_color
        if accent_color:
            self.accent_color = accent_color

        # Clear tab strip
        for btn in self._tab_group.buttons():
            self._tab_group.removeButton(btn)
        while self.tab_layout.count():
            item = self.tab_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        file_btn = QPushButton("File [F]" if self._keytips_visible else "File")
        file_btn.setObjectName("fileTabBtn")
        file_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        file_btn.clicked.connect(self.file_clicked.emit)
        self.tab_layout.addWidget(file_btn)

        visible_tabs = [t for t in config.tabs if t.visible]
        if visible_tabs and not any(t.tab_id == self._active_tab_id for t in visible_tabs):
            self._active_tab_id = visible_tabs[0].tab_id

        for tab in visible_tabs:
            label = f"{tab.label} [{tab.keytip}]" if self._keytips_visible else tab.label
            btn = QPushButton(label)
            btn.setObjectName("ribbonTabBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setCheckable(True)
            btn.setChecked(tab.tab_id == self._active_tab_id and not config.collapsed)
            btn.clicked.connect(lambda _=False, tid=tab.tab_id: self._switch_tab(tid))
            self._tab_group.addButton(btn)
            self.tab_layout.addWidget(btn)

        self.tab_layout.addStretch()

        collapse_btn = QToolButton()
        collapse_btn.setObjectName("ribbonCollapseBtn")
        collapse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        collapse_btn.setText("▾" if config.collapsed else "▴")
        collapse_btn.setFixedSize(26, 24)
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
        self.rebuild(self.config, self.icon_color, self.accent_color)

    def _render_active_groups(self, visible_tabs: List[RibbonTabConfig]) -> None:
        self._cmd_buttons.clear()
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
        wrap.setStyleSheet("background: transparent;")
        v = QVBoxLayout(wrap)
        v.setContentsMargins(8, 2, 8, 2)
        v.setSpacing(2)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(3)
        small_bucket: List[str] = []

        def make_btn(cmd_id: str, large: bool) -> QToolButton:
            btn = QToolButton()
            btn.setObjectName("ribbonBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            is_toggle = cmd_id in TOGGLEABLE_COMMANDS
            checked = self._toggled_states.get(cmd_id, False) if is_toggle else False
            if is_toggle:
                btn.setCheckable(True)
                btn.setChecked(checked)
            icon_clr = self.accent_color if checked else self.icon_color
            if large:
                btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                btn.setIcon(make_icon(cmd_id, icon_clr, 22))
                btn.setIconSize(QSize(20, 20))
                btn.setText(COMMAND_LABELS.get(cmd_id, cmd_id))
                btn.setMinimumWidth(56)
                btn.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
            else:
                btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                btn.setIcon(make_icon(cmd_id, icon_clr, 16))
                btn.setIconSize(QSize(14, 14))
                btn.setText(COMMAND_LABELS.get(cmd_id, cmd_id))
                btn.setFixedHeight(21)
                btn.setSizePolicy(QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Fixed)
            btn.setToolTip(COMMAND_LABELS.get(cmd_id, cmd_id))
            btn.clicked.connect(lambda _=False, c=cmd_id: self.command_triggered.emit(c))
            self._cmd_buttons.setdefault(cmd_id, []).append(btn)
            return btn

        def flush_small() -> None:
            if not small_bucket:
                return
            col = QWidget()
            col.setStyleSheet("background: transparent;")
            col_layout = QVBoxLayout(col)
            col_layout.setContentsMargins(0, 0, 0, 0)
            col_layout.setSpacing(1)
            for cmd_id in small_bucket:
                col_layout.addWidget(make_btn(cmd_id, large=False))
            col_layout.addStretch(1)
            controls.addWidget(col, 0, Qt.AlignmentFlag.AlignTop)
            small_bucket.clear()

        for item in group.items:
            if item.size == "large":
                flush_small()
                controls.addWidget(make_btn(item.command_id, large=True))
            else:
                small_bucket.append(item.command_id)
                if len(small_bucket) == 3:
                    flush_small()
        flush_small()

        v.addLayout(controls, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(2)
        if group.dialog_launcher:
            spacer = QWidget()
            spacer.setFixedWidth(14)
            spacer.setStyleSheet("background: transparent;")
            footer.addWidget(spacer)
        caption = QLabel(group.label)
        caption.setObjectName("groupCaption")
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.addWidget(caption, 1)

        if group.dialog_launcher:
            launcher = QToolButton()
            launcher.setObjectName("ribbonBtn")
            launcher.setCursor(Qt.CursorShape.PointingHandCursor)
            launcher.setText("↘")
            launcher.setFixedSize(14, 14)
            launcher.setToolTip(f"Open {group.label} settings")
            cmd = group.dialog_launcher
            launcher.clicked.connect(lambda _=False, c=cmd: self.command_triggered.emit(c))
            footer.addWidget(launcher)

        v.addLayout(footer)
        return wrap
