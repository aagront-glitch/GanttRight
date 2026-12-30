"""Custom QPainter Gantt Chart widget with timescales, summary brackets, arrows, and drag-to-link."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QMouseEvent, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from ..core.models import LinkType, Project, Task
from .themes import get_palette


class GanttChartWidget(QWidget):
    """Crisp custom-painted Gantt timeline aligned row-for-row with the task table."""

    task_selected = pyqtSignal(int)
    link_requested = pyqtSignal(int, int, str)  # pred_id, succ_id, link_type

    HEADER_HEIGHT = 44
    ROW_HEIGHT = 30

    def __init__(self, project: Project, theme: str = "light") -> None:
        super().__init__()
        self.project = project
        self.theme = theme
        self.px_per_day = 34
        self.show_critical = True
        self.selected_task_id: Optional[int] = None
        self._bar_rects: Dict[int, QRectF] = {}
        self._drag_source_id: Optional[int] = None
        self._drag_pos: Optional[QPointF] = None
        self.setMouseTracking(True)
        self._update_size()

    def set_project(self, project: Project) -> None:
        self.project = project
        self._update_size()
        self.update()

    def set_zoom(self, px_per_day: int) -> None:
        self.px_per_day = max(14, min(90, px_per_day))
        self._update_size()
        self.update()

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
        width = max(720, int(total_days * self.px_per_day) + 40)
        height = max(360, self.HEADER_HEIGHT + len(self.project.tasks) * self.ROW_HEIGHT + 24)
        self.setMinimumSize(width, height)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = get_palette(self.theme)
        origin, end = self._date_bounds()
        total_days = int((end - origin).days) + 2

        p.fillRect(self.rect(), QColor(pal.surface))

        # Weekend columns & day grid
        cur = origin
        for day_idx in range(total_days):
            x = day_idx * self.px_per_day
            if cur.weekday() >= 5:
                p.fillRect(QRectF(x, self.HEADER_HEIGHT, self.px_per_day, self.height()), QColor(pal.weekend_bg))
            p.setPen(QPen(QColor(pal.border), 1))
            p.drawLine(QPointF(x, self.HEADER_HEIGHT), QPointF(x, self.height()))
            # Header labels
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

        # Header bottom border
        p.fillRect(QRectF(0, 0, self.width(), 1), QColor(pal.border))
        p.setPen(QPen(QColor(pal.border), 1))
        p.drawLine(QPointF(0, self.HEADER_HEIGHT), QPointF(self.width(), self.HEADER_HEIGHT))

        # Status date vertical line
        if self.project.status_date:
            sx = self._x_for_dt(self.project.status_date, origin)
            pen = QPen(QColor(pal.status_line), 1.5, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(QPointF(sx, self.HEADER_HEIGHT), QPointF(sx, self.height()))

        # Task rows and bars
        self._bar_rects.clear()
        for row, task in enumerate(self.project.tasks):
            y = self.HEADER_HEIGHT + row * self.ROW_HEIGHT
            if task.id == self.selected_task_id:
                p.fillRect(QRectF(0, y, self.width(), self.ROW_HEIGHT), QColor(pal.hover))
            p.setPen(QPen(QColor(pal.border), 0.7))
            p.drawLine(QPointF(0, y + self.ROW_HEIGHT), QPointF(self.width(), y + self.ROW_HEIGHT))

            if task.early_start is None or task.early_finish is None:
                continue

            x1 = self._x_for_dt(task.early_start, origin)
            x2 = self._x_for_dt(task.early_finish, origin)
            bar_color = QColor(pal.critical if (self.show_critical and task.critical) else pal.task_bar)

            if task.milestone:
                cx = x1
                cy = y + self.ROW_HEIGHT / 2.0
                r = 7.0
                poly = QPolygonF([
                    QPointF(cx, cy - r),
                    QPointF(cx + r, cy),
                    QPointF(cx, cy + r),
                    QPointF(cx - r, cy),
                ])
                p.setBrush(QBrush(bar_color))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawPolygon(poly)
                self._bar_rects[task.id] = QRectF(cx - r, cy - r, r * 2, r * 2)
                p.setPen(QColor(pal.muted))
                p.drawText(QPointF(cx + 12, cy + 4), task.early_start.strftime("%b %d"))
            elif task.summary:
                sc = QColor(pal.summary_bar)
                rect = QRectF(x1, y + 9, max(8.0, x2 - x1), 6)
                p.setBrush(QBrush(sc))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRect(rect)
                # Bracket ticks
                p.drawPolygon(QPolygonF([QPointF(x1, y + 15), QPointF(x1 + 5, y + 15), QPointF(x1, y + 21)]))
                p.drawPolygon(QPolygonF([QPointF(x2, y + 15), QPointF(x2 - 5, y + 15), QPointF(x2, y + 21)]))
                self._bar_rects[task.id] = rect
            else:
                width = max(10.0, x2 - x1)
                rect = QRectF(x1, y + 6, width, 18)
                p.setBrush(QBrush(bar_color))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(rect, 3, 3)

                # Progress overlay bar
                if task.percent_complete > 0:
                    pw = width * (min(100, task.percent_complete) / 100.0)
                    p.setBrush(QBrush(QColor(0, 0, 0, 85)))
                    p.drawRoundedRect(QRectF(x1, y + 13, pw, 4), 2, 2)

                self._bar_rects[task.id] = rect
                p.setPen(QColor(pal.muted))
                p.drawText(QPointF(x2 + 6, y + 19), task.name)

        # Dependency arrows
        for task in self.project.tasks:
            succ_rect = self._bar_rects.get(task.id)
            if not succ_rect:
                continue
            for dep in task.dependencies:
                pred_rect = self._bar_rects.get(dep.predecessor_id)
                if not pred_rect:
                    continue
                is_crit = self.show_critical and task.critical
                pen = QPen(QColor(pal.critical if is_crit else pal.muted), 1.3)
                p.setPen(pen)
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
        row = int((pos.y() - self.HEADER_HEIGHT) // self.ROW_HEIGHT)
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
