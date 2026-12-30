"""Persistent user configuration and Ribbon customization store under XDG_CONFIG_HOME."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional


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


@dataclass
class AppConfig:
    theme: str = "light"  # "light" | "dark" | "colorful"
    accent_color: str = "#0F6CBD"
    window_width: int = 1360
    window_height: int = 860
    gantt_zoom_px_per_day: int = 34
    recent_files: List[str] = field(default_factory=list)
    ribbon: RibbonConfig = field(default_factory=lambda: default_ribbon_config())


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
                        ],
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
                        "Documentation",
                        [
                            RibbonItemConfig("open_about", "large"),
                            RibbonItemConfig("open_shortcuts", "small"),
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
    return RibbonConfig(
        collapsed=bool(data.get("collapsed", False)),
        qat_commands=list(data.get("qat_commands", ["save", "undo", "redo"])),
        tabs=tabs or default_ribbon_config().tabs,
    )


def load_config(path: Optional[Path] = None) -> AppConfig:
    target = path or default_config_path()
    if not target.exists():
        return AppConfig()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        ribbon = _ribbon_from_dict(raw.get("ribbon", {})) if isinstance(raw.get("ribbon"), dict) else default_ribbon_config()
        return AppConfig(
            theme=raw.get("theme", "light"),
            accent_color=raw.get("accent_color", "#0F6CBD"),
            window_width=int(raw.get("window_width", 1360)),
            window_height=int(raw.get("window_height", 860)),
            gantt_zoom_px_per_day=int(raw.get("gantt_zoom_px_per_day", 34)),
            recent_files=list(raw.get("recent_files", []))[:10],
            ribbon=ribbon,
        )
    except (OSError, ValueError, KeyError, TypeError):
        return AppConfig()


def save_config(config: AppConfig, path: Optional[Path] = None) -> Path:
    target = path or default_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(asdict(config), indent=2), encoding="utf-8")
    return target
