"""Persistent user configuration and Ribbon customization store under XDG_CONFIG_HOME."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

ALL_COLUMNS: List[tuple[str, str, bool]] = [
    ("id", "ID", True),
    ("wbs", "WBS", True),
    ("name", "Task Name", True),
    ("duration", "Duration", True),
    ("percent", "% Complete", True),
    ("predecessors", "Predecessors", True),
    ("start", "Start", False),
    ("finish", "Finish", False),
    ("slack", "Slack", False),
    ("priority", "Priority", False),
    ("resources", "Resources", False),
    ("constraint", "Constraint", False),
]

COLUMN_LABELS: Dict[str, str] = {cid: label for cid, label, _ in ALL_COLUMNS}
PINNED_COLUMN_IDS: tuple[str, ...] = ("id", "wbs", "name")
ALWAYS_VISIBLE_COLUMN_IDS: tuple[str, ...] = ("id", "name")


def is_custom_column_id(col_id: str) -> bool:
    return isinstance(col_id, str) and col_id.startswith("cf:") and len(col_id) > 3


def normalize_visible_columns(cols: List[str]) -> List[str]:
    """Keep ID, optional WBS, and Task Name fixed at the front; preserve custom order for all other columns (including cf:*)."""
    valid = set(COLUMN_LABELS)
    seen: set[str] = set()
    unique: List[str] = []
    for cid in cols:
        c = str(cid)
        if (c in valid or is_custom_column_id(c)) and c not in seen:
            seen.add(c)
            unique.append(c)
    has_wbs = "wbs" in unique
    rest = [c for c in unique if c not in PINNED_COLUMN_IDS]
    return ["id", *(["wbs"] if has_wbs else []), "name", *rest]


def default_visible_columns() -> List[str]:
    return normalize_visible_columns([cid for cid, _, vis in ALL_COLUMNS if vis])


def duration_unit_suffix(unit: str) -> str:
    return {"minutes": "m", "hours": "h", "weeks": "w"}.get(unit, "d")


def minutes_to_unit(minutes: int, unit: str, hours_per_day: float = 8.0, days_per_week: int = 5) -> float:
    hpd = max(1.0, float(hours_per_day))
    dpw = max(1, int(days_per_week))
    if unit == "minutes":
        val = float(minutes)
    elif unit == "hours":
        val = minutes / 60.0
    elif unit == "weeks":
        val = minutes / (60.0 * hpd * dpw)
    else:
        val = minutes / (60.0 * hpd)
    return round(val, 2)


def unit_to_minutes(value: float, unit: str, hours_per_day: float = 8.0, days_per_week: int = 5) -> int:
    hpd = max(1.0, float(hours_per_day))
    dpw = max(1, int(days_per_week))
    if unit == "minutes":
        mins = value
    elif unit == "hours":
        mins = value * 60.0
    elif unit == "weeks":
        mins = value * 60.0 * hpd * dpw
    else:
        mins = value * 60.0 * hpd
    return max(0, int(round(mins)))


def format_duration_minutes(minutes: int, unit: str, hours_per_day: float = 8.0, days_per_week: int = 5) -> str:
    val = minutes_to_unit(minutes, unit, hours_per_day, days_per_week)
    text = f"{int(val)}" if float(val).is_integer() else f"{val:.1f}".rstrip("0").rstrip(".")
    return f"{text}{duration_unit_suffix(unit)}"


@dataclass
class FileSettingsConfig:
    """User-customizable Gantt bar appearance, table columns, duration units, and working time."""

    duration_unit: str = "days"  # "minutes" | "hours" | "days" | "weeks"
    visible_columns: List[str] = field(default_factory=default_visible_columns)
    bar_colors: Dict[str, str] = field(default_factory=dict)
    bar_radius: int = 7
    bar_height: int = 19
    bar_3d: bool = True
    bar_label_mode: str = "resources"  # "resources" | "name" | "duration" | "percent" | "none"
    row_height: int = 32
    timescale_mode: str = "week_day"  # "week_day" | "month_week" | "week_index"
    show_vertical_grid: bool = True
    show_horizontal_grid: bool = True
    show_alternating_rows: bool = True
    show_non_working_shading: bool = True
    show_arrows: bool = True
    show_status_line: bool = True
    show_baseline_bars: bool = True
    show_progress_overlay: bool = True
    hours_per_day: float = 8.0
    days_per_week: int = 5
    # Python weekday convention: 0=Monday .. 6=Sunday
    working_weekdays: List[int] = field(default_factory=lambda: [0, 1, 2, 3, 4])
    morning_start: str = "09:00"
    morning_end: str = "12:00"
    afternoon_start: str = "13:00"
    afternoon_end: str = "18:00"
    # Task Table customization
    table_font_family: str = ""  # empty = system default
    table_font_size: int = 10
    table_text_color: str = ""
    table_header_bg: str = ""
    table_header_text_color: str = ""
    table_row_bg: str = ""
    table_alternate_row_bg: str = ""
    table_summary_row_bg: str = ""
    show_project_summary_task: bool = False


@dataclass
class RibbonItemConfig:
    command_id: str
    size: str = "large"  # "large" | "small"


@dataclass
class RibbonGroupConfig:
    group_id: str
    label: str
    items: List[RibbonItemConfig] = field(default_factory=list)
    dialog_launcher: Optional[str] = None


@dataclass
class RibbonTabConfig:
    tab_id: str
    label: str
    keytip: str
    visible: bool = True
    custom: bool = False
    groups: List[RibbonGroupConfig] = field(default_factory=list)


@dataclass
class RibbonConfig:
    collapsed: bool = False
    qat_commands: List[str] = field(default_factory=lambda: ["save", "undo", "redo"])
    tabs: List[RibbonTabConfig] = field(default_factory=list)


DEFAULT_RESOURCE_COL_ORDER: List[str] = ["type", "maxUnits", "standardRate", "group"]
DEFAULT_USAGE_LEFT_COL_ORDER: List[str] = ["details", "work", "info"]


def normalize_resource_col_order(order: List[str]) -> List[str]:
    seen = set()
    cleaned: List[str] = []
    for cid in order:
        if cid in DEFAULT_RESOURCE_COL_ORDER and cid not in seen:
            seen.add(cid)
            cleaned.append(cid)
    for cid in DEFAULT_RESOURCE_COL_ORDER:
        if cid not in seen:
            cleaned.append(cid)
    return cleaned


def normalize_usage_left_col_order(order: List[str]) -> List[str]:
    seen = set()
    cleaned: List[str] = []
    for cid in order:
        if cid in DEFAULT_USAGE_LEFT_COL_ORDER and cid not in seen:
            seen.add(cid)
            cleaned.append(cid)
    for cid in DEFAULT_USAGE_LEFT_COL_ORDER:
        if cid not in seen:
            cleaned.append(cid)
    return cleaned


@dataclass
class AppConfig:
    theme: str = "colorful"  # "light" | "dark" | "colorful"
    language: str = "auto"  # "auto" | "en" | "de" | "es" | "zh_CN" | "ja" | "pt_BR" | "fr" | "ko" | user pack
    accent_color: str = "#1D6F42"
    window_width: int = 1360
    window_height: int = 860
    gantt_zoom_px_per_day: int = 34
    recent_files: List[str] = field(default_factory=list)
    ribbon: RibbonConfig = field(default_factory=lambda: default_ribbon_config())
    file_settings: FileSettingsConfig = field(default_factory=FileSettingsConfig)
    usage_timescale: str = "day"  # "day" | "week" | "month"
    usage_date_formats: Dict[str, str] = field(
        default_factory=lambda: {
            "day": "day_short",
            "week": "week_iso",
            "month": "mon_yyyy",
        }
    )
    usage_left_col_widths: List[int] = field(default_factory=lambda: [220, 72, 128])
    usage_left_col_widths_5: List[int] = field(default_factory=lambda: [74, 210, 82, 72, 128])
    usage_left_col_order: List[str] = field(default_factory=lambda: list(DEFAULT_USAGE_LEFT_COL_ORDER))
    usage_detail_rows: List[str] = field(
        default_factory=lambda: ["work", "actual_work", "remaining_work"]
    )
    table_hidden_columns: Dict[str, List[str]] = field(default_factory=dict)
    resource_col_order: List[str] = field(default_factory=lambda: list(DEFAULT_RESOURCE_COL_ORDER))
    task_col_widths: Dict[str, int] = field(default_factory=dict)
    resource_col_widths: Dict[str, int] = field(default_factory=dict)
    gantt_split_sizes: List[int] = field(default_factory=lambda: [460, 740])
    usage_split_sizes: List[int] = field(default_factory=lambda: [520, 740])
    autosave_enabled: bool = True
    autosave_interval_minutes: int = 1
    autosave_keep_backups: int = 5


def default_ribbon_config() -> RibbonConfig:
    """Default Microsoft-Project-modeled ribbon layout (clean-room labels and IDs)."""
    return RibbonConfig(
        collapsed=False,
        qat_commands=["save", "undo", "redo"],
        tabs=[
            RibbonTabConfig(
                tab_id="task",
                label="Task",
                keytip="H",
                groups=[
                    RibbonGroupConfig(
                        "task_view",
                        "View",
                        [
                            RibbonItemConfig("view_gantt", "large"),
                            RibbonItemConfig("view_network", "small"),
                            RibbonItemConfig("view_wbs", "small"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "task_clipboard",
                        "Clipboard",
                        [
                            RibbonItemConfig("paste", "large"),
                            RibbonItemConfig("cut", "small"),
                            RibbonItemConfig("copy", "small"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "task_font",
                        "Font",
                        [
                            RibbonItemConfig("toggle_bold", "small"),
                            RibbonItemConfig("toggle_italic", "small"),
                            RibbonItemConfig("highlight_bar", "small"),
                        ],
                        dialog_launcher="format_styles",
                    ),
                    RibbonGroupConfig(
                        "task_schedule",
                        "Schedule",
                        [
                            RibbonItemConfig("mark_on_track", "small"),
                            RibbonItemConfig("indent", "small"),
                            RibbonItemConfig("outdent", "small"),
                            RibbonItemConfig("link_tasks", "large"),
                            RibbonItemConfig("unlink_tasks", "small"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "task_tasks",
                        "Tasks",
                        [
                            RibbonItemConfig("insert_task", "large"),
                            RibbonItemConfig("insert_milestone", "large"),
                            RibbonItemConfig("delete_task", "small"),
                            RibbonItemConfig("inspect_task", "large"),
                        ],
                    ),
                ],
            ),
            RibbonTabConfig(
                tab_id="resource",
                label="Resource",
                keytip="R",
                groups=[
                    RibbonGroupConfig(
                        "res_insert",
                        "Insert",
                        [
                            RibbonItemConfig("add_resource", "large"),
                            RibbonItemConfig("view_resources", "large"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "res_properties",
                        "Properties",
                        [
                            RibbonItemConfig("resource_info", "large"),
                            RibbonItemConfig("resource_calendar", "small"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "res_level",
                        "Level",
                        [
                            RibbonItemConfig("level_all", "large"),
                            RibbonItemConfig("clear_leveling", "small"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "res_assign",
                        "Assignments",
                        [
                            RibbonItemConfig("assign_resource", "large"),
                            RibbonItemConfig("view_resource_usage", "small"),
                        ],
                    ),
                ],
            ),
            RibbonTabConfig(
                tab_id="project",
                label="Project",
                keytip="P",
                groups=[
                    RibbonGroupConfig(
                        "proj_insert",
                        "Insert",
                        [
                            RibbonItemConfig("insert_summary", "large"),
                            RibbonItemConfig("set_baseline", "large"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "proj_properties",
                        "Properties",
                        [
                            RibbonItemConfig("project_info", "large"),
                            RibbonItemConfig("edit_calendars", "large"),
                            RibbonItemConfig("custom_fields", "large"),
                            RibbonItemConfig("file_settings", "large"),
                        ],
                        dialog_launcher="file_settings",
                    ),
                    RibbonGroupConfig(
                        "proj_schedule",
                        "Schedule",
                        [
                            RibbonItemConfig("recalculate", "large"),
                            RibbonItemConfig("toggle_critical", "small"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "proj_status",
                        "Status",
                        [
                            RibbonItemConfig("set_status_date", "large"),
                            RibbonItemConfig("update_project", "small"),
                        ],
                    ),
                ],
            ),
            RibbonTabConfig(
                tab_id="view",
                label="View",
                keytip="W",
                groups=[
                    RibbonGroupConfig(
                        "view_tasks",
                        "Task Views",
                        [
                            RibbonItemConfig("view_gantt", "large"),
                            RibbonItemConfig("view_network", "large"),
                            RibbonItemConfig("view_wbs", "small"),
                            RibbonItemConfig("view_task_usage", "small"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "view_res",
                        "Resource Views",
                        [
                            RibbonItemConfig("view_resources", "large"),
                            RibbonItemConfig("view_resource_usage", "small"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "view_data",
                        "Data",
                        [
                            RibbonItemConfig("filter_critical", "small"),
                            RibbonItemConfig("expand_all", "small"),
                            RibbonItemConfig("collapse_all", "small"),
                            RibbonItemConfig("table_columns", "large"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "view_zoom",
                        "Zoom",
                        [
                            RibbonItemConfig("zoom_in", "small"),
                            RibbonItemConfig("zoom_out", "small"),
                            RibbonItemConfig("zoom_fit", "large"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "view_split",
                        "Split View",
                        [
                            RibbonItemConfig("toggle_inspector", "large"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "view_window",
                        "Window",
                        [
                            RibbonItemConfig("toggle_ribbon", "small"),
                            RibbonItemConfig("open_options", "small"),
                        ],
                    ),
                ],
            ),
            RibbonTabConfig(
                tab_id="report",
                label="Report",
                keytip="E",
                groups=[
                    RibbonGroupConfig(
                        "rep_dash",
                        "Dashboards",
                        [
                            RibbonItemConfig("view_report", "large"),
                            RibbonItemConfig("export_pdf", "large"),
                        ],
                    ),
                    RibbonGroupConfig(
                        "rep_export",
                        "Export",
                        [
                            RibbonItemConfig("export_xml", "small"),
                            RibbonItemConfig("export_csv", "small"),
                        ],
                    ),
                ],
            ),
            RibbonTabConfig(
                tab_id="help",
                label="Help",
                keytip="Y",
                groups=[
                    RibbonGroupConfig(
                        "help_docs",
                        "Interactive Help",
                        [
                            RibbonItemConfig("open_help", "large"),
                            RibbonItemConfig("open_history", "large"),
                            RibbonItemConfig("open_about", "large"),
                        ],
                    ),
                ],
            ),
        ],
    )


def default_config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    folder = base / "ganttcraft"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "config.json"


def _ribbon_from_dict(data: dict) -> RibbonConfig:
    tabs: List[RibbonTabConfig] = []
    for t in data.get("tabs", []):
        groups: List[RibbonGroupConfig] = []
        for g in t.get("groups", []):
            items = [
                RibbonItemConfig(command_id=i["command_id"], size=i.get("size", "large"))
                for i in g.get("items", [])
            ]
            groups.append(
                RibbonGroupConfig(
                    group_id=g["group_id"],
                    label=g["label"],
                    items=items,
                    dialog_launcher=g.get("dialog_launcher"),
                )
            )
        tabs.append(
            RibbonTabConfig(
                tab_id=t["tab_id"],
                label=t["label"],
                keytip=t.get("keytip", "X"),
                visible=bool(t.get("visible", True)),
                custom=bool(t.get("custom", False)),
                groups=groups,
            )
        )
    resolved_tabs = tabs or default_ribbon_config().tabs
    removed_help_items = {"open_customizations_help", "open_shortcuts"}
    large_help_items = {"open_help", "open_history", "open_about"}
    for tab in resolved_tabs:
        if tab.tab_id == "help":
            for g in tab.groups:
                g.items = [
                    RibbonItemConfig(item.command_id, "large" if item.command_id in large_help_items else item.size)
                    for item in g.items
                    if item.command_id not in removed_help_items
                ]
            if not any(item.command_id == "open_help" for g in tab.groups for item in g.items):
                tab.groups = [
                    RibbonGroupConfig(
                        "help_docs",
                        "Interactive Help",
                        [
                            RibbonItemConfig("open_help", "large"),
                            RibbonItemConfig("open_history", "large"),
                            RibbonItemConfig("open_about", "large"),
                        ],
                    )
                ]
        if tab.tab_id == "view":
            for g in tab.groups:
                if g.group_id == "view_data" and not any(it.command_id == "table_columns" for it in g.items):
                    g.items.append(RibbonItemConfig("table_columns", "large"))
        if tab.tab_id == "project":
            for g in tab.groups:
                if g.group_id == "proj_properties" and not any(it.command_id == "custom_fields" for it in g.items):
                    insert_idx = next(
                        (i for i, it in enumerate(g.items) if it.command_id == "file_settings"),
                        len(g.items),
                    )
                    g.items.insert(insert_idx, RibbonItemConfig("custom_fields", "large"))
    return RibbonConfig(
        collapsed=bool(data.get("collapsed", False)),
        qat_commands=list(data.get("qat_commands", ["save", "undo", "redo"])),
        tabs=resolved_tabs,
    )


def _file_settings_from_dict(data: dict) -> FileSettingsConfig:
    defaults = FileSettingsConfig()
    raw_cols = data.get("visible_columns")
    valid_ids = {cid for cid, _, _ in ALL_COLUMNS}
    cols = (
        [str(c) for c in raw_cols if str(c) in valid_ids or is_custom_column_id(str(c))]
        if isinstance(raw_cols, list)
        else []
    )
    raw_colors = data.get("bar_colors")
    colors = (
        {str(k): str(v) for k, v in raw_colors.items() if isinstance(v, str) and v.strip()}
        if isinstance(raw_colors, dict)
        else {}
    )
    raw_days = data.get("working_weekdays")
    weekdays = (
        sorted({int(d) for d in raw_days if 0 <= int(d) <= 6})
        if isinstance(raw_days, list)
        else defaults.working_weekdays
    )
    return FileSettingsConfig(
        duration_unit=str(data.get("duration_unit", defaults.duration_unit)),
        visible_columns=normalize_visible_columns(cols or defaults.visible_columns),
        bar_colors=colors,
        bar_radius=max(0, min(12, int(data.get("bar_radius", defaults.bar_radius)))),
        bar_height=max(12, min(28, int(data.get("bar_height", defaults.bar_height)))),
        bar_3d=bool(data.get("bar_3d", defaults.bar_3d)),
        bar_label_mode=str(data.get("bar_label_mode", defaults.bar_label_mode)),
        row_height=max(24, min(48, int(data.get("row_height", defaults.row_height)))),
        timescale_mode=str(data.get("timescale_mode", defaults.timescale_mode)),
        show_vertical_grid=bool(data.get("show_vertical_grid", defaults.show_vertical_grid)),
        show_horizontal_grid=bool(data.get("show_horizontal_grid", defaults.show_horizontal_grid)),
        show_alternating_rows=bool(data.get("show_alternating_rows", defaults.show_alternating_rows)),
        show_non_working_shading=bool(data.get("show_non_working_shading", defaults.show_non_working_shading)),
        show_arrows=bool(data.get("show_arrows", defaults.show_arrows)),
        show_status_line=bool(data.get("show_status_line", defaults.show_status_line)),
        show_baseline_bars=bool(data.get("show_baseline_bars", defaults.show_baseline_bars)),
        show_progress_overlay=bool(data.get("show_progress_overlay", defaults.show_progress_overlay)),
        hours_per_day=max(1.0, min(24.0, float(data.get("hours_per_day", defaults.hours_per_day)))),
        days_per_week=max(1, min(7, int(data.get("days_per_week", defaults.days_per_week)))),
        working_weekdays=weekdays or defaults.working_weekdays,
        morning_start=str(data.get("morning_start", defaults.morning_start)),
        morning_end=str(data.get("morning_end", defaults.morning_end)),
        afternoon_start=str(data.get("afternoon_start", defaults.afternoon_start)),
        afternoon_end=str(data.get("afternoon_end", defaults.afternoon_end)),
        table_font_family=str(data.get("table_font_family", defaults.table_font_family)),
        table_font_size=max(8, min(20, int(data.get("table_font_size", defaults.table_font_size)))),
        table_text_color=str(data.get("table_text_color", defaults.table_text_color)),
        table_header_bg=str(data.get("table_header_bg", defaults.table_header_bg)),
        table_header_text_color=str(data.get("table_header_text_color", defaults.table_header_text_color)),
        table_row_bg=str(data.get("table_row_bg", defaults.table_row_bg)),
        table_alternate_row_bg=str(data.get("table_alternate_row_bg", defaults.table_alternate_row_bg)),
        table_summary_row_bg=str(data.get("table_summary_row_bg", defaults.table_summary_row_bg)),
        show_project_summary_task=bool(data.get("show_project_summary_task", defaults.show_project_summary_task)),
    )


def load_config(path: Optional[Path] = None) -> AppConfig:
    target = path or default_config_path()
    if not target.exists():
        return AppConfig()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        ribbon = _ribbon_from_dict(raw.get("ribbon", {})) if isinstance(raw.get("ribbon"), dict) else default_ribbon_config()
        fs_raw = raw.get("file_settings")
        file_settings = _file_settings_from_dict(fs_raw) if isinstance(fs_raw, dict) else FileSettingsConfig()
        raw_ts = str(raw.get("usage_timescale", "day"))
        usage_ts = raw_ts if raw_ts in ("day", "week", "month") else "day"
        default_fmts = {"day": "day_short", "week": "week_iso", "month": "mon_yyyy"}
        raw_fmts = raw.get("usage_date_formats")
        usage_fmts = dict(default_fmts)
        if isinstance(raw_fmts, dict):
            for k in ("day", "week", "month"):
                val = raw_fmts.get(k)
                if isinstance(val, str) and val.strip():
                    usage_fmts[k] = val.strip()
        raw_widths = raw.get("usage_left_col_widths")
        if isinstance(raw_widths, list) and len(raw_widths) == 3:
            usage_widths = [max(44, min(600, int(w))) for w in raw_widths]
        else:
            usage_widths = [220, 72, 128]
        raw_widths_5 = raw.get("usage_left_col_widths_5")
        if isinstance(raw_widths_5, list) and len(raw_widths_5) == 5:
            usage_widths_5 = [max(44, min(600, int(w))) for w in raw_widths_5]
        else:
            usage_widths_5 = [74, 210, 82, 72, 128]
        valid_detail_rows = ["work", "actual_work", "remaining_work"]
        raw_details = raw.get("usage_detail_rows")
        if isinstance(raw_details, list):
            parsed_details = [f for f in valid_detail_rows if f in raw_details]
            usage_detail_rows = parsed_details if parsed_details else list(valid_detail_rows)
        else:
            usage_detail_rows = list(valid_detail_rows)
        raw_hidden = raw.get("table_hidden_columns")
        table_hidden: Dict[str, List[str]] = {}
        if isinstance(raw_hidden, dict):
            for k, vals in raw_hidden.items():
                if k in ("resources", "wbs", "resource_usage", "task_usage") and isinstance(vals, list):
                    cleaned = [str(v) for v in vals]
                    if k in ("resource_usage", "task_usage"):
                        cleaned = [v for v in cleaned if v not in ("id", "name")]
                    table_hidden[k] = cleaned
        raw_res_order = raw.get("resource_col_order")
        res_order = (
            normalize_resource_col_order([str(v) for v in raw_res_order])
            if isinstance(raw_res_order, list)
            else list(DEFAULT_RESOURCE_COL_ORDER)
        )
        raw_usage_order = raw.get("usage_left_col_order")
        usage_order = (
            normalize_usage_left_col_order([str(v) for v in raw_usage_order])
            if isinstance(raw_usage_order, list)
            else list(DEFAULT_USAGE_LEFT_COL_ORDER)
        )
        raw_task_w = raw.get("task_col_widths")
        task_widths: Dict[str, int] = {}
        if isinstance(raw_task_w, dict):
            for k, v in raw_task_w.items():
                try:
                    task_widths[str(k)] = max(36, min(600, int(v)))
                except (ValueError, TypeError):
                    pass
        raw_res_w = raw.get("resource_col_widths")
        res_widths: Dict[str, int] = {}
        if isinstance(raw_res_w, dict):
            for k, v in raw_res_w.items():
                try:
                    res_widths[str(k)] = max(44, min(600, int(v)))
                except (ValueError, TypeError):
                    pass
        raw_gs = raw.get("gantt_split_sizes")
        gantt_split = (
            [max(180, int(raw_gs[0])), max(200, int(raw_gs[1]))]
            if isinstance(raw_gs, list) and len(raw_gs) == 2
            else [460, 740]
        )
        raw_us = raw.get("usage_split_sizes")
        usage_split = (
            [max(180, int(raw_us[0])), max(200, int(raw_us[1]))]
            if isinstance(raw_us, list) and len(raw_us) == 2
            else [520, 740]
        )
        return AppConfig(
            theme=raw.get("theme", "light"),
            language=str(raw.get("language", "auto")).strip() or "auto",
            accent_color=raw.get("accent_color", "#0F6CBD"),
            window_width=int(raw.get("window_width", 1360)),
            window_height=int(raw.get("window_height", 860)),
            gantt_zoom_px_per_day=int(raw.get("gantt_zoom_px_per_day", 34)),
            recent_files=list(raw.get("recent_files", []))[:10],
            ribbon=ribbon,
            file_settings=file_settings,
            usage_timescale=usage_ts,
            usage_date_formats=usage_fmts,
            usage_left_col_widths=usage_widths,
            usage_left_col_widths_5=usage_widths_5,
            usage_left_col_order=usage_order,
            usage_detail_rows=usage_detail_rows,
            table_hidden_columns=table_hidden,
            resource_col_order=res_order,
            task_col_widths=task_widths,
            resource_col_widths=res_widths,
            gantt_split_sizes=gantt_split,
            usage_split_sizes=usage_split,
            autosave_enabled=bool(raw.get("autosave_enabled", True)),
            autosave_interval_minutes=max(1, min(60, int(raw.get("autosave_interval_minutes", 1)))),
            autosave_keep_backups=max(1, min(30, int(raw.get("autosave_keep_backups", 5)))),
        )
    except (OSError, ValueError, KeyError, TypeError):
        return AppConfig()


def save_config(config: AppConfig, path: Optional[Path] = None) -> Path:
    target = path or default_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(asdict(config), indent=2), encoding="utf-8")
    return target
