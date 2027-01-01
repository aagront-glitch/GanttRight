"""Main GanttPath window wiring QAT, Fluent Ribbon, Backstage, views, and scheduling core."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Optional

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QKeySequence, QShortcut
from PyQt6.QtPrintSupport import QPrinter
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME
from ..core.commands import (
    AddDependencyCommand,
    AddTaskCommand,
    AssignResourceCommand,
    CommandStack,
    DeleteTaskCommand,
    EditAssignmentCommand,
    EditAssignmentWorkCommand,
    EditDependencyCommand,
    EditTaskFieldCommand,
    RemoveAssignmentCommand,
    RemoveDependencyCommand,
)
from ..core.models import (
    MAX_TASK_PREDECESSORS,
    MAX_TASK_RESOURCES,
    Assignment,
    ConstraintType,
    Dependency,
    LinkType,
    Project,
    Resource,
    ResourceType,
    ScheduleMode,
    Task,
    get_baseline_label,
)
from ..core.scheduler import Scheduler, clear_leveling_delays, level_resources
from ..core.timephased import (
    DEFAULT_USAGE_DETAIL_ROWS,
    TimeScale,
    apply_assignment_bucket_work_edit,
)
from ..core.custom_fields import (
    CustomFieldType,
    SummaryRowAction,
    evaluate_and_format_custom_field,
    evaluate_summary_rollup,
)
from ..core.i18n import set_language, t, tr_column
from ..io.config_store import (
    COLUMN_LABELS,
    DEFAULT_RESOURCE_COL_ORDER,
    DEFAULT_USAGE_LEFT_COL_ORDER,
    AppConfig,
    default_visible_columns,
    duration_unit_suffix,
    format_duration_minutes,
    is_custom_column_id,
    load_config,
    normalize_resource_col_order,
    normalize_usage_left_col_order,
    normalize_visible_columns,
    save_config,
    unit_to_minutes,
)
from ..io.csv_export import export_tasks_csv
from ..io.mpp import MppImportError, import_mpp_file
from ..io.mpx import import_mpx_text
from ..io.recovery import RecoveryManager, RecoverySnapshot
from ..io.sample_project import create_blank_project
from ..io.xml_msp import export_msp_xml, import_msp_xml
from .backstage import BackstageView
from .baseline_dialog import SaveBaselineDialog
from .custom_fields_dialog import CustomFieldsDialog
from .file_settings_dialog import FileSettingsDialog
from .gantt_widget import GanttChartWidget
from .help_dialog import HelpDialog
from .icons import make_icon
from .network_widget import NetworkDiagramWidget
from .options_dialog import OptionsDialog
from .recovery_dialog import CrashRecoveryDialog, RecoverySnapshotsDialog
from .ribbon import FluentRibbon, QuickAccessToolbar
from .table_columns_dialog import TableColumnsDialog
from .task_details_dialog import TaskDetailsDialog
from .task_inspector import TaskInspectorPane
from .themes import build_qss, get_palette
from .usage_grid_widget import TimePhasedUsageWidget


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.config: AppConfig = load_config()
        self.project: Project = create_blank_project()
        self.commands = CommandStack()
        self.current_file: Optional[Path] = None
        self.last_saved_at: Optional[datetime] = None
        self.selected_task_id: Optional[int] = self.project.tasks[0].id if self.project.tasks else None
        self._updating_table = False
        self._syncing_scroll = False
        self._inspector_open = True
        self._status_view_btns: dict[str, QToolButton] = {}
        self._usage_task_dialog: Optional[TaskDetailsDialog] = None
        self.recovery = RecoveryManager()
        self._dirty = False
        self._extra_dirty = False
        self._saved_cmd_sig = self._current_cmd_sig()
        self._last_autosaved_at: Optional[datetime] = None

        self.setWindowTitle(f"{APP_NAME} — {self.project.title}")
        self.resize(self.config.window_width, self.config.window_height)

        self._build_ui()
        self._apply_theme()
        self._bind_shortcuts()

        self._autosave_timer = QTimer(self)
        self._autosave_timer.timeout.connect(self._on_autosave_tick)
        self._configure_autosave_timer()

        self.refresh_all()
        self._sync_autosave_status_label()
        QTimer.singleShot(180, self._check_crash_recovery_on_startup)

    def _build_ui(self) -> None:
        self.root_stack = QStackedWidget()
        self.setCentralWidget(self.root_stack)

        # Workspace page (index 0)
        workspace = QWidget()
        ws_layout = QVBoxLayout(workspace)
        ws_layout.setContentsMargins(0, 0, 0, 0)
        ws_layout.setSpacing(0)

        pal = get_palette(self.config.theme)
        self.qat = QuickAccessToolbar(self.config.ribbon.qat_commands, pal.tab_strip_fg, self.project.title)
        self.qat.set_title(self.project.title)
        self.qat.command_triggered.connect(self.handle_command)
        self.qat.customize_requested.connect(self.open_options)
        ws_layout.addWidget(self.qat)

        self.ribbon = FluentRibbon(self.config.ribbon, pal.text, pal.accent)
        self.ribbon.command_triggered.connect(self.handle_command)
        self.ribbon.usage_timescale_changed.connect(self._on_usage_timescale_changed)
        self.ribbon.usage_date_format_changed.connect(self._on_usage_date_format_changed)
        self.ribbon.file_clicked.connect(lambda: self.root_stack.setCurrentIndex(1))
        self.ribbon.collapse_toggled.connect(lambda _: save_config(self.config))
        ws_layout.addWidget(self.ribbon)

        self.views_stack = QStackedWidget()
        # 0: Gantt split view
        self.gantt_split = QSplitter(Qt.Orientation.Horizontal)
        self.task_table = QTableWidget(0, 5)
        self.task_table.setHorizontalHeaderLabels(["WBS", "Task Name", "Dur (d)", "%", "Pred"])
        self.task_table.setAlternatingRowColors(True)
        self.task_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.task_table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.task_table.setShowGrid(True)
        self.task_table.setFrameShape(QFrame.Shape.NoFrame)
        self.task_table.verticalHeader().setVisible(False)
        self.task_table.horizontalHeader().setFixedHeight(GanttChartWidget.HEADER_HEIGHT)
        self.task_table.horizontalHeader().setSectionsMovable(True)
        self.task_table.horizontalHeader().sectionMoved.connect(self._on_task_column_moved)
        self.task_table.horizontalHeader().sectionResized.connect(self._on_task_column_resized)
        self._moving_task_cols = False
        self._resizing_task_cols = False
        self.task_table.itemChanged.connect(self._on_task_cell_edited)
        self.task_table.currentCellChanged.connect(self._on_task_row_changed)
        self.gantt_split.addWidget(self.task_table)

        self.gantt_chart = GanttChartWidget(self.project, self.config.theme, self.config.file_settings)
        self.gantt_chart.set_zoom(self.config.gantt_zoom_px_per_day)
        self.gantt_chart.task_selected.connect(self._select_task_by_id)
        self.gantt_chart.link_requested.connect(self._on_drag_link)
        self.gantt_chart.duration_resized.connect(self._on_bar_duration_resized)
        self.gantt_chart.bar_moved.connect(self._on_bar_moved)
        self.gantt_chart.progress_dragged.connect(self._on_bar_progress_dragged)
        self.gantt_scroll = QScrollArea()
        self.gantt_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.gantt_scroll.setWidget(self.gantt_chart)
        self.gantt_scroll.setWidgetResizable(True)
        self.gantt_split.addWidget(self.gantt_scroll)
        self.gantt_split.setSizes(list(self.config.gantt_split_sizes))
        self.gantt_split.splitterMoved.connect(self._on_gantt_splitter_moved)

        # Keep Task Table and Gantt rows locked vertically while scrolling
        self.task_table.verticalScrollBar().valueChanged.connect(self._sync_table_to_gantt)
        self.gantt_scroll.verticalScrollBar().valueChanged.connect(self._sync_gantt_to_table)

        self.inspector = self._build_inspector()
        gantt_outer = QSplitter(Qt.Orientation.Horizontal)
        gantt_outer.addWidget(self.gantt_split)
        gantt_outer.addWidget(self.inspector)
        gantt_outer.setSizes([980, 286])
        self.inspector.setVisible(self._inspector_open)
        self.views_stack.addWidget(gantt_outer)

        # 1: Network diagram
        self.network_widget = NetworkDiagramWidget(self.project, self.config.theme)
        net_scroll = QScrollArea()
        net_scroll.setFrameShape(QFrame.Shape.NoFrame)
        net_scroll.setWidget(self.network_widget)
        net_scroll.setWidgetResizable(True)
        self.views_stack.addWidget(net_scroll)

        # 2: Resource Sheet
        self.resource_table = QTableWidget(0, 5)
        self.resource_table.setHorizontalHeaderLabels(["Name", "Type", "Max Units", "Std Rate", "Group"])
        self.resource_table.setAlternatingRowColors(True)
        self.resource_table.setFrameShape(QFrame.Shape.NoFrame)
        self.resource_table.verticalHeader().setVisible(False)
        self.resource_table.horizontalHeader().setStretchLastSection(False)
        self.resource_table.horizontalHeader().setSectionsMovable(True)
        self._moving_res_cols = False
        self._resizing_res_cols = False
        self.resource_table.horizontalHeader().sectionMoved.connect(self._on_resource_column_moved)
        self.resource_table.horizontalHeader().sectionResized.connect(self._on_resource_column_resized)
        self.views_stack.addWidget(self.resource_table)

        # 3: WBS Tree view
        self.wbs_tree = QTreeWidget()
        self.wbs_tree.setFrameShape(QFrame.Shape.NoFrame)
        self.wbs_tree.setHeaderLabels(["WBS", "Task", "Duration (d)", "Work (h)", "Critical"])
        self.wbs_tree.header().setSectionsMovable(True)
        self.wbs_tree.header().sectionMoved.connect(
            lambda _l, _o, _n: self._enforce_pinned_header_prefix(self.wbs_tree.header(), 2)
        )
        self.views_stack.addWidget(self.wbs_tree)

        # 4: Report summary view
        self.report_label = QLabel()
        self.report_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.report_label.setMargin(24)
        self.report_label.setWordWrap(True)
        self.views_stack.addWidget(self.report_label)

        # 5: Resource Usage (time-phased)
        self.resource_usage_widget = TimePhasedUsageWidget(
            self.project,
            mode="resource",
            theme=self.config.theme,
            initial_timescale=self.config.usage_timescale,
            initial_date_formats=self.config.usage_date_formats,
            initial_left_widths=self.config.usage_left_col_widths_5,
            initial_left_col_order=self.config.usage_left_col_order,
            initial_detail_rows=self.config.usage_detail_rows,
        )
        self.resource_usage_widget.task_selected.connect(self._on_usage_task_selected)
        self.resource_usage_widget.export_csv_requested.connect(self._export_usage_csv)
        self.resource_usage_widget.timescale_changed.connect(self._on_usage_timescale_changed)
        self.resource_usage_widget.date_format_changed.connect(self._on_usage_date_format_changed)
        self.resource_usage_widget.left_col_widths_changed.connect(self._on_usage_left_widths_changed)
        self.resource_usage_widget.left_col_order_changed.connect(self._on_usage_left_order_changed)
        self.resource_usage_widget.detail_rows_changed.connect(self._on_usage_detail_rows_changed)
        self.resource_usage_widget.bucket_work_edited.connect(self._on_usage_bucket_work_edited)
        self.views_stack.addWidget(self.resource_usage_widget)

        # 6: Task Usage (time-phased)
        self.task_usage_widget = TimePhasedUsageWidget(
            self.project,
            mode="task",
            theme=self.config.theme,
            initial_timescale=self.config.usage_timescale,
            initial_date_formats=self.config.usage_date_formats,
            initial_left_widths=self.config.usage_left_col_widths_5,
            initial_left_col_order=self.config.usage_left_col_order,
            initial_detail_rows=self.config.usage_detail_rows,
        )
        self.task_usage_widget.task_selected.connect(self._on_usage_task_selected)
        self.task_usage_widget.export_csv_requested.connect(self._export_usage_csv)
        self.task_usage_widget.timescale_changed.connect(self._on_usage_timescale_changed)
        self.task_usage_widget.date_format_changed.connect(self._on_usage_date_format_changed)
        self.task_usage_widget.left_col_widths_changed.connect(self._on_usage_left_widths_changed)
        self.task_usage_widget.left_col_order_changed.connect(self._on_usage_left_order_changed)
        self.task_usage_widget.detail_rows_changed.connect(self._on_usage_detail_rows_changed)
        self.task_usage_widget.bucket_work_edited.connect(self._on_usage_bucket_work_edited)
        self.resource_usage_widget.splitter.setSizes(list(self.config.usage_split_sizes))
        self.task_usage_widget.splitter.setSizes(list(self.config.usage_split_sizes))
        self.resource_usage_widget.splitter.splitterMoved.connect(self._on_usage_splitter_moved)
        self.task_usage_widget.splitter.splitterMoved.connect(self._on_usage_splitter_moved)
        self.views_stack.addWidget(self.task_usage_widget)
        self._apply_table_hidden_columns()

        ws_layout.addWidget(self.views_stack, 1)
        self.root_stack.addWidget(workspace)

        # Backstage page (index 1)
        self.backstage = BackstageView()
        self.backstage.close_requested.connect(lambda: self.root_stack.setCurrentIndex(0))
        self.backstage.action_triggered.connect(self.handle_command)
        self.backstage.open_recent_requested.connect(self._open_recent_file)
        self.backstage.project_title_changed.connect(self._rename_project)
        self.backstage.update_save_info(
            self.project.title, self.current_file, self.last_saved_at, self.config.recent_files
        )
        self.root_stack.addWidget(self.backstage)

        # Status bar with save/recovery indicator, view switcher icons, and zoom slider
        self.status_selection = QLabel("Ready")
        self.statusBar().addWidget(self.status_selection, 1)

        self.status_autosave = QLabel("")
        self.status_autosave.setStyleSheet("padding-left: 8px; padding-right: 8px;")
        self.statusBar().addPermanentWidget(self.status_autosave)

        view_specs = [
            ("view_gantt", "Gantt Chart"),
            ("view_network", "Network Diagram"),
            ("view_resources", "Resource Sheet"),
            ("view_resource_usage", "Resource Usage"),
            ("view_task_usage", "Task Usage"),
            ("view_wbs", "WBS View"),
        ]
        for cid, tip in view_specs:
            vbtn = QToolButton()
            vbtn.setObjectName("statusViewBtn")
            vbtn.setCheckable(True)
            vbtn.setChecked(cid == "view_gantt")
            vbtn.setCursor(Qt.CursorShape.PointingHandCursor)
            vbtn.setIconSize(QSize(14, 14))
            vbtn.setFixedSize(24, 22)
            vbtn.setToolTip(tip)
            vbtn.clicked.connect(lambda _=False, cmd=cid: self.handle_command(cmd))
            self._status_view_btns[cid] = vbtn
            self.statusBar().addPermanentWidget(vbtn)

        self.zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.zoom_slider.setRange(16, 80)
        self.zoom_slider.setValue(self.config.gantt_zoom_px_per_day)
        self.zoom_slider.setFixedWidth(104)
        self.zoom_slider.valueChanged.connect(self._on_zoom_changed)
        self.zoom_label = QLabel(f" {self.config.gantt_zoom_px_per_day}px/d ")
        self.statusBar().addPermanentWidget(self.zoom_slider)
        self.statusBar().addPermanentWidget(self.zoom_label)

    def _sync_table_to_gantt(self, value: int) -> None:
        if self._syncing_scroll:
            return
        self._syncing_scroll = True
        self.gantt_scroll.verticalScrollBar().setValue(value)
        self._syncing_scroll = False

    def _sync_gantt_to_table(self, value: int) -> None:
        if self._syncing_scroll:
            return
        self._syncing_scroll = True
        self.task_table.verticalScrollBar().setValue(value)
        self._syncing_scroll = False

    def _build_inspector(self) -> TaskInspectorPane:
        pane = TaskInspectorPane(self.config.theme)
        pane.field_edited.connect(self._on_inspector_field_edited)
        pane.duration_edited.connect(self._on_inspector_duration_edited)
        pane.add_link_requested.connect(self._on_inspector_add_link)
        pane.update_link_requested.connect(self._on_inspector_update_link)
        pane.remove_link_requested.connect(self._on_inspector_remove_link)
        pane.assign_resource_requested.connect(self._on_inspector_assign_resource)
        pane.update_assignment_requested.connect(self._on_inspector_update_assignment)
        pane.remove_assignment_requested.connect(self._on_inspector_remove_assignment)
        pane.close_requested.connect(lambda: self._set_inspector_open(False))
        return pane

    def _on_inspector_field_edited(self, task_id: int, field_name: str, value: object) -> None:
        task = self.project.get_task(task_id)
        if task is None or getattr(task, field_name, None) == value:
            return
        if field_name == "constraint_type" and isinstance(value, ConstraintType):
            with self.commands.group("Change Task Constraint", self.project):
                self.commands.push(EditTaskFieldCommand(task_id, "constraint_type", value), self.project)
                if not value.requires_date:
                    if task.constraint_date is not None:
                        self.commands.push(EditTaskFieldCommand(task_id, "constraint_date", None), self.project)
                elif task.constraint_date is None:
                    use_finish = value in (ConstraintType.MFO, ConstraintType.FNET, ConstraintType.FNLT)
                    fallback = task.early_finish if use_finish else task.early_start
                    seed_dt = fallback or self.project.start_date
                    self.commands.push(EditTaskFieldCommand(task_id, "constraint_date", seed_dt), self.project)
        elif field_name == "effort_driven":
            is_effort = bool(value)
            target_mode = ScheduleMode.FIXED_WORK if is_effort else ScheduleMode.FIXED_DURATION
            with self.commands.group("Change Scheduling Mode", self.project):
                self.commands.push(EditTaskFieldCommand(task_id, "effort_driven", is_effort), self.project)
                self.commands.push(EditTaskFieldCommand(task_id, "schedule_mode", target_mode), self.project)
            self.project.recalculate_task_effort(task)
        else:
            self.commands.push(EditTaskFieldCommand(task_id, field_name, value), self.project)
        self.refresh_all()

    def _on_inspector_duration_edited(self, task_id: int, mins: int, is_milestone: bool) -> None:
        task = self.project.get_task(task_id)
        if task is None:
            return
        if task.duration_minutes != mins:
            self.commands.push(EditTaskFieldCommand(task_id, "duration_minutes", mins), self.project)
        if task.milestone != is_milestone:
            self.commands.push(EditTaskFieldCommand(task_id, "milestone", is_milestone), self.project)
        self.refresh_all()

    def _on_inspector_add_link(self, succ_id: int, pred_id: int, link_type_val: str, lag_days: float) -> None:
        if succ_id == pred_id:
            return
        succ = self.project.get_task(succ_id)
        if succ is None or any(d.predecessor_id == pred_id for d in succ.dependencies):
            return
        if len(succ.dependencies) >= MAX_TASK_PREDECESSORS:
            self.statusBar().showMessage(
                f"Maximum of {MAX_TASK_PREDECESSORS} predecessors per task reached.", 4000
            )
            return
        try:
            lt = LinkType(link_type_val)
        except ValueError:
            lt = LinkType.FS
        hpd = max(1.0, float(self.config.file_settings.hours_per_day or 8.0))
        lag_mins = int(round(lag_days * hpd * 60.0))
        self.commands.push(
            AddDependencyCommand(succ_id, Dependency(predecessor_id=pred_id, link_type=lt, lag_minutes=lag_mins)),
            self.project,
        )
        self.refresh_all()

    def _on_inspector_update_link(
        self,
        succ_id: int,
        old_pred_id: int,
        new_pred_id: int,
        link_type_val: str,
        lag_days: float,
    ) -> None:
        succ = self.project.get_task(succ_id)
        if succ is None or new_pred_id == succ_id:
            return
        prev = next((d for d in succ.dependencies if d.predecessor_id == old_pred_id), None)
        if prev is None:
            return
        if new_pred_id != old_pred_id and any(d.predecessor_id == new_pred_id for d in succ.dependencies):
            self.statusBar().showMessage(f"Task #{new_pred_id} is already a predecessor.", 3500)
            self.refresh_all()
            return
        try:
            lt = LinkType(link_type_val)
        except ValueError:
            lt = prev.link_type
        hpd = max(1.0, float(self.config.file_settings.hours_per_day or 8.0))
        lag_mins = int(round(lag_days * hpd * 60.0))
        if (
            prev.predecessor_id == new_pred_id
            and prev.link_type == lt
            and prev.lag_minutes == lag_mins
        ):
            return
        self.commands.push(
            EditDependencyCommand(
                successor_id=succ_id,
                old_predecessor_id=old_pred_id,
                new_predecessor_id=new_pred_id,
                new_link_type=lt,
                new_lag_minutes=lag_mins,
            ),
            self.project,
        )
        self.refresh_all()

    def _on_inspector_remove_link(self, succ_id: int, pred_id: int) -> None:
        self.commands.push(RemoveDependencyCommand(succ_id, pred_id), self.project)
        self.refresh_all()

    def _on_inspector_assign_resource(self, task_id: int, resource_id: int, units: float) -> None:
        existing = next(
            (a for a in self.project.assignments if a.task_id == task_id and a.resource_id == resource_id),
            None,
        )
        clamped_units = max(0.05, min(10.0, float(units)))
        if existing is not None:
            self.commands.push(
                EditAssignmentCommand(existing.id, new_units=clamped_units),
                self.project,
            )
            self.refresh_all()
            return
        if len(self.project.task_assignments(task_id)) >= MAX_TASK_RESOURCES:
            self.statusBar().showMessage(
                f"Maximum of {MAX_TASK_RESOURCES} resources per task reached.", 4000
            )
            return
        asn = Assignment(
            id=self.project.allocate_assignment_id(),
            task_id=task_id,
            resource_id=resource_id,
            units=clamped_units,
        )
        self.commands.push(AssignResourceCommand(asn), self.project)
        self.refresh_all()

    def _on_inspector_update_assignment(self, assignment_id: int, resource_id: int, units: float) -> None:
        target = next((a for a in self.project.assignments if a.id == assignment_id), None)
        if target is None:
            return
        if resource_id != target.resource_id and any(
            a.task_id == target.task_id and a.resource_id == resource_id and a.id != assignment_id
            for a in self.project.assignments
        ):
            self.statusBar().showMessage("Resource is already assigned to this task.", 3500)
            self.refresh_all()
            return
        clamped_units = max(0.05, min(10.0, float(units)))
        if target.resource_id == resource_id and abs(target.units - clamped_units) < 0.0001:
            return
        self.commands.push(
            EditAssignmentCommand(assignment_id, new_resource_id=resource_id, new_units=clamped_units),
            self.project,
        )
        self.refresh_all()

    def _on_inspector_remove_assignment(self, assignment_id: int) -> None:
        if not any(a.id == assignment_id for a in self.project.assignments):
            return
        self.commands.push(RemoveAssignmentCommand(assignment_id), self.project)
        self.refresh_all()

    def _set_inspector_open(self, visible: bool) -> None:
        self._inspector_open = visible
        self.inspector.setVisible(visible)
        self.ribbon.set_toggled("toggle_inspector", visible)
        self.ribbon.set_toggled("inspect_task", visible)

    def _bind_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+S"), self, activated=lambda: self.handle_command("save"))
        QShortcut(QKeySequence("Ctrl+O"), self, activated=lambda: self.handle_command("open"))
        QShortcut(QKeySequence("Ctrl+Z"), self, activated=lambda: self.handle_command("undo"))
        QShortcut(QKeySequence("Ctrl+Y"), self, activated=lambda: self.handle_command("redo"))
        QShortcut(QKeySequence("F1"), self, activated=lambda: self.handle_command("open_help"))
        QShortcut(QKeySequence("Alt"), self, activated=self.ribbon.toggle_keytips)

    def _apply_theme(self) -> None:
        self.setStyleSheet(build_qss(self.config.theme))
        pal = get_palette(self.config.theme)
        self.qat.rebuild(self.config.ribbon.qat_commands, pal.tab_strip_fg)
        self.qat.set_title(self.project.title)
        self.ribbon.rebuild(self.config.ribbon, pal.text, pal.accent)
        self.ribbon.set_toggled("toggle_critical", self.gantt_chart.show_critical)
        self.ribbon.set_toggled("toggle_inspector", self._inspector_open)
        self.ribbon.set_toggled("inspect_task", self._inspector_open)
        self.inspector.apply_theme(self.config.theme)
        self._refresh_status_view_icons()
        self.gantt_chart.theme = self.config.theme
        self.network_widget.theme = self.config.theme
        self.resource_usage_widget.apply_theme(self.config.theme)
        self.task_usage_widget.apply_theme(self.config.theme)
        self.gantt_chart.update()
        self.network_widget.update()

    def _refresh_status_view_icons(self) -> None:
        pal = get_palette(self.config.theme)
        for cid, btn in self._status_view_btns.items():
            clr = pal.accent if btn.isChecked() else pal.muted
            btn.setIcon(make_icon(cid, clr, 16))

    def _active_columns(self) -> List[str]:
        cols = normalize_visible_columns(list(self.config.file_settings.visible_columns))
        valid_cf_cols = {cf.column_id for cf in self.project.custom_fields}
        return [c for c in cols if (not is_custom_column_id(c)) or c in valid_cf_cols]

    def _on_task_column_moved(self, logical_idx: int, old_visual_idx: int, new_visual_idx: int) -> None:
        if self._moving_task_cols or old_visual_idx == new_visual_idx:
            return
        hdr = self.task_table.horizontalHeader()
        cols = self._active_columns()
        if not (0 <= logical_idx < len(cols)):
            return
        visual_order = [cols[hdr.logicalIndex(v)] for v in range(hdr.count())]
        normalized = normalize_visible_columns(visual_order)
        self._moving_task_cols = True
        try:
            # Reset header visual order cleanly; refresh_all rebuilds logical indices in normalized order
            for logical in range(hdr.count()):
                cur_v = hdr.visualIndex(logical)
                if cur_v != logical:
                    hdr.moveSection(cur_v, logical)
        finally:
            self._moving_task_cols = False
        if normalized != cols:
            self.config.file_settings.visible_columns = normalized
            save_config(self.config)
            self.refresh_all()

    def _enforce_pinned_header_prefix(self, hdr: QHeaderView, pinned_count: int) -> None:
        if getattr(self, "_pinning_hdr", False):
            return
        self._pinning_hdr = True
        try:
            for logical in range(min(pinned_count, hdr.count())):
                cur_v = hdr.visualIndex(logical)
                if cur_v != logical:
                    hdr.moveSection(cur_v, logical)
        finally:
            self._pinning_hdr = False

    _DEFAULT_TASK_COL_WIDTHS = {
        "id": 44,
        "wbs": 60,
        "name": 220,
        "duration": 72,
        "percent": 56,
        "predecessors": 92,
        "start": 80,
        "finish": 80,
        "slack": 64,
        "priority": 64,
        "resources": 110,
        "constraint": 130,
    }
    _DEFAULT_RES_COL_WIDTHS = {
        "name": 200,
        "type": 95,
        "maxUnits": 90,
        "standardRate": 100,
        "group": 130,
    }

    def _on_gantt_splitter_moved(self, _pos: int, _index: int) -> None:
        sizes = self.gantt_split.sizes()
        if len(sizes) == 2 and sizes[0] > 0 and sizes[1] > 0:
            self.config.gantt_split_sizes = [int(sizes[0]), int(sizes[1])]
            save_config(self.config)

    def _on_usage_splitter_moved(self, _pos: int, _index: int) -> None:
        active = self._active_usage_widget()
        if active is None:
            return
        sizes = active.splitter.sizes()
        if len(sizes) == 2 and sizes[0] > 0 and sizes[1] > 0:
            cleaned = [int(sizes[0]), int(sizes[1])]
            self.config.usage_split_sizes = cleaned
            self.resource_usage_widget.splitter.setSizes(cleaned)
            self.task_usage_widget.splitter.setSizes(cleaned)
            save_config(self.config)

    def _capture_layout_config(self) -> None:
        cols = self._active_columns()
        for ci, cid in enumerate(cols):
            w = self.task_table.columnWidth(ci)
            if w > 0:
                self.config.task_col_widths[cid] = max(36, min(600, int(w)))
        res_cols = self._active_resource_columns()
        for ci, cid in enumerate(res_cols):
            if not self.resource_table.isColumnHidden(ci):
                w = self.resource_table.columnWidth(ci)
                if w > 0:
                    self.config.resource_col_widths[cid] = max(44, min(600, int(w)))
        gs = self.gantt_split.sizes()
        if len(gs) == 2 and gs[0] > 0 and gs[1] > 0:
            self.config.gantt_split_sizes = [int(gs[0]), int(gs[1])]
        active_usage = self._active_usage_widget() or self.resource_usage_widget
        uw = [active_usage.tree.columnWidth(c) for c in range(5)]
        if all(w > 0 for w in uw):
            self.config.usage_left_col_widths_5 = [max(44, min(600, int(w))) for w in uw]
        us = active_usage.splitter.sizes()
        if len(us) == 2 and us[0] > 0 and us[1] > 0:
            self.config.usage_split_sizes = [int(us[0]), int(us[1])]

    def _on_task_column_resized(self, logical_index: int, _old_size: int, new_size: int) -> None:
        if getattr(self, "_resizing_task_cols", False) or getattr(self, "_updating_table", False):
            return
        cols = self._active_columns()
        if 0 <= logical_index < len(cols):
            cid = cols[logical_index]
            if new_size > 0:
                self.config.task_col_widths[cid] = max(36, min(600, int(new_size)))
                save_config(self.config)

    def _active_resource_columns(self) -> List[str]:
        return ["name"] + normalize_resource_col_order(self.config.resource_col_order)

    def _on_resource_column_moved(self, _logical: int, _old_v: int, _new_v: int) -> None:
        if getattr(self, "_moving_res_cols", False):
            return
        hdr = self.resource_table.horizontalHeader()
        cols = self._active_resource_columns()
        new_order: List[str] = []
        for v in range(hdr.count()):
            logical = hdr.logicalIndex(v)
            if 0 <= logical < len(cols) and cols[logical] != "name":
                new_order.append(cols[logical])
        self._moving_res_cols = True
        try:
            for logical in range(hdr.count()):
                cur_v = hdr.visualIndex(logical)
                if cur_v != logical:
                    hdr.moveSection(cur_v, logical)
        finally:
            self._moving_res_cols = False
        cleaned = normalize_resource_col_order(new_order)
        if cleaned != self.config.resource_col_order:
            self.config.resource_col_order = cleaned
            save_config(self.config)
            self.refresh_all()

    def _on_resource_column_resized(self, logical_index: int, _old_size: int, new_size: int) -> None:
        if getattr(self, "_resizing_res_cols", False) or getattr(self, "_updating_table", False):
            return
        cols = self._active_resource_columns()
        if 0 <= logical_index < len(cols):
            cid = cols[logical_index]
            if new_size > 0:
                self.config.resource_col_widths[cid] = max(44, min(600, int(new_size)))
                save_config(self.config)

    def _cell_text_for_column(self, task: Task, col_id: str) -> str:
        fs = self.config.file_settings
        if col_id == "id":
            return str(task.id)
        if col_id == "wbs":
            return task.wbs
        if col_id == "name":
            return ("  " * task.outline_level) + task.name
        if col_id == "duration":
            return format_duration_minutes(
                task.effective_duration_minutes(),
                fs.duration_unit,
                fs.hours_per_day,
                fs.days_per_week,
            )
        if col_id == "percent":
            return str(task.percent_complete)
        if col_id == "predecessors":
            return ",".join(f"{d.predecessor_id}{d.link_type.value}" for d in task.dependencies)
        if col_id == "start":
            return task.early_start.strftime("%b %d") if task.early_start else ""
        if col_id == "finish":
            return task.early_finish.strftime("%b %d") if task.early_finish else ""
        if col_id == "slack":
            return format_duration_minutes(
                task.total_slack_minutes,
                fs.duration_unit,
                fs.hours_per_day,
                fs.days_per_week,
            )
        if col_id == "priority":
            return str(task.priority)
        if col_id == "resources":
            names = []
            for asn in self.project.task_assignments(task.id):
                res = self.project.get_resource(asn.resource_id)
                if res:
                    names.append(res.initials or res.name)
            return ", ".join(names)
        if col_id == "constraint":
            return task.constraint_type.label
        if is_custom_column_id(col_id):
            cf = self.project.get_custom_field(col_id[3:])
            if cf is not None:
                return evaluate_and_format_custom_field(
                    cf,
                    task,
                    self.project,
                    duration_unit=fs.duration_unit,
                    hours_per_day=fs.hours_per_day,
                    days_per_week=fs.days_per_week,
                )
        return ""

    def refresh_all(self) -> None:
        fs = self.config.file_settings
        self.project.hours_per_day = fs.hours_per_day
        self.project.minutes_per_day = max(60, int(round(fs.hours_per_day * 60)))
        result = Scheduler(self.project).schedule()

        cols = self._active_columns()
        cf_map = {cf.column_id: cf for cf in self.project.custom_fields}
        headers = [
            t("col.dur_header", "Dur ({unit})", unit=duration_unit_suffix(fs.duration_unit))
            if c == "duration"
            else (cf_map[c].name if c in cf_map else tr_column(c, COLUMN_LABELS.get(c, c)))
            for c in cols
        ]
        self._updating_table = True
        pal = get_palette(self.config.theme)
        table_font = QFont(fs.table_font_family or self.font().family(), fs.table_font_size)
        self.task_table.setFont(table_font)
        hdr_bg = fs.table_header_bg or pal.surface_alt
        hdr_fg = fs.table_header_text_color or pal.muted
        self.task_table.horizontalHeader().setFixedHeight(GanttChartWidget.HEADER_HEIGHT)
        self.task_table.horizontalHeader().setStyleSheet(
            f"QHeaderView::section {{ background-color: {hdr_bg}; color: {hdr_fg}; border: none; border-right: 1px solid {pal.border}; border-bottom: 1px solid {pal.border}; padding: 0px 8px; font-weight: 600; font-size: 11px; }}"
        )
        self.task_table.setAlternatingRowColors(fs.show_alternating_rows)
        self.task_table.setColumnCount(len(cols))
        self.task_table.setHorizontalHeaderLabels(headers)
        hdr = self.task_table.horizontalHeader()
        hdr.setStretchLastSection(False)
        self._resizing_task_cols = True
        try:
            for ci, cid in enumerate(cols):
                hdr.setSectionResizeMode(ci, QHeaderView.ResizeMode.Interactive)
                w = self.config.task_col_widths.get(cid, self._DEFAULT_TASK_COL_WIDTHS.get(cid, 84))
                self.task_table.setColumnWidth(ci, max(36, min(600, int(w))))
        finally:
            self._resizing_task_cols = False

        show_sum = fs.show_project_summary_task
        sum_offset = 1 if show_sum else 0
        self.task_table.setRowCount(len(self.project.tasks) + sum_offset)

        fg_color = QColor(fs.table_text_color) if fs.table_text_color else None
        primary_bg = QColor(fs.table_row_bg) if fs.table_row_bg else None
        alt_bg = QColor(fs.table_alternate_row_bg) if fs.table_alternate_row_bg else None
        summary_bg = QColor(fs.table_summary_row_bg) if fs.table_summary_row_bg else QColor(pal.surface_alt)

        if show_sum:
            self.task_table.setRowHeight(0, self.gantt_chart.row_height)
            bold_font = QFont(table_font)
            bold_font.setBold(True)
            starts = [t.early_start for t in self.project.tasks if t.early_start]
            finishes = [t.early_finish for t in self.project.tasks if t.early_finish]
            total_span_min = 0
            if starts and finishes:
                cal = self.project.calendars.get(self.project.default_calendar_id)
                if cal is not None:
                    total_span_min = max(0, cal.working_minutes_between(min(starts), max(finishes)))
                else:
                    total_span_min = max(0, int((max(finishes) - min(starts)).total_seconds() // 60))
            leaf = [t for t in self.project.tasks if not t.summary and not t.milestone]
            tot_d = sum(t.effective_duration_minutes() for t in leaf)
            pct_all = int(round(sum(t.percent_complete * t.effective_duration_minutes() for t in leaf) / tot_d)) if tot_d > 0 else 0
            for col_idx, col_id in enumerate(cols):
                if col_id in ("id", "wbs"):
                    txt = "0"
                elif col_id == "name":
                    txt = self.project.title
                elif col_id == "duration":
                    txt = format_duration_minutes(total_span_min, fs.duration_unit, fs.hours_per_day, fs.days_per_week)
                elif col_id == "percent":
                    txt = f"{pct_all}%"
                elif col_id == "start" and starts:
                    txt = min(starts).strftime("%b %d")
                elif col_id == "finish" and finishes:
                    txt = max(finishes).strftime("%b %d")
                elif col_id in cf_map:
                    cf_def = cf_map[col_id]
                    if cf_def.summary_action == SummaryRowAction.NONE:
                        txt = ""
                    elif cf_def.summary_action == SummaryRowAction.FORMULA:
                        txt = ""
                    else:
                        txt = evaluate_summary_rollup(
                            cf_def,
                            [tk for tk in self.project.tasks if not tk.summary],
                            self.project,
                            duration_unit=fs.duration_unit,
                            hours_per_day=fs.hours_per_day,
                            days_per_week=fs.days_per_week,
                        )
                else:
                    txt = "—"
                item = QTableWidgetItem(txt)
                item.setFont(bold_font)
                item.setBackground(summary_bg)
                if fg_color:
                    item.setForeground(fg_color)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.task_table.setItem(0, col_idx, item)

        readonly_cols = {"id", "wbs", "start", "finish", "slack", "resources", "constraint"}
        right_align_cols = {"duration", "percent", "slack", "priority"}
        crit_override = fs.bar_colors.get("critical_bar", "")
        crit_fg = QColor(crit_override) if (crit_override and QColor(crit_override).isValid()) else QColor(pal.critical)
        bold_font = QFont(table_font)
        bold_font.setBold(True)
        for row, task in enumerate(self.project.tasks):
            table_row = row + sum_offset
            self.task_table.setRowHeight(table_row, self.gantt_chart.row_height)
            bg = (
                summary_bg
                if (task.summary and fs.table_summary_row_bg)
                else (alt_bg if (fs.show_alternating_rows and row % 2 == 1 and alt_bg) else primary_bg)
            )
            for col_idx, col_id in enumerate(cols):
                item = QTableWidgetItem(self._cell_text_for_column(task, col_id))
                if task.summary and col_id == "name":
                    item.setFont(bold_font)
                cf_def = cf_map.get(col_id)
                if col_id in right_align_cols or (
                    cf_def is not None and cf_def.field_type in (CustomFieldType.NUMBER, CustomFieldType.DURATION)
                ):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                elif cf_def is not None and cf_def.field_type == CustomFieldType.FLAG:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                else:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                if bg is not None:
                    item.setBackground(bg)
                if col_id == "name" and self.gantt_chart.show_critical and task.critical and not task.summary:
                    item.setForeground(crit_fg)
                elif col_id == "slack" and task.critical:
                    item.setForeground(crit_fg)
                elif fg_color is not None:
                    item.setForeground(fg_color)
                if col_id in readonly_cols or cf_def is not None:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.task_table.setItem(table_row, col_idx, item)
        self._updating_table = False
        self.gantt_chart.set_file_settings(fs)
        self.qat.set_title(self.project.title)

        res_cols = self._active_resource_columns()
        res_labels = {
            "name": t("res.name", "Name"),
            "type": t("res.type", "Type"),
            "maxUnits": t("res.max_units", "Max Units"),
            "standardRate": t("res.std_rate", "Std Rate"),
            "group": t("res.group", "Group"),
        }
        self._resizing_res_cols = True
        try:
            self.resource_table.setColumnCount(len(res_cols))
            self.resource_table.setHorizontalHeaderLabels([res_labels[c] for c in res_cols])
            rhdr = self.resource_table.horizontalHeader()
            rhdr.setStretchLastSection(False)
            for ci, cid in enumerate(res_cols):
                rhdr.setSectionResizeMode(ci, QHeaderView.ResizeMode.Interactive)
                w = self.config.resource_col_widths.get(cid, self._DEFAULT_RES_COL_WIDTHS.get(cid, 100))
                self.resource_table.setColumnWidth(ci, max(44, min(600, int(w))))
            self.resource_table.setRowCount(len(self.project.resources))
            for row, res in enumerate(self.project.resources):
                res_vals = {
                    "name": res.name,
                    "type": res.resource_type.value.title(),
                    "maxUnits": f"{res.max_units * 100:.0f}%",
                    "standardRate": f"${res.standard_rate:.2f}/h",
                    "group": res.group,
                }
                for ci, cid in enumerate(res_cols):
                    self.resource_table.setItem(row, ci, QTableWidgetItem(res_vals[cid]))
            res_hidden = set(self.config.table_hidden_columns.get("resources", []))
            for ci, cid in enumerate(res_cols):
                self.resource_table.setColumnHidden(ci, cid != "name" and cid in res_hidden)
        finally:
            self._resizing_res_cols = False

        self.wbs_tree.clear()
        for task in self.project.tasks:
            QTreeWidgetItem(
                self.wbs_tree,
                [
                    task.wbs,
                    task.name,
                    f"{task.effective_duration_minutes() / self.project.minutes_per_day:.1f}",
                    f"{task.work_minutes / 60:.1f}",
                    "Yes" if task.critical else "No",
                ],
            )

        self.gantt_chart.set_project(self.project)
        self.network_widget.set_project(self.project)
        self.resource_usage_widget.set_project(self.project)
        self.task_usage_widget.set_project(self.project)

        self.report_label.setText(
            f"Project: {self.project.title}\n"
            f"Tasks: {len(self.project.tasks)} ({len(result.critical_task_ids)} critical)\n"
            f"Finish Date: {result.project_finish.strftime('%Y-%m-%d')}\n"
            f"Overallocations: {len(result.overallocations)}"
        )
        if self.project.tasks:
            self.status_selection.setText(
                f"{len(self.project.tasks)} tasks · {len(result.critical_task_ids)} critical · "
                f"Finish {result.project_finish.strftime('%b %d, %Y')}"
            )
        else:
            self.status_selection.setText("0 tasks · Blank project — add a task or open a schedule file")
        sel_task = self.project.get_task(self.selected_task_id) if self.selected_task_id is not None else None
        if sel_task is None and self.project.tasks:
            sel_task = self.project.tasks[0]
        self.selected_task_id = sel_task.id if sel_task else None
        self.gantt_chart.selected_task_id = self.selected_task_id
        self.inspector.set_task(sel_task, self.project, fs)
        if self._usage_task_dialog is not None and self._usage_task_dialog.isVisible():
            dlg_task = self.project.get_task(self._usage_task_dialog.task_id)
            if dlg_task is not None:
                self._usage_task_dialog.refresh_task(dlg_task, self.project, fs)
        if hasattr(self, "_autosave_timer"):
            self._update_dirty_from_history()

    def _on_task_row_changed(self, row: int) -> None:
        offset = 1 if self.config.file_settings.show_project_summary_task else 0
        task_idx = row - offset
        if 0 <= task_idx < len(self.project.tasks):
            task = self.project.tasks[task_idx]
            self.selected_task_id = task.id
            self.gantt_chart.selected_task_id = task.id
            self.gantt_chart.update()
            self.inspector.set_task(task, self.project, self.config.file_settings)

    def _select_task_by_id(self, tid: int) -> None:
        offset = 1 if self.config.file_settings.show_project_summary_task else 0
        for row, task in enumerate(self.project.tasks):
            if task.id == tid:
                self.task_table.setCurrentCell(row + offset, 1)
                break

    def _on_task_cell_edited(self, item: QTableWidgetItem) -> None:
        if self._updating_table:
            return
        offset = 1 if self.config.file_settings.show_project_summary_task else 0
        row, col = item.row() - offset, item.column()
        cols = self._active_columns()
        if not (0 <= row < len(self.project.tasks)) or not (0 <= col < len(cols)):
            return
        task = self.project.tasks[row]
        col_id = cols[col]
        fs = self.config.file_settings
        if col_id == "name":
            self.commands.push(EditTaskFieldCommand(task.id, "name", item.text().strip()), self.project)
        elif col_id == "duration":
            raw = item.text().strip().lower().rstrip("mhdw")
            try:
                val = max(0.0, float(raw))
                mins = unit_to_minutes(val, fs.duration_unit, fs.hours_per_day, fs.days_per_week)
                self.commands.push(EditTaskFieldCommand(task.id, "duration_minutes", mins), self.project)
            except ValueError:
                pass
        elif col_id == "percent":
            try:
                pct = max(0, min(100, int(item.text().strip().rstrip("%"))))
                self.commands.push(EditTaskFieldCommand(task.id, "percent_complete", pct), self.project)
            except ValueError:
                pass
        elif col_id == "priority":
            try:
                prio = max(0, min(1000, int(item.text().strip())))
                self.commands.push(EditTaskFieldCommand(task.id, "priority", prio), self.project)
            except ValueError:
                pass
        self.refresh_all()

    def _on_drag_link(self, pred_id: int, succ_id: int, link_type: str) -> None:
        self.commands.push(AddDependencyCommand(succ_id, Dependency(pred_id, LinkType(link_type))), self.project)
        self.refresh_all()

    def _on_bar_duration_resized(self, task_id: int, new_duration_minutes: int) -> None:
        task = self.project.get_task(task_id)
        if task is None or task.summary or task.milestone:
            return
        mins = max(1, int(new_duration_minutes))
        self.commands.push(EditTaskFieldCommand(task_id, "duration_minutes", mins), self.project)
        self.project.recalculate_task_effort(task)
        self.refresh_all()

    def _on_bar_moved(self, task_id: int, constraint_type_val: str, constraint_dt: object, new_duration_minutes: int) -> None:
        task = self.project.get_task(task_id)
        if task is None or task.summary:
            return
        try:
            ctype = ConstraintType(constraint_type_val)
        except ValueError:
            ctype = ConstraintType.SNET
        label = "Resize bar start" if new_duration_minutes >= 0 else "Move task bar"
        with self.commands.group(label, self.project):
            self.commands.push(EditTaskFieldCommand(task_id, "constraint_type", ctype), self.project)
            self.commands.push(EditTaskFieldCommand(task_id, "constraint_date", constraint_dt), self.project)
            if new_duration_minutes >= 0 and not task.milestone:
                self.commands.push(EditTaskFieldCommand(task_id, "duration_minutes", max(1, int(new_duration_minutes))), self.project)
        self.project.recalculate_task_effort(task)
        self.refresh_all()

    def _on_bar_progress_dragged(self, task_id: int, new_percent: int) -> None:
        task = self.project.get_task(task_id)
        if task is None or task.summary or task.milestone:
            return
        pct = max(0, min(100, int(new_percent)))
        self.commands.push(EditTaskFieldCommand(task_id, "percent_complete", pct), self.project)
        self.refresh_all()

    def _on_zoom_changed(self, value: int) -> None:
        self.config.gantt_zoom_px_per_day = value
        self.gantt_chart.set_zoom(value)
        if hasattr(self, "zoom_label"):
            self.zoom_label.setText(f" {value}px/d ")

    def _set_active_status_view(self, cmd: str) -> None:
        for cid, btn in self._status_view_btns.items():
            btn.setChecked(cid == cmd)
        self._refresh_status_view_icons()

    def _sync_ribbon_usage_zoom(self) -> None:
        idx = self.views_stack.currentIndex()
        self.ribbon.set_table_columns_enabled(idx in (0, 2, 3, 5, 6))
        active = self._active_usage_widget()
        if active is not None:
            self.ribbon.set_usage_zoom_state(
                True,
                active.timescale.value,
                active.get_date_format(),
            )
        else:
            self.ribbon.set_usage_zoom_state(
                False,
                self.config.usage_timescale,
                self.config.usage_date_formats.get(self.config.usage_timescale, "day_short"),
            )

    def _apply_table_hidden_columns(self) -> None:
        hidden_map = self.config.table_hidden_columns
        res_hidden = set(hidden_map.get("resources", []))
        res_cols = self._active_resource_columns()
        for col_idx, cid in enumerate(res_cols):
            self.resource_table.setColumnHidden(col_idx, cid != "name" and cid in res_hidden)
        wbs_hidden = set(hidden_map.get("wbs", []))
        for col_idx, cid in ((0, "wbs"), (2, "duration"), (3, "work"), (4, "critical")):
            self.wbs_tree.setColumnHidden(col_idx, cid in wbs_hidden)
        self.resource_usage_widget.set_hidden_left_columns(hidden_map.get("resource_usage", []))
        self.task_usage_widget.set_hidden_left_columns(hidden_map.get("task_usage", []))

    def open_table_columns(self) -> None:
        idx = self.views_stack.currentIndex()
        if idx == 0:
            self.open_file_settings(initial_tab=2)
            return
        meta = {
            2: (
                "resources",
                "Resource Sheet Columns",
                "Choose which columns appear in the Resource Sheet table.",
                [
                    ("name", "Name", True),
                    ("type", "Type", False),
                    ("maxUnits", "Max Units", False),
                    ("standardRate", "Std Rate", False),
                    ("group", "Group", False),
                ],
            ),
            3: (
                "wbs",
                "WBS View Columns",
                "Choose which columns appear in the Work Breakdown Structure table.",
                [
                    ("wbs", "WBS", False),
                    ("task", "Task", True),
                    ("duration", "Duration (d)", False),
                    ("work", "Work (h)", False),
                    ("critical", "Critical", False),
                ],
            ),
            5: (
                "resource_usage",
                "Resource Usage Columns",
                "Choose which columns appear on the left Table Area.",
                [
                    ("id", "ID", True),
                    ("name", "Resource / Task", True),
                    ("details", "Details", False),
                    ("work", "Total", False),
                    ("info", "Info", False),
                ],
            ),
            6: (
                "task_usage",
                "Task Usage Columns",
                "Choose which columns appear on the left Table Area.",
                [
                    ("id", "ID", True),
                    ("name", "Task / Resource", True),
                    ("details", "Details", False),
                    ("work", "Total", False),
                    ("info", "Info", False),
                ],
            ),
        }.get(idx)
        if meta is None:
            return
        key, title, subtitle, cols = meta
        dlg = TableColumnsDialog(
            title=title,
            subtitle=subtitle,
            columns=cols,
            hidden_ids=list(self.config.table_hidden_columns.get(key, [])),
            parent=self,
        )
        if dlg.exec():
            if dlg.reset_requested:
                self.config.table_hidden_columns[key] = []
                if key == "resources":
                    self.config.resource_col_order = list(DEFAULT_RESOURCE_COL_ORDER)
                    self.config.resource_col_widths = {}
                    self.refresh_all()
                elif key in ("resource_usage", "task_usage"):
                    self.config.usage_left_col_order = list(DEFAULT_USAGE_LEFT_COL_ORDER)
                    self.config.usage_left_col_widths_5 = list(TimePhasedUsageWidget.DEFAULT_LEFT_WIDTHS)
                    self.resource_usage_widget.set_left_col_order(self.config.usage_left_col_order)
                    self.task_usage_widget.set_left_col_order(self.config.usage_left_col_order)
                    self.resource_usage_widget.set_left_col_widths(self.config.usage_left_col_widths_5)
                    self.task_usage_widget.set_left_col_widths(self.config.usage_left_col_widths_5)
                elif key == "wbs":
                    whdr = self.wbs_tree.header()
                    for logical in range(whdr.count()):
                        cur_v = whdr.visualIndex(logical)
                        if cur_v != logical:
                            whdr.moveSection(cur_v, logical)
            else:
                hidden = dlg.hidden_column_ids()
                if key in ("resource_usage", "task_usage"):
                    hidden = [c for c in hidden if c not in ("id", "name")]
                self.config.table_hidden_columns[key] = hidden
            self._apply_table_hidden_columns()
            save_config(self.config)

    def _on_usage_timescale_changed(self, scale_val: str) -> None:
        if scale_val not in ("day", "week", "month"):
            return
        ts = TimeScale(scale_val)
        self.config.usage_timescale = scale_val
        self.resource_usage_widget.set_timescale(ts)
        self.task_usage_widget.set_timescale(ts)
        self._sync_ribbon_usage_zoom()
        save_config(self.config)

    def _on_usage_date_format_changed(self, fmt_key: str) -> None:
        ts_key = self.config.usage_timescale
        self.config.usage_date_formats[ts_key] = fmt_key
        self.resource_usage_widget.set_date_format(fmt_key)
        self.task_usage_widget.set_date_format(fmt_key)
        self._sync_ribbon_usage_zoom()
        save_config(self.config)

    def _on_usage_left_widths_changed(self, widths: List[int]) -> None:
        if len(widths) != 5:
            return
        cleaned = [max(44, min(600, int(w))) for w in widths]
        if cleaned == self.config.usage_left_col_widths_5:
            return
        self.config.usage_left_col_widths_5 = cleaned
        self.resource_usage_widget.set_left_col_widths(cleaned)
        self.task_usage_widget.set_left_col_widths(cleaned)
        save_config(self.config)

    def _on_usage_left_order_changed(self, order: List[str]) -> None:
        cleaned = normalize_usage_left_col_order(order)
        if cleaned == self.config.usage_left_col_order:
            return
        self.config.usage_left_col_order = cleaned
        self.resource_usage_widget.set_left_col_order(cleaned)
        self.task_usage_widget.set_left_col_order(cleaned)
        save_config(self.config)

    def _on_usage_detail_rows_changed(self, detail_rows: List[str]) -> None:
        cleaned = [f for f in DEFAULT_USAGE_DETAIL_ROWS if f in detail_rows]
        if not cleaned:
            cleaned = list(DEFAULT_USAGE_DETAIL_ROWS)
        self.config.usage_detail_rows = cleaned
        self.resource_usage_widget.set_detail_rows(cleaned)
        self.task_usage_widget.set_detail_rows(cleaned)
        save_config(self.config)

    def _on_usage_bucket_work_edited(
        self,
        assignment_id: int,
        iso_dates: List[str],
        field_name: str,
        new_hours: float,
    ) -> None:
        res = apply_assignment_bucket_work_edit(
            self.project, assignment_id, iso_dates, field_name, new_hours
        )
        if res is None:
            self.resource_usage_widget.rebuild()
            self.task_usage_widget.rebuild()
            return
        task_id, next_rem_by_day, new_pct = res
        task = self.project.get_task(task_id)
        label = (
            f"Edit {'Work' if field_name == 'work' else 'Remaining Work'}"
            f"{f' on {task.name}' if task else ''}"
        )
        self.commands.push(
            EditAssignmentWorkCommand(
                assignment_id=assignment_id,
                task_id=task_id,
                new_remaining_by_day=next_rem_by_day,
                new_percent_complete=new_pct,
                label=label,
            ),
            self.project,
        )
        self.refresh_all()
        self.status_selection.setText(f"Updated {'Work' if field_name == 'work' else 'Remaining Work'} to {new_hours:g}h")

    def handle_command(self, cmd: str) -> None:
        if cmd == "view_gantt":
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(0)
            self._set_active_status_view("view_gantt")
            self._sync_ribbon_usage_zoom()
        elif cmd == "view_network":
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(1)
            self._set_active_status_view("view_network")
            self._sync_ribbon_usage_zoom()
        elif cmd == "view_resources":
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(2)
            self._set_active_status_view("view_resources")
            self._sync_ribbon_usage_zoom()
        elif cmd == "view_resource_usage":
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(5)
            self._set_active_status_view("view_resource_usage")
            self._sync_ribbon_usage_zoom()
        elif cmd == "view_wbs":
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(3)
            self._set_active_status_view("view_wbs")
            self._sync_ribbon_usage_zoom()
        elif cmd == "view_task_usage":
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(6)
            self._set_active_status_view("view_task_usage")
            self._sync_ribbon_usage_zoom()
        elif cmd == "expand_all":
            active = self._active_usage_widget()
            if active is not None:
                active.expand_all()
            else:
                self.wbs_tree.expandAll()
        elif cmd == "collapse_all":
            active = self._active_usage_widget()
            if active is not None:
                active.collapse_all()
            else:
                self.wbs_tree.collapseAll()
        elif cmd == "view_report":
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(4)
            self._sync_ribbon_usage_zoom()
        elif cmd in ("toggle_inspector", "inspect_task"):
            self._set_inspector_open(not self._inspector_open)
        elif cmd == "toggle_critical":
            self.gantt_chart.show_critical = not self.gantt_chart.show_critical
            self.ribbon.set_toggled("toggle_critical", self.gantt_chart.show_critical)
            self.gantt_chart.update()
            self.refresh_all()
        elif cmd == "insert_task":
            t = Task(id=self.project.allocate_task_id(), name="New Task", duration_minutes=self.project.minutes_per_day)
            self.commands.push(AddTaskCommand(t), self.project)
            self.refresh_all()
        elif cmd == "insert_milestone":
            t = Task(id=self.project.allocate_task_id(), name="Milestone", duration_minutes=0, milestone=True)
            self.commands.push(AddTaskCommand(t), self.project)
            self.refresh_all()
        elif cmd == "delete_task" and self.selected_task_id is not None:
            self.commands.push(DeleteTaskCommand(self.selected_task_id), self.project)
            self.refresh_all()
        elif cmd == "indent" and self.selected_task_id is not None:
            t = self.project.get_task(self.selected_task_id)
            if t:
                self.commands.push(EditTaskFieldCommand(t.id, "outline_level", t.outline_level + 1), self.project)
                self.refresh_all()
        elif cmd == "outdent" and self.selected_task_id is not None:
            t = self.project.get_task(self.selected_task_id)
            if t and t.outline_level > 0:
                self.commands.push(EditTaskFieldCommand(t.id, "outline_level", t.outline_level - 1), self.project)
                self.refresh_all()
        elif cmd == "unlink_tasks" and self.selected_task_id is not None:
            t = self.project.get_task(self.selected_task_id)
            if t and t.dependencies:
                self.commands.push(RemoveDependencyCommand(t.id, t.dependencies[-1].predecessor_id), self.project)
                self.refresh_all()
        elif cmd == "undo":
            undone = self.commands.undo(self.project)
            self.refresh_all()
            if undone:
                self.status_selection.setText(f"Undid: {undone.description}")
        elif cmd == "redo":
            redone = self.commands.redo(self.project)
            self.refresh_all()
            if redone:
                self.status_selection.setText(f"Redid: {redone.description}")
        elif cmd == "level_all":
            moved = level_resources(self.project, command_stack=self.commands)
            self.refresh_all()
            if moved > 0:
                self.status_selection.setText(
                    f"Resource leveling applied ({moved} shifts — Ctrl+Z undoes entire run)"
                )
            else:
                self.status_selection.setText("No resource overallocations needed leveling")
        elif cmd == "clear_leveling":
            cleared = clear_leveling_delays(self.project, command_stack=self.commands)
            self.refresh_all()
            self.status_selection.setText(
                f"Cleared leveling delays ({cleared} task{'s' if cleared != 1 else ''})"
                if cleared
                else "No leveling delays to clear"
            )
        elif cmd == "add_resource":
            r = Resource(id=self.project.allocate_resource_id(), name="New Resource", resource_type=ResourceType.WORK)
            self.project.resources.append(r)
            self._mark_dirty()
            self.refresh_all()
        elif cmd == "zoom_in":
            active = self._active_usage_widget()
            if active is not None:
                active.cycle_timescale(1)
            else:
                self.zoom_slider.setValue(self.zoom_slider.value() + 8)
        elif cmd == "zoom_out":
            active = self._active_usage_widget()
            if active is not None:
                active.cycle_timescale(-1)
            else:
                self.zoom_slider.setValue(self.zoom_slider.value() - 8)
        elif cmd == "new":
            self._new_project()
        elif cmd == "open":
            self._open_file()
        elif cmd in ("save", "save_as", "export_xml"):
            self._save_xml(force_dialog=(cmd == "save_as"))
        elif cmd == "export_csv":
            self._export_csv()
        elif cmd == "export_pdf":
            self._export_pdf()
        elif cmd in ("options", "open_options"):
            self.open_options()
        elif cmd in ("file_settings", "file_settings_bars"):
            self.open_file_settings(initial_tab=0)
        elif cmd == "file_settings_task_table":
            self.open_file_settings(initial_tab=1)
        elif cmd == "file_settings_columns":
            self.open_file_settings(initial_tab=2)
        elif cmd == "table_columns":
            self.open_table_columns()
        elif cmd == "custom_fields":
            self.open_custom_fields()
        elif cmd == "edit_calendars":
            self.open_file_settings(initial_tab=3)
        elif cmd == "file_settings_gantt":
            self.open_file_settings(initial_tab=4)
        elif cmd == "set_baseline":
            self.open_save_baseline()
        elif cmd == "open_help":
            self.open_help(initial_page=0)
        elif cmd == "open_customizations_help":
            self.open_help(initial_page=1)
        elif cmd == "open_shortcuts":
            self.open_help(initial_page=2)
        elif cmd == "open_history":
            self.open_help(initial_page=5)
        elif cmd == "open_about":
            self.open_help(initial_page=6)
        elif cmd == "recalculate":
            self.refresh_all()

    def open_help(self, initial_page: int = 0) -> None:
        dialog = HelpDialog(
            self,
            on_command=self.handle_command,
            undo_history=self.commands.undo_history,
            redo_history=self.commands.redo_history,
            on_undo_steps=self._undo_steps,
            initial_page=initial_page,
        )
        dialog.exec()

    def _undo_steps(self, count: int) -> None:
        undone = self.commands.undo_steps(self.project, count)
        self.refresh_all()
        if undone:
            self.status_selection.setText(
                f"Undid: {undone[0].description}" if len(undone) == 1 else f"Undid {len(undone)} history steps"
            )

    def open_save_baseline(self) -> None:
        dialog = SaveBaselineDialog(self.project, self.selected_task_id, self)
        dialog.exec()
        self.refresh_all()
        rec = self.project.baselines.get(self.project.active_baseline_slot)
        if rec:
            self.status_selection.setText(
                f"Active: {get_baseline_label(rec.slot)} · saved {rec.saved_at.strftime('%b %d, %Y %I:%M %p')}"
            )

    def open_custom_fields(self) -> None:
        preview_task = (
            self.project.get_task(self.selected_task_id)
            if self.selected_task_id is not None
            else (self.project.tasks[0] if self.project.tasks else None)
        )
        fs = self.config.file_settings
        dialog = CustomFieldsDialog(
            self.project,
            preview_task=preview_task,
            duration_unit=fs.duration_unit,
            hours_per_day=fs.hours_per_day,
            days_per_week=fs.days_per_week,
            parent=self,
        )
        if dialog.exec():
            self.project.custom_fields = list(dialog.fields)
            cols = list(self.config.file_settings.visible_columns)
            removed = {f"cf:{fid}" for fid in dialog.removed_field_ids}
            cols = [c for c in cols if c not in removed]
            for fid in dialog.added_field_ids:
                cid = f"cf:{fid}"
                if cid not in cols:
                    cols.append(cid)
            self.config.file_settings.visible_columns = normalize_visible_columns(cols)
            self._dirty = True
            save_config(self.config)
            self.refresh_all()
            self.status_selection.setText(f"Custom Fields saved ({len(self.project.custom_fields)} / 30)")

    def open_file_settings(self, initial_tab: int = 0) -> None:
        dialog = FileSettingsDialog(self.config, self.project, self, initial_tab=initial_tab)
        if dialog.exec():
            self.config.file_settings = dialog.settings
            self.config.gantt_zoom_px_per_day = dialog.zoom_px_per_day
            self.zoom_slider.setValue(dialog.zoom_px_per_day)
            self.project.start_date = datetime(
                dialog.project_start.year,
                dialog.project_start.month,
                dialog.project_start.day,
                self.project.start_date.hour,
                self.project.start_date.minute,
            )
            self.project.status_date = datetime(
                dialog.project_status.year,
                dialog.project_status.month,
                dialog.project_status.day,
                9,
                0,
            )
            self.project.custom_holidays = list(dialog.holidays)
            save_config(self.config)
            self._mark_dirty()
            self.refresh_all()

    def open_options(self) -> None:
        dialog = OptionsDialog(self.config, self, on_open_recovery=self._open_recovery_browser)
        if dialog.exec():
            prev_lang = self.config.language
            self.config = dialog.config
            save_config(self.config)
            if self.config.language != prev_lang:
                set_language(self.config.language)
            self._configure_autosave_timer()
            self._sync_autosave_status_label()
            self._apply_theme()
            if self.config.language != prev_lang:
                self.refresh_all()

    def _rename_project(self, new_title: str) -> None:
        self.project.title = new_title
        self.setWindowTitle(f"{APP_NAME} — {self.project.title}")
        self.qat.set_title(self.project.title)
        self._mark_dirty()

    def _record_recent(self, path: Path) -> None:
        sp = str(path)
        rec = [sp] + [p for p in self.config.recent_files if p != sp]
        self.config.recent_files = rec[:10]
        save_config(self.config)

    def _new_project(self) -> None:
        self.project = create_blank_project()
        self.current_file = None
        self.last_saved_at = None
        self.selected_task_id = None
        self.commands.clear()
        self._mark_clean()
        self.root_stack.setCurrentIndex(0)
        self.views_stack.setCurrentIndex(0)
        self._set_active_status_view("view_gantt")
        self.setWindowTitle(f"{APP_NAME} — {self.project.title}")
        self.qat.set_title(self.project.title)
        self.backstage.update_save_info(
            self.project.title, self.current_file, self.last_saved_at, self.config.recent_files
        )
        self.refresh_all()

    def _open_recent_file(self, path_str: str) -> None:
        target = Path(path_str)
        if not target.exists():
            self.status_selection.setText(f"File not found: {path_str}")
            return
        self._load_project_path(target)

    def _load_project_path(self, target: Path) -> None:
        suffix = target.suffix.lower()
        try:
            if suffix == ".mpp":
                self.project = import_mpp_file(target)
            elif suffix == ".mpx":
                self.project = import_mpx_text(target.read_text(encoding="utf-8", errors="replace"))
            else:
                self.project = import_msp_xml(target.read_text(encoding="utf-8", errors="replace"))
        except MppImportError as exc:
            QMessageBox.warning(self, "MPP Import", str(exc))
            self.status_selection.setText(f"Could not import {target.name}")
            return
        self.current_file = target
        self._record_recent(target)
        self.commands.clear()
        self._mark_clean()
        self.root_stack.setCurrentIndex(0)
        self.setWindowTitle(f"{APP_NAME} — {self.project.title}")
        self.qat.set_title(self.project.title)
        self.backstage.update_save_info(
            self.project.title, self.current_file, self.last_saved_at, self.config.recent_files
        )
        self.refresh_all()

    def _open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Project File",
            "",
            "Project Files (*.xml *.mpp *.mpx);;MS Project MPP (*.mpp);;MS Project XML (*.xml);;Legacy MPX (*.mpx)",
        )
        if not path:
            return
        self._load_project_path(Path(path))

    def _save_xml(self, force_dialog: bool = False) -> None:
        target = self.current_file
        if target is None or force_dialog:
            chosen, _ = QFileDialog.getSaveFileName(self, "Save MS Project XML", f"{self.project.title}.xml", "XML (*.xml)")
            if not chosen:
                return
            target = Path(chosen)
        target.write_text(
            export_msp_xml(self.project, duration_unit=self.config.file_settings.duration_unit),
            encoding="utf-8",
        )
        self.current_file = target
        self.last_saved_at = datetime.now()
        self._mark_clean()
        self._capture_layout_config()
        save_config(self.config)
        self._record_recent(target)
        self.backstage.update_save_info(
            self.project.title, self.current_file, self.last_saved_at, self.config.recent_files
        )
        self.status_selection.setText(f"Saved {target.name}")

    def _active_usage_widget(self) -> Optional[TimePhasedUsageWidget]:
        idx = self.views_stack.currentIndex()
        if idx == 5:
            return self.resource_usage_widget
        if idx == 6:
            return self.task_usage_widget
        return None

    def _on_usage_task_selected(self, tid: int) -> None:
        task = self.project.get_task(tid)
        if task is None:
            return
        self.selected_task_id = tid
        self.gantt_chart.selected_task_id = tid
        self.inspector.set_task(task, self.project, self.config.file_settings)

        if self._usage_task_dialog is None:
            dlg = TaskDetailsDialog(
                task=task,
                project=self.project,
                file_settings=self.config.file_settings,
                theme=self.config.theme,
                parent=self,
            )
            dlg.field_edited.connect(self._on_inspector_field_edited)
            dlg.duration_edited.connect(self._on_inspector_duration_edited)
            dlg.add_link_requested.connect(self._on_inspector_add_link)
            dlg.update_link_requested.connect(self._on_inspector_update_link)
            dlg.remove_link_requested.connect(self._on_inspector_remove_link)
            dlg.assign_resource_requested.connect(self._on_inspector_assign_resource)
            dlg.update_assignment_requested.connect(self._on_inspector_update_assignment)
            dlg.remove_assignment_requested.connect(self._on_inspector_remove_assignment)
            # Position to the right edge so the Usage table stays readable immediately
            geom = self.frameGeometry()
            dlg.move(
                max(geom.left() + 40, geom.right() - dlg.width() - 28),
                max(geom.top() + 80, geom.top() + 140),
            )
            self._usage_task_dialog = dlg
        else:
            self._usage_task_dialog.apply_theme(self.config.theme)
            self._usage_task_dialog.refresh_task(task, self.project, self.config.file_settings)

        self._usage_task_dialog.show()
        self._usage_task_dialog.raise_()
        self._usage_task_dialog.activateWindow()

    def _export_usage_csv(self, suggested_name: str, csv_text: str) -> None:
        chosen, _ = QFileDialog.getSaveFileName(self, "Export Usage Grid CSV", suggested_name, "CSV (*.csv)")
        if chosen:
            Path(chosen).write_text(csv_text, encoding="utf-8")
            self.status_selection.setText(f"Exported {Path(chosen).name}")

    def _export_csv(self) -> None:
        chosen, _ = QFileDialog.getSaveFileName(self, "Export Tasks CSV", f"{self.project.title}.csv", "CSV (*.csv)")
        if chosen:
            Path(chosen).write_text(
                export_tasks_csv(self.project, file_settings=self.config.file_settings),
                encoding="utf-8",
            )
            self.status_selection.setText(f"Exported {Path(chosen).name}")

    def _export_pdf(self) -> None:
        chosen, _ = QFileDialog.getSaveFileName(self, "Export Report PDF", f"{self.project.title}.pdf", "PDF (*.pdf)")
        if not chosen:
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(chosen)
        self.report_label.render(printer)
        self.status_selection.setText(f"Exported {Path(chosen).name}")

    def _current_cmd_sig(self) -> tuple[int, tuple[str, ...]]:
        hist = self.commands.undo_history
        return (len(hist), tuple(hist[-4:]))

    def _configure_autosave_timer(self) -> None:
        interval_ms = max(1, int(self.config.autosave_interval_minutes)) * 60 * 1000
        if self.config.autosave_enabled:
            self._autosave_timer.start(interval_ms)
        else:
            self._autosave_timer.stop()

    def _update_dirty_from_history(self) -> None:
        has_unsaved_cmds = self._current_cmd_sig() != self._saved_cmd_sig
        self._dirty = self._extra_dirty or has_unsaved_cmds
        self._sync_autosave_status_label()

    def _mark_dirty(self) -> None:
        self._extra_dirty = True
        self._dirty = True
        self._sync_autosave_status_label()

    def _mark_clean(self) -> None:
        self._extra_dirty = False
        self._dirty = False
        self._saved_cmd_sig = self._current_cmd_sig()
        self.recovery.clear_session(remove_latest=False)
        self._sync_autosave_status_label()

    def _sync_autosave_status_label(self) -> None:
        if not hasattr(self, "status_autosave"):
            return
        if not self.config.autosave_enabled:
            self.status_autosave.setText("Unsaved changes" if self._dirty else "Auto-Save off")
            return
        if self._dirty:
            if self._last_autosaved_at is not None:
                self.status_autosave.setText(
                    f"Auto-saved {self._last_autosaved_at.strftime('%I:%M %p').lstrip('0')} (unsaved)"
                )
            else:
                self.status_autosave.setText("Unsaved changes")
        elif self.last_saved_at is not None:
            self.status_autosave.setText(f"Saved {self.last_saved_at.strftime('%I:%M %p').lstrip('0')}")
        elif self._last_autosaved_at is not None:
            self.status_autosave.setText(
                f"Auto-saved {self._last_autosaved_at.strftime('%I:%M %p').lstrip('0')}"
            )
        else:
            self.status_autosave.setText(f"Auto-Save on ({self.config.autosave_interval_minutes}m)")

    def _on_autosave_tick(self) -> None:
        if not self.config.autosave_enabled or not self._dirty:
            return
        try:
            self.recovery.save_snapshot(
                self.project,
                duration_unit=self.config.file_settings.duration_unit,
                source_file=self.current_file,
                keep_backups=self.config.autosave_keep_backups,
                reason="autosave",
                dirty=True,
            )
            self._last_autosaved_at = datetime.now()
            self._sync_autosave_status_label()
        except OSError:
            pass

    def _restore_snapshot(self, snap: RecoverySnapshot) -> None:
        try:
            recovered = self.recovery.load_snapshot_project(snap)
        except Exception as exc:
            QMessageBox.warning(self, "Recovery Failed", f"Could not load recovery snapshot:\n{exc}")
            return
        self.project = recovered
        self.current_file = Path(snap.source_file) if snap.source_file else None
        self.last_saved_at = None
        self.selected_task_id = self.project.tasks[0].id if self.project.tasks else None
        self.commands.clear()
        self._extra_dirty = True
        self._dirty = True
        self._saved_cmd_sig = self._current_cmd_sig()
        self.root_stack.setCurrentIndex(0)
        self.setWindowTitle(f"{APP_NAME} — {self.project.title}")
        self.qat.set_title(self.project.title)
        self.backstage.update_save_info(
            self.project.title, self.current_file, self.last_saved_at, self.config.recent_files
        )
        self.refresh_all()
        self.status_selection.setText(f"Recovered '{self.project.title}' from {snap.formatted_time()}")

    def _open_recovery_browser(self) -> None:
        snaps = self.recovery.list_snapshots()
        dlg = RecoverySnapshotsDialog(snaps, self)
        accepted = dlg.exec()
        for sid in dlg.deleted_ids:
            self.recovery.delete_snapshot(sid)
        if accepted and dlg.selected_snapshot is not None:
            self._restore_snapshot(dlg.selected_snapshot)

    def _check_crash_recovery_on_startup(self) -> None:
        snap = self.recovery.detect_unrecovered_session(ignore_current_pid=True)
        if snap is None:
            return
        all_snaps = self.recovery.list_snapshots()
        dlg = CrashRecoveryDialog(snap, all_snaps, self)
        accepted = dlg.exec()
        if accepted and dlg.action == CrashRecoveryDialog.ACTION_RECOVER:
            self._restore_snapshot(dlg.selected_snapshot)
        elif accepted and dlg.action == CrashRecoveryDialog.ACTION_BROWSE:
            self._open_recovery_browser()
        else:
            self.recovery.clear_session(remove_latest=False)

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._dirty:
            reply = QMessageBox.question(
                self,
                "Unsaved Changes",
                "You have unsaved changes. Would you like to save your schedule before closing?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )
            if reply == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if reply == QMessageBox.StandardButton.Save:
                self._save_xml(force_dialog=False)
                if self._dirty:
                    event.ignore()
                    return
        self.recovery.clear_session(remove_latest=False)
        self._capture_layout_config()
        self.config.window_width = self.width()
        self.config.window_height = self.height()
        save_config(self.config)
        super().closeEvent(event)
