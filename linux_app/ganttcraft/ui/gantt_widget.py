"""Custom QPainter Gantt Chart widget with timescales, summary brackets, arrows, and drag-to-link."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QMouseEvent, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from ..core.models import LinkType, Project, Task
from ..io.config_store import FileSettingsConfig, format_duration_minutes
from .themes import get_palette


class GanttChartWidget(QWidget):
    """Crisp custom-painted Gantt timeline aligned row-for-row with the task table."""

    task_selected = pyqtSignal(int)
    link_requested = pyqtSignal(int, int, str)  # pred_id, succ_id, link_type

    HEADER_HEIGHT = 44

    def __init__(
        self,
        project: Project,
        theme: str = "light",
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
        self._drag_source_id: Optional[int] = None
        self._drag_pos: Optional[QPointF] = None
        self.setMouseTracking(True)
        self._update_size()

    @property
    def row_height(self) -> int:
        return max(24, min(48, int(self.file_settings.row_height)))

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
        start = min(starts, default=self.project.start_date) - timedelta(days=2)
        end = max(finishes, default=self.project.start_date + timedelta(days=14)) + timedelta(days=10)
        start = start.replace(hour=0, minute=0, second=0, microsecond=0)
        end = end.replace(hour=23, minute=59, second=0, microsecond=0)
        return start, end

    def _x_for_dt(self, dt: datetime, origin: datetime) -> float:
        days = (dt - origin).total_seconds() / 86400.0
        return days * self.px_per_day

    def _update_size(self) -> None:
        origin, end = self._date_bounds()
        total_days = max(21, int((end - origin).days) + 2)
        offset = 1 if self.file_settings.show_project_summary_task else 0
        width = max(720, int(total_days * self.px_per_day) + 40)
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
            return ", ".join(names)
        return task.name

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

        p.fillRect(self.rect(), QColor(pal.surface))

        # Non-working day shading, vertical gridlines, and timescale labels
        cur = origin
        week_num = 1
        for day_idx in range(total_days):
            x = day_idx * self.px_per_day
            is_non_working = (cur.weekday() not in working_days) or (cur.date() in holidays)
            if fs.show_non_working_shading and is_non_working:
                p.fillRect(QRectF(x, self.HEADER_HEIGHT, self.px_per_day, self.height()), QColor(pal.weekend_bg))
            if fs.show_vertical_grid:
                p.setPen(QPen(QColor(pal.border), 0.9))
                p.drawLine(QPointF(x, self.HEADER_HEIGHT), QPointF(x, self.height()))

            if fs.timescale_mode == "month_week":
                if cur.day == 1 or day_idx == 0:
                    p.setPen(QColor(pal.text))
                    p.drawText(QRectF(x + 4, 2, 120, 18), Qt.AlignmentFlag.AlignLeft, cur.strftime("%B %Y"))
                if cur.weekday() == 0:
                    p.setPen(QColor(pal.muted))
                    p.drawText(QRectF(x + 2, 22, 70, 18), Qt.AlignmentFlag.AlignLeft, f"W{cur.isocalendar().week}")
            elif fs.timescale_mode == "week_index":
                if cur.weekday() == 0 or day_idx == 0:
                    p.setPen(QColor(pal.text))
                    p.drawText(QRectF(x + 4, 2, 100, 18), Qt.AlignmentFlag.AlignLeft, f"Week {week_num}")
                    week_num += 1
                if self.px_per_day >= 22:
                    p.setPen(QColor(pal.muted))
                    p.drawText(
                        QRectF(x, 22, self.px_per_day, 18),
                        Qt.AlignmentFlag.AlignCenter,
                        cur.strftime("%a")[0],
                    )
            else:
                if cur.weekday() == 0 or day_idx == 0:
                    p.setPen(QColor(pal.text))
                    p.drawText(QRectF(x + 4, 2, 120, 18), Qt.AlignmentFlag.AlignLeft, cur.strftime("%b %d"))
                if self.px_per_day >= 22:
                    p.setPen(QColor(pal.muted))
                    p.drawText(
                        QRectF(x, 22, self.px_per_day, 18),
                        Qt.AlignmentFlag.AlignCenter,
                        cur.strftime("%d"),
                    )
            cur += timedelta(days=1)

        # Header borders
        p.fillRect(QRectF(0, 0, self.width(), 1), QColor(pal.border))
        p.setPen(QPen(QColor(pal.border), 1))
        p.drawLine(QPointF(0, self.HEADER_HEIGHT), QPointF(self.width(), self.HEADER_HEIGHT))

        # Status date vertical line
        if fs.show_status_line and self.project.status_date:
            sx = self._x_for_dt(self.project.status_date, origin)
            pen = QPen(self._color("status_line", pal.status_line), 1.5, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(QPointF(sx, self.HEADER_HEIGHT), QPointF(sx, self.height()))

        task_base_color = self._color("task_bar", pal.task_bar)
        crit_base_color = self._color("critical_bar", pal.critical)
        sum_base_color = self._color("summary_bar", pal.summary_bar)
        ms_base_color = self._color("milestone", pal.critical)
        base_bar_color = self._color("baseline_bar", pal.border)
        custom_prog_color = fs.bar_colors.get("progress_fill", "")

        # Optional Project Summary Task top row
        summary_offset = 1 if fs.show_project_summary_task else 0
        if fs.show_project_summary_task:
            sy = self.HEADER_HEIGHT
            sum_bg = QColor(fs.table_summary_row_bg) if fs.table_summary_row_bg else QColor(pal.surface_alt)
            sum_bg.setAlpha(185)
            p.fillRect(QRectF(0, sy, self.width(), rh), sum_bg)
            if fs.show_horizontal_grid:
                p.setPen(QPen(QColor(pal.border), 0.9))
                p.drawLine(QPointF(0, sy + rh), QPointF(self.width(), sy + rh))
            starts = [t.early_start for t in self.project.tasks if t.early_start]
            finishes = [t.early_finish for t in self.project.tasks if t.early_finish]
            if starts and finishes:
                px1 = self._x_for_dt(min(starts), origin)
                px2 = self._x_for_dt(max(finishes), origin)
                rect = QRectF(px1, sy + max(4.0, (rh - 12.0) / 2.0), max(10.0, px2 - px1), 6)
                p.setBrush(QBrush(sum_base_color))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRect(rect)
                by = rect.bottom()
                p.drawPolygon(QPolygonF([QPointF(px1, by), QPointF(px1 + 5.5, by), QPointF(px1, by + 6.5)]))
                p.drawPolygon(QPolygonF([QPointF(px2, by), QPointF(px2 - 5.5, by), QPointF(px2, by + 6.5)]))

        # Task rows and bars
        self._bar_rects.clear()
        for row, task in enumerate(self.project.tasks):
            y = self.HEADER_HEIGHT + (row + summary_offset) * rh
            if task.id == self.selected_task_id:
                p.fillRect(QRectF(0, y, self.width(), rh), QColor(pal.hover))
            elif task.summary and fs.table_summary_row_bg:
                c = QColor(fs.table_summary_row_bg)
                c.setAlpha(160)
                p.fillRect(QRectF(0, y, self.width(), rh), c)
            elif fs.show_alternating_rows and row % 2 == 1:
                alt = QColor(fs.table_alternate_row_bg) if fs.table_alternate_row_bg else QColor(pal.surface_alt)
                alt.setAlpha(140 if fs.table_alternate_row_bg else 95)
                p.fillRect(QRectF(0, y, self.width(), rh), alt)
            elif fs.table_row_bg:
                base_bg = QColor(fs.table_row_bg)
                base_bg.setAlpha(120)
                p.fillRect(QRectF(0, y, self.width(), rh), base_bg)

            if fs.show_horizontal_grid:
                p.setPen(QPen(QColor(pal.border), 0.7))
                p.drawLine(QPointF(0, y + rh), QPointF(self.width(), y + rh))

            if task.early_start is None or task.early_finish is None:
                continue

            x1 = self._x_for_dt(task.early_start, origin)
            x2 = self._x_for_dt(task.early_finish, origin)
            is_crit = self.show_critical and task.critical
            bar_color = crit_base_color if is_crit else task_base_color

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
                cx = x1
                cy = y + rh / 2.0
                r = 7.0
                poly = QPolygonF([
                    QPointF(cx, cy - r),
                    QPointF(cx + r, cy),
                    QPointF(cx, cy + r),
                    QPointF(cx - r, cy),
                ])
                p.setBrush(QBrush(ms_base_color if not is_crit else crit_base_color))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawPolygon(poly)
                self._bar_rects[task.id] = QRectF(cx - r, cy - r, r * 2, r * 2)
                p.setPen(QColor(pal.muted))
                p.drawText(QPointF(cx + 12, cy + 4), task.early_start.strftime("%b %d"))
            elif task.summary:
                rect = QRectF(x1, y + max(4.0, (rh - 12.0) / 2.0), max(8.0, x2 - x1), 6)
                p.setBrush(QBrush(sum_base_color))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRect(rect)
                # Bracket ticks (preserved geometry)
                by = rect.bottom()
                p.drawPolygon(QPolygonF([QPointF(x1, by), QPointF(x1 + 5, by), QPointF(x1, by + 6)]))
                p.drawPolygon(QPolygonF([QPointF(x2, by), QPointF(x2 - 5, by), QPointF(x2, by + 6)]))
                self._bar_rects[task.id] = rect
            else:
                width = max(14.0, x2 - x1)
                bar_h = min(float(fs.bar_height), max(12.0, rh - 6.0))
                bar_y = y + (rh - bar_h) / 2.0
                radius = min(float(fs.bar_radius), bar_h / 2.0)
                rect = QRectF(x1, bar_y, width, bar_h)

                if fs.bar_3d:
                    # Soft grounded drop shadow
                    p.setBrush(QBrush(QColor(0, 0, 0, 56)))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(rect.translated(0.0, 1.5), radius, radius)

                    # 3D vertical linear gradient (lighter top -> base mid -> deeper bottom)
                    body_grad = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.bottom())
                    body_grad.setColorAt(0.0, bar_color.lighter(132))
                    body_grad.setColorAt(0.45, bar_color)
                    body_grad.setColorAt(1.0, bar_color.darker(136))
                    p.setBrush(QBrush(body_grad))
                    p.setPen(QPen(bar_color.darker(150), 0.9))
                    p.drawRoundedRect(rect, radius, radius)

                    # Top specular sheen
                    if width > 16.0:
                        gloss_rect = QRectF(rect.left() + 2.0, rect.top() + 1.4, width - 4.0, min(6.2, bar_h * 0.34))
                        gloss_grad = QLinearGradient(
                            gloss_rect.left(),
                            gloss_rect.top(),
                            gloss_rect.left(),
                            gloss_rect.bottom(),
                        )
                        gloss_grad.setColorAt(0.0, QColor(255, 255, 255, 118))
                        gloss_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
                        p.setBrush(QBrush(gloss_grad))
                        p.setPen(Qt.PenStyle.NoPen)
                        p.drawRoundedRect(gloss_rect, max(2.0, radius - 2.0), max(2.0, radius - 2.0))

                    # Subtle inner rim highlight
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.setPen(QPen(QColor(255, 255, 255, 62), 0.7))
                    p.drawRoundedRect(
                        rect.adjusted(0.8, 0.8, -0.8, -0.8),
                        max(2.0, radius - 0.8),
                        max(2.0, radius - 0.8),
                    )
                else:
                    p.setBrush(QBrush(bar_color))
                    p.setPen(QPen(bar_color.darker(120), 0.8))
                    p.drawRoundedRect(rect, radius, radius)

                # Progress overlay bar
                if fs.show_progress_overlay and task.percent_complete > 0:
                    pw = max(6.0, (width - 4.0) * (min(100, task.percent_complete) / 100.0))
                    prog_rect = QRectF(x1 + 2.0, bar_y + bar_h - 6.8, pw, 4.6)
                    if custom_prog_color and QColor(custom_prog_color).isValid():
                        p.setBrush(QBrush(QColor(custom_prog_color)))
                    else:
                        prog_grad = QLinearGradient(
                            prog_rect.left(),
                            prog_rect.top(),
                            prog_rect.left(),
                            prog_rect.bottom(),
                        )
                        prog_grad.setColorAt(0.0, QColor(0, 0, 0, 75))
                        prog_grad.setColorAt(1.0, QColor(0, 0, 0, 155))
                        p.setBrush(QBrush(prog_grad))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(prog_rect, 2.3, 2.3)

                self._bar_rects[task.id] = rect
                lbl = self._task_label(task)
                if lbl:
                    p.setPen(QColor(pal.muted))
                    p.drawText(QPointF(x2 + 7, y + rh / 2.0 + 4.0), lbl)

        # Dependency arrows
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
                    p.setPen(QPen(crit_arrow if is_crit else norm_arrow, 1.3))
                    sx = pred_rect.left() if dep.link_type in (LinkType.SS, LinkType.SF) else pred_rect.right()
                    sy = pred_rect.center().y()
                    tx = succ_rect.right() if dep.link_type in (LinkType.FF, LinkType.SF) else succ_rect.left()
                    ty = succ_rect.center().y()
                    mid_x = max(sx + 10, tx - 10) if dep.link_type == LinkType.FS else sx + 12
                    p.drawLine(QPointF(sx, sy), QPointF(mid_x, sy))
                    p.drawLine(QPointF(mid_x, sy), QPointF(mid_x, ty))
                    p.drawLine(QPointF(mid_x, ty), QPointF(tx, ty))
                    # Arrowhead
                    p.drawPolygon(QPolygonF([QPointF(tx, ty), QPointF(tx - 5, ty - 3), QPointF(tx - 5, ty + 3)]))

        # Active drag-to-link preview line
        if self._drag_source_id is not None and self._drag_pos is not None:
            src = self._bar_rects.get(self._drag_source_id)
            if src:
                p.setPen(QPen(QColor(pal.accent), 1.8, Qt.PenStyle.DashLine))
                p.drawLine(src.center(), self._drag_pos)

    def _hit_task(self, pos: QPointF) -> Optional[int]:
        for tid, rect in self._bar_rects.items():
            if rect.adjusted(-4, -4, 4, 4).contains(pos):
                return tid
        return None

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        pos = event.position()
        hit = self._hit_task(pos)
        if hit is not None:
            self.selected_task_id = hit
            self._drag_source_id = hit
            self._drag_pos = pos
            self.task_selected.emit(hit)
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
        if self._drag_source_id is not None:
            self._drag_pos = event.position()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_source_id is not None:
            target = self._hit_task(event.position())
            if target is not None and target != self._drag_source_id:
                self.link_requested.emit(self._drag_source_id, target, LinkType.FS.value)
            self._drag_source_id = None
            self._drag_pos = None
            self.update()
