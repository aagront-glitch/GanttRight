"""Original geometric Fluent-style vector icons painted cleanly via QPainter."""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF


def make_icon(kind: str, color: str = "#201F1E", size: int = 24) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), max(1.4, size / 16.0))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    s = float(size)

    if kind in ("view_gantt", "gantt"):
        p.drawRect(QRectF(s * 0.14, s * 0.22, s * 0.42, s * 0.14))
        p.drawRect(QRectF(s * 0.34, s * 0.46, s * 0.50, s * 0.14))
        p.drawRect(QRectF(s * 0.24, s * 0.70, s * 0.46, s * 0.14))
    elif kind == "insert_milestone":
        poly = QPolygonF([
            QPointF(s * 0.5, s * 0.14),
            QPointF(s * 0.84, s * 0.5),
            QPointF(s * 0.5, s * 0.86),
            QPointF(s * 0.16, s * 0.5),
        ])
        p.drawPolygon(poly)
    elif kind in ("insert_task", "insert_summary"):
        p.drawRect(QRectF(s * 0.18, s * 0.22, s * 0.64, s * 0.56))
        p.drawLine(QPointF(s * 0.5, s * 0.34), QPointF(s * 0.5, s * 0.66))
        p.drawLine(QPointF(s * 0.34, s * 0.5), QPointF(s * 0.66, s * 0.5))
    elif kind in ("link_tasks", "unlink_tasks"):
        p.drawRoundedRect(QRectF(s * 0.12, s * 0.36, s * 0.38, s * 0.28), 4, 4)
        p.drawRoundedRect(QRectF(s * 0.50, s * 0.36, s * 0.38, s * 0.28), 4, 4)
        p.drawLine(QPointF(s * 0.42, s * 0.5), QPointF(s * 0.58, s * 0.5))
    elif kind in ("view_network", "network"):
        p.drawRect(QRectF(s * 0.10, s * 0.18, s * 0.30, s * 0.24))
        p.drawRect(QRectF(s * 0.60, s * 0.56, s * 0.30, s * 0.24))
        p.drawLine(QPointF(s * 0.40, s * 0.30), QPointF(s * 0.60, s * 0.68))
    elif kind in ("save", "export_xml", "export_csv", "export_pdf"):
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.16, s * 0.64, s * 0.68), 3, 3)
        p.drawRect(QRectF(s * 0.30, s * 0.16, s * 0.40, s * 0.24))
        p.drawLine(QPointF(s * 0.30, s * 0.62), QPointF(s * 0.70, s * 0.62))
    elif kind == "undo":
        p.drawLine(QPointF(s * 0.22, s * 0.42), QPointF(s * 0.76, s * 0.42))
        p.drawLine(QPointF(s * 0.22, s * 0.42), QPointF(s * 0.38, s * 0.26))
        p.drawLine(QPointF(s * 0.22, s * 0.42), QPointF(s * 0.38, s * 0.58))
    elif kind == "redo":
        p.drawLine(QPointF(s * 0.78, s * 0.42), QPointF(s * 0.24, s * 0.42))
        p.drawLine(QPointF(s * 0.78, s * 0.42), QPointF(s * 0.62, s * 0.26))
        p.drawLine(QPointF(s * 0.78, s * 0.42), QPointF(s * 0.62, s * 0.58))
    elif kind in ("add_resource", "view_resources", "assign_resource"):
        p.drawEllipse(QRectF(s * 0.33, s * 0.18, s * 0.34, s * 0.34))
        p.drawArc(QRectF(s * 0.18, s * 0.52, s * 0.64, s * 0.44), 0, 180 * 16)
    elif kind == "file_settings":
        for row_y, knob_x in ((0.26, 0.36), (0.50, 0.64), (0.74, 0.44)):
            y = s * row_y
            p.drawLine(QPointF(s * 0.16, y), QPointF(s * 0.84, y))
            p.drawEllipse(QPointF(s * knob_x, y), s * 0.08, s * 0.08)
    else:
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64), 4, 4)
        p.drawLine(QPointF(s * 0.32, s * 0.42), QPointF(s * 0.68, s * 0.42))
        p.drawLine(QPointF(s * 0.32, s * 0.60), QPointF(s * 0.58, s * 0.60))

    p.end()
    return QIcon(pm)
