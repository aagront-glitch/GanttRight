"""Custom QPainter Gantt Chart widget with timescales, summary brackets, true-hue 3D bars, and clean arrow layering."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QKeyEvent, QLinearGradient, QMouseEvent, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from ..core.models import ConstraintType, LinkType, Project, Task
from ..io.config_store import FileSettingsConfig, format_duration_minutes
from .themes import get_palette


class GanttChartWidget(QWidget):
    """Crisp custom-painted Gantt timeline aligned pixel-for-pixel with the task table."""

    task_selected = pyqtSignal(int)
    link_requested = pyqtSignal(int, int, str)  # pred_id, succ_id, link_type
    duration_resized = pyqtSignal(int, int)  # task_id, new_duration_minutes
    bar_moved = pyqtSignal(int, str, object, int)  # task_id, constraint_type_val, constraint_dt, new_dur_mins_or_-1
    progress_dragged = pyqtSignal(int, int)  # task_id, new_percent

    HEADER_HEIGHT = 44
    LEFT_PAD = 12.0

    def __init__(
        self,
        project: Project,
        theme: str = "colorful",
        file_settings: Optional[FileSettingsConfig] = None,
    ) -> None:
        super().__init__()
        self.project = project
        self.theme = theme
        self.file_settings = file_settings or FileSettingsConfig()
        self.px_per_day = 34
        self.show_critical = True
        self.selected_task_id: Optional[int] = None
        self._bar_rects: Dict[int, QRectF] = {}
        self._hovered_task_id: Optional[int] = None
        self._drag_source_id: Optional[int] = None
        self._drag_mode: Optional[str] = None  # "resize_end" | "resize_start" | "move" | "progress" | "link"
        self._drag_pos: Optional[QPointF] = None
        self._drag_start_x: float = 0.0
        self._orig_rect: Optional[QRectF] = None
        self._orig_start_dt: Optional[datetime] = None
        self._orig_finish_dt: Optional[datetime] = None
        self._orig_dur_mins: int = 0
        self._orig_pct: int = 0
        self._cur_rect: Optional[QRectF] = None
        self._cur_start_dt: Optional[datetime] = None
        self._cur_finish_dt: Optional[datetime] = None
        self._cur_dur_mins: int = 0
        self._cur_pct: int = 0
        self._last_origin: Optional[datetime] = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._update_size()

    @property
    def row_height(self) -> int:
        return max(26, min(44, int(self.file_settings.row_height)))

    def set_project(self, project: Project) -> None:
        self.project = project
        self._update_size()
        self.update()

    def set_file_settings(self, file_settings: FileSettingsConfig) -> None:
        self.file_settings = file_settings
        self._update_size()
        self.update()

    def set_zoom(self, px_per_day: int) -> None:
        self.px_per_day = max(14, min(90, px_per_day))
        self._update_size()
        self.update()

    def _color(self, key: str, fallback: str) -> QColor:
        override = self.file_settings.bar_colors.get(key, "")
        c = QColor(override) if override else QColor(fallback)
        return c if c.isValid() else QColor(fallback)

    def _date_bounds(self) -> Tuple[datetime, datetime]:
        starts = [t.early_start for t in self.project.tasks if t.early_start]
        finishes = [t.early_finish for t in self.project.tasks if t.early_finish]
        start = min(starts, default=self.project.start_date) - timedelta(days=1)
        end = max(finishes, default=self.project.start_date + timedelta(days=14)) + timedelta(days=8)
        start = start.replace(hour=0, minute=0, second=0, microsecond=0)
        end = end.replace(hour=23, minute=59, second=0, microsecond=0)
        return start, end

    def _x_for_dt(self, dt: datetime, origin: datetime) -> float:
        days = (dt - origin).total_seconds() / 86400.0
        return self.LEFT_PAD + days * self.px_per_day

    def _update_size(self) -> None:
        origin, end = self._date_bounds()
        total_days = max(21, int((end - origin).days) + 2)
        offset = 1 if self.file_settings.show_project_summary_task else 0
        width = max(720, int(total_days * self.px_per_day) + 120)
        height = max(360, self.HEADER_HEIGHT + (len(self.project.tasks) + offset) * self.row_height + 24)
        self.setMinimumSize(width, height)

    def _task_label(self, task: Task) -> str:
        mode = self.file_settings.bar_label_mode
        if mode == "none":
            return ""
        if mode == "duration":
            return format_duration_minutes(
                task.effective_duration_minutes(),
                self.file_settings.duration_unit,
                self.file_settings.hours_per_day,
                self.file_settings.days_per_week,
            )
        if mode == "percent":
            return f"{task.percent_complete}%"
        if mode == "resources":
            names = []
            for asn in self.project.task_assignments(task.id):
                res = self.project.get_resource(asn.resource_id)
                if res:
                    names.append(res.initials or res.name)
            return ", ".join(names) if names else task.name
        return task.name

    def _draw_label_pill(
        self,
        p: QPainter,
        x: float,
        cy: float,
        text: str,
        fg: QColor,
        bg: QColor,
    ) -> None:
        if not text:
            return
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(text)
        th = fm.height()
        bg_c = QColor(bg)
        bg_c.setAlpha(215)
        p.fillRect(QRectF(x - 2.0, cy - th / 2.0, tw + 4.0, th), bg_c)
        p.setPen(fg)
        p.drawText(QPointF(x, cy + fm.ascent() / 2.0 - 1.5), text)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = get_palette(self.theme)
        fs = self.file_settings
        origin, end = self._date_bounds()
        total_days = int((end - origin).days) + 2
        working_days = set(fs.working_weekdays)
        holidays = set(self.project.custom_holidays)
        rh = self.row_height
        surface_c = QColor(pal.surface)
        border_c = QColor(pal.border)

        p.fillRect(self.rect(), surface_c)

        # Header band background (matches web tokens.surfaceAlt)
        p.fillRect(QRectF(0, 0, self.width(), self.HEADER_HEIGHT), QColor(pal.surface_alt))

        # Non-working day shading, vertical gridlines, and timescale labels
        top_font = QFont(self.font())
        top_font.setPointSizeF(9.5)
        top_font.setBold(True)
        sub_font = QFont(self.font())
        sub_font.setPointSizeF(8.5)

        cur = origin
        week_num = 1
        for day_idx in range(total_days):
            x = self.LEFT_PAD + day_idx * self.px_per_day
            is_non_working = (cur.weekday() not in working_days) or (cur.date() in holidays)
            is_week_start = cur.weekday() == 0 or day_idx == 0

            if fs.show_non_working_shading and is_non_working:
                wk_c = QColor(pal.weekend_bg)
                wk_c.setAlpha(140)
                p.fillRect(QRectF(x, self.HEADER_HEIGHT, self.px_per_day, self.height()), wk_c)
            if fs.show_vertical_grid:
                gc = QColor(pal.border)
                gc.setAlpha(230 if is_week_start else 102)
                p.setPen(QPen(gc, 0.9))
                p.drawLine(QPointF(x, self.HEADER_HEIGHT), QPointF(x, self.height()))

            if fs.timescale_mode == "month_week":
                if cur.day == 1 or day_idx == 0:
                    p.setFont(top_font)
                    p.setPen(QColor(pal.text))
                    p.drawText(QRectF(x + 4, 3, 130, 18), Qt.AlignmentFlag.AlignLeft, cur.strftime("%B %Y"))
                if cur.weekday() == 0:
                    p.setFont(sub_font)
                    p.setPen(QColor(pal.muted))
                    p.drawText(QRectF(x + 2, 23, 70, 18), Qt.AlignmentFlag.AlignLeft, f"W{cur.isocalendar().week}")
            elif fs.timescale_mode == "week_index":
                if is_week_start:
                    p.setFont(top_font)
                    p.setPen(QColor(pal.text))
                    p.drawText(QRectF(x + 4, 3, 100, 18), Qt.AlignmentFlag.AlignLeft, f"W{week_num}")
                    week_num += 1
                if self.px_per_day >= 22:
                    p.setFont(sub_font)
                    p.setPen(QColor(pal.muted))
                    p.drawText(
                        QRectF(x, 23, self.px_per_day, 18),
                        Qt.AlignmentFlag.AlignCenter,
                        f"D{day_idx + 1}",
                    )
            else:
                if is_week_start:
                    p.setFont(top_font)
                    p.setPen(QColor(pal.text))
                    p.drawText(QRectF(x + 4, 3, 120, 18), Qt.AlignmentFlag.AlignLeft, cur.strftime("%b %d"))
                if self.px_per_day >= 22:
                    p.setFont(sub_font)
                    p.setPen(QColor(pal.muted))
                    p.drawText(
                        QRectF(x, 23, self.px_per_day, 18),
                        Qt.AlignmentFlag.AlignCenter,
                        cur.strftime("%d"),
                    )
            cur += timedelta(days=1)

        # Header bottom border
        p.setPen(QPen(border_c, 1.0))
        p.drawLine(QPointF(0, self.HEADER_HEIGHT), QPointF(self.width(), self.HEADER_HEIGHT))

        task_base_color = self._color("task_bar", pal.task_bar)
        crit_base_color = self._color("critical_bar", pal.critical)
        sum_base_color = self._color("summary_bar", pal.summary_bar)
        ms_base_color = self._color("milestone", pal.critical)
        base_bar_color = self._color("baseline_bar", "#64748B")
        custom_prog_color = fs.bar_colors.get("progress_fill", "")

        # Optional Project Summary Task top row
        summary_offset = 1 if fs.show_project_summary_task else 0
        if fs.show_project_summary_task:
            sy = self.HEADER_HEIGHT
            sum_bg = QColor(fs.table_summary_row_bg) if fs.table_summary_row_bg else QColor(pal.surface_alt)
            sum_bg.setAlpha(190)
            p.fillRect(QRectF(0, sy, self.width(), rh), sum_bg)
            if fs.show_horizontal_grid:
                hc = QColor(pal.border)
                hc.setAlpha(180)
                p.setPen(QPen(hc, 0.9))
                p.drawLine(QPointF(0, sy + rh), QPointF(self.width(), sy + rh))

        # Horizontal row stripes
        for row, task in enumerate(self.project.tasks):
            y = self.HEADER_HEIGHT + (row + summary_offset) * rh
            if task.id == self.selected_task_id:
                sel_c = QColor(pal.hover)
                sel_c.setAlpha(240)
                p.fillRect(QRectF(0, y, self.width(), rh), sel_c)
            elif task.summary and fs.table_summary_row_bg:
                c = QColor(fs.table_summary_row_bg)
                c.setAlpha(140)
                p.fillRect(QRectF(0, y, self.width(), rh), c)
            elif fs.show_alternating_rows and row % 2 == 1:
                alt = QColor(fs.table_alternate_row_bg) if fs.table_alternate_row_bg else QColor(pal.surface_alt)
                alt.setAlpha(140 if fs.table_alternate_row_bg else 115)
                p.fillRect(QRectF(0, y, self.width(), rh), alt)
            elif fs.table_row_bg:
                base_bg = QColor(fs.table_row_bg)
                base_bg.setAlpha(120)
                p.fillRect(QRectF(0, y, self.width(), rh), base_bg)

            if fs.show_horizontal_grid:
                hc = QColor(pal.border)
                hc.setAlpha(128)
                p.setPen(QPen(hc, 0.8))
                p.drawLine(QPointF(0, y + rh), QPointF(self.width(), y + rh))

        # Status date vertical line
        if fs.show_status_line and self.project.status_date:
            sx = self._x_for_dt(self.project.status_date, origin)
            pen = QPen(self._color("status_line", pal.status_line), 1.6, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(QPointF(sx, self.HEADER_HEIGHT), QPointF(sx, self.height()))

        # Pass 1: Precompute bar geometry for every task
        self._last_origin = origin
        self._bar_rects.clear()
        labels_to_draw: List[Tuple[float, float, str]] = []
        bar_h = min(float(fs.bar_height), max(12.0, rh - 6.0))
        radius = min(float(fs.bar_radius), bar_h / 2.0)

        for row, task in enumerate(self.project.tasks):
            if task.early_start is None or task.early_finish is None:
                continue
            y = self.HEADER_HEIGHT + (row + summary_offset) * rh
            cy = y + rh / 2.0
            x1 = self._x_for_dt(task.early_start, origin)
            x2 = self._x_for_dt(task.early_finish, origin)
            if task.milestone:
                r = 7.0
                self._bar_rects[task.id] = QRectF(x1 - r, cy - r, r * 2, r * 2)
            elif task.summary:
                self._bar_rects[task.id] = QRectF(x1, cy - 6.0, max(8.0, x2 - x1), 6.0)
            else:
                width = max(14.0, x2 - x1)
                self._bar_rects[task.id] = QRectF(x1, cy - bar_h / 2.0, width, bar_h)

        # Pass 2: Draw dependency arrows BEHIND bars and labels
        if fs.show_arrows:
            norm_arrow = self._color("dependency_arrow", pal.muted)
            crit_arrow = self._color("critical_arrow", pal.critical)
            for task in self.project.tasks:
                succ_rect = self._bar_rects.get(task.id)
                if not succ_rect:
                    continue
                for dep in task.dependencies:
                    pred_rect = self._bar_rects.get(dep.predecessor_id)
                    if not pred_rect:
                        continue
                    is_crit = self.show_critical and task.critical
                    arrow_c = crit_arrow if is_crit else norm_arrow
                    p.setPen(QPen(arrow_c, 1.45 if is_crit else 1.1))
                    p.setBrush(QBrush(arrow_c))
                    sx = pred_rect.left() if dep.link_type in (LinkType.SS, LinkType.SF) else pred_rect.right()
                    sy = pred_rect.center().y()
                    tx = succ_rect.right() if dep.link_type in (LinkType.FF, LinkType.SF) else succ_rect.left()
                    ty = succ_rect.center().y()
                    mid_x = max(sx + 10.0, tx - 10.0) if dep.link_type == LinkType.FS else sx + 12.0
                    p.drawLine(QPointF(sx, sy), QPointF(mid_x, sy))
                    p.drawLine(QPointF(mid_x, sy), QPointF(mid_x, ty))
                    p.drawLine(QPointF(mid_x, ty), QPointF(tx, ty))
                    direction = -1.0 if tx < mid_x else 1.0
                    p.drawPolygon(QPolygonF([
                        QPointF(tx, ty),
                        QPointF(tx - 5.5 * direction, ty - 3.2),
                        QPointF(tx - 5.5 * direction, ty + 3.2),
                    ]))

        # Optional Project Summary bracket bar
        if fs.show_project_summary_task:
            starts = [t.early_start for t in self.project.tasks if t.early_start]
            finishes = [t.early_finish for t in self.project.tasks if t.early_finish]
            if starts and finishes:
                sy = self.HEADER_HEIGHT
                pcy = sy + rh / 2.0
                px1 = self._x_for_dt(min(starts), origin)
                px2 = max(px1 + 10.0, self._x_for_dt(max(finishes), origin))
                p.setBrush(QBrush(sum_base_color))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(QRectF(px1, pcy - 6.0, px2 - px1, 6.0), 1.0, 1.0)
                p.drawPolygon(QPolygonF([QPointF(px1, pcy), QPointF(px1 + 5.5, pcy), QPointF(px1, pcy + 6.5)]))
                p.drawPolygon(QPolygonF([QPointF(px2, pcy), QPointF(px2 - 5.5, pcy), QPointF(px2, pcy + 6.5)]))

        # Pass 3: Draw bars, summary brackets, baselines, and milestone diamonds
        tooltip_info: Optional[Tuple[QRectF, str]] = None
        for row, task in enumerate(self.project.tasks):
            base_rect = self._bar_rects.get(task.id)
            if base_rect is None or task.early_start is None or task.early_finish is None:
                continue
            is_dragging_this = (
                self._drag_source_id == task.id
                and self._drag_mode in ("resize_end", "resize_start", "move", "progress")
            )
            rect = (
                self._cur_rect
                if (is_dragging_this and self._drag_mode in ("resize_end", "resize_start", "move") and self._cur_rect is not None)
                else base_rect
            )
            disp_pct = (
                self._cur_pct
                if (is_dragging_this and self._drag_mode == "progress")
                else task.percent_complete
            )
            disp_start = (
                self._cur_start_dt
                if (is_dragging_this and self._cur_start_dt is not None)
                else task.early_start
            )
            disp_finish = (
                self._cur_finish_dt
                if (is_dragging_this and self._cur_finish_dt is not None)
                else task.early_finish
            )
            disp_dur_mins = (
                self._cur_dur_mins
                if (is_dragging_this and self._drag_mode in ("resize_end", "resize_start"))
                else task.effective_duration_minutes()
            )
            is_hot = (
                task.id == self._hovered_task_id
                or task.id == self.selected_task_id
                or is_dragging_this
                or (self._drag_mode == "link" and self._drag_source_id == task.id)
            )
            y = self.HEADER_HEIGHT + (row + summary_offset) * rh
            cy = y + rh / 2.0
            is_crit = self.show_critical and task.critical
            bar_color = crit_base_color if is_crit else task_base_color

            # Ghost outline showing original bar position/width while dragging
            if is_dragging_this and self._drag_mode in ("resize_end", "resize_start", "move"):
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(pal.muted), 1.2, Qt.PenStyle.DashLine))
                if task.milestone:
                    gcx = base_rect.center().x()
                    gr = 7.0
                    p.drawPolygon(QPolygonF([
                        QPointF(gcx, cy - gr),
                        QPointF(gcx + gr, cy),
                        QPointF(gcx, cy + gr),
                        QPointF(gcx - gr, cy),
                    ]))
                else:
                    p.drawRoundedRect(base_rect, radius, radius)

            # Optional baseline ghost bar (active slot 0..9)
            if fs.show_baseline_bars and not task.milestone and not task.summary:
                slot = self.project.active_baseline_slot
                rec = self.project.baselines.get(slot)
                snap = rec.tasks.get(task.id) if rec else None
                b_start = snap.start if snap else (task.baseline_start if slot == 0 else None)
                b_finish = snap.finish if snap else (task.baseline_finish if slot == 0 else None)
                if b_start and b_finish:
                    bx1 = self._x_for_dt(b_start, origin)
                    bx2 = self._x_for_dt(b_finish, origin)
                    p.setBrush(QBrush(base_bar_color))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(QRectF(bx1, y + rh - 5.5, max(8.0, bx2 - bx1), 3.6), 1.8, 1.8)

            if task.milestone:
                cx = rect.center().x()
                r = 7.0
                poly = QPolygonF([
                    QPointF(cx, cy - r),
                    QPointF(cx + r, cy),
                    QPointF(cx, cy + r),
                    QPointF(cx - r, cy),
                ])
                p.setBrush(QBrush(crit_base_color if is_crit else ms_base_color))
                if is_dragging_this:
                    p.setPen(QPen(QColor(pal.accent), 1.8))
                else:
                    p.setPen(Qt.PenStyle.NoPen)
                p.drawPolygon(poly)
                if is_hot and not task.summary:
                    dot_center = self._link_dot_center(task, rect)
                    p.setBrush(QBrush(QColor(pal.surface)))
                    p.setPen(QPen(QColor(pal.accent), 1.6))
                    p.drawEllipse(dot_center, 4.2, 4.2)
                if fs.bar_label_mode != "none":
                    labels_to_draw.append((cx + (22.0 if is_hot else 12.0), cy, disp_start.strftime("%b %d")))
            elif task.summary:
                # Preserved flat summary bracket geometry
                p.setBrush(QBrush(sum_base_color))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(rect, 1.0, 1.0)
                by = rect.bottom()
                p.drawPolygon(QPolygonF([QPointF(rect.left(), by), QPointF(rect.left() + 5.0, by), QPointF(rect.left(), by + 6.0)]))
                p.drawPolygon(QPolygonF([QPointF(rect.right(), by), QPointF(rect.right() - 5.0, by), QPointF(rect.right(), by + 6.0)]))
            else:
                width = rect.width()
                if fs.bar_3d:
                    # Soft grounded drop shadow
                    p.setBrush(QBrush(QColor(0, 0, 0, 56)))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(rect.translated(0.0, 1.4), radius, radius)

                    # Pure base color fill (prevents HSL/lighter() hue shifts like crimson -> orange)
                    p.setBrush(QBrush(bar_color))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(rect, radius, radius)

                    # Translucent 3D overlay shading matching web SVG gradient
                    shade_grad = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.bottom())
                    shade_grad.setColorAt(0.0, QColor(255, 255, 255, 82))
                    shade_grad.setColorAt(0.32, QColor(255, 255, 255, 30))
                    shade_grad.setColorAt(0.55, QColor(0, 0, 0, 5))
                    shade_grad.setColorAt(1.0, QColor(0, 0, 0, 82))
                    p.setBrush(QBrush(shade_grad))
                    p.setPen(QPen(QColor(pal.accent) if is_dragging_this else QColor(0, 0, 0, 62), 1.8 if is_dragging_this else 0.7))
                    p.drawRoundedRect(rect, radius, radius)

                    # Top specular gloss highlight capsule
                    if width > 16.0:
                        gloss_rect = QRectF(
                            rect.left() + 2.0,
                            rect.top() + 1.4,
                            width - 4.0,
                            min(6.2, rect.height() * 0.34),
                        )
                        gloss_grad = QLinearGradient(
                            gloss_rect.left(),
                            gloss_rect.top(),
                            gloss_rect.left(),
                            gloss_rect.bottom(),
                        )
                        gloss_grad.setColorAt(0.0, QColor(255, 255, 255, 122))
                        gloss_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
                        p.setBrush(QBrush(gloss_grad))
                        p.setPen(Qt.PenStyle.NoPen)
                        p.drawRoundedRect(gloss_rect, max(2.0, radius - 2.0), max(2.0, radius - 2.0))

                    # Subtle inner rim highlight
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.setPen(QPen(QColor(255, 255, 255, 58), 0.65))
                    p.drawRoundedRect(
                        rect.adjusted(0.8, 0.8, -0.8, -0.8),
                        max(2.0, radius - 0.8),
                        max(2.0, radius - 0.8),
                    )
                else:
                    p.setBrush(QBrush(bar_color))
                    p.setPen(QPen(QColor(pal.accent) if is_dragging_this else QColor(0, 0, 0, 48), 1.8 if is_dragging_this else 0.7))
                    p.drawRoundedRect(rect, radius, radius)

                # Progress overlay bar
                if fs.show_progress_overlay and disp_pct > 0:
                    pw = max(6.0, (width - 4.0) * (min(100, disp_pct) / 100.0))
                    prog_rect = QRectF(rect.left() + 2.0, rect.bottom() - 6.8, pw, 4.6)
                    if custom_prog_color and QColor(custom_prog_color).isValid():
                        p.setBrush(QBrush(QColor(custom_prog_color)))
                    else:
                        prog_grad = QLinearGradient(
                            prog_rect.left(),
                            prog_rect.top(),
                            prog_rect.left(),
                            prog_rect.bottom(),
                        )
                        prog_grad.setColorAt(0.0, QColor(0, 0, 0, 72))
                        prog_grad.setColorAt(0.5, QColor(0, 0, 0, 118))
                        prog_grad.setColorAt(1.0, QColor(0, 0, 0, 158))
                        p.setBrush(QBrush(prog_grad))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(prog_rect, 2.3, 2.3)

                # Interactive hover/selected handles: resize edge grips, progress thumb, link dot
                if is_hot:
                    if width >= 22.0:
                        grip_pen = QPen(QColor(255, 255, 255, 210), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
                        p.setPen(grip_pen)
                        gy1 = rect.top() + 5.0
                        gy2 = rect.bottom() - 5.0
                        p.drawLine(QPointF(rect.left() + 4.0, gy1), QPointF(rect.left() + 4.0, gy2))
                        p.drawLine(QPointF(rect.right() - 4.0, gy1), QPointF(rect.right() - 4.0, gy2))

                    if fs.show_progress_overlay:
                        tip_x = self._progress_tip_x(rect, disp_pct)
                        ty = rect.bottom() + 1.0
                        p.setBrush(QBrush(QColor(pal.accent) if self._drag_mode == "progress" and is_dragging_this else QColor("#FFFFFF")))
                        p.setPen(QPen(QColor(0, 0, 0, 140), 0.9))
                        p.drawPolygon(QPolygonF([
                            QPointF(tip_x, ty - 1.5),
                            QPointF(tip_x - 4.5, ty + 5.5),
                            QPointF(tip_x + 4.5, ty + 5.5),
                        ]))

                    dot_center = self._link_dot_center(task, rect)
                    p.setBrush(QBrush(QColor(pal.surface)))
                    p.setPen(QPen(QColor(pal.accent), 1.6))
                    p.drawEllipse(dot_center, 4.2, 4.2)

                lbl = self._task_label(task)
                if lbl:
                    labels_to_draw.append((rect.right() + (18.0 if is_hot else 7.0), cy, lbl))

            # Build live drag tooltip text
            if is_dragging_this:
                dur_str = format_duration_minutes(
                    max(0, disp_dur_mins),
                    fs.duration_unit,
                    fs.hours_per_day,
                    fs.days_per_week,
                )
                if self._drag_mode == "resize_end":
                    txt = f"Duration: {dur_str} · Finish: {disp_finish.strftime('%b %d')}"
                elif self._drag_mode == "resize_start":
                    txt = f"Start: {disp_start.strftime('%b %d')} · Duration: {dur_str}"
                elif self._drag_mode == "move":
                    if task.milestone:
                        txt = f"Milestone: {disp_start.strftime('%b %d')}"
                    else:
                        txt = f"Start: {disp_start.strftime('%b %d')} → Finish: {disp_finish.strftime('%b %d')}"
                elif self._drag_mode == "progress":
                    txt = f"Progress: {disp_pct}%"
                else:
                    txt = ""
                if txt:
                    tooltip_info = (rect, txt)

        # Pass 4: Draw text labels LAST with subtle background mask so arrows never cut across text
        lbl_font = QFont(self.font())
        lbl_font.setPointSizeF(8.8)
        p.setFont(lbl_font)
        lbl_fg = QColor(pal.muted)
        for lx, ly, text in labels_to_draw:
            self._draw_label_pill(p, lx, ly, text, lbl_fg, surface_c)

        # Active drag-to-link preview line
        if self._drag_mode == "link" and self._drag_source_id is not None and self._drag_pos is not None:
            src_task = self.project.get_task(self._drag_source_id)
            src_rect = self._bar_rects.get(self._drag_source_id)
            if src_task and src_rect:
                origin_pt = self._link_dot_center(src_task, src_rect)
                p.setPen(QPen(QColor(pal.accent), 1.8, Qt.PenStyle.DashLine))
                p.drawLine(origin_pt, self._drag_pos)

        # Live floating tooltip pill during active drag
        if tooltip_info is not None:
            t_rect, t_text = tooltip_info
            tip_font = QFont(self.font())
            tip_font.setPointSizeF(8.4)
            tip_font.setBold(True)
            p.setFont(tip_font)
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(t_text) + 16.0
            th = fm.height() + 8.0
            tx = max(6.0, min(self.width() - tw - 6.0, t_rect.center().x() - tw / 2.0))
            ty = max(4.0, t_rect.top() - th - 7.0)
            pill = QRectF(tx, ty, tw, th)
            p.setBrush(QBrush(QColor(15, 23, 42, 235)))
            p.setPen(QPen(QColor(pal.accent), 1.1))
            p.drawRoundedRect(pill, 6.0, 6.0)
            p.setPen(QColor("#F8FAFC"))
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, t_text)

    def _link_dot_center(self, task: Task, rect: QRectF) -> QPointF:
        if task.milestone:
            return QPointF(rect.center().x() + 14.0, rect.center().y())
        return QPointF(rect.right() + 10.0, rect.center().y())

    def _progress_tip_x(self, rect: QRectF, percent: int) -> float:
        inner_w = max(0.0, rect.width() - 4.0)
        return rect.left() + 2.0 + inner_w * (max(0, min(100, percent)) / 100.0)

    def _hit_task(self, pos: QPointF) -> Optional[int]:
        for tid, rect in self._bar_rects.items():
            if rect.adjusted(-4, -4, 4, 4).contains(pos):
                return tid
        return None

    def _hit_zone(self, pos: QPointF) -> Tuple[Optional[int], Optional[str]]:
        """Return (task_id, zone) where zone is link|progress|resize_start|resize_end|move|select."""
        # 1. Hover/selected link connector dot (highest priority)
        for tid, rect in self._bar_rects.items():
            if tid not in (self._hovered_task_id, self.selected_task_id):
                continue
            task = self.project.get_task(tid)
            if task is None or task.summary:
                continue
            dot = self._link_dot_center(task, rect)
            if (pos.x() - dot.x()) ** 2 + (pos.y() - dot.y()) ** 2 <= 7.5 ** 2:
                return tid, "link"

        # 2. Progress drag triangle thumb (hovered/selected normal bars)
        if self.file_settings.show_progress_overlay:
            for tid, rect in self._bar_rects.items():
                if tid not in (self._hovered_task_id, self.selected_task_id):
                    continue
                task = self.project.get_task(tid)
                if task is None or task.summary or task.milestone:
                    continue
                tip_x = self._progress_tip_x(rect, task.percent_complete)
                thumb_rect = QRectF(tip_x - 7.0, rect.bottom() - 2.0, 14.0, 12.0)
                if thumb_rect.contains(pos):
                    return tid, "progress"

        # 3-5. Left edge, right edge, or bar body
        for tid, rect in self._bar_rects.items():
            task = self.project.get_task(tid)
            if task is None:
                continue
            if not rect.adjusted(-5, -4, 5, 4).contains(pos):
                continue
            if task.summary:
                return tid, "select"
            if task.milestone:
                return tid, "move"
            if pos.x() <= rect.left() + 6.0:
                return tid, "resize_start"
            if pos.x() >= rect.right() - 6.0:
                return tid, "resize_end"
            return tid, "move"

        return None, None

    def _compute_predecessor_min_start(self, task: Task) -> Optional[datetime]:
        min_dt: Optional[datetime] = None
        for dep in task.dependencies:
            pred = self.project.get_task(dep.predecessor_id)
            if pred is None:
                continue
            ref = pred.early_start if dep.link_type in (LinkType.SS, LinkType.SF) else pred.early_finish
            if ref is not None and (min_dt is None or ref > min_dt):
                min_dt = ref
        return min_dt

    def _shift_working_dt(self, base_dt: datetime, delta_days: float) -> datetime:
        mpd = max(60, int(self.project.minutes_per_day))
        mins = int(round(delta_days * mpd))
        cal = self.project.calendars.get(self.project.default_calendar_id)
        if cal is not None:
            try:
                return cal.add_working_minutes(base_dt, mins)
            except ValueError:
                pass
        return base_dt + timedelta(days=delta_days)

    def _cancel_drag(self) -> None:
        self._drag_source_id = None
        self._drag_mode = None
        self._drag_pos = None
        self._orig_rect = None
        self._orig_start_dt = None
        self._orig_finish_dt = None
        self._cur_rect = None
        self._cur_start_dt = None
        self._cur_finish_dt = None
        self.unsetCursor()
        self.update()

    def _apply_hover_cursor(self, zone: Optional[str]) -> None:
        if zone in ("resize_start", "resize_end", "progress"):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif zone == "move":
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        elif zone == "link":
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.unsetCursor()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape and self._drag_mode is not None:
            self._cancel_drag()
            event.accept()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position()
        hit, zone = self._hit_zone(pos)
        if hit is not None:
            self.setFocus()
            self.selected_task_id = hit
            self.task_selected.emit(hit)
            task = self.project.get_task(hit)
            rect = self._bar_rects.get(hit)
            if zone in ("link", "progress", "resize_start", "resize_end", "move") and task and rect:
                self._drag_source_id = hit
                self._drag_mode = zone
                self._drag_pos = pos
                self._drag_start_x = pos.x()
                self._orig_rect = QRectF(rect)
                self._cur_rect = QRectF(rect)
                self._orig_start_dt = task.early_start
                self._orig_finish_dt = task.early_finish
                self._cur_start_dt = task.early_start
                self._cur_finish_dt = task.early_finish
                self._orig_dur_mins = max(0, task.effective_duration_minutes())
                self._cur_dur_mins = self._orig_dur_mins
                self._orig_pct = int(task.percent_complete)
                self._cur_pct = self._orig_pct
                if zone == "move":
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
                elif zone in ("resize_start", "resize_end", "progress"):
                    self.setCursor(Qt.CursorShape.SizeHorCursor)
                elif zone == "link":
                    self.setCursor(Qt.CursorShape.CrossCursor)
            self.update()
            return
        offset = 1 if self.file_settings.show_project_summary_task else 0
        row = int((pos.y() - self.HEADER_HEIGHT) // self.row_height) - offset
        if 0 <= row < len(self.project.tasks):
            tid = self.project.tasks[row].id
            self.selected_task_id = tid
            self.task_selected.emit(tid)
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        pos = event.position()
        if self._drag_mode is None:
            hit, zone = self._hit_zone(pos)
            changed = hit != self._hovered_task_id
            self._hovered_task_id = hit
            self._apply_hover_cursor(zone)
            if changed:
                self.update()
            return

        self._drag_pos = pos
        if self._drag_mode == "link":
            self.update()
            return

        task = self.project.get_task(self._drag_source_id) if self._drag_source_id is not None else None
        if task is None or self._orig_rect is None or self._orig_start_dt is None or self._orig_finish_dt is None:
            return

        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        mpd = max(60, int(self.project.minutes_per_day))
        step_days = 0.25 if shift else 0.5
        min_mins = int(round(step_days * mpd))
        dx = pos.x() - self._drag_start_x
        raw_days = dx / max(1.0, float(self.px_per_day))
        snapped_days = round(raw_days / step_days) * step_days
        origin = self._last_origin

        if self._drag_mode == "resize_end":
            new_dur_mins = max(min_mins, self._orig_dur_mins + int(round(snapped_days * mpd)))
            new_finish = self._shift_working_dt(self._orig_start_dt, new_dur_mins / mpd)
            self._cur_dur_mins = new_dur_mins
            self._cur_start_dt = self._orig_start_dt
            self._cur_finish_dt = new_finish
            if origin is not None:
                x2 = self._x_for_dt(new_finish, origin)
                self._cur_rect = QRectF(
                    self._orig_rect.left(),
                    self._orig_rect.top(),
                    max(14.0, x2 - self._orig_rect.left()),
                    self._orig_rect.height(),
                )
        elif self._drag_mode == "resize_start":
            max_shift_days = max(0.0, (self._orig_dur_mins - min_mins) / mpd)
            clamped_days = min(max_shift_days, snapped_days)
            new_start = self._shift_working_dt(self._orig_start_dt, clamped_days)
            new_dur_mins = max(min_mins, self._orig_dur_mins - int(round(clamped_days * mpd)))
            self._cur_start_dt = new_start
            self._cur_finish_dt = self._orig_finish_dt
            self._cur_dur_mins = new_dur_mins
            if origin is not None:
                x1 = self._x_for_dt(new_start, origin)
                right = self._orig_rect.right()
                new_left = min(right - 14.0, x1)
                self._cur_rect = QRectF(new_left, self._orig_rect.top(), max(14.0, right - new_left), self._orig_rect.height())
        elif self._drag_mode == "move":
            new_start = self._shift_working_dt(self._orig_start_dt, snapped_days)
            new_finish = (
                new_start
                if task.milestone
                else self._shift_working_dt(new_start, self._orig_dur_mins / mpd)
            )
            self._cur_start_dt = new_start
            self._cur_finish_dt = new_finish
            if origin is not None:
                x1 = self._x_for_dt(new_start, origin)
                if task.milestone:
                    r = 7.0
                    self._cur_rect = QRectF(x1 - r, self._orig_rect.top(), r * 2, r * 2)
                else:
                    self._cur_rect = QRectF(x1, self._orig_rect.top(), self._orig_rect.width(), self._orig_rect.height())
        elif self._drag_mode == "progress":
            inner_w = max(1.0, self._orig_rect.width() - 4.0)
            raw_pct = ((pos.x() - (self._orig_rect.left() + 2.0)) / inner_w) * 100.0
            p_step = 1.0 if shift else 5.0
            snapped_pct = int(max(0, min(100, round(raw_pct / p_step) * p_step)))
            self._cur_pct = snapped_pct
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self._drag_mode is None and self._hovered_task_id is not None:
            self._hovered_task_id = None
            self.unsetCursor()
            self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_mode is None or self._drag_source_id is None:
            return
        mode = self._drag_mode
        src_id = self._drag_source_id
        task = self.project.get_task(src_id)

        if mode == "link":
            target = self._hit_task(event.position())
            if target is not None and target != src_id:
                self.link_requested.emit(src_id, target, LinkType.FS.value)
        elif mode == "resize_end" and task is not None:
            if self._cur_dur_mins != self._orig_dur_mins:
                self.duration_resized.emit(src_id, self._cur_dur_mins)
        elif mode == "resize_start" and task is not None and self._cur_start_dt is not None and self._orig_start_dt is not None:
            if self._cur_dur_mins != self._orig_dur_mins or self._cur_start_dt != self._orig_start_dt:
                pred_min = self._compute_predecessor_min_start(task)
                ctype = ConstraintType.MSO if (pred_min is not None and self._cur_start_dt < pred_min) else ConstraintType.SNET
                self.bar_moved.emit(src_id, ctype.value, self._cur_start_dt, self._cur_dur_mins)
        elif mode == "move" and task is not None and self._cur_start_dt is not None and self._orig_start_dt is not None:
            if self._cur_start_dt != self._orig_start_dt:
                pred_min = self._compute_predecessor_min_start(task)
                ctype = ConstraintType.MSO if (pred_min is not None and self._cur_start_dt < pred_min) else ConstraintType.SNET
                self.bar_moved.emit(src_id, ctype.value, self._cur_start_dt, -1)
        elif mode == "progress" and task is not None:
            if self._cur_pct != self._orig_pct:
                self.progress_dragged.emit(src_id, self._cur_pct)

        self._cancel_drag()
