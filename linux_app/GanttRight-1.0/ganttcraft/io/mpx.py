"""Clean-room parser for legacy MPX (text-delimited exchange) project files."""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from typing import Dict, List

from ..core.calendar import default_standard_calendar
from ..core.models import (
    Assignment,
    Dependency,
    LinkType,
    Project,
    Resource,
    ResourceType,
    Task,
)
from ..core.scheduler import Scheduler

_DUR_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([mhdw]?)\s*$", re.IGNORECASE)
_PRED_RE = re.compile(r"^\s*(\d+)\s*(FS|SS|FF|SF)?\s*([+-]\s*[0-9]+(?:\.[0-9]+)?\s*[mhdw]?)?\s*$", re.IGNORECASE)


def _parse_duration_minutes(raw: str, minutes_per_day: int = 480) -> int:
    match = _DUR_RE.match(raw or "")
    if not match:
        return minutes_per_day
    value = float(match.group(1))
    unit = (match.group(2) or "d").lower()
    if unit == "m":
        return int(round(value))
    if unit == "h":
        return int(round(value * 60))
    if unit == "w":
        return int(round(value * minutes_per_day * 5))
    return int(round(value * minutes_per_day))


def _parse_predecessors(raw: str, minutes_per_day: int = 480) -> List[Dependency]:
    deps: List[Dependency] = []
    if not raw.strip():
        return deps
    for part in raw.split(","):
        match = _PRED_RE.match(part)
        if not match:
            continue
        pred_id = int(match.group(1))
        ltype_str = (match.group(2) or "FS").upper()
        lag_raw = (match.group(3) or "").replace(" ", "")
        lag_minutes = 0
        if lag_raw:
            sign = -1 if lag_raw.startswith("-") else 1
            lag_minutes = sign * _parse_duration_minutes(lag_raw[1:], minutes_per_day)
        deps.append(Dependency(predecessor_id=pred_id, link_type=LinkType(ltype_str), lag_minutes=lag_minutes))
    return deps


def import_mpx_text(content: str) -> Project:
    """Import a legacy MPX file (records 10, 50, 70, 75)."""
    project = Project(title="Imported MPX Project")
    std = default_standard_calendar()
    project.calendars[std.calendar_id] = std

    delimiter = ","
    reader = csv.reader(io.StringIO(content), delimiter=delimiter)
    raw_rows = list(reader)

    # Detect alternate delimiter from MPX header record if present
    if raw_rows and raw_rows[0] and raw_rows[0][0].startswith("MPX"):
        if len(raw_rows[0]) >= 3 and raw_rows[0][2] in (",", ";", "\t"):
            delimiter = raw_rows[0][2]
            raw_rows = list(csv.reader(io.StringIO(content), delimiter=delimiter))

    task_id_by_seq: Dict[int, int] = {}
    res_id_by_seq: Dict[int, int] = {}
    pending_preds: List[tuple[Task, str]] = []

    for row in raw_rows:
        if not row:
            continue
        rec = row[0].strip()
        if rec == "30" and len(row) >= 2:
            project.title = row[1].strip() or project.title
            if len(row) >= 4 and row[3].strip():
                for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
                    try:
                        project.start_date = datetime.strptime(row[3].strip(), fmt).replace(hour=9, minute=0)
                        break
                    except ValueError:
                        continue
        elif rec == "50" and len(row) >= 2:
            rid = project.allocate_resource_id()
            seq = int(row[1]) if row[1].strip().isdigit() else rid
            name = row[2].strip() if len(row) >= 3 else f"Resource {rid}"
            initials = row[3].strip() if len(row) >= 4 else name[:2].upper()
            rate = float(row[4]) if len(row) >= 5 and row[4].strip() else 0.0
            res = Resource(
                id=rid,
                name=name,
                initials=initials,
                resource_type=ResourceType.WORK,
                standard_rate=rate,
            )
            project.resources.append(res)
            res_id_by_seq[seq] = rid
        elif rec == "70" and len(row) >= 3:
            tid = project.allocate_task_id()
            seq = int(row[1]) if row[1].strip().isdigit() else tid
            name = row[2].strip()
            dur_str = row[3].strip() if len(row) >= 4 else "1d"
            level_str = row[4].strip() if len(row) >= 5 else "0"
            pct_str = row[5].strip() if len(row) >= 6 else "0"
            pred_str = row[6].strip() if len(row) >= 7 else ""
            dur_min = _parse_duration_minutes(dur_str, project.minutes_per_day)
            task = Task(
                id=tid,
                name=name,
                duration_minutes=dur_min,
                milestone=(dur_min == 0),
                outline_level=max(0, int(level_str) if level_str.isdigit() else 0),
                percent_complete=max(0, min(100, int(pct_str) if pct_str.isdigit() else 0)),
            )
            project.tasks.append(task)
            task_id_by_seq[seq] = tid
            if pred_str:
                pending_preds.append((task, pred_str))
        elif rec == "75" and len(row) >= 3:
            t_seq = int(row[1]) if row[1].strip().isdigit() else 0
            r_seq = int(row[2]) if row[2].strip().isdigit() else 0
            units = float(row[3]) if len(row) >= 4 and row[3].strip() else 1.0
            tid = task_id_by_seq.get(t_seq)
            rid = res_id_by_seq.get(r_seq)
            if tid and rid:
                project.assignments.append(
                    Assignment(
                        id=project.allocate_assignment_id(),
                        task_id=tid,
                        resource_id=rid,
                        units=units,
                    )
                )

    for task, pred_str in pending_preds:
        parsed = _parse_predecessors(pred_str, project.minutes_per_day)
        task.dependencies = [
            Dependency(
                predecessor_id=task_id_by_seq.get(d.predecessor_id, d.predecessor_id),
                link_type=d.link_type,
                lag_minutes=d.lag_minutes,
            )
            for d in parsed
        ]

    Scheduler(project).schedule()
    return project
