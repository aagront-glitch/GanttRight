"""Clean-room CPM scheduling engine: WBS rollup, forward/backward pass, critical path, leveling."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Set, Tuple

from .calendar import Calendar, default_standard_calendar
from .models import (
    ConstraintType,
    Dependency,
    LinkType,
    Project,
    ResourceType,
    Task,
)


@dataclass
class OverallocationSlot:
    """Represents a day where a resource is assigned beyond max_units."""

    resource_id: int
    day: date
    assigned_units: float
    max_units: float
    task_ids: List[int] = field(default_factory=list)


@dataclass
class ScheduleResult:
    """Outcome summary returned by Scheduler.schedule()."""

    project_start: datetime
    project_finish: datetime
    critical_task_ids: List[int]
    cycle_detected: bool = False
    warnings: List[str] = field(default_factory=list)
    overallocations: List[OverallocationSlot] = field(default_factory=list)


def compute_wbs_codes(tasks: List[Task]) -> Dict[int, List[int]]:
    """Assign hierarchical WBS numbers, update summary flags, and return parent->children map."""
    counters: List[int] = []
    stack: List[Task] = []
    children_map: Dict[int, List[int]] = defaultdict(list)

    for task in tasks:
        task.summary = False
        level = max(0, task.outline_level)
        while len(counters) > level + 1:
            counters.pop()
        while len(counters) < level + 1:
            counters.append(0)
        counters[level] += 1
        task.wbs = ".".join(str(c) for c in counters)

        while stack and stack[-1].outline_level >= level:
            stack.pop()
        if stack:
            parent = stack[-1]
            parent.summary = True
            children_map[parent.id].append(task.id)
        stack.append(task)

    return children_map


def _topological_order(tasks: List[Task]) -> Tuple[List[int], bool]:
    """Return topological ordering of task IDs and whether a cycle was detected."""
    task_ids = {t.id for t in tasks}
    indegree: Dict[int, int] = {t.id: 0 for t in tasks}
    adj: Dict[int, List[int]] = defaultdict(list)

    for task in tasks:
        for dep in task.dependencies:
            if dep.predecessor_id in task_ids and dep.predecessor_id != task.id:
                adj[dep.predecessor_id].append(task.id)
                indegree[task.id] += 1

    queue = deque(tid for tid, deg in indegree.items() if deg == 0)
    order: List[int] = []
    while queue:
        tid = queue.popleft()
        order.append(tid)
        for nxt in adj[tid]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)

    if len(order) < len(tasks):
        # Include remaining nodes deterministically so UI remains usable
        seen = set(order)
        for t in tasks:
            if t.id not in seen:
                order.append(t.id)
        return order, True
    return order, False


class Scheduler:
    """Computes CPM forward/backward pass, float, critical path, and deadline flags."""

    def __init__(self, project: Project) -> None:
        self.project = project
        if not project.calendars:
            std = default_standard_calendar()
            project.calendars[std.calendar_id] = std
        if project.custom_holidays:
            base = self._base_calendar()
            existing = {e.start_date for e in base.exceptions if not e.working}
            for hday in project.custom_holidays:
                if hday not in existing:
                    base.add_holiday("Project Holiday", hday)

    def _base_calendar(self) -> Calendar:
        cal = self.project.calendars.get(self.project.default_calendar_id)
        if isinstance(cal, Calendar):
            return cal
        for candidate in self.project.calendars.values():
            if isinstance(candidate, Calendar):
                return candidate
        std = default_standard_calendar()
        self.project.calendars[std.calendar_id] = std
        return std

    def calendar_for_task(self, task: Task) -> Calendar:
        if task.calendar_id and task.calendar_id in self.project.calendars:
            cal = self.project.calendars[task.calendar_id]
            if isinstance(cal, Calendar):
                return cal
        # If exactly one work resource with a custom calendar is assigned, use it
        work_cals = []
        for asn in self.project.task_assignments(task.id):
            res = self.project.get_resource(asn.resource_id)
            if res and res.resource_type == ResourceType.WORK:
                cal = self.project.calendars.get(res.calendar_id)
                if isinstance(cal, Calendar):
                    work_cals.append(cal)
        if len(work_cals) == 1:
            return work_cals[0]
        return self._base_calendar()

    def _constraint_earliest_start(
        self, task: Task, candidate_es: datetime, cal: Calendar
    ) -> datetime:
        dur = task.effective_duration_minutes()
        ctype = task.constraint_type
        cdate = task.constraint_date
        if cdate is None:
            return candidate_es
        if ctype == ConstraintType.MSO:
            return cal.next_working_moment(cdate)
        if ctype == ConstraintType.SNET:
            return max(candidate_es, cal.next_working_moment(cdate))
        if ctype == ConstraintType.FNET:
            needed_es = cal.subtract_working_minutes(cal.prev_working_moment(cdate), dur)
            return max(candidate_es, needed_es)
        if ctype == ConstraintType.MFO:
            return cal.subtract_working_minutes(cal.prev_working_moment(cdate), dur)
        return candidate_es

    def _constraint_latest_finish(
        self, task: Task, candidate_lf: datetime, cal: Calendar
    ) -> datetime:
        dur = task.effective_duration_minutes()
        ctype = task.constraint_type
        cdate = task.constraint_date
        if cdate is None:
            return candidate_lf
        if ctype == ConstraintType.MFO:
            return cal.prev_working_moment(cdate)
        if ctype == ConstraintType.FNLT:
            return min(candidate_lf, cal.prev_working_moment(cdate))
        if ctype == ConstraintType.SNLT:
            allowed_lf = cal.add_working_minutes(cal.next_working_moment(cdate), dur)
            return min(candidate_lf, allowed_lf)
        if ctype == ConstraintType.MSO:
            return cal.add_working_minutes(cal.next_working_moment(cdate), dur)
        return candidate_lf

    def _dep_earliest_start(
        self,
        pred: Task,
        dep: Dependency,
        succ: Task,
        succ_cal: Calendar,
    ) -> datetime:
        assert pred.early_start is not None and pred.early_finish is not None
        dur = succ.effective_duration_minutes()
        lag = dep.lag_minutes

        if dep.link_type == LinkType.FS:
            anchor = succ_cal.add_working_minutes(pred.early_finish, lag)
            return succ_cal.next_working_moment(anchor) if dur > 0 else anchor
        if dep.link_type == LinkType.SS:
            anchor = succ_cal.add_working_minutes(pred.early_start, lag)
            return succ_cal.next_working_moment(anchor) if dur > 0 else anchor
        if dep.link_type == LinkType.FF:
            req_finish = succ_cal.add_working_minutes(pred.early_finish, lag)
            return succ_cal.subtract_working_minutes(req_finish, dur)
        # LinkType.SF
        req_finish = succ_cal.add_working_minutes(pred.early_start, lag)
        return succ_cal.subtract_working_minutes(req_finish, dur)

    def _dep_latest_finish(
        self,
        pred: Task,
        dep: Dependency,
        succ: Task,
        pred_cal: Calendar,
    ) -> datetime:
        assert succ.late_start is not None and succ.late_finish is not None
        pred_dur = pred.effective_duration_minutes()
        lag = dep.lag_minutes

        if dep.link_type == LinkType.FS:
            # pred_finish + lag <= succ_start  => pred_finish <= succ_start - lag
            return pred_cal.subtract_working_minutes(succ.late_start, lag)
        if dep.link_type == LinkType.SS:
            # pred_start + lag <= succ_start => pred_finish <= (succ_start - lag) + pred_dur
            max_start = pred_cal.subtract_working_minutes(succ.late_start, lag)
            return pred_cal.add_working_minutes(max_start, pred_dur)
        if dep.link_type == LinkType.FF:
            # pred_finish + lag <= succ_finish => pred_finish <= succ_finish - lag
            return pred_cal.subtract_working_minutes(succ.late_finish, lag)
        # LinkType.SF: pred_start + lag <= succ_finish
        max_start = pred_cal.subtract_working_minutes(succ.late_finish, lag)
        return pred_cal.add_working_minutes(max_start, pred_dur)

    def schedule(self) -> ScheduleResult:
        tasks = self.project.tasks
        warnings: List[str] = []
        base_cal = self._base_calendar()
        project_start = base_cal.next_working_moment(self.project.start_date)

        if not tasks:
            return ScheduleResult(
                project_start=project_start,
                project_finish=project_start,
                critical_task_ids=[],
            )

        children_map = compute_wbs_codes(tasks)
        task_map: Dict[int, Task] = {t.id: t for t in tasks}
        leaf_tasks = [t for t in tasks if not t.summary]
        order, cycle = _topological_order(leaf_tasks)
        if cycle:
            warnings.append("Circular dependency detected; order approximated.")

        # Build successor lookup among leaf tasks
        successors: Dict[int, List[Tuple[Task, Dependency]]] = defaultdict(list)
        for task in leaf_tasks:
            for dep in task.dependencies:
                if dep.predecessor_id in task_map and not task_map[dep.predecessor_id].summary:
                    successors[dep.predecessor_id].append((task, dep))

        # 1. Forward pass on leaf tasks
        for tid in order:
            task = task_map[tid]
            cal = self.calendar_for_task(task)
            dur = task.effective_duration_minutes()
            es = cal.next_working_moment(project_start)

            for dep in task.dependencies:
                pred = task_map.get(dep.predecessor_id)
                if pred is None or pred.summary or pred.early_start is None or pred.early_finish is None:
                    continue
                dep_es = self._dep_earliest_start(pred, dep, task, cal)
                if dep_es > es:
                    es = dep_es

            es = self._constraint_earliest_start(task, es, cal)
            if task.leveling_delay_minutes > 0:
                es = cal.add_working_minutes(es, task.leveling_delay_minutes)
                if dur > 0:
                    es = cal.next_working_moment(es)

            ef = es if dur == 0 else cal.add_working_minutes(es, dur)
            task.early_start = es
            task.early_finish = ef

        project_finish = max(
            (t.early_finish for t in leaf_tasks if t.early_finish is not None),
            default=project_start,
        )

        # 2. Backward pass on leaf tasks
        for tid in reversed(order):
            task = task_map[tid]
            cal = self.calendar_for_task(task)
            dur = task.effective_duration_minutes()
            lf = project_finish

            for succ, dep in successors.get(tid, []):
                if succ.late_start is None or succ.late_finish is None:
                    continue
                dep_lf = self._dep_latest_finish(task, dep, succ, cal)
                if dep_lf < lf:
                    lf = dep_lf

            if task.deadline is not None:
                deadline_lf = cal.prev_working_moment(task.deadline)
                if deadline_lf < lf:
                    lf = deadline_lf

            lf = self._constraint_latest_finish(task, lf, cal)
            ls = lf if dur == 0 else cal.subtract_working_minutes(lf, dur)

            task.late_start = ls
            task.late_finish = lf
            task.total_slack_minutes = cal.working_minutes_between(
                task.early_finish or project_start,
                task.late_finish,
            )

            # Free slack based on earliest successor requirement
            if successors.get(tid):
                min_free = task.total_slack_minutes
                for succ, dep in successors[tid]:
                    if succ.early_start is None or succ.early_finish is None:
                        continue
                    if dep.link_type == LinkType.FS:
                        limit = cal.subtract_working_minutes(succ.early_start, dep.lag_minutes)
                        gap = cal.working_minutes_between(task.early_finish or project_start, limit)
                    elif dep.link_type == LinkType.SS:
                        limit = cal.subtract_working_minutes(succ.early_start, dep.lag_minutes)
                        gap = cal.working_minutes_between(task.early_start or project_start, limit)
                    elif dep.link_type == LinkType.FF:
                        limit = cal.subtract_working_minutes(succ.early_finish, dep.lag_minutes)
                        gap = cal.working_minutes_between(task.early_finish or project_start, limit)
                    else:
                        limit = cal.subtract_working_minutes(succ.early_finish, dep.lag_minutes)
                        gap = cal.working_minutes_between(task.early_start or project_start, limit)
                    min_free = min(min_free, gap)
                task.free_slack_minutes = max(0, min_free)
            else:
                task.free_slack_minutes = max(0, task.total_slack_minutes)

            task.critical = task.total_slack_minutes <= self.project.critical_slack_threshold_minutes
            task.missed_deadline = bool(
                task.deadline is not None and task.early_finish is not None and task.early_finish > task.deadline
            )

            # ALAP shifts display start/finish to late dates when slack is positive
            if task.constraint_type == ConstraintType.ALAP and task.total_slack_minutes > 0:
                task.early_start = task.late_start
                task.early_finish = task.late_finish

        # 3. Bottom-up WBS rollup for summary tasks
        summary_tasks = sorted(
            (t for t in tasks if t.summary),
            key=lambda t: t.outline_level,
            reverse=True,
        )
        for parent in summary_tasks:
            desc_ids = children_map.get(parent.id, [])
            children = [task_map[cid] for cid in desc_ids if cid in task_map]
            if not children:
                continue
            starts = [c.early_start for c in children if c.early_start is not None]
            finishes = [c.early_finish for c in children if c.early_finish is not None]
            lstarts = [c.late_start for c in children if c.late_start is not None]
            lfinishes = [c.late_finish for c in children if c.late_finish is not None]
            parent.early_start = min(starts) if starts else project_start
            parent.early_finish = max(finishes) if finishes else project_finish
            parent.late_start = min(lstarts) if lstarts else parent.early_start
            parent.late_finish = max(lfinishes) if lfinishes else parent.early_finish
            parent.duration_minutes = base_cal.working_minutes_between(
                parent.early_start, parent.early_finish
            )
            parent.work_minutes = sum(c.work_minutes for c in children)
            total_dur = sum(max(1, c.effective_duration_minutes()) for c in children)
            parent.percent_complete = int(
                round(
                    sum(c.percent_complete * max(1, c.effective_duration_minutes()) for c in children)
                    / total_dur
                )
            )
            parent.total_slack_minutes = min(c.total_slack_minutes for c in children)
            parent.free_slack_minutes = min(c.free_slack_minutes for c in children)
            parent.critical = any(c.critical for c in children)
            parent.missed_deadline = any(c.missed_deadline for c in children)

        critical_ids = [t.id for t in tasks if t.critical]
        overalloc = detect_overallocations(self.project)
        return ScheduleResult(
            project_start=project_start,
            project_finish=project_finish,
            critical_task_ids=critical_ids,
            cycle_detected=cycle,
            warnings=warnings,
            overallocations=overalloc,
        )


def detect_overallocations(project: Project) -> List[OverallocationSlot]:
    """Detect daily resource overallocations across scheduled leaf tasks."""
    daily_units: Dict[Tuple[int, date], float] = defaultdict(float)
    daily_tasks: Dict[Tuple[int, date], List[int]] = defaultdict(list)

    for task in project.tasks:
        if task.summary or task.milestone or task.early_start is None or task.early_finish is None:
            continue
        start_day = task.early_start.date()
        end_day = task.early_finish.date()
        if task.early_finish.hour == 0 and task.early_finish.minute == 0 and end_day > start_day:
            end_day -= timedelta(days=1)

        for asn in project.task_assignments(task.id):
            res = project.get_resource(asn.resource_id)
            if res is None or res.resource_type != ResourceType.WORK:
                continue
            cur = start_day
            while cur <= end_day:
                if cur.weekday() < 5:  # working weekday check
                    key = (res.id, cur)
                    daily_units[key] += asn.units
                    if task.id not in daily_tasks[key]:
                        daily_tasks[key].append(task.id)
                cur += timedelta(days=1)

    slots: List[OverallocationSlot] = []
    for (rid, day), assigned in sorted(daily_units.items()):
        res = project.get_resource(rid)
        if res and assigned > res.max_units + 1e-6:
            slots.append(
                OverallocationSlot(
                    resource_id=rid,
                    day=day,
                    assigned_units=round(assigned, 3),
                    max_units=res.max_units,
                    task_ids=sorted(daily_tasks[(rid, day)]),
                )
            )
    return slots


def level_resources(
    project: Project,
    max_iterations: int = 40,
    command_stack: Optional[Any] = None,
) -> int:
    """Resolve resource overallocations by delaying lower-priority tasks.

    When ``command_stack`` (a :class:`CommandStack`) is supplied, every individual
    delay shift is recorded inside a single grouped :class:`CompoundCommand` so a
    complex multi-iteration leveling run can be undone or redone atomically.
    """
    from .commands import EditTaskFieldCommand

    scheduler = Scheduler(project)
    delays_applied = 0
    touched_task_ids: set[int] = set()

    if command_stack is not None:
        command_stack.begin_group("Level Resources")

    try:
        for _ in range(max_iterations):
            result = scheduler.schedule()
            if not result.overallocations:
                break

            slot = result.overallocations[0]
            candidates = [project.get_task(tid) for tid in slot.task_ids]
            valid = [t for t in candidates if t is not None and not t.summary and not t.milestone]
            if len(valid) < 2:
                break

            # Keep higher priority, earlier ID, and lower slack task in place; delay the other.
            valid.sort(
                key=lambda t: (
                    t.priority,             # Lower priority gets delayed first
                    -t.total_slack_minutes, # More slack gets delayed first
                    -t.id,
                )
            )
            victim = valid[0]
            new_delay = victim.leveling_delay_minutes + project.minutes_per_day
            if command_stack is not None:
                command_stack.push(
                    EditTaskFieldCommand(victim.id, "leveling_delay_minutes", new_delay),
                    project,
                )
            else:
                victim.leveling_delay_minutes = new_delay
            touched_task_ids.add(victim.id)
            delays_applied += 1
    except Exception:
        if command_stack is not None:
            command_stack.cancel_group(project)
        raise
    else:
        if command_stack is not None:
            if delays_applied > 0:
                task_word = "task" if len(touched_task_ids) == 1 else "tasks"
                shift_word = "shift" if delays_applied == 1 else "shifts"
                command_stack.end_group(
                    f"Level Resources ({delays_applied} {shift_word} across {len(touched_task_ids)} {task_word})"
                )
            else:
                command_stack.end_group()

    scheduler.schedule()
    return delays_applied


def clear_leveling_delays(
    project: Project,
    command_stack: Optional[Any] = None,
) -> int:
    """Reset all task leveling delays back to zero as a single grouped undo entry."""
    from .commands import EditTaskFieldCommand

    cleared = 0
    if command_stack is not None:
        command_stack.begin_group("Clear Leveling Delays")
    try:
        for task in project.tasks:
            if task.leveling_delay_minutes != 0:
                if command_stack is not None:
                    command_stack.push(
                        EditTaskFieldCommand(task.id, "leveling_delay_minutes", 0),
                        project,
                    )
                else:
                    task.leveling_delay_minutes = 0
                cleared += 1
    except Exception:
        if command_stack is not None:
            command_stack.cancel_group(project)
        raise
    else:
        if command_stack is not None:
            task_word = "task" if cleared == 1 else "tasks"
            command_stack.end_group(f"Clear Leveling Delays ({cleared} {task_word})")

    Scheduler(project).schedule()
    return cleared
