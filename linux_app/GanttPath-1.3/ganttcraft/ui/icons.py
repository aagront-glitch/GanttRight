"""Original crisp Fluent-style vector icons painted via QPainter for every ribbon command."""

from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap, QPolygonF


def make_icon(kind: str, color: str = "#1C2420", size: int = 24) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen_w = max(1.35, size / 14.5)
    pen = QPen(QColor(color), pen_w)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    s = float(size)

    if kind in ("view_gantt", "gantt"):
        p.drawLine(QPointF(s * 0.14, s * 0.16), QPointF(s * 0.14, s * 0.84))
        p.drawLine(QPointF(s * 0.14, s * 0.84), QPointF(s * 0.86, s * 0.84))
        p.drawRoundedRect(QRectF(s * 0.24, s * 0.24, s * 0.34, s * 0.13), 1.5, 1.5)
        p.drawRoundedRect(QRectF(s * 0.38, s * 0.45, s * 0.44, s * 0.13), 1.5, 1.5)
        p.drawRoundedRect(QRectF(s * 0.28, s * 0.65, s * 0.38, s * 0.12), 1.5, 1.5)

    elif kind == "insert_milestone":
        p.drawPolygon(QPolygonF([
            QPointF(s * 0.50, s * 0.14),
            QPointF(s * 0.86, s * 0.50),
            QPointF(s * 0.50, s * 0.86),
            QPointF(s * 0.14, s * 0.50),
        ]))

    elif kind in ("insert_task", "insert_summary"):
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68), 3, 3)
        p.drawLine(QPointF(s * 0.50, s * 0.33), QPointF(s * 0.50, s * 0.67))
        p.drawLine(QPointF(s * 0.33, s * 0.50), QPointF(s * 0.67, s * 0.50))

    elif kind == "delete_task":
        p.drawLine(QPointF(s * 0.18, s * 0.26), QPointF(s * 0.82, s * 0.26))
        p.drawLine(QPointF(s * 0.38, s * 0.16), QPointF(s * 0.62, s * 0.16))
        p.drawRoundedRect(QRectF(s * 0.26, s * 0.26, s * 0.48, s * 0.58), 2, 2)
        p.drawLine(QPointF(s * 0.42, s * 0.42), QPointF(s * 0.42, s * 0.70))
        p.drawLine(QPointF(s * 0.58, s * 0.42), QPointF(s * 0.58, s * 0.70))

    elif kind == "set_baseline":
        # Stacked layers diamond (matching Lucide Layers)
        p.drawPolygon(QPolygonF([
            QPointF(s * 0.50, s * 0.16),
            QPointF(s * 0.84, s * 0.36),
            QPointF(s * 0.50, s * 0.54),
            QPointF(s * 0.16, s * 0.36),
        ]))
        p.drawLine(QPointF(s * 0.16, s * 0.54), QPointF(s * 0.50, s * 0.72))
        p.drawLine(QPointF(s * 0.50, s * 0.72), QPointF(s * 0.84, s * 0.54))
        p.drawLine(QPointF(s * 0.16, s * 0.70), QPointF(s * 0.50, s * 0.88))
        p.drawLine(QPointF(s * 0.50, s * 0.88), QPointF(s * 0.84, s * 0.70))

    elif kind in ("project_info", "inspect_task", "open_about"):
        # Circle with 'i'
        p.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        p.drawPoint(QPointF(s * 0.50, s * 0.34))
        p.drawLine(QPointF(s * 0.50, s * 0.47), QPointF(s * 0.50, s * 0.70))

    elif kind in ("edit_calendars", "resource_calendar"):
        # Calendar grid
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.24, s * 0.68, s * 0.60), 2.5, 2.5)
        p.drawLine(QPointF(s * 0.16, s * 0.42), QPointF(s * 0.84, s * 0.42))
        p.drawLine(QPointF(s * 0.34, s * 0.14), QPointF(s * 0.34, s * 0.30))
        p.drawLine(QPointF(s * 0.66, s * 0.14), QPointF(s * 0.66, s * 0.30))
        p.drawPoint(QPointF(s * 0.36, s * 0.58))
        p.drawPoint(QPointF(s * 0.50, s * 0.58))
        p.drawPoint(QPointF(s * 0.64, s * 0.58))
        p.drawPoint(QPointF(s * 0.36, s * 0.72))
        p.drawPoint(QPointF(s * 0.50, s * 0.72))

    elif kind in ("set_status_date", "update_project"):
        # Calendar with small clock badge
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.22, s * 0.56, s * 0.56), 2, 2)
        p.drawLine(QPointF(s * 0.14, s * 0.38), QPointF(s * 0.70, s * 0.38))
        p.drawLine(QPointF(s * 0.30, s * 0.13), QPointF(s * 0.30, s * 0.28))
        p.drawLine(QPointF(s * 0.54, s * 0.13), QPointF(s * 0.54, s * 0.28))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(s * 0.52, s * 0.50, s * 0.36, s * 0.36))
        p.drawLine(QPointF(s * 0.70, s * 0.60), QPointF(s * 0.70, s * 0.68))
        p.drawLine(QPointF(s * 0.70, s * 0.68), QPointF(s * 0.76, s * 0.72))

    elif kind == "recalculate":
        # Circular refresh arrows
        p.drawArc(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64), 35 * 16, 130 * 16)
        p.drawArc(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64), 215 * 16, 130 * 16)
        p.drawLine(QPointF(s * 0.74, s * 0.18), QPointF(s * 0.74, s * 0.34))
        p.drawLine(QPointF(s * 0.58, s * 0.34), QPointF(s * 0.74, s * 0.34))
        p.drawLine(QPointF(s * 0.26, s * 0.82), QPointF(s * 0.26, s * 0.66))
        p.drawLine(QPointF(s * 0.26, s * 0.66), QPointF(s * 0.42, s * 0.66))

    elif kind in ("toggle_critical", "filter_critical", "view_network", "network"):
        # GitBranch node graph
        p.drawEllipse(QRectF(s * 0.18, s * 0.14, s * 0.20, s * 0.20))
        p.drawEllipse(QRectF(s * 0.18, s * 0.66, s * 0.20, s * 0.20))
        p.drawEllipse(QRectF(s * 0.62, s * 0.24, s * 0.20, s * 0.20))
        p.drawLine(QPointF(s * 0.28, s * 0.34), QPointF(s * 0.28, s * 0.66))
        p.drawLine(QPointF(s * 0.28, s * 0.56), QPointF(s * 0.72, s * 0.44))

    elif kind == "view_wbs":
        # Folder tree hierarchy
        p.drawRect(QRectF(s * 0.16, s * 0.16, s * 0.28, s * 0.20))
        p.drawRect(QRectF(s * 0.56, s * 0.40, s * 0.28, s * 0.20))
        p.drawRect(QRectF(s * 0.56, s * 0.66, s * 0.28, s * 0.20))
        p.drawLine(QPointF(s * 0.30, s * 0.36), QPointF(s * 0.30, s * 0.76))
        p.drawLine(QPointF(s * 0.30, s * 0.50), QPointF(s * 0.56, s * 0.50))
        p.drawLine(QPointF(s * 0.30, s * 0.76), QPointF(s * 0.56, s * 0.76))

    elif kind in ("view_task_usage", "view_resource_usage"):
        # Spreadsheet table
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68), 2, 2)
        p.drawLine(QPointF(s * 0.16, s * 0.38), QPointF(s * 0.84, s * 0.38))
        p.drawLine(QPointF(s * 0.16, s * 0.60), QPointF(s * 0.84, s * 0.60))
        p.drawLine(QPointF(s * 0.44, s * 0.16), QPointF(s * 0.44, s * 0.84))

    elif kind == "table_columns":
        # Three vertical table columns
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.18, s * 0.72, s * 0.64), 2, 2)
        p.drawLine(QPointF(s * 0.38, s * 0.18), QPointF(s * 0.38, s * 0.82))
        p.drawLine(QPointF(s * 0.62, s * 0.18), QPointF(s * 0.62, s * 0.82))

    elif kind == "custom_fields":
        # Formula / fx badge inside a rounded field box
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.18, s * 0.72, s * 0.64), 2.5, 2.5)
        f = QFont("serif", max(7, int(s * 0.42)), QFont.Weight.Bold)
        f.setItalic(True)
        p.setFont(f)
        p.drawText(QRectF(s * 0.14, s * 0.16, s * 0.72, s * 0.64), Qt.AlignmentFlag.AlignCenter, "fx")

    elif kind in ("view_report",):
        # Bar report document
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.14, s * 0.64, s * 0.72), 2, 2)
        p.drawLine(QPointF(s * 0.34, s * 0.70), QPointF(s * 0.34, s * 0.50))
        p.drawLine(QPointF(s * 0.50, s * 0.70), QPointF(s * 0.50, s * 0.34))
        p.drawLine(QPointF(s * 0.66, s * 0.70), QPointF(s * 0.66, s * 0.44))

    elif kind in ("file_settings", "level_all", "clear_leveling"):
        for row_y, knob_x in ((0.26, 0.36), (0.50, 0.64), (0.74, 0.44)):
            y = s * row_y
            p.drawLine(QPointF(s * 0.14, y), QPointF(s * 0.86, y))
            p.setBrush(QColor(color))
            p.drawEllipse(QPointF(s * knob_x, y), s * 0.08, s * 0.08)

    elif kind in ("link_tasks", "unlink_tasks"):
        p.drawRoundedRect(QRectF(s * 0.12, s * 0.36, s * 0.34, s * 0.28), 3.5, 3.5)
        p.drawRoundedRect(QRectF(s * 0.54, s * 0.36, s * 0.34, s * 0.28), 3.5, 3.5)
        if kind == "link_tasks":
            p.drawLine(QPointF(s * 0.38, s * 0.50), QPointF(s * 0.62, s * 0.50))
        else:
            p.drawLine(QPointF(s * 0.32, s * 0.22), QPointF(s * 0.68, s * 0.78))

    elif kind in ("save",):
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68), 2.5, 2.5)
        p.drawRect(QRectF(s * 0.30, s * 0.16, s * 0.36, s * 0.24))
        p.drawRect(QRectF(s * 0.28, s * 0.56, s * 0.44, s * 0.28))

    elif kind in ("export_xml", "export_csv", "export_pdf"):
        p.drawRoundedRect(QRectF(s * 0.20, s * 0.14, s * 0.60, s * 0.72), 2.5, 2.5)
        p.drawLine(QPointF(s * 0.50, s * 0.34), QPointF(s * 0.50, s * 0.68))
        p.drawLine(QPointF(s * 0.36, s * 0.54), QPointF(s * 0.50, s * 0.68))
        p.drawLine(QPointF(s * 0.64, s * 0.54), QPointF(s * 0.50, s * 0.68))

    elif kind == "undo":
        p.drawArc(QRectF(s * 0.24, s * 0.38, s * 0.54, s * 0.44), 0, 180 * 16)
        p.drawLine(QPointF(s * 0.24, s * 0.54), QPointF(s * 0.24, s * 0.30))
        p.drawLine(QPointF(s * 0.16, s * 0.40), QPointF(s * 0.34, s * 0.26))
        p.drawLine(QPointF(s * 0.16, s * 0.40), QPointF(s * 0.34, s * 0.54))

    elif kind == "redo":
        p.drawArc(QRectF(s * 0.22, s * 0.38, s * 0.54, s * 0.44), 0, 180 * 16)
        p.drawLine(QPointF(s * 0.84, s * 0.40), QPointF(s * 0.66, s * 0.26))
        p.drawLine(QPointF(s * 0.84, s * 0.40), QPointF(s * 0.66, s * 0.54))

    elif kind in ("add_resource", "view_resources", "assign_resource", "resource_info"):
        p.drawEllipse(QRectF(s * 0.33, s * 0.16, s * 0.34, s * 0.34))
        p.drawArc(QRectF(s * 0.16, s * 0.54, s * 0.68, s * 0.42), 0, 180 * 16)

    elif kind == "paste":
        p.drawRoundedRect(QRectF(s * 0.20, s * 0.22, s * 0.60, s * 0.64), 2.5, 2.5)
        p.drawRect(QRectF(s * 0.36, s * 0.12, s * 0.28, s * 0.16))

    elif kind == "copy":
        p.drawRoundedRect(QRectF(s * 0.32, s * 0.16, s * 0.50, s * 0.56), 2, 2)
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.30, s * 0.50, s * 0.54), 2, 2)

    elif kind == "cut":
        p.drawEllipse(QRectF(s * 0.16, s * 0.60, s * 0.22, s * 0.22))
        p.drawEllipse(QRectF(s * 0.62, s * 0.60, s * 0.22, s * 0.22))
        p.drawLine(QPointF(s * 0.34, s * 0.62), QPointF(s * 0.72, s * 0.18))
        p.drawLine(QPointF(s * 0.66, s * 0.62), QPointF(s * 0.28, s * 0.18))

    elif kind == "toggle_bold":
        f = QFont("sans-serif", int(s * 0.56), QFont.Weight.Bold)
        p.setFont(f)
        p.drawText(QRectF(0, 0, s, s), Qt.AlignmentFlag.AlignCenter, "B")

    elif kind == "toggle_italic":
        f = QFont("serif", int(s * 0.56), QFont.Weight.Medium)
        f.setItalic(True)
        p.setFont(f)
        p.drawText(QRectF(0, 0, s, s), Qt.AlignmentFlag.AlignCenter, "I")

    elif kind == "highlight_bar":
        p.drawLine(QPointF(s * 0.26, s * 0.68), QPointF(s * 0.74, s * 0.22))
        p.drawLine(QPointF(s * 0.18, s * 0.80), QPointF(s * 0.82, s * 0.80))

    elif kind == "mark_on_track":
        p.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))
        p.drawLine(QPointF(s * 0.34, s * 0.52), QPointF(s * 0.46, s * 0.64))
        p.drawLine(QPointF(s * 0.46, s * 0.64), QPointF(s * 0.68, s * 0.38))

    elif kind in ("indent", "outdent"):
        p.drawLine(QPointF(s * 0.44, s * 0.28), QPointF(s * 0.84, s * 0.28))
        p.drawLine(QPointF(s * 0.44, s * 0.50), QPointF(s * 0.84, s * 0.50))
        p.drawLine(QPointF(s * 0.44, s * 0.72), QPointF(s * 0.84, s * 0.72))
        if kind == "indent":
            p.drawLine(QPointF(s * 0.16, s * 0.36), QPointF(s * 0.32, s * 0.50))
            p.drawLine(QPointF(s * 0.16, s * 0.64), QPointF(s * 0.32, s * 0.50))
        else:
            p.drawLine(QPointF(s * 0.32, s * 0.36), QPointF(s * 0.16, s * 0.50))
            p.drawLine(QPointF(s * 0.32, s * 0.64), QPointF(s * 0.16, s * 0.50))

    elif kind in ("zoom_in", "zoom_out"):
        p.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.50, s * 0.50))
        p.drawLine(QPointF(s * 0.58, s * 0.58), QPointF(s * 0.84, s * 0.84))
        p.drawLine(QPointF(s * 0.30, s * 0.41), QPointF(s * 0.52, s * 0.41))
        if kind == "zoom_in":
            p.drawLine(QPointF(s * 0.41, s * 0.30), QPointF(s * 0.41, s * 0.52))

    elif kind in ("zoom_fit", "expand_all"):
        p.drawLine(QPointF(s * 0.18, s * 0.36), QPointF(s * 0.18, s * 0.18))
        p.drawLine(QPointF(s * 0.18, s * 0.18), QPointF(s * 0.36, s * 0.18))
        p.drawLine(QPointF(s * 0.82, s * 0.36), QPointF(s * 0.82, s * 0.18))
        p.drawLine(QPointF(s * 0.82, s * 0.18), QPointF(s * 0.64, s * 0.18))
        p.drawLine(QPointF(s * 0.18, s * 0.64), QPointF(s * 0.18, s * 0.82))
        p.drawLine(QPointF(s * 0.18, s * 0.82), QPointF(s * 0.36, s * 0.82))
        p.drawLine(QPointF(s * 0.82, s * 0.64), QPointF(s * 0.82, s * 0.82))
        p.drawLine(QPointF(s * 0.82, s * 0.82), QPointF(s * 0.64, s * 0.82))

    elif kind == "collapse_all":
        p.drawLine(QPointF(s * 0.36, s * 0.18), QPointF(s * 0.36, s * 0.36))
        p.drawLine(QPointF(s * 0.18, s * 0.36), QPointF(s * 0.36, s * 0.36))
        p.drawLine(QPointF(s * 0.64, s * 0.82), QPointF(s * 0.64, s * 0.64))
        p.drawLine(QPointF(s * 0.64, s * 0.64), QPointF(s * 0.82, s * 0.64))

    elif kind == "toggle_inspector":
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.18, s * 0.68, s * 0.64), 2.5, 2.5)
        p.drawLine(QPointF(s * 0.60, s * 0.18), QPointF(s * 0.60, s * 0.82))

    elif kind == "open_options":
        # Gear
        cx, cy = s * 0.50, s * 0.50
        p.drawEllipse(QPointF(cx, cy), s * 0.16, s * 0.16)
        p.drawEllipse(QPointF(cx, cy), s * 0.30, s * 0.30)
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            p.drawLine(
                QPointF(cx + math.cos(rad) * s * 0.30, cy + math.sin(rad) * s * 0.30),
                QPointF(cx + math.cos(rad) * s * 0.39, cy + math.sin(rad) * s * 0.39),
            )

    elif kind == "open_shortcuts":
        p.drawRoundedRect(QRectF(s * 0.12, s * 0.28, s * 0.76, s * 0.44), 2.5, 2.5)
        p.drawLine(QPointF(s * 0.32, s * 0.60), QPointF(s * 0.68, s * 0.60))
        for kx in (0.26, 0.42, 0.58, 0.74):
            p.drawPoint(QPointF(s * kx, s * 0.44))

    elif kind == "open_help":
        p.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        p.drawArc(QRectF(s * 0.36, s * 0.28, s * 0.28, s * 0.24), 180 * 16, -210 * 16)
        p.drawLine(QPointF(s * 0.50, s * 0.52), QPointF(s * 0.50, s * 0.58))
        p.drawPoint(QPointF(s * 0.50, s * 0.70))

    elif kind == "open_customizations_help":
        for row_y, knob_x in ((0.27, 0.36), (0.50, 0.66), (0.73, 0.42)):
            y = s * row_y
            p.drawLine(QPointF(s * 0.16, y), QPointF(s * 0.84, y))
            p.setBrush(QColor(color))
            p.drawEllipse(QPointF(s * knob_x, y), s * 0.085, s * 0.085)

    elif kind == "open_history":
        p.drawArc(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64), 45 * 16, 270 * 16)
        p.drawLine(QPointF(s * 0.18, s * 0.22), QPointF(s * 0.18, s * 0.38))
        p.drawLine(QPointF(s * 0.18, s * 0.38), QPointF(s * 0.34, s * 0.38))
        p.drawLine(QPointF(s * 0.50, s * 0.34), QPointF(s * 0.50, s * 0.52))
        p.drawLine(QPointF(s * 0.50, s * 0.52), QPointF(s * 0.64, s * 0.58))

    else:
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64), 3, 3)
        p.drawLine(QPointF(s * 0.32, s * 0.44), QPointF(s * 0.68, s * 0.44))
        p.drawLine(QPointF(s * 0.32, s * 0.62), QPointF(s * 0.58, s * 0.62))

    p.end()
    return QIcon(pm)
