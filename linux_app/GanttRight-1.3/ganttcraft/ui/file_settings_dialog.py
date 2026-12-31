"""File Settings dialog for customizing Gantt bar colors, columns, duration units, working time, and display."""

from __future__ import annotations

from copy import deepcopy
from datetime import date, time
from typing import Dict, List

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFontComboBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QSpinBox,
    QTabWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from ..core.models import Project
from ..io.config_store import (
    ALL_COLUMNS,
    ALWAYS_VISIBLE_COLUMN_IDS,
    PINNED_COLUMN_IDS,
    AppConfig,
    FileSettingsConfig,
    normalize_visible_columns,
)
from .themes import get_palette

BAR_COLOR_FIELDS: List[tuple[str, str, str]] = [
    ("task_bar", "Standard Task Bar", "task_bar"),
    ("critical_bar", "Critical Task Bar", "critical"),
    ("summary_bar", "Summary Bracket Bar", "summary_bar"),
    ("milestone", "Milestone Diamond", "critical"),
    ("progress_fill", "Progress Overlay", "muted"),
    ("dependency_arrow", "Dependency Arrow", "muted"),
    ("critical_arrow", "Critical Arrow", "critical"),
    ("status_line", "Status Date Line", "status_line"),
    ("baseline_bar", "Baseline Ghost Bar", "border"),
]

WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


class _BarPreviewWidget(QWidget):
    """Live preview of task, critical, milestone, and summary bars using current settings."""

    def __init__(self, settings: FileSettingsConfig, theme: str) -> None:
        super().__init__()
        self.settings = settings
        self.theme = theme
        self.setMinimumHeight(92)

    def refresh(self, settings: FileSettingsConfig) -> None:
        self.settings = settings
        self.update()

    def _col(self, key: str, fallback: str) -> QColor:
        val = self.settings.bar_colors.get(key, "")
        c = QColor(val) if val else QColor(fallback)
        return c if c.isValid() else QColor(fallback)

    def _draw_bar(self, p: QPainter, rect: QRectF, color: QColor, pct: int) -> None:
        radius = min(float(self.settings.bar_radius), rect.height() / 2.0)
        if self.settings.bar_3d:
            p.setBrush(QBrush(QColor(0, 0, 0, 56)))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(rect.translated(0.0, 1.5), radius, radius)
            grad = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.bottom())
            grad.setColorAt(0.0, color.lighter(132))
            grad.setColorAt(0.45, color)
            grad.setColorAt(1.0, color.darker(136))
            p.setBrush(QBrush(grad))
            p.setPen(QPen(color.darker(150), 0.9))
            p.drawRoundedRect(rect, radius, radius)
            if rect.width() > 16.0:
                gloss = QRectF(rect.left() + 2.0, rect.top() + 1.4, rect.width() - 4.0, min(6.2, rect.height() * 0.35))
                gg = QLinearGradient(gloss.left(), gloss.top(), gloss.left(), gloss.bottom())
                gg.setColorAt(0.0, QColor(255, 255, 255, 118))
                gg.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setBrush(QBrush(gg))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(gloss, max(2.0, radius - 2.0), max(2.0, radius - 2.0))
        else:
            p.setBrush(QBrush(color))
            p.setPen(QPen(color.darker(120), 0.8))
            p.drawRoundedRect(rect, radius, radius)

        if self.settings.show_progress_overlay and pct > 0:
            pw = max(6.0, (rect.width() - 4.0) * (pct / 100.0))
            prog = QRectF(rect.left() + 2.0, rect.bottom() - 6.8, pw, 4.6)
            p.setBrush(QBrush(self._col("progress_fill", "#00000099")))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(prog, 2.2, 2.2)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = get_palette(self.theme)
        p.fillRect(self.rect(), QColor(pal.surface))
        p.setPen(QPen(QColor(pal.border), 1))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 6, 6)

        bh = float(self.settings.bar_height)
        task_c = self._col("task_bar", pal.task_bar)
        crit_c = self._col("critical_bar", pal.critical)
        sum_c = self._col("summary_bar", pal.summary_bar)
        ms_c = self._col("milestone", pal.critical)
        base_c = self._col("baseline_bar", pal.border)
        status_c = self._col("status_line", pal.status_line)

        # Summary bracket
        sy = 16.0
        p.setBrush(QBrush(sum_c))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(18, sy, 280, 6))
        p.drawPolygon(QPolygonF([QPointF(18, sy + 6), QPointF(23, sy + 6), QPointF(18, sy + 12)]))
        p.drawPolygon(QPolygonF([QPointF(298, sy + 6), QPointF(293, sy + 6), QPointF(298, sy + 12)]))

        # Baseline ghost behind task
        if self.settings.show_baseline_bars:
            p.setBrush(QBrush(base_c))
            p.drawRoundedRect(QRectF(18, 40 + bh - 2, 130, 4), 2, 2)

        # Standard task bar
        self._draw_bar(p, QRectF(18, 36, 135, bh), task_c, 60)

        # Critical task bar
        self._draw_bar(p, QRectF(180, 36, 120, bh), crit_c, 35)

        # Arrow
        if self.settings.show_arrows:
            arr_c = self._col("critical_arrow", pal.critical)
            p.setPen(QPen(arr_c, 1.3))
            mid_y = 36 + bh / 2.0
            p.drawLine(QPointF(153, mid_y), QPointF(180, mid_y))
            p.drawPolygon(QPolygonF([QPointF(180, mid_y), QPointF(175, mid_y - 3), QPointF(175, mid_y + 3)]))

        # Milestone diamond
        mx, my = 338.0, 36 + bh / 2.0
        p.setBrush(QBrush(ms_c))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([QPointF(mx, my - 8), QPointF(mx + 8, my), QPointF(mx, my + 8), QPointF(mx - 8, my)]))

        # Status line
        if self.settings.show_status_line:
            p.setPen(QPen(status_c, 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(165, 8), QPointF(165, self.height() - 8))


class FileSettingsDialog(QDialog):
    """Comprehensive project & Gantt display customization dialog."""

    def __init__(
        self,
        config: AppConfig,
        project: Project,
        parent=None,
        initial_tab: int = 0,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("File Settings")
        self.resize(680, 560)
        self.theme = config.theme
        self.settings: FileSettingsConfig = deepcopy(config.file_settings)
        self.zoom_px_per_day: int = config.gantt_zoom_px_per_day
        self.project_start: date = project.start_date.date()
        self.project_status: date = project.status_date.date() if project.status_date else project.start_date.date()
        self.holidays: List[date] = list(project.custom_holidays)

        self._color_swatches: Dict[str, QPushButton] = {}
        self._color_labels: Dict[str, QLabel] = {}
        self._weekday_checks: Dict[int, QCheckBox] = {}
        self._table_color_swatches: Dict[str, QPushButton] = {}
        self._table_color_labels: Dict[str, QLabel] = {}
        self._build_ui()
        self.tabs.setCurrentIndex(max(0, min(4, initial_tab)))

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self.tabs.addTab(self._build_bars_tab(), "Bar Colors && Style")
        self.tabs.addTab(self._build_task_table_tab(), "Task Table")
        self.tabs.addTab(self._build_columns_tab(), "Columns && Duration")
        self.tabs.addTab(self._build_working_time_tab(), "Working Time")
        self.tabs.addTab(self._build_display_tab(), "Gantt Display Area")

        footer = QHBoxLayout()
        reset_btn = QPushButton("Reset Defaults")
        reset_btn.clicked.connect(self._reset_defaults)
        footer.addWidget(reset_btn)
        footer.addStretch()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._apply_and_accept)
        buttons.rejected.connect(self.reject)
        footer.addWidget(buttons)
        root.addLayout(footer)

    def _build_bars_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        self.preview = _BarPreviewWidget(self.settings, self.theme)
        layout.addWidget(self.preview)

        form = QFormLayout()
        self.radius_spin = QSpinBox()
        self.radius_spin.setRange(0, 12)
        self.radius_spin.setValue(self.settings.bar_radius)
        self.radius_spin.valueChanged.connect(self._sync_preview)
        form.addRow("Corner Radius (px):", self.radius_spin)

        self.height_spin = QSpinBox()
        self.height_spin.setRange(12, 28)
        self.height_spin.setValue(self.settings.bar_height)
        self.height_spin.valueChanged.connect(self._sync_preview)
        form.addRow("Bar Height (px):", self.height_spin)

        self.bar3d_chk = QCheckBox("Enable 3D rounded shading & sheen on individual task bars")
        self.bar3d_chk.setChecked(self.settings.bar_3d)
        self.bar3d_chk.toggled.connect(self._sync_preview)
        form.addRow("Bar Style:", self.bar3d_chk)

        self.bars_show_arrows_chk = QCheckBox("Show dependency lines / arrows in Gantt chart")
        self.bars_show_arrows_chk.setChecked(self.settings.show_arrows)
        self.bars_show_arrows_chk.toggled.connect(self._on_bars_show_arrows_toggled)
        form.addRow("Dependency Lines:", self.bars_show_arrows_chk)

        self.label_mode_combo = QComboBox()
        for val, lbl in [
            ("name", "Task Name"),
            ("resources", "Assigned Resources"),
            ("duration", "Duration"),
            ("percent", "% Complete"),
            ("none", "None"),
        ]:
            self.label_mode_combo.addItem(lbl, val)
        idx = self.label_mode_combo.findData(self.settings.bar_label_mode)
        self.label_mode_combo.setCurrentIndex(max(0, idx))
        form.addRow("Right-Side Bar Label:", self.label_mode_combo)
        layout.addLayout(form)

        pal = get_palette(self.theme)
        grid = QGridLayout()
        for row, (key, label, pal_attr) in enumerate(BAR_COLOR_FIELDS):
            fallback = getattr(pal, pal_attr)
            grid.addWidget(QLabel(label), row, 0)
            swatch = QPushButton()
            swatch.setFixedSize(44, 24)
            swatch.clicked.connect(lambda _=False, k=key, fb=fallback: self._pick_color(k, fb))
            hex_lbl = QLabel()
            clr_btn = QPushButton("Theme")
            clr_btn.setFixedWidth(58)
            clr_btn.clicked.connect(lambda _=False, k=key, fb=fallback: self._clear_color(k, fb))
            self._color_swatches[key] = swatch
            self._color_labels[key] = hex_lbl
            self._update_swatch(key, fallback)
            grid.addWidget(swatch, row, 1)
            grid.addWidget(hex_lbl, row, 2)
            grid.addWidget(clr_btn, row, 3)
        layout.addLayout(grid)
        layout.addStretch()
        return w

    def _update_swatch(self, key: str, fallback: str) -> None:
        val = self.settings.bar_colors.get(key, "")
        effective = val if val else fallback
        self._color_swatches[key].setStyleSheet(f"background-color: {effective}; border: 1px solid #888; border-radius: 3px;")
        self._color_labels[key].setText(val.upper() if val else f"Theme ({fallback})")

    def _pick_color(self, key: str, fallback: str) -> None:
        current = QColor(self.settings.bar_colors.get(key, fallback))
        chosen = QColorDialog.getColor(current, self, f"Select color for {key}")
        if chosen.isValid():
            self.settings.bar_colors[key] = chosen.name().upper()
            self._update_swatch(key, fallback)
            self._sync_preview()

    def _clear_color(self, key: str, fallback: str) -> None:
        self.settings.bar_colors.pop(key, None)
        self._update_swatch(key, fallback)
        self._sync_preview()

    def _on_bars_show_arrows_toggled(self, checked: bool) -> None:
        if hasattr(self, "toggle_widgets") and "show_arrows" in self.toggle_widgets:
            disp_chk = self.toggle_widgets["show_arrows"]
            if disp_chk.isChecked() != checked:
                disp_chk.blockSignals(True)
                disp_chk.setChecked(checked)
                disp_chk.blockSignals(False)
        self._sync_preview()

    def _on_display_show_arrows_toggled(self, checked: bool) -> None:
        if hasattr(self, "bars_show_arrows_chk") and self.bars_show_arrows_chk.isChecked() != checked:
            self.bars_show_arrows_chk.blockSignals(True)
            self.bars_show_arrows_chk.setChecked(checked)
            self.bars_show_arrows_chk.blockSignals(False)
        self._sync_preview()

    def _sync_preview(self) -> None:
        self.settings.bar_radius = self.radius_spin.value()
        self.settings.bar_height = self.height_spin.value()
        self.settings.bar_3d = self.bar3d_chk.isChecked()
        if hasattr(self, "bars_show_arrows_chk"):
            self.settings.show_arrows = self.bars_show_arrows_chk.isChecked()
        self.preview.refresh(self.settings)

    def _build_columns_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        form = QFormLayout()
        self.unit_combo = QComboBox()
        for val, lbl in [
            ("minutes", "Minutes (m)"),
            ("hours", "Hours (h)"),
            ("days", "Days (d)"),
            ("weeks", "Weeks (w)"),
        ]:
            self.unit_combo.addItem(lbl, val)
        idx = self.unit_combo.findData(self.settings.duration_unit)
        self.unit_combo.setCurrentIndex(max(0, idx))
        form.addRow("Duration Column Unit:", self.unit_combo)

        self.row_height_spin = QSpinBox()
        self.row_height_spin.setRange(24, 48)
        self.row_height_spin.setValue(self.settings.row_height)
        form.addRow("Row Height (px):", self.row_height_spin)
        layout.addLayout(form)

        layout.addWidget(
            QLabel(
                "Visible Task Table Columns (ID, WBS [toggleable], and Task Name stay fixed at the front; reorder all other columns):"
            )
        )
        row_box = QHBoxLayout()
        self.col_list = QListWidget()
        self._populate_column_list(self.settings.visible_columns)
        self.col_list.currentRowChanged.connect(self._sync_col_move_buttons)
        row_box.addWidget(self.col_list, 1)

        btn_col = QVBoxLayout()
        self.col_up_btn = QPushButton("Move Up")
        self.col_dn_btn = QPushButton("Move Down")
        self.col_up_btn.clicked.connect(lambda: self._move_col(-1))
        self.col_dn_btn.clicked.connect(lambda: self._move_col(1))
        btn_col.addWidget(self.col_up_btn)
        btn_col.addWidget(self.col_dn_btn)
        btn_col.addStretch()
        row_box.addLayout(btn_col)
        layout.addLayout(row_box, 1)
        self._sync_col_move_buttons(self.col_list.currentRow())
        return w

    def _populate_column_list(self, visible_cols: List[str]) -> None:
        self.col_list.clear()
        label_map = {cid: label for cid, label, _ in ALL_COLUMNS}
        custom_cols = list(getattr(self.project, "custom_fields", []))
        custom_ids: List[str] = []
        for cf in custom_cols:
            label_map[cf.column_id] = f"{cf.name} ({cf.field_type.label})"
            custom_ids.append(cf.column_id)
        normalized = normalize_visible_columns(visible_cols)
        all_non_pinned = [cid for cid, _, _ in ALL_COLUMNS if cid not in PINNED_COLUMN_IDS] + custom_ids
        ordered = (
            list(PINNED_COLUMN_IDS)
            + [c for c in normalized if c not in PINNED_COLUMN_IDS and c in label_map]
            + [cid for cid in all_non_pinned if cid not in normalized]
        )
        for cid in ordered:
            base_label = label_map[cid]
            if cid in ALWAYS_VISIBLE_COLUMN_IDS:
                text = f"{base_label}  (Fixed · Always shown)"
            elif cid == "wbs":
                text = f"{base_label}  (Fixed position)"
            else:
                text = base_label
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, cid)
            flags = item.flags()
            if cid in ALWAYS_VISIBLE_COLUMN_IDS:
                flags = (flags & ~Qt.ItemFlag.ItemIsUserCheckable)
                item.setFlags(flags)
                item.setCheckState(Qt.CheckState.Checked)
            else:
                item.setFlags(flags | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if cid in normalized else Qt.CheckState.Unchecked)
            self.col_list.addItem(item)

    def _sync_col_move_buttons(self, row: int) -> None:
        pinned_count = len(PINNED_COLUMN_IDS)
        can_move = row >= pinned_count
        self.col_up_btn.setEnabled(can_move and row > pinned_count)
        self.col_dn_btn.setEnabled(can_move and row < self.col_list.count() - 1)

    def _move_col(self, delta: int) -> None:
        pinned_count = len(PINNED_COLUMN_IDS)
        row = self.col_list.currentRow()
        target = row + delta
        if row < pinned_count or not (pinned_count <= target < self.col_list.count()):
            return
        item = self.col_list.takeItem(row)
        self.col_list.insertItem(target, item)
        self.col_list.setCurrentRow(target)
        self._sync_col_move_buttons(target)

    def _build_working_time_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        form = QFormLayout()
        self.start_edit = QDateEdit(self.project_start)
        self.start_edit.setCalendarPopup(True)
        form.addRow("Project Start Date:", self.start_edit)

        self.status_edit = QDateEdit(self.project_status)
        self.status_edit.setCalendarPopup(True)
        form.addRow("Status Date:", self.status_edit)

        self.hpd_spin = QDoubleSpinBox()
        self.hpd_spin.setRange(1.0, 24.0)
        self.hpd_spin.setSingleStep(0.5)
        self.hpd_spin.setValue(self.settings.hours_per_day)
        form.addRow("Hours per Working Day:", self.hpd_spin)

        self.dpw_spin = QSpinBox()
        self.dpw_spin.setRange(1, 7)
        self.dpw_spin.setValue(self.settings.days_per_week)
        form.addRow("Days per Working Week:", self.dpw_spin)

        days_row = QHBoxLayout()
        for idx, name in enumerate(WEEKDAY_NAMES):
            chk = QCheckBox(name)
            chk.setChecked(idx in self.settings.working_weekdays)
            self._weekday_checks[idx] = chk
            days_row.addWidget(chk)
        form.addRow("Working Weekdays:", days_row)

        shift1 = QHBoxLayout()
        self.m_start = QTimeEdit(self._parse_time(self.settings.morning_start, time(9, 0)))
        self.m_end = QTimeEdit(self._parse_time(self.settings.morning_end, time(12, 0)))
        shift1.addWidget(self.m_start)
        shift1.addWidget(QLabel("to"))
        shift1.addWidget(self.m_end)
        shift1.addStretch()
        form.addRow("Morning Shift:", shift1)

        shift2 = QHBoxLayout()
        self.a_start = QTimeEdit(self._parse_time(self.settings.afternoon_start, time(13, 0)))
        self.a_end = QTimeEdit(self._parse_time(self.settings.afternoon_end, time(18, 0)))
        shift2.addWidget(self.a_start)
        shift2.addWidget(QLabel("to"))
        shift2.addWidget(self.a_end)
        shift2.addStretch()
        form.addRow("Afternoon Shift:", shift2)
        layout.addLayout(form)

        layout.addWidget(QLabel("Holiday Exceptions:"))
        add_row = QHBoxLayout()
        self.hol_date = QDateEdit(date.today())
        self.hol_date.setCalendarPopup(True)
        add_btn = QPushButton("Add Holiday")
        add_btn.clicked.connect(self._add_holiday)
        rem_btn = QPushButton("Remove Selected")
        rem_btn.clicked.connect(self._remove_holiday)
        add_row.addWidget(self.hol_date)
        add_row.addWidget(add_btn)
        add_row.addWidget(rem_btn)
        add_row.addStretch()
        layout.addLayout(add_row)

        self.hol_list = QListWidget()
        for d in sorted(self.holidays):
            self.hol_list.addItem(d.isoformat())
        layout.addWidget(self.hol_list, 1)
        return w

    @staticmethod
    def _parse_time(value: str, fallback: time) -> time:
        try:
            parts = value.split(":")
            return time(int(parts[0]), int(parts[1]))
        except (ValueError, IndexError):
            return fallback

    def _add_holiday(self) -> None:
        qd = self.hol_date.date()
        d = date(qd.year(), qd.month(), qd.day())
        if d not in self.holidays:
            self.holidays.append(d)
            self.hol_list.clear()
            for item_d in sorted(self.holidays):
                self.hol_list.addItem(item_d.isoformat())

    def _remove_holiday(self) -> None:
        row = self.hol_list.currentRow()
        if row < 0:
            return
        iso = self.hol_list.item(row).text()
        self.holidays = [d for d in self.holidays if d.isoformat() != iso]
        self.hol_list.takeItem(row)

    def _build_display_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        form = QFormLayout()
        self.timescale_combo = QComboBox()
        for val, lbl in [
            ("week_day", "Week & Day"),
            ("month_week", "Month & Week"),
            ("week_index", "Week Index (W1, W2…)"),
        ]:
            self.timescale_combo.addItem(lbl, val)
        idx = self.timescale_combo.findData(self.settings.timescale_mode)
        self.timescale_combo.setCurrentIndex(max(0, idx))
        form.addRow("Timescale Format:", self.timescale_combo)

        zoom_row = QHBoxLayout()
        self.zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.zoom_slider.setRange(16, 80)
        self.zoom_slider.setValue(self.zoom_px_per_day)
        self.zoom_val_lbl = QLabel(f"{self.zoom_px_per_day} px/day")
        self.zoom_slider.valueChanged.connect(lambda v: self.zoom_val_lbl.setText(f"{v} px/day"))
        zoom_row.addWidget(self.zoom_slider, 1)
        zoom_row.addWidget(self.zoom_val_lbl)
        form.addRow("Timeline Zoom:", zoom_row)
        layout.addLayout(form)

        self.toggle_widgets: Dict[str, QCheckBox] = {}
        toggles = [
            ("show_vertical_grid", "Show vertical timescale gridlines"),
            ("show_horizontal_grid", "Show horizontal row gridlines"),
            ("show_alternating_rows", "Show alternating row shading"),
            ("show_non_working_shading", "Shade weekends & non-working days"),
            ("show_arrows", "Show dependency lines / arrows in Gantt chart"),
            ("show_status_line", "Show status date vertical line"),
            ("show_baseline_bars", "Show baseline ghost bars"),
            ("show_progress_overlay", "Show task completion progress overlay"),
        ]
        for attr, lbl in toggles:
            chk = QCheckBox(lbl)
            chk.setChecked(bool(getattr(self.settings, attr)))
            if attr == "show_arrows":
                chk.toggled.connect(self._on_display_show_arrows_toggled)
            self.toggle_widgets[attr] = chk
            layout.addWidget(chk)

        layout.addStretch()
        return w

    def _build_task_table_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        self.show_proj_summary_chk = QCheckBox("Show Project Summary Task (top-level WBS 0 row)")
        self.show_proj_summary_chk.setChecked(self.settings.show_project_summary_task)
        layout.addWidget(self.show_proj_summary_chk)

        self.table_alt_chk = QCheckBox("Alternate row colors")
        self.table_alt_chk.setChecked(self.settings.show_alternating_rows)
        layout.addWidget(self.table_alt_chk)

        form = QFormLayout()
        self.table_font_combo = QFontComboBox()
        if self.settings.table_font_family:
            self.table_font_combo.setCurrentText(self.settings.table_font_family)
        form.addRow("Font Family:", self.table_font_combo)

        self.table_font_size_spin = QSpinBox()
        self.table_font_size_spin.setRange(8, 20)
        self.table_font_size_spin.setValue(self.settings.table_font_size)
        form.addRow("Font Size (pt):", self.table_font_size_spin)
        layout.addLayout(form)

        pal = get_palette(self.theme)
        fields = [
            ("table_text_color", "Text Color", pal.text),
            ("table_header_bg", "Header Background", pal.surface_alt),
            ("table_header_text_color", "Header Text", pal.muted),
            ("table_row_bg", "Primary Row Color", pal.surface),
            ("table_alternate_row_bg", "Alternate Row Color", pal.surface_alt),
            ("table_summary_row_bg", "Summary Row Color", pal.surface_alt),
        ]
        grid = QGridLayout()
        for row, (attr, label, fallback) in enumerate(fields):
            grid.addWidget(QLabel(label), row, 0)
            swatch = QPushButton()
            swatch.setFixedSize(44, 24)
            swatch.clicked.connect(lambda _=False, a=attr, fb=fallback: self._pick_table_color(a, fb))
            hex_lbl = QLabel()
            clr_btn = QPushButton("Theme")
            clr_btn.setFixedWidth(58)
            clr_btn.clicked.connect(lambda _=False, a=attr, fb=fallback: self._clear_table_color(a, fb))
            self._table_color_swatches[attr] = swatch
            self._table_color_labels[attr] = hex_lbl
            self._update_table_swatch(attr, fallback)
            grid.addWidget(swatch, row, 1)
            grid.addWidget(hex_lbl, row, 2)
            grid.addWidget(clr_btn, row, 3)
        layout.addLayout(grid)
        layout.addStretch()
        return w

    def _update_table_swatch(self, attr: str, fallback: str) -> None:
        val = str(getattr(self.settings, attr, ""))
        effective = val if val else fallback
        self._table_color_swatches[attr].setStyleSheet(
            f"background-color: {effective}; border: 1px solid #888; border-radius: 3px;"
        )
        self._table_color_labels[attr].setText(val.upper() if val else f"Theme ({fallback})")

    def _pick_table_color(self, attr: str, fallback: str) -> None:
        current = QColor(str(getattr(self.settings, attr, "")) or fallback)
        chosen = QColorDialog.getColor(current, self, f"Select color for {attr}")
        if chosen.isValid():
            setattr(self.settings, attr, chosen.name().upper())
            self._update_table_swatch(attr, fallback)

    def _clear_table_color(self, attr: str, fallback: str) -> None:
        setattr(self.settings, attr, "")
        self._update_table_swatch(attr, fallback)

    def _reset_defaults(self) -> None:
        self.settings = FileSettingsConfig()
        pal = get_palette(self.theme)
        for key, _label, pal_attr in BAR_COLOR_FIELDS:
            self._update_swatch(key, getattr(pal, pal_attr))
        for attr, fb in [
            ("table_text_color", pal.text),
            ("table_header_bg", pal.surface_alt),
            ("table_header_text_color", pal.muted),
            ("table_row_bg", pal.surface),
            ("table_alternate_row_bg", pal.surface_alt),
            ("table_summary_row_bg", pal.surface_alt),
        ]:
            self._update_table_swatch(attr, fb)
        self.radius_spin.setValue(self.settings.bar_radius)
        self.height_spin.setValue(self.settings.bar_height)
        self.bar3d_chk.setChecked(self.settings.bar_3d)
        self.bars_show_arrows_chk.setChecked(self.settings.show_arrows)
        self.label_mode_combo.setCurrentIndex(max(0, self.label_mode_combo.findData(self.settings.bar_label_mode)))
        self.unit_combo.setCurrentIndex(max(0, self.unit_combo.findData(self.settings.duration_unit)))
        self.row_height_spin.setValue(self.settings.row_height)
        self.timescale_combo.setCurrentIndex(max(0, self.timescale_combo.findData(self.settings.timescale_mode)))
        self.hpd_spin.setValue(self.settings.hours_per_day)
        self.dpw_spin.setValue(self.settings.days_per_week)
        self.show_proj_summary_chk.setChecked(self.settings.show_project_summary_task)
        self.table_alt_chk.setChecked(self.settings.show_alternating_rows)
        self.table_font_size_spin.setValue(self.settings.table_font_size)
        for idx, chk in self._weekday_checks.items():
            chk.setChecked(idx in self.settings.working_weekdays)
        for attr, chk in self.toggle_widgets.items():
            chk.setChecked(bool(getattr(self.settings, attr)))
        self._populate_column_list([cid for cid, _, vis in ALL_COLUMNS if vis])
        self._sync_col_move_buttons(self.col_list.currentRow())
        self._sync_preview()

    def _apply_and_accept(self) -> None:
        self.settings.bar_radius = self.radius_spin.value()
        self.settings.bar_height = self.height_spin.value()
        self.settings.bar_3d = self.bar3d_chk.isChecked()
        self.settings.bar_label_mode = str(self.label_mode_combo.currentData())
        self.settings.duration_unit = str(self.unit_combo.currentData())
        self.settings.row_height = self.row_height_spin.value()
        self.settings.timescale_mode = str(self.timescale_combo.currentData())
        self.zoom_px_per_day = self.zoom_slider.value()

        selected_cols: List[str] = []
        for i in range(self.col_list.count()):
            item = self.col_list.item(i)
            cid = str(item.data(Qt.ItemDataRole.UserRole))
            if cid in ALWAYS_VISIBLE_COLUMN_IDS or item.checkState() == Qt.CheckState.Checked:
                selected_cols.append(cid)
        self.settings.visible_columns = normalize_visible_columns(selected_cols)

        self.settings.hours_per_day = float(self.hpd_spin.value())
        self.settings.days_per_week = int(self.dpw_spin.value())
        chosen_days = [idx for idx, chk in self._weekday_checks.items() if chk.isChecked()]
        self.settings.working_weekdays = chosen_days or [0, 1, 2, 3, 4]
        self.settings.morning_start = self.m_start.time().toString("HH:mm")
        self.settings.morning_end = self.m_end.time().toString("HH:mm")
        self.settings.afternoon_start = self.a_start.time().toString("HH:mm")
        self.settings.afternoon_end = self.a_end.time().toString("HH:mm")

        for attr, chk in self.toggle_widgets.items():
            setattr(self.settings, attr, chk.isChecked())
        self.settings.show_arrows = self.bars_show_arrows_chk.isChecked()

        # Task Table settings (keep alternating row toggle synced between both tabs)
        self.settings.show_project_summary_task = self.show_proj_summary_chk.isChecked()
        self.settings.show_alternating_rows = self.table_alt_chk.isChecked()
        self.settings.table_font_family = self.table_font_combo.currentFont().family()
        self.settings.table_font_size = self.table_font_size_spin.value()

        sd = self.start_edit.date()
        self.project_start = date(sd.year(), sd.month(), sd.day())
        st = self.status_edit.date()
        self.project_status = date(st.year(), st.month(), st.day())
        self.accept()
