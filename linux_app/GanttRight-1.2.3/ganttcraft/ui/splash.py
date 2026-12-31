"""Frameless rounded startup splash screen displaying GanttRight™ and its logo."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .. import APP_NAME

# Matches the exact outer rounded-square fill in assets/io.ganttcraft.Desktop.svg.
SPLASH_BG_COLOR = "#1D6F42"
SPLASH_TITLE_COLOR = "#E2E6EA"
SPLASH_BORDER_COLOR = QColor(255, 255, 255, 38)
SPLASH_DURATION_MS = 6000
SPLASH_CORNER_RADIUS = 24
SPLASH_WIDTH = 460
SPLASH_HEIGHT = 290
LOGO_SIZE = 112
TITLE_FONT_FAMILIES = [
    "Montserrat",
    "Poppins",
    "Inter",
    "Plus Jakarta Sans",
    "Cantarell",
    "Noto Sans",
    "DejaVu Sans",
]


def _render_logo_pixmap(icon_path: Optional[Path], size: int) -> QPixmap:
    """Load the SVG logo at crisp resolution, falling back to exact vector painting."""
    if icon_path is not None and icon_path.exists():
        pm = QIcon(str(icon_path)).pixmap(size, size)
        if not pm.isNull():
            return pm

    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    scale = size / 128.0
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)

    # Exact geometry & colors from assets/io.ganttcraft.Desktop.svg
    p.setBrush(QColor(SPLASH_BG_COLOR))
    p.drawRoundedRect(QRectF(8 * scale, 8 * scale, 112 * scale, 112 * scale), 24 * scale, 24 * scale)

    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(22 * scale, 28 * scale, 50 * scale, 14 * scale), 4 * scale, 4 * scale)

    p.setBrush(QColor("#A7F3D0"))
    p.drawRoundedRect(QRectF(40 * scale, 54 * scale, 66 * scale, 14 * scale), 4 * scale, 4 * scale)

    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(28 * scale, 80 * scale, 46 * scale, 14 * scale), 4 * scale, 4 * scale)

    p.setBrush(QColor("#FDE68A"))
    p.drawPolygon(
        QPolygonF(
            [
                QPointF(94 * scale, 76 * scale),
                QPointF(106 * scale, 87 * scale),
                QPointF(94 * scale, 98 * scale),
                QPointF(82 * scale, 87 * scale),
            ]
        )
    )
    p.end()
    return pm


class GanttRightSplash(QWidget):
    """Minimal, rounded startup splash screen matching the application logo color."""

    def __init__(self, icon_path: Optional[Path] = None) -> None:
        super().__init__(
            None,
            Qt.WindowType.SplashScreen
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setObjectName("ganttRightSplash")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(SPLASH_WIDTH, SPLASH_HEIGHT)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 42, 32, 36)
        layout.setSpacing(18)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Split APP_NAME into upright "Gantt" + italicized "Right" + superscript "™"
        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(0)
        title_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lead_text = APP_NAME[:-5] if APP_NAME.endswith("Right") else APP_NAME
        accent_text = "Right" if APP_NAME.endswith("Right") else ""

        gantt_font = QFont()
        gantt_font.setFamilies(TITLE_FONT_FAMILIES)
        gantt_font.setPointSize(36)
        gantt_font.setWeight(QFont.Weight.Bold)
        gantt_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)

        lead_lbl = QLabel(lead_text)
        lead_lbl.setFont(gantt_font)
        lead_lbl.setStyleSheet(
            f"color: {SPLASH_TITLE_COLOR}; background: transparent; border: none;"
        )
        title_row.addWidget(lead_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        if accent_text:
            right_font = QFont(gantt_font)
            right_font.setItalic(True)
            right_lbl = QLabel(accent_text)
            right_lbl.setFont(right_font)
            # Small right padding prevents italic overhang from clipping against TM
            right_lbl.setStyleSheet(
                f"color: {SPLASH_TITLE_COLOR}; background: transparent; border: none; padding-right: 4px;"
            )
            title_row.addWidget(right_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        tm_font = QFont()
        tm_font.setFamilies(TITLE_FONT_FAMILIES)
        tm_font.setPointSize(13)
        tm_font.setWeight(QFont.Weight.DemiBold)
        tm_lbl = QLabel("™")
        tm_lbl.setFont(tm_font)
        tm_lbl.setStyleSheet(
            f"color: {SPLASH_TITLE_COLOR}; background: transparent; border: none; padding-top: 6px; padding-left: 1px;"
        )
        title_row.addWidget(tm_lbl, 0, Qt.AlignmentFlag.AlignTop)

        layout.addLayout(title_row)

        logo_lbl = QLabel()
        logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_lbl.setPixmap(_render_logo_pixmap(icon_path, LOGO_SIZE))
        logo_lbl.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(logo_lbl, 0, Qt.AlignmentFlag.AlignHCenter)

        self._center_on_screen()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(QColor(SPLASH_BG_COLOR))
        p.setPen(QPen(SPLASH_BORDER_COLOR, 1.0))
        p.drawRoundedRect(rect, SPLASH_CORNER_RADIUS, SPLASH_CORNER_RADIUS)
        p.end()

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        x = avail.x() + (avail.width() - self.width()) // 2
        y = avail.y() + (avail.height() - self.height()) // 2
        self.move(x, y)
