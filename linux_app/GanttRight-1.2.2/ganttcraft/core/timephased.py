"""Clean-room time-phased work allocation engine for Resource Usage and Task Usage grids."""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import Enum
from typing import Dict, List, Optional, Tuple

from .calendar import Calendar
from .models import Assignment, ContourType, Project, Resource, ResourceType, Task
from .scheduler import Scheduler


class TimeScale(str, Enum):
    """Display bucket granularity for time-phased usage grids."""

    DAY = "day"
    WEEK = "week"
    MONTH = "month"


DEFAULT_DATE_FORMATS: Dict[TimeScale, str] = {
    TimeScale.DAY: "day_short",
    TimeScale.WEEK: "week_iso",
    TimeScale.MONTH: "mon_yyyy",
}

DATE_FORMAT_OPTIONS: Dict[TimeScale, List[Tuple[str, str]]] = {
    TimeScale.DAY: [
        ("day_short", "Mon 5 / Jan 05"),
        ("dow_mmdd", "Mon 01/05"),
        ("month_day", "Jan 5"),
        ("mm_dd", "01/05"),
        ("dd_mm", "05/01"),
        ("iso", "2026-01-05"),
        ("dow_num", "M 5"),
    ],
    TimeScale.WEEK: [
        ("week_iso", "W02 / Jan 5–11"),
        ("week_of", "Week of Jan 5"),
        ("range_short", "Jan 5–11"),
        ("range_slash", "01/05–01/11"),
        ("week_num_yr", "W02 2026"),
        ("iso_start", "2026-01-05"),
    ],
    TimeScale.MONTH: [
        ("mon_yyyy", "Jan 2026"),
        ("month_full", "January 2026"),
        ("mon_yy", "Jan '26"),
        ("yyyy_mm", "2026-01"),
        ("mm_yyyy", "01/2026"),
        ("mon_only", "Jan"),
    ],
}


def date_format_options(timescale: TimeScale) -> List[Tuple[str, str]]:
    """Return ``(format_key, display_label)`` choices valid for ``timescale``."""
    return list(DATE_FORMAT_OPTIONS.get(timescale, DATE_FORMAT_OPTIONS[TimeScale.DAY]))


def resolve_date_format(timescale: TimeScale, fmt_key: Optional[str]) -> str:
    """Return ``fmt_key`` if valid for ``timescale``, otherwise the default key."""
    valid = {k for k, _ in DATE_FORMAT_OPTIONS[timescale]}
    if fmt_key and fmt_key in valid:
        return fmt_key
    return DEFAULT_DATE_FORMATS[timescale]


def format_bucket_header(
    bucket: TimeBucket,
    timescale: TimeScale,
    date_format: Optional[str] = None,
) -> str:
    """Format a TimeBucket header label according to the selected standard date format."""
    fmt = resolve_date_format(timescale, date_format)
    s = bucket.start_date
    e = bucket.end_date

    if timescale == TimeScale.DAY:
        if fmt == "dow_mmdd":
            return f"{s.strftime('%a')}\n{s.strftime('%m/%d')}"
        if fmt == "month_day":
            return f"{s.strftime('%b')} {s.day}"
        if fmt == "mm_dd":
            return s.strftime("%m/%d")
        if fmt == "dd_mm":
            return s.strftime("%d/%m")
        if fmt == "iso":
            return s.isoformat()
        if fmt == "dow_num":
            return f"{s.strftime('%a')[0]} {s.day}"
        return f"{bucket.label}\n{bucket.sublabel}"

    if timescale == TimeScale.WEEK:
        iso_year, iso_week, _ = s.isocalendar()
        if fmt == "week_of":
            return f"Week of\n{s.strftime('%b')} {s.day}"
        if fmt == "range_short":
            if s.month == e.month:
                return f"{s.strftime('%b')} {s.day}–{e.day}"
            return f"{s.strftime('%b')} {s.day}–{e.strftime('%b')} {e.day}"
        if fmt == "range_slash":
            return f"{s.strftime('%m/%d')}–\n{e.strftime('%m/%d')}"
        if fmt == "week_num_yr":
            return f"W{iso_week:02d}\n{iso_year}"
        if fmt == "iso_start":
            return s.isoformat()
        return f"{bucket.label}\n{bucket.sublabel}"

    # TimeScale.MONTH
    if fmt == "month_full":
        return s.strftime("%B %Y")
    if fmt == "mon_yy":
        return s.strftime("%b '%y")
    if fmt == "yyyy_mm":
        return s.strftime("%Y-%m")
    if fmt == "mm_yyyy":
        return s.strftime("%m/%Y")
    if fmt == "mon_only":
        return s.strftime("%b")
    return s.strftime("%b %Y")


def suggested_column_width(timescale: TimeScale, date_format: Optional[str] = None) -> int:
    """Return a clean default bucket column width tailored to the chosen date format."""
    fmt = resolve_date_format(timescale, date_format)
    if timescale == TimeScale.DAY:
        if fmt == "iso":
            return 88
        if fmt == "dow_num":
            return 48
        if fmt in ("mm_dd", "dd_mm"):
            return 56
        return 66
    if timescale == TimeScale.WEEK:
        if fmt in ("range_short", "week_of"):
            return 94
        if fmt == "iso_start":
            return 90
        if fmt == "range_slash":
            return 78
        return 82
    if fmt == "month_full":
        return 108
    if fmt == "mon_only":
        return 56
    return 82


@dataclass(frozen=True)
class TimeBucket:
    """One column bucket on the time-phased usage timeline."""

    key: str
    label: str
    sublabel: str
    start_date: date
    end_date: date  # inclusive
    is_weekend: bool = False


@dataclass
class UsageDetailRow:
    """Expandable child row representing a single task↔resource assignment."""

    assignment_id: int
    task_id: int
    task_name: str
    resource_id: int
    resource_name: str
    units: float
    contour: ContourType
    total_minutes: int
    bucket_minutes: List[int] = field(default_factory=list)
    overallocated_buckets: List[bool] = field(default_factory=list)


@dataclass
class UsageParentRow:
    """Top-level row in Resource Usage (resource) or Task Usage (task)."""

    kind: str  # "resource" | "task"
    entity_id: int
    code: str
    name: str
    subtitle: str
    max_units: float
    resource_type: Optional[ResourceType]
    total_minutes: int
    bucket_minutes: List[int] = field(default_factory=list)
    bucket_capacity_minutes: List[int] = field(default_factory=list)
    overallocated_buckets: List[bool] = field(default_factory=list)
    has_overallocation: bool = False
    children: List[UsageDetailRow] = field(default_factory=list)


@dataclass
class TimePhasedGrid:
    """Computed time-phased allocation matrix ready for UI display or CSV export."""

    mode: str  # "resource" | "task"
    timescale: TimeScale
    buckets: List[TimeBucket]
    rows: List[UsageParentRow]
    grand_total_minutes: int
    bucket_totals_minutes: List[int]
    overallocated_cell_count: int


def _iso_week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _month_end(d: date) -> date:
    if d.month == 12:
        return date(d.year, 12, 31)
    return date(d.year, d.month + 1, 1) - timedelta(days=1)


def generate_buckets(start_day: date, end_day: date, timescale: TimeScale) -> List[TimeBucket]:
    """Generate contiguous time buckets covering ``start_day..end_day`` inclusive."""
    if end_day < start_day:
        return []

    buckets: List[TimeBucket] = []
    if timescale == TimeScale.DAY:
        cur = start_day
        while cur <= end_day:
            buckets.append(
                TimeBucket(
                    key=cur.isoformat(),
                    label=f"{cur.strftime('%a')} {cur.day}",
                    sublabel=cur.strftime("%b %d"),
                    start_date=cur,
                    end_date=cur,
                    is_weekend=cur.weekday() >= 5,
                )
            )
            cur += timedelta(days=1)
        return buckets

    if timescale == TimeScale.WEEK:
        cur = _iso_week_start(start_day)
        while cur <= end_day:
            wk_end = cur + timedelta(days=6)
            iso_year, iso_week, _ = cur.isocalendar()
            if cur.month == wk_end.month:
                rng = f"{cur.strftime('%b')} {cur.day}–{wk_end.day}"
            else:
                rng = f"{cur.strftime('%b %d')}–{wk_end.strftime('%b %d')}"
            buckets.append(
                TimeBucket(
                    key=f"{iso_year}-W{iso_week:02d}",
                    label=f"W{iso_week:02d}",
                    sublabel=rng,
                    start_date=cur,
                    end_date=wk_end,
                    is_weekend=False,
                )
            )
            cur += timedelta(days=7)
        return buckets

    # TimeScale.MONTH
    cur = date(start_day.year, start_day.month, 1)
    while cur <= end_day:
        m_end = _month_end(cur)
        buckets.append(
            TimeBucket(
                key=f"{cur.year}-{cur.month:02d}",
                label=cur.strftime("%b %Y"),
                sublabel=f"{cur.strftime('%b')} 1–{m_end.day}",
                start_date=cur,
                end_date=m_end,
                is_weekend=False,
            )
        )
        cur = m_end + timedelta(days=1)
    return buckets


def _bucket_key_for_day(d: date, timescale: TimeScale) -> str:
    if timescale == TimeScale.DAY:
        return d.isoformat()
    if timescale == TimeScale.WEEK:
        iso_year, iso_week, _ = _iso_week_start(d).isocalendar()
        return f"{iso_year}-W{iso_week:02d}"
    return f"{d.year}-{d.month:02d}"


def _calendar_working_minutes_by_day(
    cal: Calendar,
    start_dt: datetime,
    end_dt: datetime,
) -> Dict[date, int]:
    """Return working minutes per date within ``[start_dt, end_dt]``."""
    out: Dict[date, int] = {}
    if end_dt <= start_dt:
        return out
    cur = start_dt.date()
    last = end_dt.date()
    while cur <= last:
        day_min = 0
        for s, e in cal.day_ranges(cur):
            lo = max(s, start_dt)
            hi = min(e, end_dt)
            if hi > lo:
                day_min += int((hi - lo).total_seconds() // 60)
        if day_min > 0:
            out[cur] = day_min
        cur += timedelta(days=1)
    return out


def _calendar_full_day_minutes(cal: Calendar, day: date) -> int:
    total = 0
    for s, e in cal.day_ranges(day):
        total += int((e - s).total_seconds() // 60)
    return total


def _allocate_integer_minutes(total_minutes: int, weights: List[float]) -> List[int]:
    """Distribute integer minutes across buckets using largest-remainder rounding."""
    n = len(weights)
    if n == 0 or total_minutes <= 0:
        return [0] * n
    w_sum = sum(weights)
    if w_sum <= 0:
        weights = [1.0] * n
        w_sum = float(n)
    exact = [(total_minutes * w) / w_sum for w in weights]
    floored = [int(x) for x in exact]
    remainder = total_minutes - sum(floored)
    if remainder > 0:
        order = sorted(range(n), key=lambda i: (exact[i] - floored[i], weights[i]), reverse=True)
        for i in range(remainder):
            floored[order[i]] += 1
    return floored


def _distribute_assignment_daily(
    task: Task,
    asn: Assignment,
    cal: Calendar,
) -> Tuple[int, Dict[date, int]]:
    """Compute exact daily work minutes for one task↔resource assignment."""
    if task.summary or task.milestone or task.early_start is None or task.early_finish is None:
        return 0, {}
    units = max(0.0, float(asn.units))
    if units <= 0.0 and not (asn.work_minutes and asn.work_minutes > 0):
        return 0, {}

    day_avail = _calendar_working_minutes_by_day(cal, task.early_start, task.early_finish)
    if not day_avail:
        return 0, {}

    days = sorted(day_avail.keys())
    total_avail = sum(day_avail[d] for d in days)
    if asn.work_minutes is not None and asn.work_minutes > 0:
        total_work = int(asn.work_minutes)
    else:
        total_work = int(round(total_avail * units))

    if total_work <= 0:
        return 0, {}

    if asn.contour == ContourType.FLAT:
        weights = [float(day_avail[d]) for d in days]
    else:
        raw_contour = asn.contour_weights(len(days))
        weights = [raw_contour[i] * float(day_avail[days[i]]) for i in range(len(days))]

    allocated = _allocate_integer_minutes(total_work, weights)
    return total_work, {days[i]: allocated[i] for i in range(len(days)) if allocated[i] > 0}


def _resource_calendar(project: Project, res: Resource, base_cal: Calendar) -> Calendar:
    cal = project.calendars.get(res.calendar_id)
    if isinstance(cal, Calendar):
        return cal
    return base_cal


def _safe_date_span(project: Project) -> Tuple[Optional[date], Optional[date]]:
    starts = [t.early_start.date() for t in project.tasks if t.early_start is not None]
    finishes = [t.early_finish.date() for t in project.tasks if t.early_finish is not None]
    if not starts or not finishes:
        return None, None
    start_d = min(starts)
    end_d = max(finishes)
    # Trim midnight-only finish boundary so e.g. Tue 00:00 doesn't add an empty day
    for t in project.tasks:
        if (
            t.early_finish is not None
            and t.early_finish.date() == end_d
            and t.early_finish.time() != time(0, 0)
        ):
            break
    else:
        if end_d > start_d:
            end_d = end_d - timedelta(days=1)
    return start_d, end_d


def format_hours(minutes: int, blank_zero: bool = True) -> str:
    """Format integer working minutes cleanly as compact hours (e.g. '8h', '4.5h')."""
    if minutes <= 0:
        return "" if blank_zero else "0h"
    hours = minutes / 60.0
    if abs(hours - round(hours)) < 0.005:
        return f"{int(round(hours))}h"
    if abs(hours * 10 - round(hours * 10)) < 0.05:
        return f"{hours:.1f}h"
    return f"{hours:.2f}h"


def format_utilization_pct(assigned_minutes: int, capacity_minutes: int) -> str:
    """Format bucket utilization percentage relative to capacity."""
    if assigned_minutes <= 0:
        return ""
    if capacity_minutes <= 0:
        return "—"
    pct = int(round((assigned_minutes / capacity_minutes) * 100.0))
    return f"{pct}%"


def build_timephased_grid(
    project: Project,
    mode: str = "resource",
    timescale: TimeScale = TimeScale.DAY,
    overallocated_only: bool = False,
) -> TimePhasedGrid:
    """Build a complete Resource Usage or Task Usage time-phased allocation grid."""
    if mode not in ("resource", "task"):
        raise ValueError(f"Unsupported usage grid mode: {mode!r}")

    scheduler = Scheduler(project)
    base_cal = scheduler._base_calendar()
    if any(t.early_start is None or t.early_finish is None for t in project.tasks if not t.summary):
        scheduler.schedule()

    start_d, end_d = _safe_date_span(project)
    if start_d is None or end_d is None:
        return TimePhasedGrid(
            mode=mode,
            timescale=timescale,
            buckets=[],
            rows=[],
            grand_total_minutes=0,
            bucket_totals_minutes=[],
            overallocated_cell_count=0,
        )

    buckets = generate_buckets(start_d, end_d, timescale)
    bucket_idx_by_key: Dict[str, int] = {b.key: idx for idx, b in enumerate(buckets)}
    num_buckets = len(buckets)

    # Precompute daily/bucket work allocations for every valid assignment
    task_map: Dict[int, Task] = {t.id: t for t in project.tasks}
    res_map: Dict[int, Resource] = {r.id: r for r in project.resources}

    asn_buckets: Dict[int, List[int]] = {}
    asn_totals: Dict[int, int] = {}
    res_bucket_totals: Dict[int, List[int]] = defaultdict(lambda: [0] * num_buckets)
    res_bucket_cap: Dict[int, List[int]] = {}
    res_bucket_over: Dict[int, List[bool]] = {}

    for res in project.resources:
        cal = _resource_calendar(project, res, base_cal)
        caps = [0] * num_buckets
        if res.resource_type == ResourceType.WORK:
            max_u = max(0.0, float(res.max_units))
            for idx, b in enumerate(buckets):
                cur = b.start_date
                work_min = 0
                while cur <= b.end_date:
                    work_min += _calendar_full_day_minutes(cal, cur)
                    cur += timedelta(days=1)
                caps[idx] = int(round(work_min * max_u))
        res_bucket_cap[res.id] = caps

    for asn in project.assignments:
        task = task_map.get(asn.task_id)
        res = res_map.get(asn.resource_id)
        if task is None or res is None:
            continue
        t_cal = scheduler.calendar_for_task(task)
        total_work, daily_map = _distribute_assignment_daily(task, asn, t_cal)
        b_mins = [0] * num_buckets
        for day, mins in daily_map.items():
            idx = bucket_idx_by_key.get(_bucket_key_for_day(day, timescale))
            if idx is not None:
                b_mins[idx] += mins
                res_bucket_totals[res.id][idx] += mins
        asn_buckets[asn.id] = b_mins
        asn_totals[asn.id] = total_work

    for res in project.resources:
        totals = res_bucket_totals[res.id]
        caps = res_bucket_cap[res.id]
        if res.resource_type == ResourceType.WORK:
            res_bucket_over[res.id] = [
                totals[i] > caps[i] + 1 for i in range(num_buckets)
            ]
        else:
            res_bucket_over[res.id] = [False] * num_buckets

    rows: List[UsageParentRow] = []
    bucket_totals = [0] * num_buckets
    grand_total = 0
    over_cell_count = 0

    if mode == "resource":
        for res in project.resources:
            totals = list(res_bucket_totals[res.id])
            caps = list(res_bucket_cap[res.id])
            overs = list(res_bucket_over[res.id])
            has_over = any(overs)
            if overallocated_only and not has_over:
                continue

            children: List[UsageDetailRow] = []
            for asn in project.resource_assignments(res.id):
                task = task_map.get(asn.task_id)
                if task is None or asn.id not in asn_buckets:
                    continue
                b_mins = list(asn_buckets[asn.id])
                child_over = [overs[i] and b_mins[i] > 0 for i in range(num_buckets)]
                children.append(
                    UsageDetailRow(
                        assignment_id=asn.id,
                        task_id=task.id,
                        task_name=task.name,
                        resource_id=res.id,
                        resource_name=res.name,
                        units=asn.units,
                        contour=asn.contour,
                        total_minutes=asn_totals[asn.id],
                        bucket_minutes=b_mins,
                        overallocated_buckets=child_over,
                    )
                )

            res_total = sum(totals)
            grand_total += res_total
            for i in range(num_buckets):
                bucket_totals[i] += totals[i]
                if overs[i]:
                    over_cell_count += 1

            subtitle = (
                f"{int(round(res.max_units * 100))}% max · {res.resource_type.value.title()}"
            )
            rows.append(
                UsageParentRow(
                    kind="resource",
                    entity_id=res.id,
                    code=res.initials or f"R{res.id}",
                    name=res.name,
                    subtitle=subtitle,
                    max_units=res.max_units,
                    resource_type=res.resource_type,
                    total_minutes=res_total,
                    bucket_minutes=totals,
                    bucket_capacity_minutes=caps,
                    overallocated_buckets=overs,
                    has_overallocation=has_over,
                    children=children,
                )
            )
    else:
        # Task Usage mode
        for task in project.tasks:
            if task.summary:
                continue
            children = []
            t_bucket_mins = [0] * num_buckets
            t_bucket_overs = [False] * num_buckets
            t_total = 0

            for asn in project.task_assignments(task.id):
                res = res_map.get(asn.resource_id)
                if res is None or asn.id not in asn_buckets:
                    continue
                b_mins = list(asn_buckets[asn.id])
                r_overs = res_bucket_over.get(res.id, [False] * num_buckets)
                child_over = [r_overs[i] and b_mins[i] > 0 for i in range(num_buckets)]
                for i in range(num_buckets):
                    t_bucket_mins[i] += b_mins[i]
                    if child_over[i]:
                        t_bucket_overs[i] = True
                t_total += asn_totals[asn.id]
                children.append(
                    UsageDetailRow(
                        assignment_id=asn.id,
                        task_id=task.id,
                        task_name=task.name,
                        resource_id=res.id,
                        resource_name=res.name,
                        units=asn.units,
                        contour=asn.contour,
                        total_minutes=asn_totals[asn.id],
                        bucket_minutes=b_mins,
                        overallocated_buckets=child_over,
                    )
                )

            has_over = any(t_bucket_overs)
            if overallocated_only and not has_over:
                continue

            grand_total += t_total
            for i in range(num_buckets):
                bucket_totals[i] += t_bucket_mins[i]
                if t_bucket_overs[i]:
                    over_cell_count += 1

            if task.milestone:
                sub = "Milestone"
            elif task.early_start and task.early_finish:
                sub = f"{task.early_start.strftime('%b %d')} – {task.early_finish.strftime('%b %d')}"
            else:
                sub = "Unscheduled"

            rows.append(
                UsageParentRow(
                    kind="task",
                    entity_id=task.id,
                    code=task.wbs or str(task.id),
                    name=task.name,
                    subtitle=sub,
                    max_units=1.0,
                    resource_type=None,
                    total_minutes=t_total,
                    bucket_minutes=t_bucket_mins,
                    bucket_capacity_minutes=[0] * num_buckets,
                    overallocated_buckets=t_bucket_overs,
                    has_overallocation=has_over,
                    children=children,
                )
            )

    return TimePhasedGrid(
        mode=mode,
        timescale=timescale,
        buckets=buckets,
        rows=rows,
        grand_total_minutes=grand_total,
        bucket_totals_minutes=bucket_totals,
        overallocated_cell_count=over_cell_count,
    )


def export_usage_csv(grid: TimePhasedGrid, date_format: Optional[str] = None) -> str:
    """Serialize a TimePhasedGrid to RFC-4180 CSV text."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    header = ["Row Type", "Code", "Name", "Detail", "Total (h)"]
    for b in grid.buckets:
        col_title = format_bucket_header(b, grid.timescale, date_format).replace("\n", " ")
        header.append(col_title)
    writer.writerow(header)

    for parent in grid.rows:
        p_label = "Resource" if parent.kind == "resource" else "Task"
        p_row = [
            p_label,
            parent.code,
            parent.name,
            parent.subtitle,
            f"{parent.total_minutes / 60.0:.2f}",
        ] + [f"{m / 60.0:.2f}" if m > 0 else "" for m in parent.bucket_minutes]
        writer.writerow(p_row)

        for child in parent.children:
            c_name = child.task_name if parent.kind == "resource" else child.resource_name
            c_detail = f"{int(round(child.units * 100))}% ({child.contour.value})"
            c_row = [
                "Assignment",
                str(child.task_id if parent.kind == "resource" else child.resource_id),
                f"  {c_name}",
                c_detail,
                f"{child.total_minutes / 60.0:.2f}",
            ] + [f"{m / 60.0:.2f}" if m > 0 else "" for m in child.bucket_minutes]
            writer.writerow(c_row)

    total_row = [
        "Total",
        "",
        "Grand Total",
        "",
        f"{grid.grand_total_minutes / 60.0:.2f}",
    ] + [f"{m / 60.0:.2f}" if m > 0 else "" for m in grid.bucket_totals_minutes]
    writer.writerow(total_row)
    return buf.getvalue()
