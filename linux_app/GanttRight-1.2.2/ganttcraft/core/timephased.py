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


DEFAULT_USAGE_DETAIL_ROWS: List[str] = ["work", "actual_work", "remaining_work"]

USAGE_DETAIL_LABELS: Dict[str, str] = {
    "work": "Work",
    "actual_work": "Act. Work",
    "remaining_work": "Rem. Work",
}

USAGE_DETAIL_FULL_LABELS: Dict[str, str] = {
    "work": "Work",
    "actual_work": "Actual Work",
    "remaining_work": "Remaining Work",
}


def format_resource_id(resource_id: int) -> str:
    """Format a resource ID with zero-padded 3-digit RES- prefix (e.g. RES-001)."""
    return f"RES-{max(0, int(resource_id)):03d}"


def format_task_id(task_id: int) -> str:
    """Format a task ID as a plain integer string with no prefix."""
    return str(int(task_id))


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
    display_id: str = ""
    actual_total_minutes: int = 0
    remaining_total_minutes: int = 0
    bucket_minutes: List[int] = field(default_factory=list)
    actual_bucket_minutes: List[int] = field(default_factory=list)
    remaining_bucket_minutes: List[int] = field(default_factory=list)
    bucket_iso_dates: List[List[str]] = field(default_factory=list)
    bucket_can_edit_work: List[bool] = field(default_factory=list)
    bucket_can_edit_remaining: List[bool] = field(default_factory=list)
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
    display_id: str = ""
    actual_total_minutes: int = 0
    remaining_total_minutes: int = 0
    bucket_minutes: List[int] = field(default_factory=list)
    actual_bucket_minutes: List[int] = field(default_factory=list)
    remaining_bucket_minutes: List[int] = field(default_factory=list)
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
    grand_actual_minutes: int = 0
    grand_remaining_minutes: int = 0
    bucket_actual_totals_minutes: List[int] = field(default_factory=list)
    bucket_remaining_totals_minutes: List[int] = field(default_factory=list)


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


def _compute_daily_assignment_plan(
    task: Task,
    asn: Assignment,
    cal: Calendar,
) -> Tuple[int, int, int, Dict[date, int], Dict[date, int], Dict[date, int]]:
    """Compute (work, actual, remaining) totals and per-day integer-minute maps.

    Defaults split chronologically from ``task.percent_complete``, then applies any
    explicit per-day overrides stored on ``asn.actual_work_by_day`` or
    ``asn.remaining_work_by_day``.
    """
    base_total, base_work_map = _distribute_assignment_daily(task, asn, cal)
    override_actual = {
        date.fromisoformat(k): max(0, int(v))
        for k, v in (asn.actual_work_by_day or {}).items()
    }
    override_rem = {
        date.fromisoformat(k): max(0, int(v))
        for k, v in (asn.remaining_work_by_day or {}).items()
    }
    all_days = sorted(set(base_work_map.keys()) | set(override_actual.keys()) | set(override_rem.keys()))
    if not all_days:
        return 0, 0, 0, {}, {}, {}

    pct = max(0.0, min(100.0, float(task.percent_complete)))
    target_actual_total = int(round(base_total * (pct / 100.0)))

    work_by_day: Dict[date, int] = {}
    actual_by_day: Dict[date, int] = {}
    rem_by_day: Dict[date, int] = {}

    rem_actual_budget = target_actual_total
    for d in all_days:
        base_w = base_work_map.get(d, 0)
        if d in override_actual:
            act = override_actual[d]
            rem_actual_budget = max(0, rem_actual_budget - min(base_w, act))
        else:
            act = min(base_w, rem_actual_budget)
            rem_actual_budget -= act

        if d in override_rem:
            rem = override_rem[d]
        else:
            rem = max(0, base_w - act)

        tot = act + rem
        if tot > 0 or d in override_actual or d in override_rem:
            work_by_day[d] = tot
            actual_by_day[d] = act
            rem_by_day[d] = rem

    return (
        sum(work_by_day.values()),
        sum(actual_by_day.values()),
        sum(rem_by_day.values()),
        work_by_day,
        actual_by_day,
        rem_by_day,
    )


def apply_assignment_bucket_work_edit(
    project: Project,
    assignment_id: int,
    target_iso_dates: List[str],
    field_name: str,
    new_hours: float,
) -> Optional[Tuple[int, Dict[str, int], int]]:
    """Edit Work or Remaining Work for an assignment across one or more ISO dates.

    Returns ``(task_id, new_remaining_work_by_day, new_task_percent_complete)`` or
    ``None`` when the edit is not permitted (e.g., editing strictly completed Work).
    """
    if field_name not in ("work", "remaining_work") or not target_iso_dates:
        return None
    asn = next((a for a in project.assignments if a.id == assignment_id), None)
    if asn is None:
        return None
    task = project.get_task(asn.task_id)
    if task is None or task.summary or task.milestone:
        return None

    scheduler = Scheduler(project)
    cal = scheduler.calendar_for_task(task)
    _, _, _, work_map, actual_map, rem_map = _compute_daily_assignment_plan(task, asn, cal)

    target_dates = [date.fromisoformat(s) for s in target_iso_dates]
    cur_actual_sum = sum(actual_map.get(d, 0) for d in target_dates)
    cur_rem_sum = sum(rem_map.get(d, 0) for d in target_dates)

    # Strictly completed cells cannot have Work edited
    if field_name == "work" and cur_actual_sum > 0 and cur_rem_sum == 0:
        return None

    new_total_mins = max(0, int(round(max(0.0, float(new_hours)) * 60.0)))
    if field_name == "work":
        target_rem_mins = max(0, new_total_mins - cur_actual_sum)
    else:
        target_rem_mins = new_total_mins

    # Weight distribution across target days: existing remaining -> existing work -> equal
    weights = [float(rem_map.get(d, 0)) for d in target_dates]
    if sum(weights) <= 0:
        weights = [float(work_map.get(d, 0)) for d in target_dates]
    if sum(weights) <= 0:
        weights = [1.0] * len(target_dates)

    distributed = _allocate_integer_minutes(target_rem_mins, weights)
    next_rem_overrides = dict(asn.remaining_work_by_day or {})
    for d, mins in zip(target_dates, distributed):
        next_rem_overrides[d.isoformat()] = max(0, int(mins))

    # Temporarily evaluate new task percent_complete across all assignments on this task
    old_overrides = asn.remaining_work_by_day
    asn.remaining_work_by_day = next_rem_overrides
    try:
        total_w = 0
        total_a = 0
        for ta in project.task_assignments(task.id):
            tw, tact, _, _, _, _ = _compute_daily_assignment_plan(task, ta, cal)
            total_w += tw
            total_a += tact
        new_pct = int(round((total_a / total_w) * 100.0)) if total_w > 0 else int(task.percent_complete)
        new_pct = max(0, min(100, new_pct))
    finally:
        asn.remaining_work_by_day = old_overrides

    return task.id, next_rem_overrides, new_pct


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
            grand_actual_minutes=0,
            grand_remaining_minutes=0,
            bucket_actual_totals_minutes=[],
            bucket_remaining_totals_minutes=[],
        )

    buckets = generate_buckets(start_d, end_d, timescale)
    bucket_idx_by_key: Dict[str, int] = {b.key: idx for idx, b in enumerate(buckets)}
    num_buckets = len(buckets)

    # Precompute daily/bucket work, actual work, and remaining work allocations
    task_map: Dict[int, Task] = {t.id: t for t in project.tasks}
    res_map: Dict[int, Resource] = {r.id: r for r in project.resources}

    asn_buckets: Dict[int, List[int]] = {}
    asn_actual_buckets: Dict[int, List[int]] = {}
    asn_rem_buckets: Dict[int, List[int]] = {}
    asn_iso_dates: Dict[int, List[List[str]]] = {}
    asn_totals: Dict[int, int] = {}
    asn_actual_totals: Dict[int, int] = {}
    asn_rem_totals: Dict[int, int] = {}

    res_bucket_totals: Dict[int, List[int]] = defaultdict(lambda: [0] * num_buckets)
    res_bucket_actual: Dict[int, List[int]] = defaultdict(lambda: [0] * num_buckets)
    res_bucket_rem: Dict[int, List[int]] = defaultdict(lambda: [0] * num_buckets)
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
        tot_w, tot_a, tot_r, work_map, actual_map, rem_map = _compute_daily_assignment_plan(
            task, asn, t_cal
        )
        b_w = [0] * num_buckets
        b_a = [0] * num_buckets
        b_r = [0] * num_buckets
        b_dates: List[List[str]] = [[] for _ in range(num_buckets)]
        for day, mins in work_map.items():
            idx = bucket_idx_by_key.get(_bucket_key_for_day(day, timescale))
            if idx is not None:
                a_m = actual_map.get(day, 0)
                r_m = rem_map.get(day, 0)
                b_w[idx] += mins
                b_a[idx] += a_m
                b_r[idx] += r_m
                b_dates[idx].append(day.isoformat())
                res_bucket_totals[res.id][idx] += mins
                res_bucket_actual[res.id][idx] += a_m
                res_bucket_rem[res.id][idx] += r_m
        asn_buckets[asn.id] = b_w
        asn_actual_buckets[asn.id] = b_a
        asn_rem_buckets[asn.id] = b_r
        asn_iso_dates[asn.id] = b_dates
        asn_totals[asn.id] = tot_w
        asn_actual_totals[asn.id] = tot_a
        asn_rem_totals[asn.id] = tot_r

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
    bucket_actual_totals = [0] * num_buckets
    bucket_rem_totals = [0] * num_buckets
    grand_total = 0
    grand_actual = 0
    grand_rem = 0
    over_cell_count = 0

    def _edit_flags(b_a: List[int], b_r: List[int], b_dates: List[List[str]]) -> Tuple[List[bool], List[bool]]:
        can_rem: List[bool] = []
        can_work: List[bool] = []
        for i in range(num_buckets):
            has_days = len(b_dates[i]) > 0
            can_rem.append(has_days)
            is_strictly_done = b_a[i] > 0 and b_r[i] == 0
            can_work.append(has_days and not is_strictly_done)
        return can_work, can_rem

    if mode == "resource":
        for res in project.resources:
            totals = list(res_bucket_totals[res.id])
            actuals = list(res_bucket_actual[res.id])
            rems = list(res_bucket_rem[res.id])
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
                b_act = list(asn_actual_buckets[asn.id])
                b_rem = list(asn_rem_buckets[asn.id])
                b_dates = [list(ds) for ds in asn_iso_dates[asn.id]]
                can_work, can_rem = _edit_flags(b_act, b_rem, b_dates)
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
                        display_id=format_task_id(task.id),
                        actual_total_minutes=asn_actual_totals[asn.id],
                        remaining_total_minutes=asn_rem_totals[asn.id],
                        bucket_minutes=b_mins,
                        actual_bucket_minutes=b_act,
                        remaining_bucket_minutes=b_rem,
                        bucket_iso_dates=b_dates,
                        bucket_can_edit_work=can_work,
                        bucket_can_edit_remaining=can_rem,
                        overallocated_buckets=child_over,
                    )
                )

            res_total = sum(totals)
            res_actual = sum(actuals)
            res_rem = sum(rems)
            grand_total += res_total
            grand_actual += res_actual
            grand_rem += res_rem
            for i in range(num_buckets):
                bucket_totals[i] += totals[i]
                bucket_actual_totals[i] += actuals[i]
                bucket_rem_totals[i] += rems[i]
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
                    display_id=format_resource_id(res.id),
                    actual_total_minutes=res_actual,
                    remaining_total_minutes=res_rem,
                    bucket_minutes=totals,
                    actual_bucket_minutes=actuals,
                    remaining_bucket_minutes=rems,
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
            t_bucket_act = [0] * num_buckets
            t_bucket_rem = [0] * num_buckets
            t_bucket_overs = [False] * num_buckets
            t_total = 0
            t_actual = 0
            t_rem = 0

            for asn in project.task_assignments(task.id):
                res = res_map.get(asn.resource_id)
                if res is None or asn.id not in asn_buckets:
                    continue
                b_mins = list(asn_buckets[asn.id])
                b_act = list(asn_actual_buckets[asn.id])
                b_rem = list(asn_rem_buckets[asn.id])
                b_dates = [list(ds) for ds in asn_iso_dates[asn.id]]
                can_work, can_rem = _edit_flags(b_act, b_rem, b_dates)
                r_overs = res_bucket_over.get(res.id, [False] * num_buckets)
                child_over = [r_overs[i] and b_mins[i] > 0 for i in range(num_buckets)]
                for i in range(num_buckets):
                    t_bucket_mins[i] += b_mins[i]
                    t_bucket_act[i] += b_act[i]
                    t_bucket_rem[i] += b_rem[i]
                    if child_over[i]:
                        t_bucket_overs[i] = True
                t_total += asn_totals[asn.id]
                t_actual += asn_actual_totals[asn.id]
                t_rem += asn_rem_totals[asn.id]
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
                        display_id=format_resource_id(res.id),
                        actual_total_minutes=asn_actual_totals[asn.id],
                        remaining_total_minutes=asn_rem_totals[asn.id],
                        bucket_minutes=b_mins,
                        actual_bucket_minutes=b_act,
                        remaining_bucket_minutes=b_rem,
                        bucket_iso_dates=b_dates,
                        bucket_can_edit_work=can_work,
                        bucket_can_edit_remaining=can_rem,
                        overallocated_buckets=child_over,
                    )
                )

            has_over = any(t_bucket_overs)
            if overallocated_only and not has_over:
                continue

            grand_total += t_total
            grand_actual += t_actual
            grand_rem += t_rem
            for i in range(num_buckets):
                bucket_totals[i] += t_bucket_mins[i]
                bucket_actual_totals[i] += t_bucket_act[i]
                bucket_rem_totals[i] += t_bucket_rem[i]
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
                    display_id=format_task_id(task.id),
                    actual_total_minutes=t_actual,
                    remaining_total_minutes=t_rem,
                    bucket_minutes=t_bucket_mins,
                    actual_bucket_minutes=t_bucket_act,
                    remaining_bucket_minutes=t_bucket_rem,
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
        grand_actual_minutes=grand_actual,
        grand_remaining_minutes=grand_rem,
        bucket_actual_totals_minutes=bucket_actual_totals,
        bucket_remaining_totals_minutes=bucket_rem_totals,
    )


def _metric_values(obj, metric: str) -> Tuple[int, List[int]]:
    if metric == "actual_work":
        return obj.actual_total_minutes, obj.actual_bucket_minutes
    if metric == "remaining_work":
        return obj.remaining_total_minutes, obj.remaining_bucket_minutes
    return obj.total_minutes, obj.bucket_minutes


def export_usage_csv(
    grid: TimePhasedGrid,
    date_format: Optional[str] = None,
    detail_rows: Optional[List[str]] = None,
) -> str:
    """Serialize a TimePhasedGrid to RFC-4180 CSV text including IDs and selected metrics."""
    active_metrics = [
        m for m in (detail_rows or DEFAULT_USAGE_DETAIL_ROWS) if m in USAGE_DETAIL_LABELS
    ] or list(DEFAULT_USAGE_DETAIL_ROWS)

    buf = io.StringIO()
    writer = csv.writer(buf)
    header = ["ID", "Row Type", "Name", "Metric", "Info", "Total (h)"]
    for b in grid.buckets:
        col_title = format_bucket_header(b, grid.timescale, date_format).replace("\n", " ")
        header.append(col_title)
    writer.writerow(header)

    for parent in grid.rows:
        p_label = "Resource" if parent.kind == "resource" else "Task"
        for metric in active_metrics:
            total_m, b_vals = _metric_values(parent, metric)
            writer.writerow(
                [
                    parent.display_id,
                    p_label,
                    parent.name,
                    USAGE_DETAIL_FULL_LABELS[metric],
                    parent.subtitle,
                    f"{total_m / 60.0:.2f}",
                ]
                + [f"{m / 60.0:.2f}" if m > 0 else "" for m in b_vals]
            )

        for child in parent.children:
            c_name = child.task_name if parent.kind == "resource" else child.resource_name
            c_detail = f"{int(round(child.units * 100))}% ({child.contour.value})"
            for metric in active_metrics:
                total_m, b_vals = _metric_values(child, metric)
                writer.writerow(
                    [
                        child.display_id,
                        "Assignment",
                        f"  {c_name}",
                        USAGE_DETAIL_FULL_LABELS[metric],
                        c_detail,
                        f"{total_m / 60.0:.2f}",
                    ]
                    + [f"{m / 60.0:.2f}" if m > 0 else "" for m in b_vals]
                )

    for metric in active_metrics:
        if metric == "actual_work":
            gt, gb = grid.grand_actual_minutes, grid.bucket_actual_totals_minutes
        elif metric == "remaining_work":
            gt, gb = grid.grand_remaining_minutes, grid.bucket_remaining_totals_minutes
        else:
            gt, gb = grid.grand_total_minutes, grid.bucket_totals_minutes
        writer.writerow(
            [
                "",
                "Total",
                "Grand Total",
                USAGE_DETAIL_FULL_LABELS[metric],
                "",
                f"{gt / 60.0:.2f}",
            ]
            + [f"{m / 60.0:.2f}" if m > 0 else "" for m in gb]
        )
    return buf.getvalue()
