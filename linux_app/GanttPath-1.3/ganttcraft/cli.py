"""Headless command-line interface for GanttPath™ (zero PyQt6 imports required).

Supports schedule inspection, CI health validation, critical path queries,
task/resource listing, time-phased usage reports, resource leveling, and
format conversion/export (XML, CSV, Usage CSV, JSON) directly from the terminal.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, TextIO

from . import APP_NAME, APP_VERSION
from .core.models import Project, Task
from .core.scheduler import (
    ScheduleResult,
    Scheduler,
    clear_leveling_delays,
    level_resources,
)
from .core.timephased import (
    TimeScale,
    build_timephased_grid,
    export_usage_csv,
    format_hours,
)
from .core.i18n import (
    available_languages,
    get_language,
    install_language_pack,
    is_valid_language_setting,
    set_language,
    t,
    user_locales_dir,
)
from .io.config_store import FileSettingsConfig, format_duration_minutes, load_config, save_config
from .io.csv_export import export_resources_csv, export_tasks_csv
from .io.mpp import get_mpp_backend_status, import_mpp_file
from .io.mpx import import_mpx_text
from .io.xml_msp import export_msp_xml, import_msp_xml

CLI_SUBCOMMANDS = frozenset(
    {
        "info",
        "check",
        "critical",
        "tasks",
        "resources",
        "usage",
        "level",
        "export",
        "convert",
        "backends",
        "lang",
        "gui",
    }
)

HEADLESS_FLAGS = frozenset(
    {
        "-h",
        "--help",
        "-V",
        "--version",
        "--check",
        "--info",
        "--export-csv",
        "--export-xml",
        "--export-json",
    }
)

SUPPORTED_EXTENSIONS = (".xml", ".mpp", ".mpx")


def _extract_lang_flag(argv: Sequence[str]) -> tuple[Optional[str], List[str]]:
    """Strip `--lang <code>` or `--lang=<code>` anywhere in argv."""
    lang: Optional[str] = None
    cleaned: List[str] = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok == "--lang" and i + 1 < len(argv):
            lang = argv[i + 1]
            i += 2
            continue
        if tok.startswith("--lang="):
            lang = tok.split("=", 1)[1]
            i += 1
            continue
        cleaned.append(tok)
        i += 1
    return lang, cleaned


def should_run_cli(argv: Sequence[str]) -> bool:
    """Return True when argv targets the headless CLI instead of the desktop GUI."""
    if not argv:
        return False
    _, cleaned = _extract_lang_flag(argv)
    if not cleaned:
        return False
    first = cleaned[0]
    if first in CLI_SUBCOMMANDS and first != "gui":
        return True
    if first in HEADLESS_FLAGS:
        return True
    return False


def _normalize_legacy_flags(argv: Sequence[str]) -> List[str]:
    """Translate shorthand flags like `--check file.xml` into subcommand form."""
    if not argv:
        return []
    first = argv[0]
    rest = list(argv[1:])
    if first == "--check":
        return ["check", *rest]
    if first == "--info":
        return ["info", *rest]
    if first == "--export-csv":
        return ["export", "--format", "csv", *rest]
    if first == "--export-xml":
        return ["export", "--format", "xml", *rest]
    if first == "--export-json":
        return ["export", "--format", "json", *rest]
    return list(argv)


def load_project_from_path(path: Path | str) -> tuple[Project, ScheduleResult]:
    """Load an .xml, .mpp, or .mpx project file and run the CPM scheduler."""
    p = Path(path).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"File not found: {p}")
    if not p.is_file():
        raise ValueError(f"Path is not a file: {p}")

    ext = p.suffix.lower()
    if ext == ".xml":
        text = p.read_text(encoding="utf-8", errors="replace")
        project = import_msp_xml(text)
    elif ext == ".mpp":
        project = import_mpp_file(p)
    elif ext == ".mpx":
        text = p.read_text(encoding="utf-8", errors="replace")
        project = import_mpx_text(text)
    else:
        raise ValueError(
            f"Unsupported file type '{ext or '(none)'}'. Expected one of: {', '.join(SUPPORTED_EXTENSIONS)}"
        )

    result = Scheduler(project).schedule()
    return project, result


def _fmt_dt(dt: Optional[datetime]) -> str:
    return dt.strftime("%Y-%m-%d %H:%M") if dt else ""


def _fmt_date(dt: Optional[datetime]) -> str:
    return dt.strftime("%Y-%m-%d") if dt else ""


def _fmt_dur(task_minutes: int, project: Project, unit: str) -> str:
    return format_duration_minutes(task_minutes, unit, project.hours_per_day, 5)


def _format_preds(task: Task, minutes_per_day: int) -> str:
    mpd = max(1, minutes_per_day)
    parts: List[str] = []
    for d in task.dependencies:
        lag = ""
        if d.lag_minutes:
            days = d.lag_minutes / mpd
            if float(days).is_integer():
                lag = f"{int(days):+d}d"
            else:
                lag = f"{days:+.2f}".rstrip("0").rstrip(".") + "d"
        parts.append(f"{d.predecessor_id}{d.link_type.value}{lag}")
    return ", ".join(parts)


def _format_task_resources(task: Task, project: Project) -> str:
    parts: List[str] = []
    for asn in project.task_assignments(task.id):
        res = project.get_resource(asn.resource_id)
        if res:
            pct = int(round(asn.units * 100))
            parts.append(f"{res.name} ({pct}%)" if pct != 100 else res.name)
    return ", ".join(parts)


def _write_output(text: str, out_path: Optional[str], stdout: TextIO) -> None:
    if out_path and out_path != "-":
        dest = Path(out_path).expanduser()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
    else:
        stdout.write(text)
        if text and not text.endswith("\n"):
            stdout.write("\n")


def _print_table(headers: List[str], rows: List[List[str]], stdout: TextIO) -> None:
    if not rows:
        return
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            if i < len(widths):
                widths[i] = max(widths[i], len(cell))
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    stdout.write(fmt.format(*headers).rstrip() + "\n")
    stdout.write("  ".join("-" * w for w in widths) + "\n")
    for row in rows:
        padded = row + [""] * (len(headers) - len(row))
        stdout.write(fmt.format(*padded).rstrip() + "\n")


def _task_to_dict(task: Task, project: Project) -> Dict[str, Any]:
    return {
        "id": task.id,
        "wbs": task.wbs,
        "name": task.name,
        "outline_level": task.outline_level,
        "summary": task.summary,
        "milestone": task.milestone,
        "critical": task.critical,
        "missed_deadline": task.missed_deadline,
        "duration_minutes": task.effective_duration_minutes(),
        "work_minutes": task.work_minutes,
        "percent_complete": task.percent_complete,
        "priority": task.priority,
        "constraint_type": task.constraint_type.value,
        "constraint_date": _fmt_dt(task.constraint_date) or None,
        "deadline": _fmt_dt(task.deadline) or None,
        "start": _fmt_dt(task.early_start) or None,
        "finish": _fmt_dt(task.early_finish) or None,
        "late_start": _fmt_dt(task.late_start) or None,
        "late_finish": _fmt_dt(task.late_finish) or None,
        "total_slack_minutes": task.total_slack_minutes,
        "free_slack_minutes": task.free_slack_minutes,
        "leveling_delay_minutes": task.leveling_delay_minutes,
        "predecessors": [
            {
                "predecessor_id": d.predecessor_id,
                "link_type": d.link_type.value,
                "lag_minutes": d.lag_minutes,
            }
            for d in task.dependencies
        ],
        "resources": [
            {
                "resource_id": asn.resource_id,
                "name": (project.get_resource(asn.resource_id).name if project.get_resource(asn.resource_id) else ""),
                "units": asn.units,
                "contour": asn.contour.value,
            }
            for asn in project.task_assignments(task.id)
        ],
        "notes": task.notes,
    }


def _project_to_dict(project: Project, result: ScheduleResult) -> Dict[str, Any]:
    return {
        "title": project.title,
        "start": _fmt_dt(result.project_start),
        "finish": _fmt_dt(result.project_finish),
        "hours_per_day": project.hours_per_day,
        "critical_task_ids": result.critical_task_ids,
        "cycle_detected": result.cycle_detected,
        "warnings": result.warnings,
        "overallocations": [
            {
                "resource_id": s.resource_id,
                "resource_name": (project.get_resource(s.resource_id).name if project.get_resource(s.resource_id) else ""),
                "day": s.day.isoformat(),
                "assigned_units": s.assigned_units,
                "max_units": s.max_units,
                "task_ids": s.task_ids,
            }
            for s in result.overallocations
        ],
        "tasks": [_task_to_dict(t, project) for t in project.tasks],
        "resources": [
            {
                "id": r.id,
                "name": r.name,
                "initials": r.initials,
                "type": r.resource_type.value,
                "max_units": r.max_units,
                "standard_rate": r.standard_rate,
                "overtime_rate": r.overtime_rate,
                "group": r.group,
                "email": r.email,
            }
            for r in project.resources
        ],
        "assignments": [
            {
                "task_id": a.task_id,
                "resource_id": a.resource_id,
                "units": a.units,
                "contour": a.contour.value,
            }
            for a in project.assignments
        ],
    }


def _compute_health_report(project: Project, result: ScheduleResult) -> Dict[str, Any]:
    task_ids = {t.id for t in project.tasks}
    dangling_deps: List[Dict[str, Any]] = []
    for t in project.tasks:
        for d in t.dependencies:
            if d.predecessor_id not in task_ids:
                dangling_deps.append(
                    {"task_id": t.id, "task_name": t.name, "missing_predecessor_id": d.predecessor_id}
                )
            elif d.predecessor_id == t.id:
                dangling_deps.append(
                    {"task_id": t.id, "task_name": t.name, "missing_predecessor_id": d.predecessor_id, "self_link": True}
                )

    missed_deadlines = [
        {
            "task_id": t.id,
            "wbs": t.wbs,
            "name": t.name,
            "deadline": _fmt_dt(t.deadline),
            "finish": _fmt_dt(t.early_finish),
        }
        for t in project.tasks
        if not t.summary and t.missed_deadline
    ]

    zero_dur_non_milestones = [
        {"task_id": t.id, "wbs": t.wbs, "name": t.name}
        for t in project.tasks
        if not t.summary and not t.milestone and t.effective_duration_minutes() == 0
    ]

    overallocations = [
        {
            "resource_id": s.resource_id,
            "resource_name": (project.get_resource(s.resource_id).name if project.get_resource(s.resource_id) else f"R{s.resource_id}"),
            "day": s.day.isoformat(),
            "assigned_pct": int(round(s.assigned_units * 100)),
            "max_pct": int(round(s.max_units * 100)),
            "task_ids": s.task_ids,
        }
        for s in result.overallocations
    ]

    errors: List[str] = []
    warnings: List[str] = []

    if result.cycle_detected:
        errors.append("Circular dependency detected.")
    for dd in dangling_deps:
        if dd.get("self_link"):
            errors.append(f"Task {dd['task_id']} ({dd['task_name']}) depends on itself.")
        else:
            errors.append(
                f"Task {dd['task_id']} ({dd['task_name']}) references missing predecessor ID {dd['missing_predecessor_id']}."
            )
    for md in missed_deadlines:
        warnings.append(
            f"Task {md['task_id']} ({md['name']}) misses deadline {md['deadline']} (finishes {md['finish']})."
        )
    if overallocations:
        unique_res = len({o["resource_id"] for o in overallocations})
        warnings.append(
            f"{len(overallocations)} overallocated resource-day slot(s) across {unique_res} resource(s)."
        )
    for zd in zero_dur_non_milestones:
        warnings.append(
            f"Task {zd['task_id']} ({zd['name']}) has 0 duration but is not marked as a milestone."
        )

    return {
        "title": project.title,
        "start": _fmt_dt(result.project_start),
        "finish": _fmt_dt(result.project_finish),
        "task_count": len(project.tasks),
        "resource_count": len(project.resources),
        "assignment_count": len(project.assignments),
        "cycle_detected": result.cycle_detected,
        "dangling_dependencies": dangling_deps,
        "missed_deadlines": missed_deadlines,
        "overallocations": overallocations,
        "zero_duration_non_milestones": zero_dur_non_milestones,
        "errors": errors,
        "warnings": warnings,
        "ok": len(errors) == 0,
    }


def _cmd_info(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    project, result = load_project_from_path(args.file)
    leaves = [t for t in project.tasks if not t.summary]
    summaries = [t for t in project.tasks if t.summary]
    milestones = [t for t in leaves if t.milestone]
    critical_leaves = [t for t in leaves if t.critical]
    missed = [t for t in leaves if t.missed_deadline]
    total_work_min = sum(t.work_minutes for t in leaves)
    overalloc_resources = sorted({s.resource_id for s in result.overallocations})

    payload = {
        "title": project.title,
        "file": str(Path(args.file)),
        "start": _fmt_dt(result.project_start),
        "finish": _fmt_dt(result.project_finish),
        "hours_per_day": project.hours_per_day,
        "tasks_total": len(project.tasks),
        "tasks_leaf": len(leaves),
        "tasks_summary": len(summaries),
        "milestones": len(milestones),
        "resources": len(project.resources),
        "assignments": len(project.assignments),
        "total_work_hours": round(total_work_min / 60.0, 2),
        "critical_task_count": len(critical_leaves),
        "critical_task_ids": [t.id for t in critical_leaves],
        "overallocation_slots": len(result.overallocations),
        "overallocated_resource_ids": overalloc_resources,
        "missed_deadlines": len(missed),
        "cycle_detected": result.cycle_detected,
        "warnings": result.warnings,
    }

    if args.json:
        stdout.write(json.dumps(payload, indent=2) + "\n")
        return 0

    lines = [
        f"{t('cli.project', 'Project') + ':':<15}{payload['title']}",
        f"{t('cli.file', 'File') + ':':<15}{payload['file']}",
        f"{t('cli.span', 'Schedule Span') + ':':<15}{payload['start']}  ->  {payload['finish']}",
        f"{t('cli.calendar', 'Calendar') + ':':<15}{payload['hours_per_day']}h/day",
        f"{t('cli.tasks', 'Tasks') + ':':<15}"
        + t(
            "cli.tasks_val",
            "{total} total ({leaf} leaf, {summary} summary, {milestones} milestones)",
            total=payload["tasks_total"],
            leaf=payload["tasks_leaf"],
            summary=payload["tasks_summary"],
            milestones=payload["milestones"],
        ),
        f"{t('cli.resources', 'Resources') + ':':<15}"
        + t(
            "cli.resources_val",
            "{count} ({assignments} assignments, {hours:.2f}h work)",
            count=payload["resources"],
            assignments=payload["assignments"],
            hours=payload["total_work_hours"],
        ),
        f"{t('cli.critical_path', 'Critical Path') + ':':<15}"
        + t("cli.critical_val", "{count} leaf task(s)", count=payload["critical_task_count"])
        + (f" [IDs: {', '.join(map(str, payload['critical_task_ids']))}]" if payload["critical_task_ids"] else ""),
        f"{t('cli.overallocs', 'Overallocs') + ':':<15}"
        + t(
            "cli.overallocs_val",
            "{slots} day-slot(s) across {res} resource(s)",
            slots=payload["overallocation_slots"],
            res=len(overalloc_resources),
        ),
        f"{t('cli.deadlines', 'Deadlines') + ':':<15}"
        + t("cli.deadlines_val", "{count} missed", count=payload["missed_deadlines"]),
    ]
    if payload["cycle_detected"]:
        lines.append(f"{t('cli.status', 'Status') + ':':<15}{t('cli.status_error', 'ERROR (circular dependency detected)')}")
    elif payload["missed_deadlines"] or payload["overallocation_slots"]:
        lines.append(f"{t('cli.status', 'Status') + ':':<15}{t('cli.status_warn', 'WARN (review missed deadlines or overallocations)')}")
    else:
        lines.append(f"{t('cli.status', 'Status') + ':':<15}{t('cli.status_ok', 'OK')}")
    stdout.write("\n".join(lines) + "\n")
    return 0


def _cmd_check(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    project, result = load_project_from_path(args.file)
    report = _compute_health_report(project, result)
    failed = bool(report["errors"]) or (args.strict and bool(report["warnings"]))

    if args.json:
        report["passed"] = not failed
        stdout.write(json.dumps(report, indent=2) + "\n")
        return 1 if failed else 0

    stdout.write(f"{t('cli.checking', 'Checking')}: {report['title']} ({args.file})\n")
    stdout.write(f"{t('cli.span_short', 'Span')}:     {report['start']} -> {report['finish']}\n")
    for err in report["errors"]:
        stdout.write(f"  [ERROR] {err}\n")
    for warn in report["warnings"]:
        stdout.write(f"  [WARN]  {warn}\n")

    if not report["errors"] and not report["warnings"]:
        stdout.write(f"{t('cli.check_pass', 'PASS: no issues found.')}\n")
    elif not failed:
        stdout.write(f"{t('cli.check_warn', 'PASS with {warnings} warning(s).', warnings=len(report['warnings']))}\n")
    else:
        stdout.write(
            f"{t('cli.check_fail', 'FAIL: {errors} error(s), {warnings} warning(s).', errors=len(report['errors']), warnings=len(report['warnings']))}\n"
        )
    return 1 if failed else 0


def _cmd_critical(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    project, _ = load_project_from_path(args.file)
    crit = [t for t in project.tasks if not t.summary and t.critical]
    crit.sort(key=lambda t: (t.early_start or datetime.min, t.id))

    if args.json:
        stdout.write(json.dumps([_task_to_dict(t, project) for t in crit], indent=2) + "\n")
        return 0

    if not crit:
        stdout.write("No critical tasks found.\n")
        return 0

    rows = [
        [
            str(t.id),
            t.wbs,
            t.name,
            _fmt_dur(t.effective_duration_minutes(), project, args.units),
            _fmt_dt(t.early_start),
            _fmt_dt(t.early_finish),
            _fmt_dur(t.total_slack_minutes, project, args.units),
        ]
        for t in crit
    ]
    _print_table(["ID", "WBS", "Task Name", "Duration", "Start", "Finish", "Slack"], rows, stdout)
    return 0


def _cmd_tasks(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    project, _ = load_project_from_path(args.file)
    tasks = list(project.tasks)

    if args.critical:
        tasks = [t for t in tasks if t.critical]
    if args.milestones:
        tasks = [t for t in tasks if t.milestone]
    if args.overdue:
        tasks = [t for t in tasks if t.missed_deadline]
    if args.incomplete:
        tasks = [t for t in tasks if t.percent_complete < 100]
    if not args.include_summary and not args.summary_only:
        pass
    if args.summary_only:
        tasks = [t for t in tasks if t.summary]
    if args.search:
        needle = args.search.lower()
        tasks = [
            t
            for t in tasks
            if needle in t.name.lower()
            or needle in t.wbs.lower()
            or needle in _format_task_resources(t, project).lower()
        ]
    if args.limit is not None and args.limit >= 0:
        tasks = tasks[: args.limit]

    if args.json:
        stdout.write(json.dumps([_task_to_dict(t, project) for t in tasks], indent=2) + "\n")
        return 0

    if not tasks:
        stdout.write("No matching tasks.\n")
        return 0

    rows = [
        [
            str(t.id),
            t.wbs,
            ("  " * max(0, t.outline_level)) + t.name,
            _fmt_dur(t.effective_duration_minutes(), project, args.units),
            f"{t.percent_complete}%",
            _fmt_date(t.early_start),
            _fmt_date(t.early_finish),
            "*" if t.critical else "",
            _format_task_resources(t, project),
        ]
        for t in tasks
    ]
    _print_table(["ID", "WBS", "Task Name", "Dur", "Done", "Start", "Finish", "C", "Resources"], rows, stdout)
    return 0


def _cmd_resources(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    project, result = load_project_from_path(args.file)
    overalloc_days: Dict[int, int] = {}
    for s in result.overallocations:
        overalloc_days[s.resource_id] = overalloc_days.get(s.resource_id, 0) + 1

    grid = build_timephased_grid(project, mode="resource", timescale=TimeScale.DAY)
    total_work_by_res: Dict[int, int] = {r.entity_id: r.total_minutes for r in grid.rows}
    asn_count_by_res: Dict[int, int] = {}
    for a in project.assignments:
        asn_count_by_res[a.resource_id] = asn_count_by_res.get(a.resource_id, 0) + 1

    resources = list(project.resources)
    if args.overallocated:
        resources = [r for r in resources if overalloc_days.get(r.id, 0) > 0]

    payload = [
        {
            "id": r.id,
            "name": r.name,
            "type": r.resource_type.value,
            "max_pct": int(round(r.max_units * 100)),
            "standard_rate": r.standard_rate,
            "assignments": asn_count_by_res.get(r.id, 0),
            "work_hours": round(total_work_by_res.get(r.id, 0) / 60.0, 2),
            "overallocated_days": overalloc_days.get(r.id, 0),
            "group": r.group,
            "email": r.email,
        }
        for r in resources
    ]

    if args.json:
        stdout.write(json.dumps(payload, indent=2) + "\n")
        return 0

    if not payload:
        stdout.write("No matching resources.\n")
        return 0

    rows = [
        [
            str(r["id"]),
            r["name"],
            r["type"],
            f"{r['max_pct']}%",
            str(r["assignments"]),
            f"{r['work_hours']:.2f}h",
            str(r["overallocated_days"]),
            r["group"],
        ]
        for r in payload
    ]
    _print_table(["ID", "Resource Name", "Type", "Max", "Tasks", "Work", "Overalloc Days", "Group"], rows, stdout)
    return 0


def _cmd_usage(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    project, _ = load_project_from_path(args.file)
    ts = TimeScale(args.scale)
    grid = build_timephased_grid(
        project,
        mode=args.mode,
        timescale=ts,
        overallocated_only=args.overallocated,
    )
    metrics = [m.strip().lower() for m in args.metrics.split(",") if m.strip()] if args.metrics else None

    if args.csv is not None or args.output:
        csv_text = export_usage_csv(grid, detail_rows=metrics)
        dest = args.csv if args.csv is not None else args.output
        _write_output(csv_text, dest, stdout)
        return 0

    if args.json:
        data = {
            "mode": grid.mode,
            "timescale": grid.timescale.value,
            "buckets": [{"key": b.key, "label": b.label, "start": b.start_date.isoformat(), "end": b.end_date.isoformat()} for b in grid.buckets],
            "rows": [
                {
                    "id": r.display_id,
                    "name": r.name,
                    "subtitle": r.subtitle,
                    "total_hours": round(r.total_minutes / 60.0, 2),
                    "overallocated": r.has_overallocation,
                    "children": [
                        {
                            "name": (c.task_name if r.kind == "resource" else c.resource_name),
                            "units_pct": int(round(c.units * 100)),
                            "contour": c.contour.value,
                            "total_hours": round(c.total_minutes / 60.0, 2),
                        }
                        for c in r.children
                    ],
                }
                for r in grid.rows
            ],
        }
        stdout.write(json.dumps(data, indent=2) + "\n")
        return 0

    if not grid.rows:
        stdout.write("No matching usage rows.\n")
        return 0

    rows = [
        [
            r.display_id,
            r.name,
            r.subtitle,
            format_hours(r.total_minutes, blank_zero=False) + "h",
            "YES" if r.has_overallocation else "no",
            str(len(r.children)),
        ]
        for r in grid.rows
    ]
    kind_label = "Resource" if args.mode == "resource" else "Task"
    _print_table(["ID", f"{kind_label} Name", "Info", "Total Work", "Overalloc", "Items"], rows, stdout)
    return 0


def _cmd_level(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    project, before_result = load_project_from_path(args.file)
    before_count = len(before_result.overallocations)
    if args.clear:
        changed = clear_leveling_delays(project)
        action = "cleared"
    else:
        changed = level_resources(project, max_iterations=args.max_iterations)
        action = "shifts_applied"
    after_result = Scheduler(project).schedule()

    out_path = args.file if args.in_place else args.output
    saved_to: Optional[str] = None
    if out_path:
        xml_text = export_msp_xml(project, duration_unit=args.units)
        _write_output(xml_text, out_path, stdout)
        saved_to = out_path

    payload = {
        "title": project.title,
        "action": "clear" if args.clear else "level",
        action: changed,
        "overallocations_before": before_count,
        "overallocations_after": len(after_result.overallocations),
        "project_finish_before": _fmt_dt(before_result.project_finish),
        "project_finish_after": _fmt_dt(after_result.project_finish),
        "saved_to": saved_to,
    }
    if args.json:
        stdout.write(json.dumps(payload, indent=2) + "\n")
        return 0

    stdout.write(f"Project:        {payload['title']}\n")
    stdout.write(f"Action:         {payload['action']} ({changed} task update(s))\n")
    stdout.write(f"Overallocs:     {payload['overallocations_before']} -> {payload['overallocations_after']}\n")
    stdout.write(f"Project Finish: {payload['project_finish_before']} -> {payload['project_finish_after']}\n")
    if saved_to:
        stdout.write(f"Saved XML to:   {saved_to}\n")
    return 0


def _export_by_format(
    project: Project,
    result: ScheduleResult,
    fmt: str,
    units: str,
    mode: str,
    scale: str,
    overallocated: bool,
) -> str:
    fs = FileSettingsConfig(duration_unit=units, hours_per_day=project.hours_per_day)
    if fmt == "xml":
        return export_msp_xml(project, duration_unit=units)
    if fmt == "csv":
        return export_tasks_csv(project, file_settings=fs)
    if fmt == "resources-csv":
        return export_resources_csv(project)
    if fmt == "usage-csv":
        grid = build_timephased_grid(
            project,
            mode=mode,
            timescale=TimeScale(scale),
            overallocated_only=overallocated,
        )
        return export_usage_csv(grid)
    if fmt == "json":
        return json.dumps(_project_to_dict(project, result), indent=2) + "\n"
    raise ValueError(f"Unsupported export format: {fmt}")


def _cmd_export(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    project, result = load_project_from_path(args.file)
    rendered = _export_by_format(
        project,
        result,
        fmt=args.format,
        units=args.units,
        mode=args.mode,
        scale=args.scale,
        overallocated=args.overallocated,
    )
    _write_output(rendered, args.output, stdout)
    return 0


def _cmd_convert(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    project, result = load_project_from_path(args.file)
    out = Path(args.output).expanduser()
    ext = out.suffix.lower()
    if ext == ".xml":
        fmt = "xml"
    elif ext == ".csv":
        fmt = "csv"
    elif ext == ".json":
        fmt = "json"
    else:
        raise ValueError(f"Cannot infer output format from '{out.name}'. Use .xml, .csv, or .json.")

    rendered = _export_by_format(
        project,
        result,
        fmt=fmt,
        units=args.units,
        mode="resource",
        scale="day",
        overallocated=False,
    )
    _write_output(rendered, str(out), stdout)
    stdout.write(
        t(
            "cli.converted",
            "Converted {src} -> {dst} ({fmt}, {count} tasks)",
            src=args.file,
            dst=out,
            fmt=fmt.upper(),
            count=len(project.tasks),
        )
        + "\n"
    )
    return 0


def _cmd_backends(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    st = get_mpp_backend_status()
    summary = st.summary()
    payload = {
        "builtin_mpp14_ready": st.builtin_mpp14_ready,
        "olefile_installed": st.olefile_installed,
        "mpxj_installed": st.mpxj_installed,
        "jpype_installed": st.jpype_installed,
        "java_available": st.java_available,
        "full_mpp_ready": st.full_mpp_ready,
        "summary": summary,
    }
    if args.json:
        stdout.write(json.dumps(payload, indent=2) + "\n")
        return 0
    stdout.write(
        f"{t('cli.mpp14_label', 'MPP14+ (Project 2010-365)')}: "
        f"{t('cli.available_native', 'available (native Python)') if st.builtin_mpp14_ready else t('cli.unavailable', 'unavailable')}\n"
    )
    stdout.write(
        f"{t('cli.mpp_legacy_label', 'Legacy MPP (Project 98-2007)')}: "
        f"{t('cli.available_mpxj', 'available (MPXJ + Java)') if st.full_mpp_ready else t('cli.optional_mpxj', 'optional (install mpxj + JRE)')}\n"
    )
    stdout.write(f"{t('cli.summary', 'Summary')}: {summary}\n")
    return 0


def _cmd_lang(args: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    action = args.lang_action or "list"
    if action == "list":
        langs = available_languages()
        active = get_language()
        if args.json:
            stdout.write(
                json.dumps(
                    {
                        "active": active,
                        "configured": load_config().language,
                        "user_locales_dir": str(user_locales_dir(create=False)),
                        "languages": langs,
                    },
                    indent=2,
                )
                + "\n"
            )
            return 0
        stdout.write(t("cli.lang_header", "Available languages (active: {active}):", active=active) + "\n")
        for entry in langs:
            src_lbl = (
                t("cli.lang_builtin", "built-in")
                if entry["source"] == "builtin"
                else t("cli.lang_user", "user pack")
            )
            mark = f" [{t('cli.lang_active', 'active')}]" if entry["code"] == active else ""
            stdout.write(f"  {entry['code']:<8} {entry['native_name']} ({entry['english_name']}) — {src_lbl}{mark}\n")
        stdout.write(t("cli.lang_dir", "Custom packs folder: {path}", path=user_locales_dir(create=False)) + "\n")
        return 0

    if action == "set":
        raw_code = str(args.code or "").strip()
        if not is_valid_language_setting(raw_code):
            stderr.write(
                t(
                    "cli.lang_unknown",
                    "Unsupported language code '{code}'. Run `ganttpath lang list` to see available codes.",
                    code=raw_code,
                )
                + "\n"
            )
            return 2
        cfg = load_config()
        cfg.language = "auto" if raw_code.lower() in ("auto", "system", "default") else raw_code
        save_config(cfg)
        active = set_language(cfg.language)
        stdout.write(
            t(
                "cli.lang_set_ok",
                "Default language saved as '{setting}' (active: {active}).",
                setting=cfg.language,
                active=active,
            )
            + "\n"
        )
        return 0

    if action == "install":
        code, dest = install_language_pack(args.file, code=args.code)
        stdout.write(
            t("cli.lang_install_ok", "Installed language pack '{code}' to {path}.", code=code, path=dest) + "\n"
        )
        return 0

    stderr.write(f"Unknown lang action: {action}\n")
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ganttpath",
        description=f"{APP_NAME}™ {APP_VERSION} — Headless CLI (Linux & macOS) for CPM scheduling, validation, and export.",
        epilog=(
            "Shortcuts: `--check`, `--info`, `--export-csv`, `--export-xml`, `--export-json`.\n"
            "Passing no arguments (or a single .xml/.mpp/.mpx path) launches the desktop GUI."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-V", "--version", action="version", version=f"{APP_NAME} {APP_VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    # info
    p_info = sub.add_parser("info", help="Show schedule summary, span, counts, and health.")
    p_info.add_argument("file", help="Path to .xml, .mpp, or .mpx schedule.")
    p_info.add_argument("--json", action="store_true", help="Output JSON.")

    # check
    p_chk = sub.add_parser("check", help="Validate schedule (cycles, dangling links, deadlines, overallocations).")
    p_chk.add_argument("file", help="Path to .xml, .mpp, or .mpx schedule.")
    p_chk.add_argument("--strict", action="store_true", help="Exit non-zero on warnings as well as errors.")
    p_chk.add_argument("--json", action="store_true", help="Output JSON report.")

    # critical
    p_crit = sub.add_parser("critical", help="List tasks on the critical path.")
    p_crit.add_argument("file", help="Path to .xml, .mpp, or .mpx schedule.")
    p_crit.add_argument("--units", choices=["minutes", "hours", "days", "weeks"], default="days")
    p_crit.add_argument("--json", action="store_true", help="Output JSON.")

    # tasks
    p_tasks = sub.add_parser("tasks", help="List and filter tasks.")
    p_tasks.add_argument("file", help="Path to .xml, .mpp, or .mpx schedule.")
    p_tasks.add_argument("--critical", action="store_true", help="Show critical tasks only.")
    p_tasks.add_argument("--milestones", action="store_true", help="Show milestones only.")
    p_tasks.add_argument("--overdue", action="store_true", help="Show tasks missing their deadline.")
    p_tasks.add_argument("--incomplete", action="store_true", help="Show tasks under 100%% complete.")
    p_tasks.add_argument("--summary-only", action="store_true", help="Show summary tasks only.")
    p_tasks.add_argument("--include-summary", action="store_true", help="Include summary rows (default).")
    p_tasks.add_argument("--search", help="Case-insensitive filter on task name, WBS, or resources.")
    p_tasks.add_argument("--limit", type=int, help="Limit number of rows returned.")
    p_tasks.add_argument("--units", choices=["minutes", "hours", "days", "weeks"], default="days")
    p_tasks.add_argument("--json", action="store_true", help="Output JSON.")

    # resources
    p_res = sub.add_parser("resources", help="List resources, workloads, and overallocation counts.")
    p_res.add_argument("file", help="Path to .xml, .mpp, or .mpx schedule.")
    p_res.add_argument("--overallocated", action="store_true", help="Show overallocated resources only.")
    p_res.add_argument("--json", action="store_true", help="Output JSON.")

    # usage
    p_use = sub.add_parser("usage", help="Inspect or export time-phased Resource/Task Usage grids.")
    p_use.add_argument("file", help="Path to .xml, .mpp, or .mpx schedule.")
    p_use.add_argument("--mode", choices=["resource", "task"], default="resource")
    p_use.add_argument("--scale", choices=["day", "week", "month"], default="day")
    p_use.add_argument("--overallocated", action="store_true", help="Show overallocated rows only.")
    p_use.add_argument("--metrics", help="Comma-separated metrics for CSV (e.g. work,actual,remaining).")
    p_use.add_argument("--csv", nargs="?", const="-", help="Export usage CSV to path (or stdout if omitted).")
    p_use.add_argument("-o", "--output", help="Output file path.")
    p_use.add_argument("--json", action="store_true", help="Output JSON.")

    # level
    p_lvl = sub.add_parser("level", help="Level overallocated resources (or clear leveling delays).")
    p_lvl.add_argument("file", help="Path to .xml, .mpp, or .mpx schedule.")
    p_lvl.add_argument("--clear", action="store_true", help="Clear existing leveling delays instead of leveling.")
    p_lvl.add_argument("--max-iterations", type=int, default=40, help="Maximum leveling passes (default: 40).")
    p_lvl.add_argument("--units", choices=["minutes", "hours", "days", "weeks"], default="days")
    p_lvl.add_argument("-o", "--output", help="Write leveled MSPDI XML to this path.")
    p_lvl.add_argument("--in-place", action="store_true", help="Overwrite input file with leveled XML.")
    p_lvl.add_argument("--json", action="store_true", help="Output JSON.")

    # export
    p_exp = sub.add_parser("export", help="Export schedule to XML, CSV, Resources CSV, Usage CSV, or JSON.")
    p_exp.add_argument("file", help="Path to .xml, .mpp, or .mpx schedule.")
    p_exp.add_argument(
        "--format",
        choices=["xml", "csv", "resources-csv", "usage-csv", "json"],
        default="csv",
        help="Output format (default: csv).",
    )
    p_exp.add_argument("--mode", choices=["resource", "task"], default="resource", help="Mode for usage-csv.")
    p_exp.add_argument("--scale", choices=["day", "week", "month"], default="day", help="Scale for usage-csv.")
    p_exp.add_argument("--overallocated", action="store_true", help="Overallocated filter for usage-csv.")
    p_exp.add_argument("--units", choices=["minutes", "hours", "days", "weeks"], default="days")
    p_exp.add_argument("-o", "--output", default="-", help="Output file path (default: stdout).")

    # convert
    p_conv = sub.add_parser("convert", help="Convert .mpp/.mpx/.xml to .xml, .csv, or .json by output extension.")
    p_conv.add_argument("file", help="Input .xml, .mpp, or .mpx path.")
    p_conv.add_argument("-o", "--output", required=True, help="Output file path (.xml, .csv, or .json).")
    p_conv.add_argument("--units", choices=["minutes", "hours", "days", "weeks"], default="days")

    # backends
    p_back = sub.add_parser("backends", help="Report local .mpp import backend availability.")
    p_back.add_argument("--json", action="store_true", help="Output JSON.")

    # lang
    p_lang = sub.add_parser("lang", help="List built-in languages, set default language, or install a custom JSON pack.")
    lang_sub = p_lang.add_subparsers(dest="lang_action")
    p_lang_list = lang_sub.add_parser("list", help="List available built-in and custom languages.")
    p_lang_list.add_argument("--json", action="store_true", help="Output JSON.")
    p_lang_set = lang_sub.add_parser("set", help="Persist the default language (auto, en, de, es, zh_CN, ja, pt_BR, fr, ko).")
    p_lang_set.add_argument("code", help="Language code or 'auto'.")
    p_lang_inst = lang_sub.add_parser("install", help="Install a custom JSON language pack into ~/.config/ganttcraft/locales/.")
    p_lang_inst.add_argument("file", help="Path to a valid JSON translation file.")
    p_lang_inst.add_argument("--code", help="Override target language code (defaults to filename or meta.code).")
    p_lang.add_argument("--json", action="store_true", help="Output JSON when listing languages.")

    return parser


def run_cli(
    argv: Optional[Sequence[str]] = None,
    stdout: Optional[TextIO] = None,
    stderr: Optional[TextIO] = None,
) -> int:
    """Execute the headless CLI and return a POSIX exit code."""
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    raw_args = list(sys.argv[1:] if argv is None else argv)
    lang_override, stripped_args = _extract_lang_flag(raw_args)
    if lang_override:
        set_language(lang_override)
    else:
        set_language(load_config().language)
    norm_args = _normalize_legacy_flags(stripped_args)

    parser = build_parser()
    try:
        args = parser.parse_args(norm_args)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 0

    handlers = {
        "info": _cmd_info,
        "check": _cmd_check,
        "critical": _cmd_critical,
        "tasks": _cmd_tasks,
        "resources": _cmd_resources,
        "usage": _cmd_usage,
        "level": _cmd_level,
        "export": _cmd_export,
        "convert": _cmd_convert,
        "backends": _cmd_backends,
        "lang": _cmd_lang,
    }
    handler = handlers.get(args.command)
    if handler is None:
        err.write(f"Unknown command: {args.command}\n")
        return 2

    try:
        return handler(args, out, err)
    except Exception as exc:
        err.write(f"Error: {exc}\n")
        return 2
