"""Fluent-inspired Light, Dark, and Colorful themes matching the GanttRight web workbench."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    name: str
    window_bg: str
    surface: str
    surface_alt: str
    ribbon_bg: str
    tab_strip_bg: str
    tab_strip_fg: str
    backstage_rail_bg: str
    backstage_rail_fg: str
    border: str
    text: str
    muted: str
    hover: str
    pressed: str
    accent: str
    accent_hover: str
    critical: str
    task_bar: str
    summary_bar: str
    weekend_bg: str
    status_line: str


THEMES = {
    "light": ThemePalette(
        name="light",
        window_bg="#F3F2F1",
        surface="#FFFFFF",
        surface_alt="#FAF9F8",
        ribbon_bg="#FFFFFF",
        tab_strip_bg="#F3F2F1",
        tab_strip_fg="#242424",
        backstage_rail_bg="#185ABD",
        backstage_rail_fg="#FFFFFF",
        border="#E1DFDD",
        text="#201F1E",
        muted="#605E5C",
        hover="#EDEBE9",
        pressed="#E1DFDD",
        accent="#0F6CBD",
        accent_hover="#115EA3",
        critical="#C50F1F",
        task_bar="#0F6CBD",
        summary_bar="#323130",
        weekend_bg="#F6F5F4",
        status_line="#0B6A0B",
    ),
    "dark": ThemePalette(
        name="dark",
        window_bg="#1E1E1E",
        surface="#252526",
        surface_alt="#2D2D30",
        ribbon_bg="#252526",
        tab_strip_bg="#1E1E1E",
        tab_strip_fg="#F3F3F3",
        backstage_rail_bg="#113A5D",
        backstage_rail_fg="#FFFFFF",
        border="#3E3E42",
        text="#F3F3F3",
        muted="#A1A1AA",
        hover="#37373D",
        pressed="#46464D",
        accent="#2899F5",
        accent_hover="#4AA8F7",
        critical="#F1707B",
        task_bar="#2899F5",
        summary_bar="#D4D4D8",
        weekend_bg="#2A2A2D",
        status_line="#6CCB5F",
    ),
    "colorful": ThemePalette(
        name="colorful",
        window_bg="#F5F7F6",
        surface="#FFFFFF",
        surface_alt="#EEF4F1",
        ribbon_bg="#FFFFFF",
        tab_strip_bg="#1D6F42",
        tab_strip_fg="#FFFFFF",
        backstage_rail_bg="#1D6F42",
        backstage_rail_fg="#FFFFFF",
        border="#D5E0D9",
        text="#1C2420",
        muted="#526059",
        hover="#E6F0EA",
        pressed="#D3E4DA",
        accent="#1D6F42",
        accent_hover="#165734",
        critical="#C50F1F",
        task_bar="#1D6F42",
        summary_bar="#1F2933",
        weekend_bg="#EEF4F0",
        status_line="#0F6CBD",
    ),
}


def get_palette(theme: str) -> ThemePalette:
    return THEMES.get(theme, THEMES["colorful"])


def build_qss(theme: str) -> str:
    p = get_palette(theme)
    is_colored = theme == "colorful"
    file_btn_bg = "rgba(255, 255, 255, 0.16)" if is_colored else p.accent
    file_btn_hover = "rgba(255, 255, 255, 0.26)" if is_colored else p.accent_hover
    qat_border = "rgba(255, 255, 255, 0.16)" if is_colored else p.border
    tab_hover = "rgba(255, 255, 255, 0.14)" if is_colored else p.hover
    tab_active_border = "#FFFFFF" if is_colored else p.accent
    return f"""
    QMainWindow, QWidget {{
        background-color: {p.window_bg};
        color: {p.text};
        font-family: "Inter", "Carlito", "Noto Sans", "Liberation Sans", sans-serif;
        font-size: 12px;
    }}
    QFrame#qatBar {{
        background-color: {p.tab_strip_bg};
        border-bottom: 1px solid {qat_border};
    }}
    QLabel#qatTitle {{
        background: transparent;
        color: {p.tab_strip_fg};
        font-size: 13px;
        font-weight: 600;
    }}
    QToolButton#qatBtn {{
        background: transparent;
        color: {p.tab_strip_fg};
        border: none;
        border-radius: 4px;
        padding: 4px 5px;
    }}
    QToolButton#qatBtn:hover {{
        background-color: {tab_hover};
    }}
    QToolButton#qatBtn::menu-indicator {{
        image: none;
        width: 0px;
    }}
    QFrame#ribbonContainer {{
        background-color: {p.ribbon_bg};
        border-bottom: 1px solid {p.border};
    }}
    QFrame#tabStrip {{
        background-color: {p.tab_strip_bg};
    }}
    QWidget#ribbonBody {{
        background-color: {p.ribbon_bg};
    }}
    QPushButton#ribbonTabBtn {{
        background: transparent;
        color: {p.tab_strip_fg};
        border: none;
        padding: 6px 14px 5px 14px;
        font-size: 13px;
        font-weight: 500;
        border-bottom: 2px solid transparent;
    }}
    QPushButton#ribbonTabBtn:hover {{
        background-color: {tab_hover};
    }}
    QPushButton#ribbonTabBtn:checked {{
        font-weight: 700;
        border-bottom: 2px solid {tab_active_border};
    }}
    QPushButton#fileTabBtn {{
        background-color: {file_btn_bg};
        color: #FFFFFF;
        border: none;
        border-radius: 4px;
        padding: 4px 15px;
        margin: 2px 6px 3px 6px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton#fileTabBtn:hover {{
        background-color: {file_btn_hover};
    }}
    QToolButton#ribbonBtn {{
        background: transparent;
        color: {p.text};
        border: 1px solid transparent;
        border-radius: 4px;
        padding: 3px 7px;
        font-size: 13px;
    }}
    QToolButton#ribbonBtn:hover {{
        background-color: {p.hover};
        border-color: {p.border};
    }}
    QToolButton#ribbonBtn:checked {{
        background-color: {p.hover};
        color: {p.accent};
    }}
    QToolButton#ribbonBtn:pressed {{
        background-color: {p.pressed};
    }}
    QToolButton#ribbonCollapseBtn {{
        background: transparent;
        color: {p.tab_strip_fg};
        border: none;
        border-radius: 4px;
        padding: 3px 6px;
    }}
    QToolButton#ribbonCollapseBtn:hover {{
        background-color: {tab_hover};
    }}
    QLabel#groupCaption {{
        background: transparent;
        color: {p.muted};
        font-size: 12px;
    }}
    QFrame#groupSeparator {{
        background-color: {p.border};
    }}
    QFrame#inspectorPane {{
        background-color: {p.surface};
        border-left: 1px solid {p.border};
    }}
    QLabel#inspectorTitle {{
        background: transparent;
        color: {p.text};
        font-size: 12px;
        font-weight: 700;
    }}
    QFrame#backstageRail {{
        background-color: {p.backstage_rail_bg};
    }}
    QPushButton#backstageNavBtn {{
        background: transparent;
        color: {p.backstage_rail_fg};
        border: none;
        text-align: left;
        padding: 10px 20px;
        font-size: 13px;
    }}
    QPushButton#backstageNavBtn:hover, QPushButton#backstageNavBtn:checked {{
        background-color: rgba(255, 255, 255, 0.16);
        font-weight: 600;
    }}
    QTableWidget, QTreeWidget {{
        background-color: {p.surface};
        alternate-background-color: {p.surface_alt};
        border: none;
        border-right: 1px solid {p.border};
        gridline-color: {p.border};
        selection-background-color: {p.hover};
        selection-color: {p.text};
        outline: 0;
    }}
    QTableWidget::item {{
        padding: 0px 6px;
    }}
    QTableWidget::item:selected {{
        background-color: {p.hover};
        color: {p.text};
    }}
    QHeaderView::section {{
        background-color: {p.surface_alt};
        color: {p.muted};
        border: none;
        border-right: 1px solid {p.border};
        border-bottom: 1px solid {p.border};
        padding: 0px 8px;
        font-weight: 600;
        font-size: 11px;
    }}
    QScrollArea {{
        border: none;
        background-color: {p.surface};
    }}
    QSplitter::handle {{
        background-color: {p.border};
        width: 1px;
        height: 1px;
    }}
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QTimeEdit, QTextEdit {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 4px;
        padding: 4px 8px;
    }}
    QLineEdit:focus, QComboBox:focus, QTextEdit:focus {{
        border-color: {p.accent};
    }}
    QPushButton {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 4px;
        padding: 5px 12px;
    }}
    QPushButton:hover {{
        background-color: {p.hover};
    }}
    QPushButton#primaryBtn {{
        background-color: {p.accent};
        color: #FFFFFF;
        border-color: {p.accent};
        font-weight: 600;
    }}
    QPushButton#primaryBtn:hover {{
        background-color: {p.accent_hover};
    }}
    QStatusBar {{
        background-color: {p.surface_alt};
        color: {p.muted};
        border-top: 1px solid {p.border};
        font-size: 11px;
    }}
    QStatusBar::item {{
        border: none;
    }}
    QToolButton#statusViewBtn {{
        background: transparent;
        border: none;
        border-radius: 3px;
        padding: 3px 4px;
    }}
    QToolButton#statusViewBtn:hover {{
        background-color: {p.hover};
    }}
    QToolButton#statusViewBtn:checked {{
        background-color: {p.hover};
    }}
    QSlider::groove:horizontal {{
        height: 4px;
        background: {p.border};
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {p.accent};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        width: 12px;
        height: 12px;
        margin: -4px 0;
        border-radius: 6px;
        background: {p.accent};
    }}
    """
