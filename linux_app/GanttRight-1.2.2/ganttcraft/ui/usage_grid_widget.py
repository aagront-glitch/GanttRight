"""PyQt6 time-phased Resource Usage and Task Usage grid views."""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.models import Project, ResourceType
from ..core.timephased import (
    DEFAULT_DATE_FORMATS,
    TimePhasedGrid,
    TimeScale,
    UsageDetailRow,
    UsageParentRow,
    build_timephased_grid,
    date_format_options,
    export_usage_csv,
    format_bucket_header,
    format_hours,
    format_utilization_pct,
    resolve_date_format,
    suggested_column_width,
)
from .themes import get_palette


class TimePhasedUsageWidget(QWidget):
    """Synchronized tree + time-phased spreadsheet for Resource Usage or Task Usage."""

    task_selected = pyqtSignal(int)
    export_csv_requested = pyqtSignal(str, str)  # (suggested_filename, csv_content)
    timescale_changed = pyqtSignal(str)
    date_format_changed = pyqtSignal(str)
    left_col_widths_changed = pyqtSignal(list)

    HEADER_HEIGHT = 42
    ROW_HEIGHT = 28

    _SCALE_ORDER = [TimeScale.MONTH, TimeScale.WEEK, TimeScale.DAY]

    def __init__(
        self,
        project: Project,
        mode: str = "resource",
        theme: str = "colorful",
        initial_timescale: str = "day",
        initial_date_formats: Optional[Dict[str, str]] = None,
        initial_left_widths: Optional[List[int]] = None,
    ) -> None:
        super().__init__()
        if mode not in ("resource", "task"):
            raise ValueError(f"Unsupported usage view mode: {mode!r}")
        self.project = project
        self.mode = mode
        self.theme = theme
        self.timescale: TimeScale = (
            TimeScale(initial_timescale)
            if initial_timescale in ("day", "week", "month")
            else TimeScale.DAY
        )
        self.date_formats: Dict[TimeScale, str] = {
            ts: resolve_date_format(
                ts,
                (initial_date_formats or {}).get(ts.value, DEFAULT_DATE_FORMATS[ts]),
            )
            for ts in TimeScale
        }
        self._left_col_widths: List[int] = (
            [max(44, min(600, int(w))) for w in initial_left_widths]
            if (initial_left_widths and len(initial_left_widths) == 3)
            else [220, 72, 128]
        )
        self.overallocated_only: bool = False
        self.display_mode: str = "hours"  # "hours" | "units"
        self._expanded_ids: Set[int] = set()
        self._initialized_expansion = False
        self._syncing_scroll = False
        self._suppress_tree_signals = False
        self._suppress_header_resize = False
        self._grid_data: Optional[TimePhasedGrid] = None
        self._row_refs: List[Tuple[str, object]] = []  # ("parent"|"child"|"total", obj)

        self._build_ui()
        self.apply_theme(theme)
        self.rebuild()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Compact toolbar strip
        self.toolbar = QFrame()
        self.toolbar.setFixedHeight(40)
        tb = QHBoxLayout(self.toolbar)
        tb.setContentsMargins(12, 4, 12, 4)
        tb.setSpacing(8)

        title_text = "Resource Usage" if self.mode == "resource" else "Task Usage"
        self.title_label = QLabel(title_text)
        title_font = QFont()
        title_font.setBold(True)
        title_font.setPointSize(10)
        self.title_label.setFont(title_font)
        tb.addWidget(self.title_label)

        self.summary_label = QLabel("")
        tb.addWidget(self.summary_label)

        tb.addStretch(1)

        scale_lbl = QLabel("View by:")
        tb.addWidget(scale_lbl)
        self.scale_combo = QComboBox()
        self.scale_combo.addItem("Days", TimeScale.DAY.value)
        self.scale_combo.addItem("Weeks", TimeScale.WEEK.value)
        self.scale_combo.addItem("Months", TimeScale.MONTH.value)
        cur_scale_idx = self.scale_combo.findData(self.timescale.value)
        if cur_scale_idx >= 0:
            self.scale_combo.setCurrentIndex(cur_scale_idx)
        self.scale_combo.currentIndexChanged.connect(self._on_scale_changed)
        tb.addWidget(self.scale_combo)

        fmt_lbl = QLabel("Date format:")
        tb.addWidget(fmt_lbl)
        self.date_fmt_combo = QComboBox()
        self.date_fmt_combo.setMinimumWidth(124)
        self._populate_date_format_combo()
        self.date_fmt_combo.currentIndexChanged.connect(self._on_date_format_changed)
        tb.addWidget(self.date_fmt_combo)

        if self.mode == "resource":
            self.unit_combo = QComboBox()
            self.unit_combo.addItem("Hours", "hours")
            self.unit_combo.addItem("Units %", "units")
            self.unit_combo.currentIndexChanged.connect(self._on_display_mode_changed)
            tb.addWidget(self.unit_combo)
        else:
            self.unit_combo = None

        self.over_check = QCheckBox("Overallocated Only")
        self.over_check.toggled.connect(self._on_overallocated_toggled)
        tb.addWidget(self.over_check)

        self.expand_btn = QPushButton("Expand All")
        self.expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.expand_btn.clicked.connect(self.expand_all)
        tb.addWidget(self.expand_btn)

        self.collapse_btn = QPushButton("Collapse All")
        self.collapse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.collapse_btn.clicked.connect(self.collapse_all)
        tb.addWidget(self.collapse_btn)

        self.export_btn = QPushButton("Export CSV")
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.clicked.connect(self._on_export_csv)
        tb.addWidget(self.export_btn)

        root.addWidget(self.toolbar)

        # Empty-state banner (shown when project has no applicable rows)
        self.empty_label = QLabel("")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.empty_label.setContentsMargins(32, 48, 32, 48)
        self.empty_label.setVisible(False)
        root.addWidget(self.empty_label, 1)

        # Synchronized splitter: left hierarchy tree <-> right time-phased table
        self.splitter = QSplitter(Qt.Orientation.Horizontal)

        self.tree = QTreeWidget()
        self.tree.setFrameShape(QFrame.Shape.NoFrame)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setRootIsDecorated(True)
        self.tree.setIndentation(16)
        self.tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tree.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tree.setHeaderLabels(
            ["Resource / Task" if self.mode == "resource" else "Task / Resource", "Work", "Info"]
        )
        hdr = self.tree.header()
        hdr.setFixedHeight(self.HEADER_HEIGHT)
        hdr.setStretchLastSection(False)
        hdr.setMinimumSectionSize(44)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        self._apply_left_col_widths()
        hdr.sectionResized.connect(self._on_left_col_resized)
        self.tree.itemExpanded.connect(self._on_item_expanded)
        self.tree.itemCollapsed.connect(self._on_item_collapsed)
        self.tree.currentItemChanged.connect(self._on_tree_current_changed)
        self.splitter.addWidget(self.tree)

        self.grid_table = QTableWidget(0, 0)
        self.grid_table.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_table.setAlternatingRowColors(True)
        self.grid_table.setShowGrid(True)
        self.grid_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.grid_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.grid_table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.grid_table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.grid_table.verticalHeader().setVisible(False)
        self.grid_table.verticalHeader().setDefaultSectionSize(self.ROW_HEIGHT)
        self.grid_table.horizontalHeader().setFixedHeight(self.HEADER_HEIGHT)
        self.grid_table.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.splitter.addWidget(self.grid_table)
        self.splitter.setSizes([380, 820])

        self.tree.verticalScrollBar().valueChanged.connect(self._sync_tree_to_grid)
        self.grid_table.verticalScrollBar().valueChanged.connect(self._sync_grid_to_tree)

        root.addWidget(self.splitter, 1)

    def _sync_tree_to_grid(self, value: int) -> None:
        if self._syncing_scroll:
            return
        self._syncing_scroll = True
        self.grid_table.verticalScrollBar().setValue(value)
        self._syncing_scroll = False

    def _sync_grid_to_tree(self, value: int) -> None:
        if self._syncing_scroll:
            return
        self._syncing_scroll = True
        self.tree.verticalScrollBar().setValue(value)
        self._syncing_scroll = False

    def _populate_date_format_combo(self) -> None:
        self.date_fmt_combo.blockSignals(True)
        self.date_fmt_combo.clear()
        for key, label in date_format_options(self.timescale):
            self.date_fmt_combo.addItem(label, key)
        active_key = resolve_date_format(self.timescale, self.date_formats.get(self.timescale))
        self.date_formats[self.timescale] = active_key
        idx = self.date_fmt_combo.findData(active_key)
        if idx >= 0:
            self.date_fmt_combo.setCurrentIndex(idx)
        self.date_fmt_combo.blockSignals(False)

    def _apply_left_col_widths(self) -> None:
        self._suppress_header_resize = True
        try:
            for col_idx, width in enumerate(self._left_col_widths):
                self.tree.setColumnWidth(col_idx, max(44, int(width)))
        finally:
            self._suppress_header_resize = False

    def set_left_col_widths(self, widths: List[int]) -> None:
        if len(widths) != 3:
            return
        cleaned = [max(44, min(600, int(w))) for w in widths]
        if cleaned == self._left_col_widths:
            return
        self._left_col_widths = cleaned
        self._apply_left_col_widths()

    def set_hidden_left_columns(self, hidden_ids: List[str]) -> None:
        """Show or hide optional left-side table columns (Work, Info)."""
        hidden = set(hidden_ids)
        self.tree.setColumnHidden(1, "work" in hidden)
        self.tree.setColumnHidden(2, "info" in hidden)

    def _on_left_col_resized(self, logical_index: int, _old_size: int, new_size: int) -> None:
        if self._suppress_header_resize or not (0 <= logical_index < 3):
            return
        clamped = max(44, min(600, int(new_size)))
        if self._left_col_widths[logical_index] != clamped:
            self._left_col_widths[logical_index] = clamped
            self.left_col_widths_changed.emit(list(self._left_col_widths))

    def get_date_format(self) -> str:
        return resolve_date_format(self.timescale, self.date_formats.get(self.timescale))

    def _on_scale_changed(self, _index: int) -> None:
        raw = self.scale_combo.currentData()
        if raw in (ts.value for ts in TimeScale):
            self.timescale = TimeScale(raw)
            self._populate_date_format_combo()
            self.rebuild()
            self.timescale_changed.emit(self.timescale.value)

    def _on_date_format_changed(self, _index: int) -> None:
        raw = str(self.date_fmt_combo.currentData() or "")
        resolved = resolve_date_format(self.timescale, raw)
        if self.date_formats.get(self.timescale) != resolved:
            self.date_formats[self.timescale] = resolved
            self._populate_grid_table()
            self.date_format_changed.emit(resolved)

    def _on_display_mode_changed(self, _index: int) -> None:
        if self.unit_combo is not None:
            self.display_mode = str(self.unit_combo.currentData() or "hours")
            self._populate_grid_table()

    def _on_overallocated_toggled(self, checked: bool) -> None:
        self.overallocated_only = bool(checked)
        self.rebuild()

    def _on_item_expanded(self, item: QTreeWidgetItem) -> None:
        if self._suppress_tree_signals:
            return
        meta = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(meta, tuple) and len(meta) == 2 and meta[0] == "parent":
            parent: UsageParentRow = meta[1]
            self._expanded_ids.add(parent.entity_id)
            self._populate_grid_table()

    def _on_item_collapsed(self, item: QTreeWidgetItem) -> None:
        if self._suppress_tree_signals:
            return
        meta = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(meta, tuple) and len(meta) == 2 and meta[0] == "parent":
            parent: UsageParentRow = meta[1]
            self._expanded_ids.discard(parent.entity_id)
            self._populate_grid_table()

    def _on_tree_current_changed(
        self, current: Optional[QTreeWidgetItem], _prev: Optional[QTreeWidgetItem]
    ) -> None:
        if current is None:
            return
        meta = current.data(0, Qt.ItemDataRole.UserRole)
        if not isinstance(meta, tuple) or len(meta) != 2:
            return
        kind, obj = meta
        if kind == "parent" and isinstance(obj, UsageParentRow) and obj.kind == "task":
            self.task_selected.emit(obj.entity_id)
        elif kind == "child" and isinstance(obj, UsageDetailRow):
            self.task_selected.emit(obj.task_id)

    def _on_export_csv(self) -> None:
        if self._grid_data is None:
            return
        csv_text = export_usage_csv(self._grid_data, date_format=self.get_date_format())
        suffix = "resource_usage" if self.mode == "resource" else "task_usage"
        safe_title = "".join(
            ch if (ch.isalnum() or ch in "-_") else "_"
            for ch in (self.project.title or "project")
        ).strip("_") or "project"
        filename = f"{safe_title}_{suffix}_{self.timescale.value}.csv"
        self.export_csv_requested.emit(filename, csv_text)

    def set_project(self, project: Project) -> None:
        self.project = project
        self.rebuild()

    def set_timescale(self, scale: TimeScale, emit_signal: bool = False) -> None:
        if scale == self.timescale:
            return
        self.timescale = scale
        idx = self.scale_combo.findData(scale.value)
        if idx >= 0:
            self.scale_combo.blockSignals(True)
            self.scale_combo.setCurrentIndex(idx)
            self.scale_combo.blockSignals(False)
        self._populate_date_format_combo()
        self.rebuild()
        if emit_signal:
            self.timescale_changed.emit(self.timescale.value)

    def set_date_format(self, fmt_key: str, emit_signal: bool = False) -> None:
        resolved = resolve_date_format(self.timescale, fmt_key)
        if self.date_formats.get(self.timescale) == resolved:
            return
        self.date_formats[self.timescale] = resolved
        idx = self.date_fmt_combo.findData(resolved)
        if idx >= 0:
            self.date_fmt_combo.blockSignals(True)
            self.date_fmt_combo.setCurrentIndex(idx)
            self.date_fmt_combo.blockSignals(False)
        self._populate_grid_table()
        if emit_signal:
            self.date_format_changed.emit(resolved)

    def cycle_timescale(self, direction: int) -> None:
        """Step timescale granularity (+1 zooms in to finer buckets, -1 zooms out)."""
        cur_idx = self._SCALE_ORDER.index(self.timescale)
        nxt_idx = max(0, min(len(self._SCALE_ORDER) - 1, cur_idx + direction))
        if nxt_idx != cur_idx:
            self.set_timescale(self._SCALE_ORDER[nxt_idx], emit_signal=True)

    def expand_all(self) -> None:
        if self._grid_data is None:
            return
        self._expanded_ids = {r.entity_id for r in self._grid_data.rows}
        self._suppress_tree_signals = True
        self.tree.expandAll()
        self._suppress_tree_signals = False
        self._populate_grid_table()

    def collapse_all(self) -> None:
        self._expanded_ids.clear()
        self._suppress_tree_signals = True
        self.tree.collapseAll()
        self._suppress_tree_signals = False
        self._populate_grid_table()

    def apply_theme(self, theme: str) -> None:
        self.theme = theme
        pal = get_palette(theme)
        self.toolbar.setStyleSheet(
            f"QFrame {{ background-color: {pal.surface_alt}; border-bottom: 1px solid {pal.border}; }}"
        )
        self.empty_label.setStyleSheet(
            f"QLabel {{ background-color: {pal.surface}; color: {pal.muted}; font-size: 13px; }}"
        )
        self.tree.setStyleSheet(
            f"QTreeWidget {{ background-color: {pal.surface}; alternate-background-color: {pal.surface_alt}; "
            f"color: {pal.text}; border: none; border-right: 1px solid {pal.border}; outline: 0; }}"
            f"QTreeWidget::item {{ height: {self.ROW_HEIGHT}px; }}"
            f"QTreeWidget::item:selected {{ background-color: {pal.hover}; color: {pal.text}; }}"
        )
        self.grid_table.setStyleSheet(
            f"QTableWidget {{ background-color: {pal.surface}; alternate-background-color: {pal.surface_alt}; "
            f"color: {pal.text}; border: none; gridline-color: {pal.border}; outline: 0; }}"
            f"QTableWidget::item {{ padding: 0px 4px; }}"
            f"QTableWidget::item:selected {{ background-color: {pal.hover}; color: {pal.text}; }}"
        )
        if self._grid_data is not None:
            self._populate_tree_and_grid()

    def rebuild(self) -> None:
        self._grid_data = build_timephased_grid(
            self.project,
            mode=self.mode,
            timescale=self.timescale,
            overallocated_only=self.overallocated_only,
        )
        if not self._initialized_expansion and self._grid_data.rows:
            self._expanded_ids = {r.entity_id for r in self._grid_data.rows}
            self._initialized_expansion = True
        self._populate_tree_and_grid()

    def _over_colors(self) -> Tuple[QColor, QColor]:
        pal = get_palette(self.theme)
        if self.theme == "dark":
            return QColor(120, 36, 44, 150), QColor(pal.critical)
        return QColor(254, 226, 226), QColor(pal.critical)

    def _populate_tree_and_grid(self) -> None:
        grid = self._grid_data
        if grid is None:
            return
        pal = get_palette(self.theme)
        total_h = format_hours(grid.grand_total_minutes, blank_zero=False)
        if grid.overallocated_cell_count > 0:
            unit_word = "period" if grid.overallocated_cell_count == 1 else "periods"
            self.summary_label.setText(
                f"· {total_h} total work · {grid.overallocated_cell_count} overallocated {unit_word}"
            )
            self.summary_label.setStyleSheet(f"color: {pal.critical}; font-weight: 600;")
        else:
            self.summary_label.setText(f"· {total_h} total work · No overallocations")
            self.summary_label.setStyleSheet(f"color: {pal.muted};")

        if not grid.buckets or not grid.rows:
            self.splitter.setVisible(False)
            self.empty_label.setVisible(True)
            if self.overallocated_only and grid.buckets:
                self.empty_label.setText(
                    "No overallocated periods found at this timescale.\n"
                    "Uncheck 'Overallocated Only' to view all scheduled allocations."
                )
            elif self.mode == "resource":
                self.empty_label.setText(
                    "No resource usage data yet.\n"
                    "Add tasks and resources (or open samples/sample_schedule.xml) to inspect time-phased workloads."
                )
            else:
                self.empty_label.setText(
                    "No task usage data yet.\n"
                    "Add tasks (or open samples/sample_schedule.xml) to inspect time-phased allocations."
                )
            return

        self.empty_label.setVisible(False)
        self.splitter.setVisible(True)

        self._suppress_tree_signals = True
        self.tree.clear()
        bold_font = QFont(self.font())
        bold_font.setBold(True)
        crit_fg = QColor(pal.critical)
        summary_bg = QBrush(QColor(pal.surface_alt))
        over_bg, _ = self._over_colors()

        for parent in grid.rows:
            p_item = QTreeWidgetItem(
                self.tree,
                [
                    parent.name,
                    format_hours(parent.total_minutes, blank_zero=False),
                    parent.subtitle,
                ],
            )
            p_item.setData(0, Qt.ItemDataRole.UserRole, ("parent", parent))
            p_item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            p_item.setFont(0, bold_font)
            p_item.setFont(1, bold_font)
            if parent.has_overallocation:
                p_item.setForeground(0, crit_fg)
                p_item.setBackground(1, QBrush(over_bg))
                p_item.setForeground(1, crit_fg)
            else:
                p_item.setBackground(0, summary_bg)
                p_item.setBackground(1, summary_bg)
                p_item.setBackground(2, summary_bg)

            for child in parent.children:
                c_name = child.task_name if parent.kind == "resource" else child.resource_name
                contour_tag = (
                    f" · {child.contour.value.replace('_', ' ')}"
                    if child.contour.value != "flat"
                    else ""
                )
                c_info = f"{int(round(child.units * 100))}%{contour_tag}"
                c_item = QTreeWidgetItem(
                    p_item,
                    [
                        c_name,
                        format_hours(child.total_minutes, blank_zero=False),
                        c_info,
                    ],
                )
                c_item.setData(0, Qt.ItemDataRole.UserRole, ("child", child))
                c_item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if any(child.overallocated_buckets):
                    c_item.setForeground(0, crit_fg)

            p_item.setExpanded(parent.entity_id in self._expanded_ids)

        # Grand Total footer row pinned as the final row
        total_item = QTreeWidgetItem(
            self.tree,
            [
                "Total",
                format_hours(grid.grand_total_minutes, blank_zero=False),
                f"{len(grid.rows)} rows",
            ],
        )
        total_item.setData(0, Qt.ItemDataRole.UserRole, ("total", None))
        total_item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        for col in range(3):
            total_item.setFont(col, bold_font)
            total_item.setBackground(col, summary_bg)

        self._suppress_tree_signals = False
        self._populate_grid_table()

    def _collect_visible_rows(self) -> List[Tuple[str, object]]:
        rows: List[Tuple[str, object]] = []
        top_count = self.tree.topLevelItemCount()
        for i in range(top_count):
            top = self.tree.topLevelItem(i)
            if top is None:
                continue
            meta = top.data(0, Qt.ItemDataRole.UserRole)
            if isinstance(meta, tuple) and len(meta) == 2:
                rows.append((meta[0], meta[1]))
            if top.isExpanded():
                for j in range(top.childCount()):
                    ch = top.child(j)
                    if ch is None:
                        continue
                    c_meta = ch.data(0, Qt.ItemDataRole.UserRole)
                    if isinstance(c_meta, tuple) and len(c_meta) == 2:
                        rows.append((c_meta[0], c_meta[1]))
        return rows

    def _populate_grid_table(self) -> None:
        grid = self._grid_data
        if grid is None or not grid.buckets:
            return
        pal = get_palette(self.theme)
        over_bg_color, over_fg_color = self._over_colors()
        weekend_bg = QBrush(QColor(pal.weekend_bg))
        summary_bg = QBrush(QColor(pal.surface_alt))
        over_bg = QBrush(over_bg_color)
        bold_font = QFont(self.font())
        bold_font.setBold(True)

        visible_rows = self._collect_visible_rows()
        self._row_refs = visible_rows
        num_cols = len(grid.buckets)
        active_fmt = self.get_date_format()
        col_width = suggested_column_width(self.timescale, active_fmt)

        self.grid_table.setUpdatesEnabled(False)
        try:
            self.grid_table.setRowCount(len(visible_rows))
            self.grid_table.setColumnCount(num_cols)
            headers = [
                format_bucket_header(b, self.timescale, active_fmt)
                for b in grid.buckets
            ]
            self.grid_table.setHorizontalHeaderLabels(headers)
            for col in range(num_cols):
                self.grid_table.setColumnWidth(col, col_width)

            show_units = self.mode == "resource" and self.display_mode == "units"
            parent_cap_by_res: Dict[int, List[int]] = {
                r.entity_id: r.bucket_capacity_minutes
                for r in grid.rows
                if r.kind == "resource"
            }

            for r_idx, (kind, obj) in enumerate(visible_rows):
                self.grid_table.setRowHeight(r_idx, self.ROW_HEIGHT)

                if kind == "parent" and isinstance(obj, UsageParentRow):
                    for c_idx, b in enumerate(grid.buckets):
                        mins = obj.bucket_minutes[c_idx]
                        cap = obj.bucket_capacity_minutes[c_idx]
                        is_over = obj.overallocated_buckets[c_idx]
                        if show_units and obj.resource_type == ResourceType.WORK:
                            txt = format_utilization_pct(mins, cap)
                        else:
                            txt = format_hours(mins, blank_zero=True)
                        item = QTableWidgetItem(txt)
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                        item.setFont(bold_font)
                        if is_over:
                            item.setBackground(over_bg)
                            item.setForeground(over_fg_color)
                            item.setToolTip(
                                f"{obj.name} · {b.label} ({b.sublabel})\n"
                                f"OVERALLOCATED: {format_hours(mins, False)} assigned / {format_hours(cap, False)} capacity "
                                f"({format_utilization_pct(mins, cap)})"
                            )
                        elif b.is_weekend:
                            item.setBackground(weekend_bg)
                        else:
                            item.setBackground(summary_bg)
                        if not is_over and mins > 0:
                            tip = f"{obj.name} · {b.label} ({b.sublabel}): {format_hours(mins, False)}"
                            if cap > 0:
                                tip += f" / {format_hours(cap, False)} ({format_utilization_pct(mins, cap)})"
                            item.setToolTip(tip)
                        self.grid_table.setItem(r_idx, c_idx, item)

                elif kind == "child" and isinstance(obj, UsageDetailRow):
                    res_caps = parent_cap_by_res.get(obj.resource_id, [])
                    for c_idx, b in enumerate(grid.buckets):
                        mins = obj.bucket_minutes[c_idx]
                        is_over = obj.overallocated_buckets[c_idx]
                        if show_units and c_idx < len(res_caps) and res_caps[c_idx] > 0:
                            txt = format_utilization_pct(mins, res_caps[c_idx])
                        else:
                            txt = format_hours(mins, blank_zero=True)
                        item = QTableWidgetItem(txt)
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                        if is_over:
                            item.setBackground(over_bg)
                            item.setForeground(over_fg_color)
                        elif b.is_weekend:
                            item.setBackground(weekend_bg)
                        if mins > 0:
                            item.setToolTip(
                                f"{obj.task_name} — {obj.resource_name}\n"
                                f"{b.label} ({b.sublabel}): {format_hours(mins, False)}"
                                f"{' (resource overallocated)' if is_over else ''}"
                            )
                        self.grid_table.setItem(r_idx, c_idx, item)

                else:  # Grand Total row
                    for c_idx, b in enumerate(grid.buckets):
                        mins = grid.bucket_totals_minutes[c_idx]
                        txt = format_hours(mins, blank_zero=True)
                        item = QTableWidgetItem(txt)
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                        item.setFont(bold_font)
                        item.setBackground(weekend_bg if b.is_weekend else summary_bg)
                        if mins > 0:
                            item.setToolTip(f"Total · {b.label} ({b.sublabel}): {format_hours(mins, False)}")
                        self.grid_table.setItem(r_idx, c_idx, item)
        finally:
            self.grid_table.setUpdatesEnabled(True)
