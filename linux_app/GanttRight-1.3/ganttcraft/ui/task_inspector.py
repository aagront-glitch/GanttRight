"""Full-featured Task Inspector side pane matching the GanttRight web workbench."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, Optional

from PyQt6.QtCore import QDate, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStyle,
    QStyleOptionComboBox,
    QStylePainter,
    QTableWidget,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..core.models import (
    MAX_TASK_PREDECESSORS,
    MAX_TASK_RESOURCES,
    ConstraintType,
    LinkType,
    Project,
    Task,
)
from ..io.config_store import (
    FileSettingsConfig,
    duration_unit_suffix,
    format_duration_minutes,
    minutes_to_unit,
    unit_to_minutes,
)
from ..core.timephased import format_resource_id
from .themes import get_palette


CONSTRAINT_ITEMS = [(c.label, c.value) for c in ConstraintType]
LINK_TYPE_ITEMS = [(lt.label, lt.value) for lt in LinkType]


def _make_divider(border_color: str) -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFixedHeight(1)
    line.setStyleSheet(f"background-color: {border_color}; border: none;")
    return line


def _format_lag_days(lag_days: float) -> str:
    clean = round(float(lag_days), 2)
    if clean == int(clean):
        return f"{int(clean)}d"
    return f"{clean:g}d"


def _parse_lag_days(text: str) -> Optional[float]:
    cleaned = re.sub(r"d(ays?)?$", "", text.strip(), flags=re.IGNORECASE).strip()
    if cleaned == "":
        return 0.0
    try:
        return round(float(cleaned), 2)
    except ValueError:
        return None


class _AbbrevComboBox(QComboBox):
    """QComboBox showing full relationship labels in the popup but only the abbreviation when closed."""

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QStylePainter(self)
        try:
            opt = QStyleOptionComboBox()
            self.initStyleOption(opt)
            data = self.currentData()
            if data:
                opt.currentText = str(data)
            painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, opt)
            painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, opt)
        finally:
            painter.end()


class TaskInspectorPane(QFrame):
    """Collapsible right-hand Task Information panel with General, Predecessors, and Resources tabs."""

    field_edited = pyqtSignal(int, str, object)  # task_id, field_name, new_value
    duration_edited = pyqtSignal(int, int, bool)  # task_id, duration_minutes, is_milestone
    add_link_requested = pyqtSignal(int, int, str, float)  # succ_id, pred_id, link_type, lag_days
    update_link_requested = pyqtSignal(int, int, int, str, float)  # succ_id, old_pred_id, new_pred_id, link_type, lag_days
    remove_link_requested = pyqtSignal(int, int)  # successor_id, predecessor_id
    assign_resource_requested = pyqtSignal(int, int, float)  # task_id, resource_id, units
    update_assignment_requested = pyqtSignal(int, int, float)  # assignment_id, resource_id, units
    remove_assignment_requested = pyqtSignal(int)  # assignment_id
    close_requested = pyqtSignal()

    def __init__(self, theme: str = "colorful") -> None:
        super().__init__()
        self.setObjectName("inspectorPane")
        self.setMinimumWidth(380)
        self.setMaximumWidth(460)
        self.theme = theme
        self._task_id: Optional[int] = None
        self._project: Optional[Project] = None
        self._file_settings: FileSettingsConfig = FileSettingsConfig()
        self._loading = False
        self._pending_notes_task_id: Optional[int] = None
        self._pred_row_counts: Dict[int, int] = {}
        self._row_counts: Dict[int, int] = {}

        self._notes_timer = QTimer(self)
        self._notes_timer.setSingleShot(True)
        self._notes_timer.setInterval(450)
        self._notes_timer.timeout.connect(self._commit_notes)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Pinned Header
        self._header_wrap = QWidget()
        self._header_wrap.setObjectName("inspectorHeader")
        header_row = QHBoxLayout(self._header_wrap)
        header_row.setContentsMargins(16, 12, 10, 10)
        header_row.setSpacing(8)
        header_box = QVBoxLayout()
        header_box.setContentsMargins(0, 0, 0, 0)
        header_box.setSpacing(2)
        self._meta_lbl = QLabel("No task selected")
        self._meta_lbl.setStyleSheet("background: transparent; font-size: 11px; font-family: monospace;")
        self._title_lbl = QLabel("Task Details")
        self._title_lbl.setWordWrap(True)
        self._title_lbl.setStyleSheet("background: transparent; font-size: 14px; font-weight: 700;")
        header_box.addWidget(self._meta_lbl)
        header_box.addWidget(self._title_lbl)
        header_row.addLayout(header_box, 1)

        self._close_btn = QPushButton("×")
        self._close_btn.setObjectName("inspectorCloseBtn")
        self._close_btn.setFixedSize(26, 26)
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.setToolTip("Close Task Information")
        self._close_btn.setAccessibleName("Close Task Information")
        self._close_btn.clicked.connect(self.close_requested.emit)
        header_row.addWidget(self._close_btn, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
        outer.addWidget(self._header_wrap)

        # Tabbed body: General | Predecessors | Resources
        self._tabs = QTabWidget()
        self._tabs.setObjectName("inspectorTabs")
        self._tabs.setDocumentMode(True)
        outer.addWidget(self._tabs, 1)

        # --- General Tab ---
        self._scroll = QScrollArea()
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._content = QWidget()
        self._content.setObjectName("inspectorContent")
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(16, 14, 16, 16)
        self._layout.setSpacing(10)
        self._scroll.setWidget(self._content)

        # Name field
        self._name_lbl = QLabel("Name")
        self._name_edit = QLineEdit()
        self._name_edit.textEdited.connect(self._on_name_live)
        self._name_edit.editingFinished.connect(self._commit_name)
        self._layout.addWidget(self._name_lbl)
        self._layout.addWidget(self._name_edit)

        # Duration & Priority 2-column grid
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        self._dur_lbl = QLabel("Duration (d)")
        self._dur_spin = QDoubleSpinBox()
        self._dur_spin.setRange(0.0, 9999.0)
        self._dur_spin.setDecimals(2)
        self._dur_spin.setSingleStep(0.5)
        self._dur_spin.valueChanged.connect(self._on_duration_changed)

        self._prio_lbl = QLabel("Priority")
        self._prio_spin = QSpinBox()
        self._prio_spin.setRange(0, 1000)
        self._prio_spin.setSingleStep(50)
        self._prio_spin.valueChanged.connect(self._on_priority_changed)

        grid.addWidget(self._dur_lbl, 0, 0)
        grid.addWidget(self._prio_lbl, 0, 1)
        grid.addWidget(self._dur_spin, 1, 0)
        grid.addWidget(self._prio_spin, 1, 1)
        self._layout.addLayout(grid)

        # % Complete & Scheduling Mode
        self._pct_lbl = QLabel("% Complete")
        self._pct_spin = QSpinBox()
        self._pct_spin.setRange(0, 100)
        self._pct_spin.setSingleStep(5)
        self._pct_spin.setSuffix("%")
        self._pct_spin.valueChanged.connect(self._on_percent_changed)

        self._sched_mode_lbl = QLabel("Scheduling Mode")
        self._sched_mode_combo = QComboBox()
        self._sched_mode_combo.addItem("Schedule Driven (fixed duration)", False)
        self._sched_mode_combo.addItem("Effort Driven (resources change duration)", True)
        self._sched_mode_combo.currentIndexChanged.connect(self._on_effort_driven_changed)

        pct_grid = QGridLayout()
        pct_grid.setHorizontalSpacing(8)
        pct_grid.setVerticalSpacing(4)
        pct_grid.addWidget(self._pct_lbl, 0, 0)
        pct_grid.addWidget(self._sched_mode_lbl, 0, 1)
        pct_grid.addWidget(self._pct_spin, 1, 0)
        pct_grid.addWidget(self._sched_mode_combo, 1, 1)
        pct_grid.setColumnStretch(0, 1)
        pct_grid.setColumnStretch(1, 2)
        self._layout.addLayout(pct_grid)

        # Constraint dropdown
        self._constraint_lbl = QLabel("Constraint")
        self._constraint_combo = QComboBox()
        for label, value in CONSTRAINT_ITEMS:
            self._constraint_combo.addItem(label, value)
        self._constraint_combo.currentIndexChanged.connect(self._on_constraint_changed)
        self._layout.addWidget(self._constraint_lbl)
        self._layout.addWidget(self._constraint_combo)

        # Constraint Date input (enabled only for constraints other than ASAP / ALAP)
        self._constraint_date_lbl = QLabel("Constraint Date")
        self._constraint_date_edit = QDateEdit()
        self._constraint_date_edit.setCalendarPopup(True)
        self._constraint_date_edit.setDisplayFormat("yyyy-MM-dd")
        self._constraint_date_edit.setMinimumDate(QDate(1900, 1, 1))
        self._constraint_date_edit.setSpecialValueText("—")
        self._constraint_date_edit.setDate(self._constraint_date_edit.minimumDate())
        self._constraint_date_edit.setEnabled(False)
        self._constraint_date_edit.dateChanged.connect(self._on_constraint_date_changed)
        self._layout.addWidget(self._constraint_date_lbl)
        self._layout.addWidget(self._constraint_date_edit)

        # Schedule Dates section
        self._div_dates = _make_divider("#D5E0D9")
        self._layout.addWidget(self._div_dates)
        dates_title = QLabel("Schedule Dates")
        dates_title.setStyleSheet("background: transparent; font-size: 12px; font-weight: 700;")
        self._layout.addWidget(dates_title)

        dates_grid = QGridLayout()
        dates_grid.setVerticalSpacing(4)
        self._start_key = QLabel("Start:")
        self._start_val = QLabel("—")
        self._start_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._finish_key = QLabel("Finish:")
        self._finish_val = QLabel("—")
        self._finish_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._slack_key = QLabel("Total Slack:")
        self._slack_val = QLabel("—")
        self._slack_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        for col_lbl in (self._start_key, self._finish_key, self._slack_key):
            col_lbl.setStyleSheet("background: transparent; font-size: 11px; font-family: monospace;")
        for val_lbl in (self._start_val, self._finish_val, self._slack_val):
            val_lbl.setStyleSheet("background: transparent; font-size: 11px; font-family: monospace;")
        dates_grid.addWidget(self._start_key, 0, 0)
        dates_grid.addWidget(self._start_val, 0, 1)
        dates_grid.addWidget(self._finish_key, 1, 0)
        dates_grid.addWidget(self._finish_val, 1, 1)
        dates_grid.addWidget(self._slack_key, 2, 0)
        dates_grid.addWidget(self._slack_val, 2, 1)
        self._layout.addLayout(dates_grid)

        # Notes section
        self._div_notes = _make_divider("#D5E0D9")
        self._layout.addWidget(self._div_notes)
        self._notes_lbl = QLabel("Notes")
        self._notes_edit = QTextEdit()
        self._notes_edit.setFixedHeight(86)
        self._notes_edit.textChanged.connect(self._on_notes_changed)
        self._layout.addWidget(self._notes_lbl)
        self._layout.addWidget(self._notes_edit)

        self._layout.addStretch(1)
        self._tabs.addTab(self._scroll, "General")

        # --- Predecessors Tab ---
        self._pred_scroll = QScrollArea()
        self._pred_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._pred_scroll.setWidgetResizable(True)
        self._pred_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._pred_content = QWidget()
        self._pred_content.setObjectName("inspectorPredecessorsContent")
        self._pred_layout = QVBoxLayout(self._pred_content)
        self._pred_layout.setContentsMargins(10, 12, 10, 14)
        self._pred_layout.setSpacing(8)
        self._pred_scroll.setWidget(self._pred_content)

        pred_hdr = QHBoxLayout()
        pred_hdr.setSpacing(6)
        self._pred_hdr_lbl = QLabel("Link predecessor tasks and set lag in days.")
        self._pred_count_lbl = QLabel(f"0 / {MAX_TASK_PREDECESSORS}")
        self._pred_count_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        pred_hdr.addWidget(self._pred_hdr_lbl, 1)
        pred_hdr.addWidget(self._pred_count_lbl, 0)
        self._pred_layout.addLayout(pred_hdr)

        self._pred_table = QTableWidget(0, 5)
        self._pred_table.setHorizontalHeaderLabels(["ID", "Task Name", "Type", "Lag", ""])
        self._pred_table.verticalHeader().setVisible(False)
        self._pred_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self._pred_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._pred_table.setShowGrid(True)
        self._pred_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._pred_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        hdr = self._pred_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self._pred_table.setColumnWidth(0, 56)
        self._pred_table.setColumnWidth(2, 60)
        self._pred_table.setColumnWidth(3, 56)
        self._pred_table.setColumnWidth(4, 24)
        self._pred_layout.addWidget(self._pred_table)

        self._pred_empty_hint = QLabel("Add another task to create predecessor links.")
        self._pred_empty_hint.setWordWrap(True)
        self._pred_empty_hint.setVisible(False)
        self._pred_layout.addWidget(self._pred_empty_hint)

        self._div_pred_footer = _make_divider("#D5E0D9")
        self._pred_layout.addWidget(self._div_pred_footer)

        self._add_pred_row_btn = QPushButton("+ Add Row")
        self._add_pred_row_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_pred_row_btn.clicked.connect(self._on_add_predecessor_row)
        self._pred_layout.addWidget(self._add_pred_row_btn)

        self._pred_limit_lbl = QLabel(f"Maximum of {MAX_TASK_PREDECESSORS} predecessors per task reached.")
        self._pred_limit_lbl.setWordWrap(True)
        self._pred_limit_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pred_limit_lbl.setVisible(False)
        self._pred_layout.addWidget(self._pred_limit_lbl)

        self._pred_layout.addStretch(1)
        self._tabs.addTab(self._pred_scroll, "Predecessors")

        # --- Resources Tab ---
        self._res_scroll = QScrollArea()
        self._res_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._res_scroll.setWidgetResizable(True)
        self._res_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._res_content = QWidget()
        self._res_content.setObjectName("inspectorResourcesContent")
        self._res_layout = QVBoxLayout(self._res_content)
        self._res_layout.setContentsMargins(12, 12, 12, 14)
        self._res_layout.setSpacing(8)
        self._res_scroll.setWidget(self._res_content)

        # Column header + X / 30 count
        res_hdr = QHBoxLayout()
        res_hdr.setSpacing(6)
        self._res_hdr_lbl = QLabel("#   Resource")
        self._res_count_lbl = QLabel(f"0 / {MAX_TASK_RESOURCES}")
        self._res_count_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        res_hdr.addWidget(self._res_hdr_lbl, 1)
        res_hdr.addWidget(self._res_count_lbl, 0)
        self._res_layout.addLayout(res_hdr)

        self._res_rows_host = QWidget()
        self._res_rows_host.setStyleSheet("background: transparent;")
        self._res_rows_layout = QVBoxLayout(self._res_rows_host)
        self._res_rows_layout.setContentsMargins(0, 0, 0, 0)
        self._res_rows_layout.setSpacing(6)
        self._res_layout.addWidget(self._res_rows_host)

        self._res_empty_hint = QLabel("No resources defined yet. Add resources in Resource Sheet first.")
        self._res_empty_hint.setWordWrap(True)
        self._res_empty_hint.setVisible(False)
        self._res_layout.addWidget(self._res_empty_hint)

        self._div_res_footer = _make_divider("#D5E0D9")
        self._res_layout.addWidget(self._div_res_footer)

        self._add_row_btn = QPushButton("+ Add Row")
        self._add_row_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_row_btn.clicked.connect(self._on_add_resource_row)
        self._res_layout.addWidget(self._add_row_btn)

        self._res_limit_lbl = QLabel(f"Maximum of {MAX_TASK_RESOURCES} resources per task reached.")
        self._res_limit_lbl.setWordWrap(True)
        self._res_limit_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._res_limit_lbl.setVisible(False)
        self._res_layout.addWidget(self._res_limit_lbl)

        self._res_layout.addStretch(1)
        self._tabs.addTab(self._res_scroll, "Resources")

        self.apply_theme(theme)

    def apply_theme(self, theme: str) -> None:
        self.theme = theme
        pal = get_palette(theme)
        self.setStyleSheet(f"QFrame#inspectorPane {{ background-color: {pal.surface}; border-left: 1px solid {pal.border}; }}")
        self._header_wrap.setStyleSheet(f"QWidget#inspectorHeader {{ background-color: {pal.surface}; }}")
        self._content.setStyleSheet(f"QWidget#inspectorContent {{ background-color: {pal.surface}; color: {pal.text}; }}")
        self._pred_content.setStyleSheet(f"QWidget#inspectorPredecessorsContent {{ background-color: {pal.surface}; color: {pal.text}; }}")
        self._res_content.setStyleSheet(f"QWidget#inspectorResourcesContent {{ background-color: {pal.surface}; color: {pal.text}; }}")
        for sc in (self._scroll, self._pred_scroll, self._res_scroll):
            sc.setStyleSheet(f"QScrollArea {{ background-color: {pal.surface}; border: none; }}")
        self._tabs.setStyleSheet(
            f"QTabWidget#inspectorTabs::pane {{ border: none; border-top: 1px solid {pal.border}; background-color: {pal.surface}; }}"
            f"QTabWidget#inspectorTabs QTabBar {{ background-color: {pal.surface_alt}; }}"
            f"QTabWidget#inspectorTabs QTabBar::tab {{"
            f"  background-color: transparent; color: {pal.muted}; border: none;"
            f"  border-bottom: 2px solid transparent; padding: 7px 11px; font-size: 12px; font-weight: 500;"
            f"}}"
            f"QTabWidget#inspectorTabs QTabBar::tab:selected {{"
            f"  background-color: {pal.surface}; color: {pal.accent};"
            f"  border-bottom: 2px solid {pal.accent}; font-weight: 600;"
            f"}}"
            f"QTabWidget#inspectorTabs QTabBar::tab:hover:!selected {{ color: {pal.text}; }}"
        )
        self._pred_table.setStyleSheet(
            f"QTableWidget {{ background-color: {pal.surface}; color: {pal.text}; "
            f"gridline-color: {pal.border}; border: 1px solid {pal.border}; border-radius: 4px; }}"
            f"QHeaderView::section {{ background-color: {pal.surface_alt}; color: {pal.muted}; "
            f"border: none; border-bottom: 1px solid {pal.border}; padding: 4px 5px; font-size: 11px; font-weight: 600; }}"
        )
        for div in (self._div_dates, self._div_notes, self._div_pred_footer, self._div_res_footer):
            div.setStyleSheet(f"background-color: {pal.border}; border: none;")
        muted_lbl = f"background: transparent; color: {pal.muted}; font-size: 11px;"
        self._meta_lbl.setStyleSheet(f"background: transparent; color: {pal.muted}; font-size: 11px; font-family: monospace;")
        self._title_lbl.setStyleSheet(f"background: transparent; color: {pal.text}; font-size: 14px; font-weight: 700;")
        self._close_btn.setStyleSheet(
            f"QPushButton#inspectorCloseBtn {{ background: transparent; color: {pal.muted}; border: none; "
            f"border-radius: 4px; font-size: 16px; font-weight: 600; padding: 0px; }}"
            f"QPushButton#inspectorCloseBtn:hover {{ background-color: {pal.hover}; color: {pal.text}; }}"
        )
        for lbl in (
            self._name_lbl,
            self._dur_lbl,
            self._prio_lbl,
            self._pct_lbl,
            self._sched_mode_lbl,
            self._constraint_lbl,
            self._constraint_date_lbl,
            self._notes_lbl,
            self._pred_hdr_lbl,
            self._pred_empty_hint,
            self._pred_limit_lbl,
            self._res_empty_hint,
            self._res_limit_lbl,
        ):
            lbl.setStyleSheet(muted_lbl)
        self._res_hdr_lbl.setStyleSheet(f"background: transparent; color: {pal.muted}; font-size: 11px; font-weight: 600;")
        for cnt in (self._pred_count_lbl, self._res_count_lbl):
            cnt.setStyleSheet(f"background: transparent; color: {pal.muted}; font-size: 11px; font-family: monospace;")
        for lbl in (self._start_key, self._finish_key, self._slack_key):
            lbl.setStyleSheet(f"background: transparent; color: {pal.muted}; font-size: 11px; font-family: monospace;")
        field_qss = (
            f"background-color: {pal.surface_alt}; color: {pal.text}; "
            f"border: 1px solid {pal.border}; border-radius: 4px; padding: 4px 7px; font-size: 12px;"
        )
        date_qss = (
            f"QDateEdit {{ background-color: {pal.surface_alt}; color: {pal.text}; "
            f"border: 1px solid {pal.border}; border-radius: 4px; padding: 4px 7px; "
            f"font-size: 12px; font-family: monospace; }} "
            f"QDateEdit:disabled {{ background-color: {pal.ribbon_bg}; color: {pal.muted}; "
            f"border: 1px solid {pal.border}; }}"
        )
        btn_qss = (
            f"QPushButton {{ background-color: {pal.surface_alt}; color: {pal.text}; "
            f"border: 1px solid {pal.border}; border-radius: 4px; padding: 5px 10px; font-size: 12px; font-weight: 500; }}"
            f"QPushButton:hover:enabled {{ background-color: {pal.hover}; }}"
            f"QPushButton:disabled {{ background-color: {pal.ribbon_bg}; color: {pal.muted}; }}"
        )
        self._name_edit.setStyleSheet(field_qss)
        self._dur_spin.setStyleSheet(field_qss + " font-family: monospace;")
        self._prio_spin.setStyleSheet(field_qss + " font-family: monospace;")
        self._pct_spin.setStyleSheet(field_qss + " font-family: monospace;")
        self._sched_mode_combo.setStyleSheet(field_qss)
        self._constraint_combo.setStyleSheet(field_qss)
        self._constraint_date_edit.setStyleSheet(date_qss)
        self._notes_edit.setStyleSheet(field_qss)
        self._add_pred_row_btn.setStyleSheet(btn_qss)
        self._add_row_btn.setStyleSheet(btn_qss)

    def _clear_layout(self, layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
            elif item.layout():
                sub = item.layout()
                while sub.count():
                    si = sub.takeAt(0)
                    sw = si.widget()
                    if sw is not None:
                        sw.hide()
                        sw.setParent(None)
                        sw.deleteLater()

    def _rebuild_predecessor_rows(self, task: Optional[Task], project: Optional[Project]) -> None:
        pal = get_palette(self.theme)
        self._pred_table.setRowCount(0)

        if task is None or project is None:
            self._tabs.setTabText(1, "Predecessors")
            self._pred_count_lbl.setText(f"0 / {MAX_TASK_PREDECESSORS}")
            self._pred_empty_hint.setVisible(False)
            self._add_pred_row_btn.setEnabled(False)
            self._pred_limit_lbl.setVisible(False)
            self._pred_table.setFixedHeight(32)
            return

        deps = task.dependencies
        dep_count = len(deps)
        self._tabs.setTabText(1, f"Predecessors ({dep_count})")
        self._pred_count_lbl.setText(f"{dep_count} / {MAX_TASK_PREDECESSORS}")

        min_rows = max(5, min(MAX_TASK_PREDECESSORS, dep_count))
        stored_rows = self._pred_row_counts.get(task.id, 5)
        visible_rows = max(min_rows, min(MAX_TASK_PREDECESSORS, stored_rows))
        self._pred_row_counts[task.id] = visible_rows

        used_pred_ids = {d.predecessor_id for d in deps}
        task_name_map = {t.id: t.name for t in project.tasks}
        candidates = [t for t in project.tasks if t.id != task.id]
        hpd = max(1.0, float(self._file_settings.hours_per_day or 8.0))

        cell_combo_qss = (
            f"QComboBox {{ background-color: {pal.surface_alt}; color: {pal.text}; "
            f"border: 1px solid {pal.border}; border-radius: 3px; padding: 1px 4px; "
            f"font-size: 11px; font-family: monospace; }}"
            f"QComboBox:disabled {{ background-color: {pal.ribbon_bg}; color: {pal.muted}; }}"
        )
        lag_qss = (
            f"QLineEdit {{ background-color: {pal.surface_alt}; color: {pal.text}; "
            f"border: 1px solid {pal.border}; border-radius: 3px; padding: 1px 4px; "
            f"font-size: 11px; font-family: monospace; }}"
            f"QLineEdit:disabled {{ background-color: {pal.ribbon_bg}; color: {pal.muted}; }}"
        )

        self._pred_table.setRowCount(visible_rows)
        row_h = 30
        for row_idx in range(visible_rows):
            self._pred_table.setRowHeight(row_idx, row_h)
            dep = deps[row_idx] if row_idx < dep_count else None
            tid = task.id
            cur_pred_id = dep.predecessor_id if dep is not None else None
            cur_lt = dep.link_type.value if dep is not None else LinkType.FS.value
            cur_lag_days = round(dep.lag_minutes / (hpd * 60.0), 2) if dep is not None else 0.0

            # Col 0: ID dropdown
            id_combo = QComboBox()
            id_combo.setStyleSheet(cell_combo_qss)
            id_combo.addItem("—", 0)
            id_model = id_combo.model()
            selected_id_idx = 0
            for ct in candidates:
                id_combo.addItem(str(ct.id), ct.id)
                c_idx = id_combo.count() - 1
                taken = ct.id in used_pred_ids and (dep is None or dep.predecessor_id != ct.id)
                if taken and hasattr(id_model, "item"):
                    item = id_model.item(c_idx)
                    if item is not None:
                        item.setEnabled(False)
                if dep is not None and ct.id == dep.predecessor_id:
                    selected_id_idx = c_idx
            id_combo.setCurrentIndex(selected_id_idx)

            def _make_id_handler(s_id: int, old_p: Optional[int], c_box: QComboBox, lt_v: str, lg_d: float):
                def _handler(index: int) -> None:
                    if self._loading or index < 0:
                        return
                    pid = int(c_box.itemData(index) or 0)
                    if old_p is not None:
                        if pid <= 0:
                            QTimer.singleShot(0, lambda: self.remove_link_requested.emit(s_id, old_p))
                        elif pid != old_p:
                            QTimer.singleShot(0, lambda: self.update_link_requested.emit(s_id, old_p, pid, lt_v, lg_d))
                    elif pid > 0:
                        QTimer.singleShot(0, lambda: self.add_link_requested.emit(s_id, pid, LinkType.FS.value, 0.0))
                return _handler

            id_combo.activated.connect(_make_id_handler(tid, cur_pred_id, id_combo, cur_lt, cur_lag_days))
            self._pred_table.setCellWidget(row_idx, 0, id_combo)

            # Col 1: Uneditable autopopulated Task Name
            pred_name = task_name_map.get(dep.predecessor_id, "") if dep is not None else ""
            name_lbl = QLabel(pred_name or "—")
            name_lbl.setToolTip(pred_name)
            name_lbl.setStyleSheet(
                f"background: transparent; color: {pal.text if dep is not None else pal.muted}; "
                f"font-size: 11px; padding: 0 4px;"
            )
            self._pred_table.setCellWidget(row_idx, 1, name_lbl)

            # Col 2: Relationship dropdown (full labels in popup, abbreviation only in cell)
            rel_combo = _AbbrevComboBox()
            rel_combo.setStyleSheet(cell_combo_qss)
            rel_combo.setEnabled(dep is not None)
            for label, val in LINK_TYPE_ITEMS:
                rel_combo.addItem(label, val)
            r_idx = rel_combo.findData(cur_lt)
            if r_idx >= 0:
                rel_combo.setCurrentIndex(r_idx)
            if dep is not None:
                rel_combo.setToolTip(dep.link_type.label)
                def _make_rel_handler(s_id: int, p_id: int, cb: QComboBox, lg: float):
                    def _handler(idx: int) -> None:
                        if self._loading or idx < 0:
                            return
                        new_lt = str(cb.itemData(idx) or "FS")
                        QTimer.singleShot(0, lambda: self.update_link_requested.emit(s_id, p_id, p_id, new_lt, lg))
                    return _handler

                rel_combo.activated.connect(_make_rel_handler(tid, cur_pred_id, rel_combo, cur_lag_days))
            self._pred_table.setCellWidget(row_idx, 2, rel_combo)

            # Col 3: Lag in days (autopopulates with 0d; negative, zero, or positive)
            lag_edit = QLineEdit(_format_lag_days(cur_lag_days))
            lag_edit.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lag_edit.setStyleSheet(lag_qss)
            lag_edit.setEnabled(dep is not None)
            lag_edit.setToolTip("Lag in days (negative, zero, or positive)")
            if dep is not None:
                def _make_lag_handler(
                    s_id: int,
                    p_id: int,
                    lt_v: str,
                    prev_lg: float,
                    ed: QLineEdit,
                ):
                    def _commit() -> None:
                        if self._loading:
                            return
                        parsed = _parse_lag_days(ed.text())
                        if parsed is None:
                            ed.setText(_format_lag_days(prev_lg))
                            return
                        ed.setText(_format_lag_days(parsed))
                        if parsed != prev_lg:
                            QTimer.singleShot(
                                0,
                                lambda: self.update_link_requested.emit(s_id, p_id, p_id, lt_v, parsed),
                            )
                    return _commit

                lag_edit.editingFinished.connect(
                    _make_lag_handler(tid, cur_pred_id, cur_lt, cur_lag_days, lag_edit)
                )
            self._pred_table.setCellWidget(row_idx, 3, lag_edit)

            # Col 4: Remove button
            can_remove = (dep is not None) or (visible_rows > 5)
            rem_btn = QPushButton("×")
            rem_btn.setFixedSize(22, 22)
            rem_btn.setEnabled(can_remove)
            rem_btn.setCursor(Qt.CursorShape.PointingHandCursor if can_remove else Qt.CursorShape.ArrowCursor)
            if can_remove:
                rem_btn.setStyleSheet(
                    "QPushButton { background: transparent; border: none; color: #DC2626; font-size: 14px; font-weight: 700; padding: 0; }"
                    "QPushButton:hover { background-color: rgba(220,38,38,0.12); border-radius: 3px; }"
                )
            else:
                rem_btn.setStyleSheet(
                    f"QPushButton {{ background: transparent; border: none; color: {pal.muted}; font-size: 14px; padding: 0; }}"
                )
            rem_btn.setToolTip("Remove predecessor" if dep is not None else ("Remove row" if visible_rows > 5 else "Empty row"))
            if dep is not None:
                rem_btn.clicked.connect(
                    lambda _=False, s_id=tid, p_id=cur_pred_id: QTimer.singleShot(
                        0, lambda: self.remove_link_requested.emit(s_id, p_id)
                    )
                )
            elif visible_rows > 5:
                rem_btn.clicked.connect(
                    lambda _=False, t_id=tid, mn=min_rows, vr=visible_rows: QTimer.singleShot(
                        0, lambda: self._shrink_predecessor_rows(t_id, mn, vr)
                    )
                )
            self._pred_table.setCellWidget(row_idx, 4, rem_btn)

        hdr_h = max(24, self._pred_table.horizontalHeader().sizeHint().height())
        self._pred_table.setFixedHeight(hdr_h + visible_rows * row_h + 2)
        self._pred_empty_hint.setVisible(len(candidates) == 0)
        can_add_row = visible_rows < MAX_TASK_PREDECESSORS
        self._add_pred_row_btn.setEnabled(can_add_row)
        self._pred_limit_lbl.setVisible((dep_count >= MAX_TASK_PREDECESSORS) or (not can_add_row))

    def _on_add_predecessor_row(self) -> None:
        if self._task_id is None or self._project is None:
            return
        task = self._project.get_task(self._task_id)
        if task is None:
            return
        dep_count = len(task.dependencies)
        min_rows = max(5, min(MAX_TASK_PREDECESSORS, dep_count))
        current = max(min_rows, self._pred_row_counts.get(task.id, 5))
        if current >= MAX_TASK_PREDECESSORS:
            return
        self._pred_row_counts[task.id] = min(MAX_TASK_PREDECESSORS, current + 1)
        prev_loading = self._loading
        self._loading = True
        try:
            self._rebuild_predecessor_rows(task, self._project)
        finally:
            self._loading = prev_loading

    def _shrink_predecessor_rows(self, task_id: int, min_rows: int, visible_rows: int) -> None:
        if self._project is None:
            return
        task = self._project.get_task(task_id)
        if task is None:
            return
        self._pred_row_counts[task_id] = max(min_rows, visible_rows - 1)
        prev_loading = self._loading
        self._loading = True
        try:
            self._rebuild_predecessor_rows(task, self._project)
        finally:
            self._loading = prev_loading

    def _rebuild_resource_rows(self, task: Optional[Task], project: Optional[Project]) -> None:
        pal = get_palette(self.theme)
        self._clear_layout(self._res_rows_layout)

        if task is None or project is None:
            self._tabs.setTabText(2, "Resources")
            self._res_count_lbl.setText(f"0 / {MAX_TASK_RESOURCES}")
            self._res_empty_hint.setVisible(False)
            self._add_row_btn.setEnabled(False)
            self._res_limit_lbl.setVisible(False)
            return

        task_asns = project.task_assignments(task.id)
        asn_count = len(task_asns)
        self._tabs.setTabText(2, f"Resources ({asn_count})")
        self._res_count_lbl.setText(f"{asn_count} / {MAX_TASK_RESOURCES}")

        min_rows = max(3, min(MAX_TASK_RESOURCES, asn_count))
        stored_rows = self._row_counts.get(task.id, 3)
        visible_rows = max(min_rows, min(MAX_TASK_RESOURCES, stored_rows))
        self._row_counts[task.id] = visible_rows

        assigned_resource_ids = {a.resource_id for a in task_asns}
        row_combo_qss = (
            f"QComboBox {{ background-color: {pal.surface_alt}; color: {pal.text}; "
            f"border: 1px solid {pal.border}; border-radius: 4px; padding: 3px 6px; font-size: 11px; }}"
        )
        row_spin_qss = (
            f"QSpinBox {{ background-color: {pal.surface_alt}; color: {pal.text}; "
            f"border: 1px solid {pal.border}; border-radius: 4px; padding: 3px 4px; "
            f"font-size: 11px; font-family: monospace; }}"
            f"QSpinBox:disabled {{ background-color: {pal.ribbon_bg}; color: {pal.muted}; }}"
        )

        for idx in range(visible_rows):
            asn = task_asns[idx] if idx < asn_count else None
            row_w = QWidget()
            row_w.setStyleSheet("background: transparent;")
            rh = QHBoxLayout(row_w)
            rh.setContentsMargins(0, 0, 0, 0)
            rh.setSpacing(5)

            num_lbl = QLabel(str(idx + 1))
            num_lbl.setFixedWidth(16)
            num_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            num_lbl.setStyleSheet(f"background: transparent; color: {pal.muted}; font-size: 10px; font-family: monospace;")
            rh.addWidget(num_lbl, 0)

            combo = QComboBox()
            combo.setStyleSheet(row_combo_qss)
            combo.addItem("— Select resource —", 0)
            model = combo.model()
            selected_idx = 0
            for r in project.resources:
                combo.addItem(f"{format_resource_id(r.id)} · {r.name} ({r.resource_type.value})", r.id)
                c_idx = combo.count() - 1
                taken_elsewhere = r.id in assigned_resource_ids and (asn is None or asn.resource_id != r.id)
                if taken_elsewhere and hasattr(model, "item"):
                    item = model.item(c_idx)
                    if item is not None:
                        item.setEnabled(False)
                if asn is not None and r.id == asn.resource_id:
                    selected_idx = c_idx
            combo.setCurrentIndex(selected_idx)

            tid = task.id
            aid = asn.id if asn is not None else None
            current_units = asn.units if asn is not None else 1.0

            def _make_combo_handler(t_id: int, a_id: Optional[int], c_box: QComboBox, u_val: float):
                def _handler(index: int) -> None:
                    if self._loading or index < 0:
                        return
                    rid = int(c_box.itemData(index) or 0)
                    if a_id is not None:
                        if rid <= 0:
                            QTimer.singleShot(0, lambda: self.remove_assignment_requested.emit(a_id))
                        else:
                            QTimer.singleShot(0, lambda: self.update_assignment_requested.emit(a_id, rid, u_val))
                    elif rid > 0:
                        QTimer.singleShot(0, lambda: self.assign_resource_requested.emit(t_id, rid, 1.0))
                return _handler

            combo.activated.connect(_make_combo_handler(tid, aid, combo, current_units))
            rh.addWidget(combo, 1)

            units_spin = QSpinBox()
            units_spin.setRange(5, 1000)
            units_spin.setSingleStep(25)
            units_spin.setSuffix("%")
            units_spin.setFixedWidth(62)
            units_spin.setStyleSheet(row_spin_qss)
            units_spin.setEnabled(asn is not None)
            units_spin.setValue(int(round(current_units * 100)))
            if asn is not None:
                cur_rid = asn.resource_id
                def _make_units_handler(a_id: int, r_id: int, sp: QSpinBox):
                    def _commit() -> None:
                        if self._loading:
                            return
                        units_val = max(0.05, min(10.0, sp.value() / 100.0))
                        QTimer.singleShot(0, lambda: self.update_assignment_requested.emit(a_id, r_id, units_val))
                    return _commit

                units_spin.editingFinished.connect(_make_units_handler(aid, cur_rid, units_spin))
            rh.addWidget(units_spin, 0)

            can_remove = (asn is not None) or (visible_rows > 3)
            rem_btn = QPushButton("×")
            rem_btn.setFixedSize(22, 22)
            rem_btn.setEnabled(can_remove)
            rem_btn.setCursor(Qt.CursorShape.PointingHandCursor if can_remove else Qt.CursorShape.ArrowCursor)
            if can_remove:
                rem_btn.setStyleSheet(
                    "QPushButton { background: transparent; border: none; color: #DC2626; font-size: 14px; font-weight: 700; padding: 0; }"
                    "QPushButton:hover { background-color: rgba(220,38,38,0.12); border-radius: 3px; }"
                )
            else:
                rem_btn.setStyleSheet(
                    f"QPushButton {{ background: transparent; border: none; color: {pal.muted}; font-size: 14px; padding: 0; }}"
                )
            rem_btn.setToolTip("Remove assignment" if asn is not None else ("Remove row" if visible_rows > 3 else "Empty row"))
            if asn is not None:
                rem_btn.clicked.connect(
                    lambda _=False, a_id=aid: QTimer.singleShot(
                        0, lambda: self.remove_assignment_requested.emit(a_id)
                    )
                )
            elif visible_rows > 3:
                rem_btn.clicked.connect(
                    lambda _=False, t_id=tid, mn=min_rows, vr=visible_rows: QTimer.singleShot(
                        0, lambda: self._shrink_resource_rows(t_id, mn, vr)
                    )
                )
            rh.addWidget(rem_btn, 0)

            self._res_rows_layout.addWidget(row_w)

        self._res_empty_hint.setVisible(len(project.resources) == 0)
        can_add_row = visible_rows < MAX_TASK_RESOURCES
        self._add_row_btn.setEnabled(can_add_row)
        self._res_limit_lbl.setVisible((asn_count >= MAX_TASK_RESOURCES) or (not can_add_row))

    def _on_add_resource_row(self) -> None:
        if self._task_id is None or self._project is None:
            return
        task = self._project.get_task(self._task_id)
        if task is None:
            return
        asn_count = len(self._project.task_assignments(task.id))
        min_rows = max(3, min(MAX_TASK_RESOURCES, asn_count))
        current = max(min_rows, self._row_counts.get(task.id, 3))
        if current >= MAX_TASK_RESOURCES:
            return
        self._row_counts[task.id] = min(MAX_TASK_RESOURCES, current + 1)
        prev_loading = self._loading
        self._loading = True
        try:
            self._rebuild_resource_rows(task, self._project)
        finally:
            self._loading = prev_loading

    def _shrink_resource_rows(self, task_id: int, min_rows: int, visible_rows: int) -> None:
        if self._project is None:
            return
        task = self._project.get_task(task_id)
        if task is None:
            return
        self._row_counts[task_id] = max(min_rows, visible_rows - 1)
        prev_loading = self._loading
        self._loading = True
        try:
            self._rebuild_resource_rows(task, self._project)
        finally:
            self._loading = prev_loading

    def set_task(
        self,
        task: Optional[Task],
        project: Project,
        file_settings: FileSettingsConfig,
    ) -> None:
        self._project = project
        self._file_settings = file_settings
        pal = get_palette(self.theme)
        crit_override = file_settings.bar_colors.get("critical_bar", "")
        crit_hex = crit_override if (crit_override and crit_override.startswith("#")) else pal.critical

        self._loading = True
        try:
            if task is None:
                self._task_id = None
                self._meta_lbl.setText("No task selected")
                self._title_lbl.setText("Select a task")
                self._name_edit.setText("")
                self._name_edit.setEnabled(False)
                self._dur_spin.setValue(0.0)
                self._dur_spin.setEnabled(False)
                self._prio_spin.setValue(500)
                self._prio_spin.setEnabled(False)
                self._pct_spin.setValue(0)
                self._pct_spin.setEnabled(False)
                self._sched_mode_combo.setCurrentIndex(0)
                self._sched_mode_combo.setEnabled(False)
                self._constraint_combo.setEnabled(False)
                self._constraint_date_edit.setDate(self._constraint_date_edit.minimumDate())
                self._constraint_date_edit.setEnabled(False)
                self._notes_edit.setPlainText("")
                self._notes_edit.setEnabled(False)
                self._start_val.setText("—")
                self._finish_val.setText("—")
                self._slack_val.setText("—")
                self._rebuild_predecessor_rows(None, None)
                self._rebuild_resource_rows(None, None)
                return

            self._task_id = task.id
            self._meta_lbl.setText(f"Task #{task.id} · WBS {task.wbs}")
            self._title_lbl.setText(task.name)

            self._name_edit.setEnabled(True)
            if not self._name_edit.hasFocus():
                self._name_edit.setText(task.name)

            suffix = duration_unit_suffix(file_settings.duration_unit)
            self._dur_lbl.setText(f"Duration ({suffix})")
            self._dur_spin.setEnabled(not task.summary)
            self._dur_spin.setSingleStep(
                0.2 if file_settings.duration_unit == "weeks" else (0.5 if file_settings.duration_unit == "days" else 1.0)
            )
            dur_val = minutes_to_unit(
                task.effective_duration_minutes(),
                file_settings.duration_unit,
                file_settings.hours_per_day,
                file_settings.days_per_week,
            )
            if not self._dur_spin.hasFocus():
                self._dur_spin.setValue(dur_val)

            self._prio_spin.setEnabled(True)
            if not self._prio_spin.hasFocus():
                self._prio_spin.setValue(int(task.priority))

            self._pct_spin.setEnabled(not task.summary)
            if not self._pct_spin.hasFocus():
                self._pct_spin.setValue(int(task.percent_complete))

            self._sched_mode_combo.setEnabled(not task.summary and not task.milestone)
            sm_idx = self._sched_mode_combo.findData(bool(task.effort_driven))
            if sm_idx >= 0:
                self._sched_mode_combo.setCurrentIndex(sm_idx)

            self._constraint_combo.setEnabled(True)
            c_idx = self._constraint_combo.findData(task.constraint_type.value)
            if c_idx >= 0:
                self._constraint_combo.setCurrentIndex(c_idx)

            needs_date = task.constraint_type.requires_date
            self._constraint_date_edit.setEnabled(needs_date)
            if needs_date and task.constraint_date is not None:
                d = task.constraint_date
                self._constraint_date_edit.setDate(QDate(d.year, d.month, d.day))
            else:
                self._constraint_date_edit.setDate(self._constraint_date_edit.minimumDate())

            # Schedule Dates
            self._start_val.setText(task.early_start.strftime("%b %d") if task.early_start else "—")
            self._finish_val.setText(task.early_finish.strftime("%b %d") if task.early_finish else "—")
            slack_text = format_duration_minutes(
                task.total_slack_minutes,
                file_settings.duration_unit,
                file_settings.hours_per_day,
                file_settings.days_per_week,
            )
            self._slack_val.setText(slack_text)
            slack_clr = crit_hex if task.critical else pal.text
            self._slack_val.setStyleSheet(
                f"background: transparent; color: {slack_clr}; font-size: 11px; font-family: monospace; font-weight: {'700' if task.critical else '400'};"
            )
            self._start_val.setStyleSheet(f"background: transparent; color: {pal.text}; font-size: 11px; font-family: monospace;")
            self._finish_val.setStyleSheet(f"background: transparent; color: {pal.text}; font-size: 11px; font-family: monospace;")

            # Predecessors tab table (5 rows initially, + Add Row, hard cap 30)
            self._rebuild_predecessor_rows(task, project)

            # Resources tab rows (3 rows initially, + Add Row, hard cap 30)
            self._rebuild_resource_rows(task, project)

            # Notes
            self._notes_edit.setEnabled(True)
            if not self._notes_edit.hasFocus():
                self._notes_edit.setPlainText(task.notes)
        finally:
            self._loading = False

    def _on_name_live(self, text: str) -> None:
        if not self._loading and text.strip():
            self._title_lbl.setText(text.strip())

    def _commit_name(self) -> None:
        if self._loading or self._task_id is None:
            return
        name = self._name_edit.text().strip()
        if name:
            self.field_edited.emit(self._task_id, "name", name)

    def _on_duration_changed(self, value: float) -> None:
        if self._loading or self._task_id is None:
            return
        fs = self._file_settings
        mins = unit_to_minutes(max(0.0, value), fs.duration_unit, fs.hours_per_day, fs.days_per_week)
        self.duration_edited.emit(self._task_id, mins, mins == 0)

    def _on_priority_changed(self, value: int) -> None:
        if self._loading or self._task_id is None:
            return
        self.field_edited.emit(self._task_id, "priority", int(value))

    def _on_percent_changed(self, value: int) -> None:
        if self._loading or self._task_id is None:
            return
        self.field_edited.emit(self._task_id, "percent_complete", int(value))

    def _on_effort_driven_changed(self, index: int) -> None:
        if self._loading or self._task_id is None or index < 0:
            return
        effort_driven = bool(self._sched_mode_combo.itemData(index))
        self.field_edited.emit(self._task_id, "effort_driven", effort_driven)

    def _on_constraint_changed(self, index: int) -> None:
        if self._loading or self._task_id is None or index < 0:
            return
        value = self._constraint_combo.itemData(index)
        try:
            ctype = ConstraintType(value)
        except ValueError:
            return
        self.field_edited.emit(self._task_id, "constraint_type", ctype)

    def _on_constraint_date_changed(self, qdate: QDate) -> None:
        if self._loading or self._task_id is None or not self._constraint_date_edit.isEnabled():
            return
        if not qdate.isValid() or qdate <= self._constraint_date_edit.minimumDate():
            self.field_edited.emit(self._task_id, "constraint_date", None)
            return
        dt = datetime(qdate.year(), qdate.month(), qdate.day(), 9, 0)
        self.field_edited.emit(self._task_id, "constraint_date", dt)

    def _on_notes_changed(self) -> None:
        if self._loading or self._task_id is None:
            return
        self._pending_notes_task_id = self._task_id
        self._notes_timer.start()

    def _commit_notes(self) -> None:
        tid = self._pending_notes_task_id
        if tid is None:
            return
        self._pending_notes_task_id = None
        self.field_edited.emit(tid, "notes", self._notes_edit.toPlainText())
