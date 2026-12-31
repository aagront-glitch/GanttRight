"""PyQt6 time-phased Resource Usage and Task Usage grid views."""

from __future__ import annotations

import re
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
    DEFAULT_USAGE_DETAIL_ROWS,
    USAGE_DETAIL_FULL_LABELS,
    USAGE_DETAIL_LABELS,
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


_NUM_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*h?\s*$", re.IGNORECASE)


def _metric_total(obj, metric: str) -> int:
    if metric == "actual_work":
        return obj.actual_total_minutes
    if metric == "remaining_work":
        return obj.remaining_total_minutes
    return obj.total_minutes


def _metric_buckets(obj, metric: str) -> List[int]:
    if metric == "actual_work":
        return obj.actual_bucket_minutes
    if metric == "remaining_work":
        return obj.remaining_bucket_minutes
    return obj.bucket_minutes


class TimePhasedUsageWidget(QWidget):
    """Synchronized 5-column tree + editable time-phased spreadsheet for Usage views."""

    task_selected = pyqtSignal(int)
    export_csv_requested = pyqtSignal(str, str)  # (suggested_filename, csv_content)
    timescale_changed = pyqtSignal(str)
    date_format_changed = pyqtSignal(str)
    left_col_widths_changed = pyqtSignal(list)
    left_col_order_changed = pyqtSignal(list)
    detail_rows_changed = pyqtSignal(list)
    bucket_work_edited = pyqtSignal(int, list, str, float)  # (asn_id, iso_dates, field, new_hours)

    HEADER_HEIGHT = 42
    ROW_HEIGHT = 24
    DEFAULT_LEFT_WIDTHS = [74, 210, 82, 72, 128]
    DEFAULT_OPTIONAL_ORDER = ["details", "work", "info"]
    _OPT_COL_TO_LOGICAL = {"details": 2, "work": 3, "info": 4}
    _LOGICAL_TO_OPT_COL = {2: "details", 3: "work", 4: "info"}

    _SCALE_ORDER = [TimeScale.MONTH, TimeScale.WEEK, TimeScale.DAY]

    def __init__(
        self,
        project: Project,
        mode: str = "resource",
        theme: str = "colorful",
        initial_timescale: str = "day",
        initial_date_formats: Optional[Dict[str, str]] = None,
        initial_left_widths: Optional[List[int]] = None,
        initial_left_col_order: Optional[List[str]] = None,
        initial_detail_rows: Optional[List[str]] = None,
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
        if initial_left_widths and len(initial_left_widths) == 5:
            self._left_col_widths = [max(44, min(600, int(w))) for w in initial_left_widths]
        else:
            self._left_col_widths = list(self.DEFAULT_LEFT_WIDTHS)
        sanitized_details = [
            f for f in DEFAULT_USAGE_DETAIL_ROWS if f in (initial_detail_rows or DEFAULT_USAGE_DETAIL_ROWS)
        ]
        self._detail_rows: List[str] = sanitized_details or list(DEFAULT_USAGE_DETAIL_ROWS)
        self.overallocated_only: bool = False
        self.display_mode: str = "hours"  # "hours" | "units"
        self._expanded_ids: Set[int] = set()
        self._initialized_expansion = False
        self._syncing_scroll = False
        self._left_col_order: List[str] = self._normalize_opt_order(initial_left_col_order)
        self._suppress_tree_signals = False
        self._suppress_header_resize = False
        self._suppress_header_move = False
        self._suppress_cell_changed = False
        self._grid_data: Optional[TimePhasedGrid] = None
        self._row_refs: List[Tuple[str, object, str]] = []  # (kind, obj, metric)

        self._build_ui()
        self.apply_theme(theme)
        self.rebuild()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Compact two-row toolbar strip (row 1: controls, row 2: color legend)
        self.toolbar = QFrame()
        self.toolbar.setObjectName("usageToolbar")
        tb_root = QVBoxLayout(self.toolbar)
        tb_root.setContentsMargins(0, 0, 0, 0)
        tb_root.setSpacing(0)

        tb_top = QWidget()
        tb_top.setMinimumHeight(38)
        tb = QHBoxLayout(tb_top)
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

        det_lbl = QLabel("Details:")
        tb.addWidget(det_lbl)
        self._detail_checks: Dict[str, QCheckBox] = {}
        for key in DEFAULT_USAGE_DETAIL_ROWS:
            cb = QCheckBox(USAGE_DETAIL_FULL_LABELS[key])
            cb.setChecked(key in self._detail_rows)
            cb.toggled.connect(lambda checked, k=key: self._on_detail_toggled(k, checked))
            self._detail_checks[key] = cb
            tb.addWidget(cb)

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
        self.date_fmt_combo.setMinimumWidth(116)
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

        self.over_check = QCheckBox("Overallocated")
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

        tb_root.addWidget(tb_top)

        self.legend_bar = QFrame()
        self.legend_bar.setObjectName("usageLegendBar")
        lg = QHBoxLayout(self.legend_bar)
        lg.setContentsMargins(12, 4, 12, 4)
        lg.setSpacing(14)

        self.legend_title_lbl = QLabel("Legend:")
        self.legend_work_sample = QLabel("8h")
        self.legend_work_desc = QLabel("Work (total scheduled)")
        self.legend_act_sample = QLabel("Act · 8h")
        self.legend_act_desc = QLabel("Actual Work (completed, locked)")
        self.legend_rem_sample = QLabel("Rem · 8h")
        self.legend_rem_desc = QLabel("Remaining Work (future, editable)")
        self.legend_over_sample = QLabel("12h")
        self.legend_over_desc = QLabel("Overallocated (exceeds capacity; row name red)")

        for sample, desc in (
            (self.legend_work_sample, self.legend_work_desc),
            (self.legend_act_sample, self.legend_act_desc),
            (self.legend_rem_sample, self.legend_rem_desc),
            (self.legend_over_sample, self.legend_over_desc),
        ):
            if sample is self.legend_work_sample:
                lg.addWidget(self.legend_title_lbl)
            pair = QHBoxLayout()
            pair.setContentsMargins(0, 0, 0, 0)
            pair.setSpacing(5)
            pair.addWidget(sample)
            pair.addWidget(desc)
            lg.addLayout(pair)
        lg.addStretch(1)
        tb_root.addWidget(self.legend_bar)

        root.addWidget(self.toolbar)

        # Empty-state banner
        self.empty_label = QLabel("")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.empty_label.setContentsMargins(32, 48, 32, 48)
        self.empty_label.setVisible(False)
        root.addWidget(self.empty_label, 1)

        # Synchronized splitter: 5-column left hierarchy tree <-> right editable time-phased table
        self.splitter = QSplitter(Qt.Orientation.Horizontal)

        self.tree = QTreeWidget()
        self.tree.setFrameShape(QFrame.Shape.NoFrame)
        self.tree.setAlternatingRowColors(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setRootIsDecorated(True)
        self.tree.setIndentation(14)
        self.tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tree.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tree.setHeaderLabels(
            [
                "ID",
                "Resource / Task" if self.mode == "resource" else "Task / Resource",
                "Details",
                "Total",
                "Info",
            ]
        )
        hdr = self.tree.header()
        hdr.setFixedHeight(self.HEADER_HEIGHT)
        hdr.setStretchLastSection(False)
        hdr.setSectionsMovable(True)
        hdr.setMinimumSectionSize(44)
        for c in range(5):
            hdr.setSectionResizeMode(c, QHeaderView.ResizeMode.Interactive)
        self._apply_left_col_widths()
        self._apply_left_col_order()
        hdr.sectionResized.connect(self._on_left_col_resized)
        hdr.sectionMoved.connect(self._on_left_col_moved)
        self.tree.itemExpanded.connect(self._on_item_expanded)
        self.tree.itemCollapsed.connect(self._on_item_collapsed)
        self.tree.itemClicked.connect(self._on_tree_item_clicked)
        self.splitter.addWidget(self.tree)

        self.grid_table = QTableWidget(0, 0)
        self.grid_table.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_table.setAlternatingRowColors(False)
        self.grid_table.setShowGrid(True)
        self.grid_table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.SelectedClicked
        )
        self.grid_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.grid_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.grid_table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.grid_table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.grid_table.verticalHeader().setVisible(False)
        self.grid_table.verticalHeader().setDefaultSectionSize(self.ROW_HEIGHT)
        self.grid_table.horizontalHeader().setFixedHeight(self.HEADER_HEIGHT)
        self.grid_table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self.grid_table.cellChanged.connect(self._on_grid_cell_changed)
        self.splitter.addWidget(self.grid_table)
        self.splitter.setSizes([520, 740])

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
        if len(widths) != 5:
            return
        cleaned = [max(44, min(600, int(w))) for w in widths]
        if cleaned == self._left_col_widths:
            return
        self._left_col_widths = cleaned
        self._apply_left_col_widths()

    def _normalize_opt_order(self, order: Optional[List[str]]) -> List[str]:
        seen = set()
        out: List[str] = []
        for cid in (order or self.DEFAULT_OPTIONAL_ORDER):
            if cid in self.DEFAULT_OPTIONAL_ORDER and cid not in seen:
                seen.add(cid)
                out.append(cid)
        for cid in self.DEFAULT_OPTIONAL_ORDER:
            if cid not in seen:
                out.append(cid)
        return out

    def _apply_left_col_order(self) -> None:
        hdr = self.tree.header()
        self._suppress_header_move = True
        try:
            desired_logical = [0, 1] + [self._OPT_COL_TO_LOGICAL[cid] for cid in self._left_col_order]
            for visual_target, logical in enumerate(desired_logical):
                cur_v = hdr.visualIndex(logical)
                if cur_v != visual_target:
                    hdr.moveSection(cur_v, visual_target)
        finally:
            self._suppress_header_move = False

    def set_left_col_order(self, order: List[str]) -> None:
        cleaned = self._normalize_opt_order(order)
        if cleaned == self._left_col_order:
            return
        self._left_col_order = cleaned
        self._apply_left_col_order()

    def _on_left_col_moved(self, _logical: int, _old_v: int, _new_v: int) -> None:
        if self._suppress_header_move:
            return
        hdr = self.tree.header()
        # Keep ID (0) and Name (1) strictly pinned at visual indices 0 and 1
        self._suppress_header_move = True
        try:
            for pinned in (0, 1):
                cur_v = hdr.visualIndex(pinned)
                if cur_v != pinned:
                    hdr.moveSection(cur_v, pinned)
            next_opt: List[str] = []
            for v in range(2, 5):
                logical = hdr.logicalIndex(v)
                cid = self._LOGICAL_TO_OPT_COL.get(logical)
                if cid:
                    next_opt.append(cid)
        finally:
            self._suppress_header_move = False
        cleaned = self._normalize_opt_order(next_opt)
        if cleaned != self._left_col_order:
            self._left_col_order = cleaned
            self.left_col_order_changed.emit(list(self._left_col_order))

    def set_hidden_left_columns(self, hidden_ids: List[str]) -> None:
        """Show or hide optional left-side table columns (Details, Total, Info); ID and Name stay fixed."""
        hidden = set(hidden_ids)
        self.tree.setColumnHidden(0, False)
        self.tree.setColumnHidden(1, False)
        self.tree.setColumnHidden(2, "details" in hidden)
        self.tree.setColumnHidden(3, "work" in hidden)
        self.tree.setColumnHidden(4, "info" in hidden)

    def _on_left_col_resized(self, logical_index: int, _old_size: int, new_size: int) -> None:
        if self._suppress_header_resize or not (0 <= logical_index < 5):
            return
        clamped = max(44, min(600, int(new_size)))
        if self._left_col_widths[logical_index] != clamped:
            self._left_col_widths[logical_index] = clamped
            self.left_col_widths_changed.emit(list(self._left_col_widths))

    def get_date_format(self) -> str:
        return resolve_date_format(self.timescale, self.date_formats.get(self.timescale))

    def set_detail_rows(self, detail_rows: List[str], emit_signal: bool = False) -> None:
        cleaned = [f for f in DEFAULT_USAGE_DETAIL_ROWS if f in detail_rows]
        if not cleaned:
            cleaned = list(DEFAULT_USAGE_DETAIL_ROWS)
        if cleaned == self._detail_rows:
            return
        self._detail_rows = cleaned
        for key, cb in self._detail_checks.items():
            cb.blockSignals(True)
            cb.setChecked(key in self._detail_rows)
            cb.blockSignals(False)
        self._populate_tree_and_grid()
        if emit_signal:
            self.detail_rows_changed.emit(list(self._detail_rows))

    def _on_detail_toggled(self, key: str, checked: bool) -> None:
        if not checked and len(self._detail_rows) == 1 and key in self._detail_rows:
            cb = self._detail_checks[key]
            cb.blockSignals(True)
            cb.setChecked(True)
            cb.blockSignals(False)
            return
        next_rows = [
            f
            for f in DEFAULT_USAGE_DETAIL_ROWS
            if (checked if f == key else f in self._detail_rows)
        ]
        if not next_rows:
            next_rows = [key]
        if next_rows != self._detail_rows:
            self._detail_rows = next_rows
            self._populate_tree_and_grid()
            self.detail_rows_changed.emit(list(self._detail_rows))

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
        if isinstance(meta, tuple) and len(meta) == 3 and meta[0] == "parent":
            parent: UsageParentRow = meta[1]
            self._expanded_ids.add(parent.entity_id)
            self._populate_grid_table()

    def _on_item_collapsed(self, item: QTreeWidgetItem) -> None:
        if self._suppress_tree_signals:
            return
        meta = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(meta, tuple) and len(meta) == 3 and meta[0] == "parent":
            parent: UsageParentRow = meta[1]
            self._expanded_ids.discard(parent.entity_id)
            self._populate_grid_table()

    def _on_tree_item_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        meta = item.data(0, Qt.ItemDataRole.UserRole)
        if not isinstance(meta, tuple) or len(meta) != 3:
            return
        kind, obj, _metric = meta
        # Clicking a Task row opens the Task Details modal (never jumps back to Gantt)
        if kind == "parent" and isinstance(obj, UsageParentRow) and obj.kind == "task":
            self.task_selected.emit(obj.entity_id)
        elif (
            (kind == "child" or kind == "child_sub")
            and isinstance(obj, UsageDetailRow)
            and self.mode == "resource"
        ):
            self.task_selected.emit(obj.task_id)

    def _on_grid_cell_changed(self, row: int, col: int) -> None:
        if self._suppress_cell_changed or self._grid_data is None:
            return
        if not (0 <= row < len(self._row_refs)) or col >= len(self._grid_data.buckets):
            return
        kind, obj, metric = self._row_refs[row]
        if kind not in ("child", "child_sub") or not isinstance(obj, UsageDetailRow):
            return
        if metric not in ("work", "remaining_work"):
            return
        item = self.grid_table.item(row, col)
        if item is None:
            return
        raw_text = (item.text() or "").strip()
        if raw_text == "":
            new_hours = 0.0
        else:
            m = _NUM_RE.match(raw_text)
            if not m:
                self._populate_grid_table()
                return
            new_hours = max(0.0, float(m.group(1)))
        iso_dates = obj.bucket_iso_dates[col] if col < len(obj.bucket_iso_dates) else []
        if not iso_dates:
            self._populate_grid_table()
            return
        if metric == "work" and not (
            col < len(obj.bucket_can_edit_work) and obj.bucket_can_edit_work[col]
        ):
            self._populate_grid_table()
            return
        if metric == "remaining_work" and not (
            col < len(obj.bucket_can_edit_remaining) and obj.bucket_can_edit_remaining[col]
        ):
            self._populate_grid_table()
            return
        self.bucket_work_edited.emit(obj.assignment_id, list(iso_dates), metric, new_hours)

    def _on_export_csv(self) -> None:
        if self._grid_data is None:
            return
        csv_text = export_usage_csv(
            self._grid_data,
            date_format=self.get_date_format(),
            detail_rows=self._detail_rows,
        )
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
            f"QFrame#usageToolbar {{ background-color: {pal.surface_alt}; border-bottom: 1px solid {pal.border}; }}"
        )
        self.legend_bar.setStyleSheet(
            f"QFrame#usageLegendBar {{ background-color: {pal.surface}; border-top: 1px solid {pal.border}; }}"
        )
        act_fg = self._metric_fg("actual_work").name()
        rem_fg = self._metric_fg("remaining_work").name()
        over_bg_c, over_fg_c = self._over_colors()
        over_bg_css = (
            f"rgba({over_bg_c.red()}, {over_bg_c.green()}, {over_bg_c.blue()}, {over_bg_c.alpha() / 255.0:.2f})"
        )
        desc_style = f"color: {pal.muted}; font-size: 11px; border: none; background: transparent;"
        self.legend_title_lbl.setStyleSheet(f"color: {pal.muted}; font-size: 11px; font-weight: 600; border: none; background: transparent;")
        for desc_lbl in (
            self.legend_work_desc,
            self.legend_act_desc,
            self.legend_rem_desc,
            self.legend_over_desc,
        ):
            desc_lbl.setStyleSheet(desc_style)
        self.legend_work_sample.setStyleSheet(
            f"color: {pal.text}; font-size: 11px; font-weight: 600; font-family: monospace; border: none; background: transparent;"
        )
        self.legend_act_sample.setStyleSheet(
            f"color: {act_fg}; font-size: 11px; font-style: italic; font-family: monospace; border: none; background: transparent;"
        )
        self.legend_rem_sample.setStyleSheet(
            f"color: {rem_fg}; font-size: 11px; font-family: monospace; border: none; background: transparent;"
        )
        self.legend_over_sample.setStyleSheet(
            f"color: {over_fg_c.name()}; background-color: {over_bg_css}; font-size: 11px; font-weight: 600; "
            f"font-family: monospace; padding: 0px 5px; border-radius: 3px; border: none;"
        )
        self.empty_label.setStyleSheet(
            f"QLabel {{ background-color: {pal.surface}; color: {pal.muted}; font-size: 13px; }}"
        )
        self.tree.setStyleSheet(
            f"QTreeWidget {{ background-color: {pal.surface}; color: {pal.text}; border: none; border-right: 1px solid {pal.border}; outline: 0; }}"
            f"QTreeWidget::item {{ height: {self.ROW_HEIGHT}px; }}"
            f"QTreeWidget::item:selected {{ background-color: {pal.hover}; color: {pal.text}; }}"
        )
        self.grid_table.setStyleSheet(
            f"QTableWidget {{ background-color: {pal.surface}; color: {pal.text}; border: none; gridline-color: {pal.border}; outline: 0; }}"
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

    def _metric_fg(self, metric: str) -> QColor:
        pal = get_palette(self.theme)
        if metric == "actual_work":
            return QColor("#4ADE80" if self.theme == "dark" else "#15803D")
        if metric == "remaining_work":
            return QColor("#60A5FA" if self.theme == "dark" else "#1D4ED8")
        return QColor(pal.text)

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
        act_h = format_hours(grid.grand_actual_minutes, blank_zero=False)
        rem_h = format_hours(grid.grand_remaining_minutes, blank_zero=False)
        if grid.overallocated_cell_count > 0:
            unit_word = "period" if grid.overallocated_cell_count == 1 else "periods"
            self.summary_label.setText(
                f"· {total_h} ({act_h} act / {rem_h} rem) · {grid.overallocated_cell_count} overalloc {unit_word}"
            )
            self.summary_label.setStyleSheet(f"color: {pal.critical}; font-weight: 600;")
        else:
            self.summary_label.setText(f"· {total_h} ({act_h} act / {rem_h} rem)")
            self.summary_label.setStyleSheet(f"color: {pal.muted};")

        if not grid.buckets or not grid.rows:
            self.splitter.setVisible(False)
            self.empty_label.setVisible(True)
            if self.overallocated_only and grid.buckets:
                self.empty_label.setText(
                    "No overallocated periods found at this timescale.\n"
                    "Uncheck 'Overallocated' to view all scheduled allocations."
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
        italic_font = QFont(self.font())
        italic_font.setItalic(True)
        mono_font = QFont(self.font())
        mono_font.setFamily("monospace")
        crit_fg = QColor(pal.critical)
        muted_fg = QColor(pal.muted)
        summary_bg = QBrush(QColor(pal.surface_alt))
        over_bg, _ = self._over_colors()

        active_metrics = self._detail_rows or list(DEFAULT_USAGE_DETAIL_ROWS)

        for parent in grid.rows:
            # Parent primary metric row (acts as expandable group header)
            p_primary = active_metrics[0]
            p_item = QTreeWidgetItem(
                self.tree,
                [
                    parent.display_id,
                    parent.name,
                    USAGE_DETAIL_LABELS[p_primary],
                    format_hours(_metric_total(parent, p_primary), blank_zero=False),
                    parent.subtitle,
                ],
            )
            p_item.setData(0, Qt.ItemDataRole.UserRole, ("parent", parent, p_primary))
            p_item.setTextAlignment(3, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            p_item.setFont(0, mono_font)
            p_item.setFont(1, bold_font)
            p_item.setFont(3, bold_font if p_primary == "work" else italic_font)
            p_item.setForeground(0, muted_fg)
            p_item.setForeground(2, self._metric_fg(p_primary))
            p_item.setForeground(3, self._metric_fg(p_primary))
            for col in range(5):
                p_item.setBackground(col, summary_bg)
            if parent.has_overallocation:
                p_item.setForeground(1, crit_fg)
                if p_primary == "work":
                    p_item.setBackground(3, QBrush(over_bg))
                    p_item.setForeground(3, crit_fg)

            # Additional stacked metrics for parent (inserted as first children)
            for m_key in active_metrics[1:]:
                pm_item = QTreeWidgetItem(
                    p_item,
                    [
                        "",
                        "",
                        USAGE_DETAIL_LABELS[m_key],
                        format_hours(_metric_total(parent, m_key), blank_zero=False),
                        "",
                    ],
                )
                pm_item.setData(0, Qt.ItemDataRole.UserRole, ("parent_sub", parent, m_key))
                pm_item.setTextAlignment(3, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                pm_item.setForeground(2, self._metric_fg(m_key))
                pm_item.setForeground(3, self._metric_fg(m_key))
                if m_key == "actual_work":
                    pm_item.setFont(3, italic_font)
                for col in range(5):
                    pm_item.setBackground(col, summary_bg)

            for child in parent.children:
                c_name = child.task_name if parent.kind == "resource" else child.resource_name
                contour_tag = (
                    f" · {child.contour.value.replace('_', ' ')}"
                    if child.contour.value != "flat"
                    else ""
                )
                c_info = f"{int(round(child.units * 100))}%{contour_tag}"
                for m_idx, m_key in enumerate(active_metrics):
                    c_item = QTreeWidgetItem(
                        p_item,
                        [
                            child.display_id if m_idx == 0 else "",
                            c_name if m_idx == 0 else "",
                            USAGE_DETAIL_LABELS[m_key],
                            format_hours(_metric_total(child, m_key), blank_zero=False),
                            c_info if m_idx == 0 else "",
                        ],
                    )
                    c_item.setData(
                        0,
                        Qt.ItemDataRole.UserRole,
                        ("child" if m_idx == 0 else "child_sub", child, m_key),
                    )
                    c_item.setTextAlignment(3, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    c_item.setFont(0, mono_font)
                    c_item.setForeground(0, muted_fg)
                    c_item.setForeground(2, self._metric_fg(m_key))
                    c_item.setForeground(3, self._metric_fg(m_key))
                    if m_key == "actual_work":
                        c_item.setFont(3, italic_font)
                    if m_idx == 0 and any(child.overallocated_buckets):
                        c_item.setForeground(1, crit_fg)

            p_item.setExpanded(parent.entity_id in self._expanded_ids)

        # Grand Total rows
        for m_idx, m_key in enumerate(active_metrics):
            gt = (
                grid.grand_actual_minutes
                if m_key == "actual_work"
                else (grid.grand_remaining_minutes if m_key == "remaining_work" else grid.grand_total_minutes)
            )
            total_item = QTreeWidgetItem(
                self.tree,
                [
                    "",
                    "Total" if m_idx == 0 else "",
                    USAGE_DETAIL_LABELS[m_key],
                    format_hours(gt, blank_zero=False),
                    f"{len(grid.rows)} rows" if m_idx == 0 else "",
                ],
            )
            total_item.setData(0, Qt.ItemDataRole.UserRole, ("total", None, m_key))
            total_item.setTextAlignment(3, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            for col in range(5):
                total_item.setFont(col, bold_font)
                total_item.setBackground(col, summary_bg)
            total_item.setForeground(2, self._metric_fg(m_key))
            total_item.setForeground(3, self._metric_fg(m_key))

        self._suppress_tree_signals = False
        self._populate_grid_table()

    def _collect_visible_rows(self) -> List[Tuple[str, object, str]]:
        rows: List[Tuple[str, object, str]] = []
        top_count = self.tree.topLevelItemCount()
        for i in range(top_count):
            top = self.tree.topLevelItem(i)
            if top is None:
                continue
            meta = top.data(0, Qt.ItemDataRole.UserRole)
            if isinstance(meta, tuple) and len(meta) == 3:
                rows.append((meta[0], meta[1], meta[2]))
            if top.isExpanded():
                for j in range(top.childCount()):
                    ch = top.child(j)
                    if ch is None:
                        continue
                    c_meta = ch.data(0, Qt.ItemDataRole.UserRole)
                    if isinstance(c_meta, tuple) and len(c_meta) == 3:
                        rows.append((c_meta[0], c_meta[1], c_meta[2]))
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
        italic_font = QFont(self.font())
        italic_font.setItalic(True)

        visible_rows = self._collect_visible_rows()
        self._row_refs = visible_rows
        num_cols = len(grid.buckets)
        active_fmt = self.get_date_format()
        col_width = suggested_column_width(self.timescale, active_fmt)

        self._suppress_cell_changed = True
        self.grid_table.setUpdatesEnabled(False)
        try:
            self.grid_table.setRowCount(len(visible_rows))
            self.grid_table.setColumnCount(num_cols)
            headers = [format_bucket_header(b, self.timescale, active_fmt) for b in grid.buckets]
            self.grid_table.setHorizontalHeaderLabels(headers)
            for col in range(num_cols):
                self.grid_table.setColumnWidth(col, col_width)

            show_units = self.mode == "resource" and self.display_mode == "units"
            parent_cap_by_res: Dict[int, List[int]] = {
                r.entity_id: r.bucket_capacity_minutes
                for r in grid.rows
                if r.kind == "resource"
            }

            for r_idx, (kind, obj, metric) in enumerate(visible_rows):
                self.grid_table.setRowHeight(r_idx, self.ROW_HEIGHT)
                m_fg = self._metric_fg(metric)

                if kind in ("parent", "parent_sub") and isinstance(obj, UsageParentRow):
                    b_vals = _metric_buckets(obj, metric)
                    for c_idx, b in enumerate(grid.buckets):
                        mins = b_vals[c_idx]
                        cap = obj.bucket_capacity_minutes[c_idx]
                        is_over = metric == "work" and obj.overallocated_buckets[c_idx]
                        if show_units and metric == "work" and obj.resource_type == ResourceType.WORK:
                            txt = format_utilization_pct(mins, cap)
                        else:
                            txt = format_hours(mins, blank_zero=True)
                        item = QTableWidgetItem(txt)
                        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                        if metric == "work":
                            item.setFont(bold_font)
                        elif metric == "actual_work":
                            item.setFont(italic_font)
                        item.setForeground(over_fg_color if is_over else m_fg)
                        if is_over:
                            item.setBackground(over_bg)
                        elif b.is_weekend:
                            item.setBackground(weekend_bg)
                        else:
                            item.setBackground(summary_bg)
                        if mins > 0:
                            item.setToolTip(
                                f"{obj.name} · {USAGE_DETAIL_FULL_LABELS[metric]} · {b.label} ({b.sublabel}): "
                                f"{format_hours(mins, False)}"
                            )
                        self.grid_table.setItem(r_idx, c_idx, item)

                elif kind in ("child", "child_sub") and isinstance(obj, UsageDetailRow):
                    res_caps = parent_cap_by_res.get(obj.resource_id, [])
                    b_vals = _metric_buckets(obj, metric)
                    for c_idx, b in enumerate(grid.buckets):
                        mins = b_vals[c_idx]
                        is_over = metric == "work" and obj.overallocated_buckets[c_idx]
                        if show_units and metric == "work" and c_idx < len(res_caps) and res_caps[c_idx] > 0:
                            txt = format_utilization_pct(mins, res_caps[c_idx])
                        else:
                            txt = format_hours(mins, blank_zero=True)
                        item = QTableWidgetItem(txt)
                        can_edit = (
                            not show_units
                            and (
                                (metric == "remaining_work" and c_idx < len(obj.bucket_can_edit_remaining) and obj.bucket_can_edit_remaining[c_idx])
                                or (metric == "work" and c_idx < len(obj.bucket_can_edit_work) and obj.bucket_can_edit_work[c_idx])
                            )
                        )
                        if can_edit:
                            item.setFlags(
                                Qt.ItemFlag.ItemIsEnabled
                                | Qt.ItemFlag.ItemIsSelectable
                                | Qt.ItemFlag.ItemIsEditable
                            )
                        else:
                            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                        if metric == "actual_work":
                            item.setFont(italic_font)
                        item.setForeground(over_fg_color if is_over else m_fg)
                        if is_over:
                            item.setBackground(over_bg)
                        elif b.is_weekend:
                            item.setBackground(weekend_bg)

                        if metric == "work" and c_idx < len(obj.bucket_iso_dates) and obj.bucket_iso_dates[c_idx] and not obj.bucket_can_edit_work[c_idx]:
                            item.setToolTip(
                                f"{obj.task_name} — {obj.resource_name}\n"
                                f"Completed work is locked ({format_hours(mins, False)} actual)."
                            )
                        elif can_edit:
                            item.setToolTip(
                                f"{obj.task_name} — {obj.resource_name}\n"
                                f"{USAGE_DETAIL_FULL_LABELS[metric]} · Double-click to edit hours"
                            )
                        elif mins > 0:
                            item.setToolTip(
                                f"{obj.task_name} — {obj.resource_name}\n"
                                f"{USAGE_DETAIL_FULL_LABELS[metric]}: {format_hours(mins, False)}"
                            )
                        self.grid_table.setItem(r_idx, c_idx, item)

                else:  # Grand Total rows
                    b_vals = (
                        grid.bucket_actual_totals_minutes
                        if metric == "actual_work"
                        else (
                            grid.bucket_remaining_totals_minutes
                            if metric == "remaining_work"
                            else grid.bucket_totals_minutes
                        )
                    )
                    for c_idx, b in enumerate(grid.buckets):
                        mins = b_vals[c_idx] if c_idx < len(b_vals) else 0
                        item = QTableWidgetItem(format_hours(mins, blank_zero=True))
                        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                        item.setFont(bold_font)
                        item.setForeground(m_fg)
                        item.setBackground(weekend_bg if b.is_weekend else summary_bg)
                        self.grid_table.setItem(r_idx, c_idx, item)
        finally:
            self.grid_table.setUpdatesEnabled(True)
            self._suppress_cell_changed = False
