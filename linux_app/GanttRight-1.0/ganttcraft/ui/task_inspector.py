"""Full-featured Task Inspector side pane matching the GanttRight web workbench."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..core.models import ConstraintType, Project, Task
from ..io.config_store import (
    FileSettingsConfig,
    duration_unit_suffix,
    format_duration_minutes,
    minutes_to_unit,
    unit_to_minutes,
)
from .themes import get_palette


CONSTRAINT_VALUES = [c.value for c in ConstraintType]


def _make_divider(border_color: str) -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFixedHeight(1)
    line.setStyleSheet(f"background-color: {border_color}; border: none;")
    return line


class TaskInspectorPane(QFrame):
    """Collapsible right-hand Task Information panel mirroring the web inspector."""

    field_edited = pyqtSignal(int, str, object)  # task_id, field_name, new_value
    duration_edited = pyqtSignal(int, int, bool)  # task_id, duration_minutes, is_milestone
    remove_link_requested = pyqtSignal(int, int)  # successor_id, predecessor_id
    assign_resource_requested = pyqtSignal(int, int, float)  # task_id, resource_id, units
    remove_assignment_requested = pyqtSignal(int)  # assignment_id

    def __init__(self, theme: str = "colorful") -> None:
        super().__init__()
        self.setObjectName("inspectorPane")
        self.setMinimumWidth(256)
        self.setMaximumWidth(340)
        self.theme = theme
        self._task_id: Optional[int] = None
        self._file_settings: FileSettingsConfig = FileSettingsConfig()
        self._loading = False
        self._pending_notes_task_id: Optional[int] = None

        self._notes_timer = QTimer(self)
        self._notes_timer.setSingleShot(True)
        self._notes_timer.setInterval(450)
        self._notes_timer.timeout.connect(self._commit_notes)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._scroll = QScrollArea()
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(self._scroll)

        self._content = QWidget()
        self._content.setObjectName("inspectorContent")
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(16, 14, 16, 16)
        self._layout.setSpacing(10)
        self._scroll.setWidget(self._content)

        # Header
        header_box = QVBoxLayout()
        header_box.setSpacing(2)
        self._meta_lbl = QLabel("No task selected")
        self._meta_lbl.setStyleSheet("background: transparent; font-size: 11px; font-family: monospace;")
        self._title_lbl = QLabel("Task Details")
        self._title_lbl.setWordWrap(True)
        self._title_lbl.setStyleSheet("background: transparent; font-size: 14px; font-weight: 700;")
        header_box.addWidget(self._meta_lbl)
        header_box.addWidget(self._title_lbl)
        self._layout.addLayout(header_box)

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

        # Constraint dropdown
        self._constraint_lbl = QLabel("Constraint")
        self._constraint_combo = QComboBox()
        self._constraint_combo.addItems(CONSTRAINT_VALUES)
        self._constraint_combo.currentTextChanged.connect(self._on_constraint_changed)
        self._layout.addWidget(self._constraint_lbl)
        self._layout.addWidget(self._constraint_combo)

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

        # Predecessors section
        self._div_preds = _make_divider("#D5E0D9")
        self._layout.addWidget(self._div_preds)
        preds_title = QLabel("Predecessors")
        preds_title.setStyleSheet("background: transparent; font-size: 12px; font-weight: 700;")
        self._layout.addWidget(preds_title)

        self._preds_host = QWidget()
        self._preds_host.setStyleSheet("background: transparent;")
        self._preds_layout = QVBoxLayout(self._preds_host)
        self._preds_layout.setContentsMargins(0, 0, 0, 0)
        self._preds_layout.setSpacing(4)
        self._layout.addWidget(self._preds_host)

        # Assign Resource section
        self._div_res = _make_divider("#D5E0D9")
        self._layout.addWidget(self._div_res)
        res_title = QLabel("Assign Resource")
        res_title.setStyleSheet("background: transparent; font-size: 12px; font-weight: 700;")
        self._layout.addWidget(res_title)

        self._res_combo = QComboBox()
        self._res_combo.activated.connect(self._on_assign_resource)
        self._layout.addWidget(self._res_combo)

        self._assigned_host = QWidget()
        self._assigned_host.setStyleSheet("background: transparent;")
        self._assigned_layout = QVBoxLayout(self._assigned_host)
        self._assigned_layout.setContentsMargins(0, 0, 0, 0)
        self._assigned_layout.setSpacing(3)
        self._layout.addWidget(self._assigned_host)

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
        self.apply_theme(theme)

    def apply_theme(self, theme: str) -> None:
        self.theme = theme
        pal = get_palette(theme)
        self.setStyleSheet(f"QFrame#inspectorPane {{ background-color: {pal.surface}; border-left: 1px solid {pal.border}; }}")
        self._content.setStyleSheet(f"QWidget#inspectorContent {{ background-color: {pal.surface}; color: {pal.text}; }}")
        self._scroll.setStyleSheet(f"QScrollArea {{ background-color: {pal.surface}; border: none; }}")
        for div in (self._div_dates, self._div_preds, self._div_res, self._div_notes):
            div.setStyleSheet(f"background-color: {pal.border}; border: none;")
        muted_lbl = f"background: transparent; color: {pal.muted}; font-size: 11px;"
        self._meta_lbl.setStyleSheet(f"background: transparent; color: {pal.muted}; font-size: 11px; font-family: monospace;")
        self._title_lbl.setStyleSheet(f"background: transparent; color: {pal.text}; font-size: 14px; font-weight: 700;")
        for lbl in (self._name_lbl, self._dur_lbl, self._prio_lbl, self._constraint_lbl, self._notes_lbl):
            lbl.setStyleSheet(muted_lbl)
        for lbl in (self._start_key, self._finish_key, self._slack_key):
            lbl.setStyleSheet(f"background: transparent; color: {pal.muted}; font-size: 11px; font-family: monospace;")
        field_qss = (
            f"background-color: {pal.surface_alt}; color: {pal.text}; "
            f"border: 1px solid {pal.border}; border-radius: 4px; padding: 4px 7px; font-size: 12px;"
        )
        self._name_edit.setStyleSheet(field_qss)
        self._dur_spin.setStyleSheet(field_qss + " font-family: monospace;")
        self._prio_spin.setStyleSheet(field_qss + " font-family: monospace;")
        self._constraint_combo.setStyleSheet(field_qss)
        self._res_combo.setStyleSheet(field_qss)
        self._notes_edit.setStyleSheet(field_qss)

    def _clear_layout(self, layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                sub = item.layout()
                while sub.count():
                    si = sub.takeAt(0)
                    if si.widget():
                        si.widget().deleteLater()

    def set_task(
        self,
        task: Optional[Task],
        project: Project,
        file_settings: FileSettingsConfig,
    ) -> None:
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
                self._constraint_combo.setEnabled(False)
                self._res_combo.setEnabled(False)
                self._notes_edit.setPlainText("")
                self._notes_edit.setEnabled(False)
                self._start_val.setText("—")
                self._finish_val.setText("—")
                self._slack_val.setText("—")
                self._clear_layout(self._preds_layout)
                self._clear_layout(self._assigned_layout)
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

            self._constraint_combo.setEnabled(True)
            self._constraint_combo.setCurrentText(task.constraint_type.value)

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

            # Predecessors
            self._clear_layout(self._preds_layout)
            if not task.dependencies:
                hint = QLabel("Drag from another Gantt bar onto this bar to link.")
                hint.setWordWrap(True)
                hint.setStyleSheet(f"background: transparent; color: {pal.muted}; font-size: 11px;")
                self._preds_layout.addWidget(hint)
            else:
                for dep in task.dependencies:
                    row_w = QWidget()
                    row_w.setStyleSheet("background: transparent;")
                    rh = QHBoxLayout(row_w)
                    rh.setContentsMargins(0, 0, 0, 0)
                    rh.setSpacing(6)
                    lag_str = ""
                    if dep.lag_minutes:
                        lag_txt = format_duration_minutes(
                            abs(dep.lag_minutes),
                            file_settings.duration_unit,
                            file_settings.hours_per_day,
                            file_settings.days_per_week,
                        )
                        lag_str = f" ({'+' if dep.lag_minutes > 0 else '-'}{lag_txt})"
                    lbl = QLabel(f"#{dep.predecessor_id} · {dep.link_type.value}{lag_str}")
                    lbl.setStyleSheet(f"background: transparent; color: {pal.text}; font-size: 11px; font-family: monospace;")
                    rem = QPushButton("Remove")
                    rem.setCursor(Qt.CursorShape.PointingHandCursor)
                    rem.setStyleSheet(
                        "QPushButton { background: transparent; border: none; color: #DC2626; font-size: 11px; padding: 1px 2px; }"
                        "QPushButton:hover { text-decoration: underline; }"
                    )
                    pid = dep.predecessor_id
                    tid = task.id
                    rem.clicked.connect(lambda _=False, s=tid, p=pid: self.remove_link_requested.emit(s, p))
                    rh.addWidget(lbl, 1)
                    rh.addWidget(rem, 0)
                    self._preds_layout.addWidget(row_w)

            # Assign Resource dropdown
            self._res_combo.setEnabled(True)
            self._res_combo.clear()
            self._res_combo.addItem("+ Assign resource (100%)...", 0)
            for res in project.resources:
                self._res_combo.addItem(f"{res.name} ({res.resource_type.value})", res.id)
            self._res_combo.setCurrentIndex(0)

            # Current resource assignments readout
            self._clear_layout(self._assigned_layout)
            for asn in project.task_assignments(task.id):
                res = project.get_resource(asn.resource_id)
                if not res:
                    continue
                aw = QWidget()
                aw.setStyleSheet("background: transparent;")
                ah = QHBoxLayout(aw)
                ah.setContentsMargins(0, 0, 0, 0)
                ah.setSpacing(6)
                lbl = QLabel(f"{res.name} ({int(round(asn.units * 100))}%)")
                lbl.setStyleSheet(f"background: transparent; color: {pal.muted}; font-size: 11px;")
                rem = QPushButton("Remove")
                rem.setCursor(Qt.CursorShape.PointingHandCursor)
                rem.setStyleSheet(
                    "QPushButton { background: transparent; border: none; color: #DC2626; font-size: 11px; padding: 1px 2px; }"
                    "QPushButton:hover { text-decoration: underline; }"
                )
                aid = asn.id
                rem.clicked.connect(lambda _=False, a=aid: self.remove_assignment_requested.emit(a))
                ah.addWidget(lbl, 1)
                ah.addWidget(rem, 0)
                self._assigned_layout.addWidget(aw)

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

    def _on_constraint_changed(self, value: str) -> None:
        if self._loading or self._task_id is None:
            return
        try:
            ctype = ConstraintType(value)
        except ValueError:
            return
        self.field_edited.emit(self._task_id, "constraint_type", ctype)

    def _on_assign_resource(self, index: int) -> None:
        if self._loading or self._task_id is None or index <= 0:
            return
        rid = self._res_combo.itemData(index)
        if rid and int(rid) > 0:
            self.assign_resource_requested.emit(self._task_id, int(rid), 1.0)
        self._res_combo.setCurrentIndex(0)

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
