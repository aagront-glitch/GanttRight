"""Custom QPainter PERT / Network Diagram displaying CPM node boxes and critical edges."""

from __future__ import annotations

from typing import Dict

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from ..core.models import Project
from .themes import get_palette


class NetworkDiagramWidget(QWidget):
    NODE_W = 200
    NODE_H = 88
    GAP_X = 64
    GAP_Y = 34

    def __init__(self, project: Project, theme: str = "light") -> None:
        super().__init__()
        self.project = project
        self.theme = theme
        self._update_size()

    def set_project(self, project: Project) -> None:
        self.project = project
        self._update_size()
        self.update()

    def _compute_positions(self) -> Dict[int, QRectF]:
        leaves = [t for t in self.project.tasks if not t.summary]
        depth: Dict[int, int] = {}
        for t in leaves:
            if not t.dependencies:
                depth[t.id] = 0
            else:
                depth[t.id] = max((depth.get(d.predecessor_id, 0) + 1 for d in t.dependencies), default=0)

        columns: Dict[int, list] = {}
        for t in leaves:
            columns.setdefault(depth[t.id], []).append(t)

        rects: Dict[int, QRectF] = {}
        for col_idx, items in sorted(columns.items()):
            for row_idx, task in enumerate(items):
                x = 28 + col_idx * (self.NODE_W + self.GAP_X)
                y = 28 + row_idx * (self.NODE_H + self.GAP_Y)
                rects[task.id] = QRectF(x, y, self.NODE_W, self.NODE_H)
        return rects

    def _update_size(self) -> None:
        rects = self._compute_positions()
        if not rects:
            self.setMinimumSize(640, 360)
            return
        max_x = max(r.right() for r in rects.values()) + 40
        max_y = max(r.bottom() for r in rects.values()) + 40
        self.setMinimumSize(int(max(640, max_x)), int(max(360, max_y)))

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = get_palette(self.theme)
        p.fillRect(self.rect(), QColor(pal.window_bg))

        rects = self._compute_positions()
        task_map = {t.id: t for t in self.project.tasks}

        # Connectors
        for task in self.project.tasks:
            dst = rects.get(task.id)
            if not dst:
                continue
            for dep in task.dependencies:
                src = rects.get(dep.predecessor_id)
                if not src:
                    continue
                is_crit = task.critical and task_map.get(dep.predecessor_id, task).critical
                p.setPen(QPen(QColor(pal.critical if is_crit else pal.muted), 1.6 if is_crit else 1.2))
                p1 = QPointF(src.right(), src.center().y())
                p2 = QPointF(dst.left(), dst.center().y())
                mid_x = (p1.x() + p2.x()) / 2.0
                p.drawLine(p1, QPointF(mid_x, p1.y()))
                p.drawLine(QPointF(mid_x, p1.y()), QPointF(mid_x, p2.y()))
                p.drawLine(QPointF(mid_x, p2.y()), p2)
                p.drawPolygon(QPolygonF([p2, QPointF(p2.x() - 6, p2.y() - 3.5), QPointF(p2.x() - 6, p2.y() + 3.5)]))

        # Nodes
        for tid, rect in rects.items():
            task = task_map[tid]
            p.setBrush(QBrush(QColor(pal.surface)))
            p.setPen(QPen(QColor(pal.critical if task.critical else pal.border), 2.0 if task.critical else 1.1))
            p.drawRoundedRect(rect, 6, 6)

            # Title row
            p.setPen(QColor(pal.text))
            p.drawText(rect.adjusted(10, 6, -10, -60), Qt.AlignmentFlag.AlignLeft, f"{task.wbs} {task.name}")

            # Divider
            p.setPen(QPen(QColor(pal.border), 1))
            p.drawLine(QPointF(rect.left(), rect.top() + 30), QPointF(rect.right(), rect.top() + 30))

            es = task.early_start.strftime("%m/%d") if task.early_start else "—"
            ef = task.early_finish.strftime("%m/%d") if task.early_finish else "—"
            slack_d = task.total_slack_minutes / self.project.minutes_per_day
            dur_d = task.effective_duration_minutes() / self.project.minutes_per_day

            p.setPen(QColor(pal.muted))
            p.drawText(rect.adjusted(10, 36, -10, -26), Qt.AlignmentFlag.AlignLeft, f"ES {es}  ·  EF {ef}")
            p.drawText(
                rect.adjusted(10, 58, -10, -6),
                Qt.AlignmentFlag.AlignLeft,
                f"Dur {dur_d:.1f}d  ·  Slack {slack_d:.1f}d",
            )
