"""Main GanttRight window wiring QAT, Fluent Ribbon, Backstage, views, and scheduling core."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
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
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME
from ..core.commands import (
    AddDependencyCommand,
    AddTaskCommand,
    CommandStack,
    DeleteTaskCommand,
    EditTaskFieldCommand,
    RemoveDependencyCommand,
)
from ..core.models import Dependency, LinkType, Project, Resource, ResourceType, Task
from ..core.scheduler import Scheduler, level_resources
from ..io.config_store import AppConfig, load_config, save_config
from ..io.csv_export import export_tasks_csv
from ..io.mpx import import_mpx_text
from ..io.sample_project import create_sample_project
from ..io.xml_msp import export_msp_xml, import_msp_xml
from .backstage import BackstageView
from .gantt_widget import GanttChartWidget
from .network_widget import NetworkDiagramWidget
from .options_dialog import OptionsDialog
from .ribbon import FluentRibbon, QuickAccessToolbar
from .themes import build_qss, get_palette


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.config: AppConfig = load_config()
        self.project: Project = create_sample_project()
        self.commands = CommandStack()
        self.current_file: Optional[Path] = None
        self.selected_task_id: Optional[int] = self.project.tasks[0].id if self.project.tasks else None
        self._updating_table = False

        self.setWindowTitle(f"{APP_NAME} — {self.project.title}")
        self.resize(self.config.window_width, self.config.window_height)

        self._build_ui()
        self._apply_theme()
        self._bind_shortcuts()
        self.refresh_all()

    def _build_ui(self) -> None:
        self.root_stack = QStackedWidget()
        self.setCentralWidget(self.root_stack)

        # Workspace page (index 0)
        workspace = QWidget()
        ws_layout = QVBoxLayout(workspace)
        ws_layout.setContentsMargins(0, 0, 0, 0)
        ws_layout.setSpacing(0)

        pal = get_palette(self.config.theme)
        self.qat = QuickAccessToolbar(self.config.ribbon.qat_commands, pal.text)
        self.qat.command_triggered.connect(self.handle_command)
        self.qat.customize_requested.connect(self.open_options)
        ws_layout.addWidget(self.qat)

        self.ribbon = FluentRibbon(self.config.ribbon, pal.text)
        self.ribbon.command_triggered.connect(self.handle_command)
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
        self.task_table.verticalHeader().setVisible(False)
        self.task_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.task_table.itemChanged.connect(self._on_task_cell_edited)
        self.task_table.currentCellChanged.connect(self._on_task_row_changed)
        self.gantt_split.addWidget(self.task_table)

        self.gantt_chart = GanttChartWidget(self.project, self.config.theme)
        self.gantt_chart.set_zoom(self.config.gantt_zoom_px_per_day)
        self.gantt_chart.task_selected.connect(self._select_task_by_id)
        self.gantt_chart.link_requested.connect(self._on_drag_link)
        gantt_scroll = QScrollArea()
        gantt_scroll.setWidget(self.gantt_chart)
        gantt_scroll.setWidgetResizable(True)
        self.gantt_split.addWidget(gantt_scroll)
        self.gantt_split.setSizes([420, 900])

        self.inspector = self._build_inspector()
        gantt_outer = QSplitter(Qt.Orientation.Horizontal)
        gantt_outer.addWidget(self.gantt_split)
        gantt_outer.addWidget(self.inspector)
        gantt_outer.setSizes([1060, 260])
        self.inspector.setVisible(False)
        self.views_stack.addWidget(gantt_outer)

        # 1: Network diagram
        self.network_widget = NetworkDiagramWidget(self.project, self.config.theme)
        net_scroll = QScrollArea()
        net_scroll.setWidget(self.network_widget)
        net_scroll.setWidgetResizable(True)
        self.views_stack.addWidget(net_scroll)

        # 2: Resource Sheet
        self.resource_table = QTableWidget(0, 5)
        self.resource_table.setHorizontalHeaderLabels(["Name", "Type", "Max Units", "Std Rate", "Group"])
        self.resource_table.setAlternatingRowColors(True)
        self.resource_table.verticalHeader().setVisible(False)
        self.resource_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.views_stack.addWidget(self.resource_table)

        # 3: WBS Tree view
        self.wbs_tree = QTreeWidget()
        self.wbs_tree.setHeaderLabels(["WBS", "Task", "Duration (d)", "Work (h)", "Critical"])
        self.views_stack.addWidget(self.wbs_tree)

        # 4: Report summary view
        self.report_label = QLabel()
        self.report_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.report_label.setMargin(24)
        self.report_label.setWordWrap(True)
        self.views_stack.addWidget(self.report_label)

        ws_layout.addWidget(self.views_stack, 1)
        self.root_stack.addWidget(workspace)

        # Backstage page (index 1)
        self.backstage = BackstageView()
        self.backstage.close_requested.connect(lambda: self.root_stack.setCurrentIndex(0))
        self.backstage.action_triggered.connect(self.handle_command)
        self.root_stack.addWidget(self.backstage)

        # Status bar with zoom slider
        self.status_selection = QLabel("Ready")
        self.statusBar().addWidget(self.status_selection, 1)
        self.zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.zoom_slider.setRange(16, 80)
        self.zoom_slider.setValue(self.config.gantt_zoom_px_per_day)
        self.zoom_slider.setFixedWidth(130)
        self.zoom_slider.valueChanged.connect(self._on_zoom_changed)
        self.statusBar().addPermanentWidget(QLabel("Zoom "))
        self.statusBar().addPermanentWidget(self.zoom_slider)

    def _build_inspector(self) -> QFrame:
        frame = QFrame()
        layout = QFormLayout(frame)
        layout.setContentsMargins(12, 12, 12, 12)
        self.insp_name = QLineEdit()
        self.insp_dur = QSpinBox()
        self.insp_dur.setRange(0, 365)
        self.insp_pct = QSpinBox()
        self.insp_pct.setRange(0, 100)
        self.insp_notes = QTextEdit()
        layout.addRow("Name:", self.insp_name)
        layout.addRow("Duration (d):", self.insp_dur)
        layout.addRow("% Complete:", self.insp_pct)
        layout.addRow("Notes:", self.insp_notes)
        return frame

    def _bind_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+S"), self, activated=lambda: self.handle_command("save"))
        QShortcut(QKeySequence("Ctrl+Z"), self, activated=lambda: self.handle_command("undo"))
        QShortcut(QKeySequence("Ctrl+Y"), self, activated=lambda: self.handle_command("redo"))
        QShortcut(QKeySequence("Alt"), self, activated=self.ribbon.toggle_keytips)

    def _apply_theme(self) -> None:
        self.setStyleSheet(build_qss(self.config.theme))
        pal = get_palette(self.config.theme)
        self.qat.rebuild(self.config.ribbon.qat_commands, pal.text)
        self.ribbon.rebuild(self.config.ribbon, pal.tab_strip_fg if self.config.theme != "colorful" else pal.text)
        self.gantt_chart.theme = self.config.theme
        self.network_widget.theme = self.config.theme
        self.gantt_chart.update()
        self.network_widget.update()

    def refresh_all(self) -> None:
        result = Scheduler(self.project).schedule()
        self._updating_table = True
        self.task_table.setRowCount(len(self.project.tasks))
        for row, task in enumerate(self.project.tasks):
            wbs_item = QTableWidgetItem(task.wbs)
            wbs_item.setFlags(wbs_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            name_item = QTableWidgetItem(("  " * task.outline_level) + task.name)
            dur_item = QTableWidgetItem(f"{task.effective_duration_minutes() / self.project.minutes_per_day:.1f}")
            pct_item = QTableWidgetItem(str(task.percent_complete))
            preds = ",".join(f"{d.predecessor_id}{d.link_type.value}" for d in task.dependencies)
            pred_item = QTableWidgetItem(preds)
            self.task_table.setItem(row, 0, wbs_item)
            self.task_table.setItem(row, 1, name_item)
            self.task_table.setItem(row, 2, dur_item)
            self.task_table.setItem(row, 3, pct_item)
            self.task_table.setItem(row, 4, pred_item)
        self._updating_table = False

        self.resource_table.setRowCount(len(self.project.resources))
        for row, res in enumerate(self.project.resources):
            self.resource_table.setItem(row, 0, QTableWidgetItem(res.name))
            self.resource_table.setItem(row, 1, QTableWidgetItem(res.resource_type.value.title()))
            self.resource_table.setItem(row, 2, QTableWidgetItem(f"{res.max_units * 100:.0f}%"))
            self.resource_table.setItem(row, 3, QTableWidgetItem(f"${res.standard_rate:.2f}/h"))
            self.resource_table.setItem(row, 4, QTableWidgetItem(res.group))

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

        self.report_label.setText(
            f"Project: {self.project.title}\n"
            f"Tasks: {len(self.project.tasks)} ({len(result.critical_task_ids)} critical)\n"
            f"Finish Date: {result.project_finish.strftime('%Y-%m-%d')}\n"
            f"Overallocations: {len(result.overallocations)}"
        )
        self.status_selection.setText(
            f"{len(self.project.tasks)} tasks · {len(result.critical_task_ids)} critical · "
            f"Finish {result.project_finish.strftime('%b %d, %Y')}"
        )

    def _on_task_row_changed(self, row: int) -> None:
        if 0 <= row < len(self.project.tasks):
            task = self.project.tasks[row]
            self.selected_task_id = task.id
            self.gantt_chart.selected_task_id = task.id
            self.gantt_chart.update()
            self.insp_name.setText(task.name)
            self.insp_dur.setValue(int(round(task.effective_duration_minutes() / self.project.minutes_per_day)))
            self.insp_pct.setValue(task.percent_complete)
            self.insp_notes.setPlainText(task.notes)

    def _select_task_by_id(self, tid: int) -> None:
        for row, task in enumerate(self.project.tasks):
            if task.id == tid:
                self.task_table.setCurrentCell(row, 1)
                break

    def _on_task_cell_edited(self, item: QTableWidgetItem) -> None:
        if self._updating_table:
            return
        row, col = item.row(), item.column()
        if not (0 <= row < len(self.project.tasks)):
            return
        task = self.project.tasks[row]
        if col == 1:
            self.commands.push(EditTaskFieldCommand(task.id, "name", item.text().strip()), self.project)
        elif col == 2:
            try:
                days = max(0.0, float(item.text()))
                mins = int(round(days * self.project.minutes_per_day))
                self.commands.push(EditTaskFieldCommand(task.id, "duration_minutes", mins), self.project)
            except ValueError:
                pass
        elif col == 3:
            try:
                pct = max(0, min(100, int(item.text())))
                self.commands.push(EditTaskFieldCommand(task.id, "percent_complete", pct), self.project)
            except ValueError:
                pass
        self.refresh_all()

    def _on_drag_link(self, pred_id: int, succ_id: int, link_type: str) -> None:
        self.commands.push(AddDependencyCommand(succ_id, Dependency(pred_id, LinkType(link_type))), self.project)
        self.refresh_all()

    def _on_zoom_changed(self, value: int) -> None:
        self.config.gantt_zoom_px_per_day = value
        self.gantt_chart.set_zoom(value)

    def handle_command(self, cmd: str) -> None:
        if cmd == "view_gantt":
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(0)
        elif cmd == "view_network":
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(1)
        elif cmd in ("view_resources", "view_resource_usage"):
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(2)
        elif cmd in ("view_wbs", "view_task_usage"):
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(3)
        elif cmd == "view_report":
            self.root_stack.setCurrentIndex(0)
            self.views_stack.setCurrentIndex(4)
        elif cmd == "toggle_inspector":
            self.inspector.setVisible(not self.inspector.isVisible())
        elif cmd == "toggle_critical":
            self.gantt_chart.show_critical = not self.gantt_chart.show_critical
            self.gantt_chart.update()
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
            self.commands.undo(self.project)
            self.refresh_all()
        elif cmd == "redo":
            self.commands.redo(self.project)
            self.refresh_all()
        elif cmd == "level_all":
            moved = level_resources(self.project)
            self.refresh_all()
            self.status_selection.setText(f"Resource leveling applied ({moved} day-shifts)")
        elif cmd == "clear_leveling":
            for t in self.project.tasks:
                t.leveling_delay_minutes = 0
            self.refresh_all()
        elif cmd == "add_resource":
            r = Resource(id=self.project.allocate_resource_id(), name="New Resource", resource_type=ResourceType.WORK)
            self.project.resources.append(r)
            self.refresh_all()
        elif cmd == "zoom_in":
            self.zoom_slider.setValue(self.zoom_slider.value() + 8)
        elif cmd == "zoom_out":
            self.zoom_slider.setValue(self.zoom_slider.value() - 8)
        elif cmd == "open":
            self._open_file()
        elif cmd in ("save", "save_as", "export_xml"):
            self._save_xml(force_dialog=(cmd == "save_as"))
        elif cmd == "export_csv":
            self._export_csv()
        elif cmd == "export_pdf":
            self._export_pdf()
        elif cmd == "options":
            self.open_options()
        elif cmd == "recalculate":
            self.refresh_all()

    def open_options(self) -> None:
        dialog = OptionsDialog(self.config, self)
        if dialog.exec():
            self.config = dialog.config
            save_config(self.config)
            self._apply_theme()

    def _open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Project File",
            "",
            "Project Files (*.xml *.mpx);;MS Project XML (*.xml);;Legacy MPX (*.mpx)",
        )
        if not path:
            return
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        self.project = import_mpx_text(text) if path.lower().endswith(".mpx") else import_msp_xml(text)
        self.current_file = Path(path)
        self.commands.clear()
        self.root_stack.setCurrentIndex(0)
        self.setWindowTitle(f"{APP_NAME} — {self.project.title}")
        self.refresh_all()

    def _save_xml(self, force_dialog: bool = False) -> None:
        target = self.current_file
        if target is None or force_dialog:
            chosen, _ = QFileDialog.getSaveFileName(self, "Save MS Project XML", f"{self.project.title}.xml", "XML (*.xml)")
            if not chosen:
                return
            target = Path(chosen)
        target.write_text(export_msp_xml(self.project), encoding="utf-8")
        self.current_file = target
        self.status_selection.setText(f"Saved {target.name}")

    def _export_csv(self) -> None:
        chosen, _ = QFileDialog.getSaveFileName(self, "Export Tasks CSV", f"{self.project.title}.csv", "CSV (*.csv)")
        if chosen:
            Path(chosen).write_text(export_tasks_csv(self.project), encoding="utf-8")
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

    def closeEvent(self, event) -> None:  # noqa: N802
        self.config.window_width = self.width()
        self.config.window_height = self.height()
        save_config(self.config)
        super().closeEvent(event)
