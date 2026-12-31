"""Clean-room data model for GanttRight projects, tasks, dependencies, and resources."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Dict, List, Optional

BASELINE_SLOT_COUNT = 10  # 0 = Main Baseline, 1..9 = Baseline 1..9
MAX_TASK_RESOURCES = 30  # Maximum resources assignable to a single task via Task Information
MAX_TASK_PREDECESSORS = 30  # Maximum predecessors assignable to a single task via Task Information


def get_baseline_label(slot: int) -> str:
    return "Main Baseline" if slot == 0 else f"Baseline {slot}"


@dataclass
class BaselineTaskSnapshot:
    """Captured start, finish, and duration for one task inside a baseline slot."""

    start: Optional[datetime]
    finish: Optional[datetime]
    duration_minutes: int


@dataclass
class BaselineRecord:
    """A saved project baseline snapshot with last-saved timestamp."""

    slot: int
    saved_at: datetime
    tasks: Dict[int, BaselineTaskSnapshot] = field(default_factory=dict)


class LinkType(str, Enum):
    """Task dependency relationship types."""

    FS = "FS"  # Finish-to-Start
    SS = "SS"  # Start-to-Start
    FF = "FF"  # Finish-to-Finish
    SF = "SF"  # Start-to-Finish

    @property
    def label(self) -> str:
        """Spelled-out display name with abbreviation in parentheses."""
        return LINK_TYPE_LABELS[self]


LINK_TYPE_LABELS: Dict[LinkType, str] = {
    LinkType.FS: "Finish-to-Start (FS)",
    LinkType.SS: "Start-to-Start (SS)",
    LinkType.FF: "Finish-to-Finish (FF)",
    LinkType.SF: "Start-to-Finish (SF)",
}


class ConstraintType(str, Enum):
    """Task scheduling constraints matching standard CPM semantics."""

    ASAP = "ASAP"  # As Soon As Possible
    ALAP = "ALAP"  # As Late As Possible
    MSO = "MSO"    # Must Start On
    MFO = "MFO"    # Must Finish On
    SNET = "SNET"  # Start No Earlier Than
    SNLT = "SNLT"  # Start No Later Than
    FNET = "FNET"  # Finish No Earlier Than
    FNLT = "FNLT"  # Finish No Later Than

    @property
    def label(self) -> str:
        """Spelled-out display name with abbreviation in parentheses."""
        return CONSTRAINT_LABELS[self]

    @property
    def requires_date(self) -> bool:
        """Return True for constraints that take a Constraint Date (all except ASAP/ALAP)."""
        return self not in (ConstraintType.ASAP, ConstraintType.ALAP)


CONSTRAINT_LABELS: Dict[ConstraintType, str] = {
    ConstraintType.ASAP: "As Soon As Possible (ASAP)",
    ConstraintType.ALAP: "As Late As Possible (ALAP)",
    ConstraintType.MSO: "Must Start On (MSO)",
    ConstraintType.MFO: "Must Finish On (MFO)",
    ConstraintType.SNET: "Start No Earlier Than (SNET)",
    ConstraintType.SNLT: "Start No Later Than (SNLT)",
    ConstraintType.FNET: "Finish No Earlier Than (FNET)",
    ConstraintType.FNLT: "Finish No Later Than (FNLT)",
}


class ScheduleMode(str, Enum):
    """Effort vs duration driven task calculation mode."""

    FIXED_DURATION = "fixed_duration"
    FIXED_UNITS = "fixed_units"
    FIXED_WORK = "fixed_work"


class ResourceType(str, Enum):
    """Resource categories."""

    WORK = "work"
    MATERIAL = "material"
    COST = "cost"


class ContourType(str, Enum):
    """Work allocation contour shapes across a task's duration."""

    FLAT = "flat"
    FRONT_LOADED = "front_loaded"
    BACK_LOADED = "back_loaded"
    BELL = "bell"


@dataclass
class Dependency:
    """Directed dependency edge from predecessor_id to successor task."""

    predecessor_id: int
    link_type: LinkType = LinkType.FS
    lag_minutes: int = 0  # Negative values represent lead time


@dataclass
class Task:
    """Represents a task, summary/WBS parent, or milestone."""

    id: int
    name: str
    duration_minutes: int = 480  # Default: 1 working day (8h)
    work_minutes: int = 480
    percent_complete: int = 0
    outline_level: int = 0
    milestone: bool = False
    summary: bool = False
    effort_driven: bool = False
    schedule_mode: ScheduleMode = ScheduleMode.FIXED_DURATION
    constraint_type: ConstraintType = ConstraintType.ASAP
    constraint_date: Optional[datetime] = None
    deadline: Optional[datetime] = None
    priority: int = 500  # 0..1000 used by resource leveling
    notes: str = ""
    calendar_id: Optional[str] = None
    dependencies: List[Dependency] = field(default_factory=list)
    leveling_delay_minutes: int = 0
    fixed_cost: float = 0.0
    wbs: str = ""

    # Computed scheduling fields
    early_start: Optional[datetime] = None
    early_finish: Optional[datetime] = None
    late_start: Optional[datetime] = None
    late_finish: Optional[datetime] = None
    total_slack_minutes: int = 0
    free_slack_minutes: int = 0
    critical: bool = False
    missed_deadline: bool = False

    # Baseline snapshot (optional)
    baseline_start: Optional[datetime] = None
    baseline_finish: Optional[datetime] = None
    baseline_duration_minutes: Optional[int] = None

    def effective_duration_minutes(self) -> int:
        return 0 if self.milestone else max(0, self.duration_minutes)


@dataclass
class Resource:
    """Work, material, or cost resource assignable to tasks."""

    id: int
    name: str
    initials: str = ""
    resource_type: ResourceType = ResourceType.WORK
    max_units: float = 1.0  # 1.0 == 100%
    standard_rate: float = 0.0  # Currency per hour (work) or unit (material)
    overtime_rate: float = 0.0
    cost_per_use: float = 0.0
    group: str = ""
    email: str = ""
    calendar_id: str = "standard"
    notes: str = ""


@dataclass
class Assignment:
    """Links a resource to a task with allocation units and work contour."""

    id: int
    task_id: int
    resource_id: int
    units: float = 1.0  # 1.0 == 100%
    work_minutes: Optional[int] = None
    contour: ContourType = ContourType.FLAT
    fixed_cost: float = 0.0
    actual_work_by_day: Dict[str, int] = field(default_factory=dict)
    remaining_work_by_day: Dict[str, int] = field(default_factory=dict)

    def contour_weights(self, buckets: int) -> List[float]:
        """Return normalized allocation weights across N time buckets."""
        if buckets <= 0:
            return []
        if buckets == 1 or self.contour == ContourType.FLAT:
            return [1.0 / buckets] * buckets
        if self.contour == ContourType.FRONT_LOADED:
            raw = [float(buckets - i) for i in range(buckets)]
        elif self.contour == ContourType.BACK_LOADED:
            raw = [float(i + 1) for i in range(buckets)]
        else:  # BELL
            mid = (buckets - 1) / 2.0
            raw = [max(0.25, 1.0 - abs(i - mid) / max(mid + 0.5, 1.0)) for i in range(buckets)]
        total = sum(raw)
        return [w / total for w in raw]


@dataclass
class Project:
    """Top-level project container."""

    title: str = "New Project"
    author: str = ""
    company: str = ""
    start_date: datetime = field(default_factory=lambda: datetime(2026, 1, 5, 9, 0))
    status_date: Optional[datetime] = None
    default_calendar_id: str = "standard"
    hours_per_day: float = 8.0
    minutes_per_day: int = 480
    critical_slack_threshold_minutes: int = 0
    schedule_from_start: bool = True
    notes: str = ""
    tasks: List[Task] = field(default_factory=list)
    resources: List[Resource] = field(default_factory=list)
    assignments: List[Assignment] = field(default_factory=list)
    calendars: Dict[str, "CalendarRef"] = field(default_factory=dict)  # type: ignore[name-defined]
    custom_holidays: List[date] = field(default_factory=list)
    baselines: Dict[int, BaselineRecord] = field(default_factory=dict)
    active_baseline_slot: int = 0
    custom_fields: List["CustomFieldDef"] = field(default_factory=list)  # type: ignore[name-defined]
    next_task_id: int = 1
    next_resource_id: int = 1
    next_assignment_id: int = 1

    def get_custom_field(self, field_id: str) -> Optional["CustomFieldDef"]:  # type: ignore[name-defined]
        for cf in self.custom_fields:
            if cf.field_id == field_id:
                return cf
        return None

    def save_baseline(
        self,
        slot: int,
        task_ids: Optional[List[int]] = None,
        set_active: bool = True,
        saved_at: Optional[datetime] = None,
    ) -> BaselineRecord:
        """Capture task schedules into slot 0 (Main Baseline) or 1..9 with a timestamp."""
        if not (0 <= slot < BASELINE_SLOT_COUNT):
            raise ValueError(f"Baseline slot must be between 0 and {BASELINE_SLOT_COUNT - 1}")
        ts = saved_at or datetime.now()
        existing = self.baselines.get(slot)
        snaps: Dict[int, BaselineTaskSnapshot] = dict(existing.tasks) if (task_ids is not None and existing) else {}
        id_filter = set(task_ids) if task_ids is not None else None
        for task in self.tasks:
            if id_filter is not None and task.id not in id_filter:
                continue
            snap = BaselineTaskSnapshot(
                start=task.early_start,
                finish=task.early_finish,
                duration_minutes=task.effective_duration_minutes(),
            )
            snaps[task.id] = snap
            if slot == 0:
                task.baseline_start = snap.start
                task.baseline_finish = snap.finish
                task.baseline_duration_minutes = snap.duration_minutes
        record = BaselineRecord(slot=slot, saved_at=ts, tasks=snaps)
        self.baselines[slot] = record
        if set_active:
            self.active_baseline_slot = slot
        return record

    def clear_baseline(self, slot: int) -> None:
        """Remove a saved baseline slot (0..9)."""
        self.baselines.pop(slot, None)
        if slot == 0:
            for task in self.tasks:
                task.baseline_start = None
                task.baseline_finish = None
                task.baseline_duration_minutes = None

    def get_task(self, task_id: int) -> Optional[Task]:
        for task in self.tasks:
            if task.id == task_id:
                return task
        return None

    def get_resource(self, resource_id: int) -> Optional[Resource]:
        for res in self.resources:
            if res.id == resource_id:
                return res
        return None

    def task_assignments(self, task_id: int) -> List[Assignment]:
        return [a for a in self.assignments if a.task_id == task_id]

    def resource_assignments(self, resource_id: int) -> List[Assignment]:
        return [a for a in self.assignments if a.resource_id == resource_id]

    def allocate_task_id(self) -> int:
        used = {t.id for t in self.tasks}
        while self.next_task_id in used:
            self.next_task_id += 1
        tid = self.next_task_id
        self.next_task_id += 1
        return tid

    def allocate_resource_id(self) -> int:
        used = {r.id for r in self.resources}
        while self.next_resource_id in used:
            self.next_resource_id += 1
        rid = self.next_resource_id
        self.next_resource_id += 1
        return rid

    def allocate_assignment_id(self) -> int:
        used = {a.id for a in self.assignments}
        while self.next_assignment_id in used:
            self.next_assignment_id += 1
        aid = self.next_assignment_id
        self.next_assignment_id += 1
        return aid

    def recalculate_task_effort(self, task: Task) -> None:
        """Apply fixed-duration / fixed-units / fixed-work math."""
        work_assigns = []
        for asn in self.task_assignments(task.id):
            res = self.get_resource(asn.resource_id)
            if res and res.resource_type == ResourceType.WORK:
                work_assigns.append(asn)
        total_units = sum(max(0.0, a.units) for a in work_assigns)
        if task.milestone or task.summary:
            return
        if total_units <= 0:
            task.work_minutes = task.duration_minutes if task.effort_driven else 0
            return
        if task.schedule_mode == ScheduleMode.FIXED_DURATION:
            task.work_minutes = int(round(task.duration_minutes * total_units))
        elif task.schedule_mode == ScheduleMode.FIXED_WORK:
            task.duration_minutes = max(1, int(round(task.work_minutes / total_units)))
        else:  # FIXED_UNITS
            if task.effort_driven and task.work_minutes > 0:
                task.duration_minutes = max(1, int(round(task.work_minutes / total_units)))
            else:
                task.work_minutes = int(round(task.duration_minutes * total_units))


# Type alias used to avoid circular import with calendar.py
CalendarRef = object
