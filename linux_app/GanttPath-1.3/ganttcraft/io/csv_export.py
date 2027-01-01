"""CSV exporters exporting all populated exposable Task Sheet columns and resources."""

from __future__ import annotations

import csv
import io
from typing import Callable, List, Optional, Tuple

from ..core.custom_fields import evaluate_and_format_custom_field
from ..core.models import Project, Task
from .config_store import FileSettingsConfig, format_duration_minutes


def _format_preds(task: Task, minutes_per_day: int) -> str:
    parts: List[str] = []
    mpd = max(1, minutes_per_day)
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


def _format_resources(task: Task, project: Project) -> str:
    names: List[str] = []
    for asn in project.task_assignments(task.id):
        res = project.get_resource(asn.resource_id)
        if res:
            pct = int(round(asn.units * 100))
            names.append(f"{res.name} ({pct}%)" if pct != 100 else res.name)
    return ", ".join(names)


def export_tasks_csv(
    project: Project,
    file_settings: Optional[FileSettingsConfig] = None,
) -> str:
    """Export every exposable Task Sheet column that has at least one populated value."""
    fs = file_settings or FileSettingsConfig(hours_per_day=project.hours_per_day)
    dur_unit = fs.duration_unit
    hpd = fs.hours_per_day
    dpw = fs.days_per_week
    mpd = max(1, project.minutes_per_day)

    def fmt_dur(mins: int) -> str:
        return format_duration_minutes(mins, dur_unit, hpd, dpw)

    # (header, raw_value_extractor, is_boolean_flag)
    # Every exposable column is included in the CSV if at least one task carries a value for it.
    columns: List[Tuple[str, Callable[[Task], str], bool]] = [
        ("ID", lambda t: str(t.id), False),
        ("WBS", lambda t: t.wbs, False),
        ("Task Name", lambda t: t.name, False),
        ("Outline Level", lambda t: str(t.outline_level), False),
        ("Duration", lambda t: fmt_dur(t.effective_duration_minutes()), False),
        ("Duration Days", lambda t: f"{t.effective_duration_minutes() / mpd:.2f}", False),
        ("% Complete", lambda t: str(t.percent_complete), False),
        ("Predecessors", lambda t: _format_preds(t, mpd), False),
        ("Start", lambda t: t.early_start.strftime("%Y-%m-%d %H:%M") if t.early_start else "", False),
        ("Finish", lambda t: t.early_finish.strftime("%Y-%m-%d %H:%M") if t.early_finish else "", False),
        ("Late Start", lambda t: t.late_start.strftime("%Y-%m-%d %H:%M") if t.late_start else "", False),
        ("Late Finish", lambda t: t.late_finish.strftime("%Y-%m-%d %H:%M") if t.late_finish else "", False),
        ("Total Slack", lambda t: fmt_dur(t.total_slack_minutes), False),
        ("Free Slack", lambda t: fmt_dur(t.free_slack_minutes), False),
        ("Priority", lambda t: str(t.priority), False),
        ("Resources", lambda t: _format_resources(t, project), False),
        ("Work Hours", lambda t: f"{t.work_minutes / 60:.2f}" if t.work_minutes else "", False),
        ("Constraint", lambda t: t.constraint_type.label, False),
        ("Constraint Date", lambda t: t.constraint_date.strftime("%Y-%m-%d %H:%M") if t.constraint_date else "", False),
        ("Deadline", lambda t: t.deadline.strftime("%Y-%m-%d %H:%M") if t.deadline else "", False),
        ("Schedule Mode", lambda t: t.schedule_mode.value.replace("_", " ").title(), False),
        ("Effort Driven", lambda t: "Yes" if t.effort_driven else "", True),
        ("Milestone", lambda t: "Yes" if t.milestone else "", True),
        ("Summary", lambda t: "Yes" if t.summary else "", True),
        ("Critical", lambda t: "Yes" if t.critical else "", True),
        ("Leveling Delay", lambda t: fmt_dur(t.leveling_delay_minutes) if t.leveling_delay_minutes else "", False),
        ("Fixed Cost", lambda t: f"{t.fixed_cost:.2f}" if t.fixed_cost else "", False),
        ("Baseline Start", lambda t: t.baseline_start.strftime("%Y-%m-%d %H:%M") if t.baseline_start else "", False),
        ("Baseline Finish", lambda t: t.baseline_finish.strftime("%Y-%m-%d %H:%M") if t.baseline_finish else "", False),
        (
            "Baseline Duration",
            lambda t: fmt_dur(t.baseline_duration_minutes) if t.baseline_duration_minutes is not None else "",
            False,
        ),
        ("Notes", lambda t: t.notes.strip(), False),
    ]

    for cf in getattr(project, "custom_fields", []):
        columns.append(
            (
                cf.name,
                lambda t, _cf=cf: evaluate_and_format_custom_field(
                    _cf,
                    t,
                    project,
                    duration_unit=dur_unit,
                    hours_per_day=hpd,
                    days_per_week=dpw,
                ),
                False,
            )
        )

    # Determine which exposable columns have at least one non-empty value
    active_columns: List[Tuple[str, Callable[[Task], str], bool]] = []
    for header, getter, is_bool in columns:
        if any(getter(t).strip() != "" for t in project.tasks):
            active_columns.append((header, getter, is_bool))

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([hdr for hdr, _, _ in active_columns])
    for task in project.tasks:
        row = []
        for _hdr, getter, is_bool in active_columns:
            val = getter(task)
            if is_bool and val == "":
                val = "No"
            row.append(val)
        writer.writerow(row)
    return buf.getvalue()


def export_resources_csv(project: Project) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        ["ID", "Name", "Initials", "Type", "MaxUnitsPct", "StandardRate", "OvertimeRate", "Group", "Email"]
    )
    for res in project.resources:
        writer.writerow(
            [
                res.id,
                res.name,
                res.initials,
                res.resource_type.value,
                f"{res.max_units * 100:.0f}",
                f"{res.standard_rate:.2f}",
                f"{res.overtime_rate:.2f}",
                res.group,
                res.email,
            ]
        )
    return buf.getvalue()
