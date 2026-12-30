"""Frameless startup splash screen displaying the GanttRight title and logo."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QIcon, QPainter, QPixmap, QPolygonF
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from .. import APP_NAME

# Matches the exact outer rounded-square fill in assets/io.ganttcraft.Desktop.svg.
SPLASH_BG_COLOR = "#1D6F42"
SPLASH_TITLE_COLOR = "#E2E6EA"
SPLASH_DURATION_MS = 6000
SPLASH_WIDTH = 440
SPLASH_HEIGHT = 280
LOGO_SIZE = 112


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
    """Minimal, professional startup splash screen matching the application logo color."""

    def __init__(self, icon_path: Optional[Path] = None) -> None:
        super().__init__(
            None,
            Qt.WindowType.SplashScreen
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setObjectName("ganttRightSplash")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        pal = self.palette()
        pal.setColor(self.backgroundRole(), QColor(SPLASH_BG_COLOR))
        self.setPalette(pal)
        self.setAutoFillBackground(True)
        self.setFixedSize(SPLASH_WIDTH, SPLASH_HEIGHT)
        self.setStyleSheet(f"QWidget#ganttRightSplash {{ background-color: {SPLASH_BG_COLOR}; }}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 42, 32, 36)
        layout.setSpacing(18)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title_lbl = QLabel(APP_NAME)
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_font = QFont()
        title_font.setFamilies(
            ["Montserrat", "Poppins", "Inter", "Plus Jakarta Sans", "Cantarell", "Noto Sans", "DejaVu Sans"]
        )
        title_font.setPointSize(36)
        title_font.setWeight(QFont.Weight.Bold)
        title_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.4)
        title_lbl.setFont(title_font)
        title_lbl.setStyleSheet(
            f"color: {SPLASH_TITLE_COLOR}; background: transparent; border: none;"
        )
        layout.addWidget(title_lbl, 0, Qt.AlignmentFlag.AlignHCenter)

        logo_lbl = QLabel()
        logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_lbl.setPixmap(_render_logo_pixmap(icon_path, LOGO_SIZE))
        logo_lbl.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(logo_lbl, 0, Qt.AlignmentFlag.AlignHCenter)

        self._center_on_screen()

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        x = avail.x() + (avail.width() - self.width()) // 2
        y = avail.y() + (avail.height() - self.height()) // 2
        self.move(x, y)
