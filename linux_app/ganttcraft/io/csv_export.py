"""CSV exporters for tasks and resources."""

from __future__ import annotations

import csv
import io

from ..core.models import Project


def export_tasks_csv(project: Project) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "ID",
            "WBS",
            "Name",
            "OutlineLevel",
            "DurationDays",
            "WorkHours",
            "PercentComplete",
            "Start",
            "Finish",
            "Critical",
            "TotalSlackDays",
            "Predecessors",
            "Constraint",
            "Notes",
        ]
    )
    for task in project.tasks:
        preds = ", ".join(
            f"{d.predecessor_id}{d.link_type.value}"
            + (f"{d.lag_minutes // 480:+d}d" if d.lag_minutes else "")
            for d in task.dependencies
        )
        writer.writerow(
            [
                task.id,
                task.wbs,
                task.name,
                task.outline_level,
                f"{task.effective_duration_minutes() / project.minutes_per_day:.2f}",
                f"{task.work_minutes / 60:.2f}",
                task.percent_complete,
                task.early_start.isoformat() if task.early_start else "",
                task.early_finish.isoformat() if task.early_finish else "",
                "Yes" if task.critical else "No",
                f"{task.total_slack_minutes / project.minutes_per_day:.2f}",
                preds,
                task.constraint_type.value,
                task.notes,
            ]
        )
    return buf.getvalue()


def export_resources_csv(project: Project) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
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
