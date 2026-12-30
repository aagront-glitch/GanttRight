"""Unit tests for calendar arithmetic, CPM forward/backward pass, lag/lead, constraints, and leveling."""

from __future__ import annotations

import unittest
from datetime import date, datetime

from ganttcraft.core.calendar import default_standard_calendar
from ganttcraft.core.commands import (
    AddDependencyCommand,
    AddTaskCommand,
    AssignResourceCommand,
    CommandStack,
    DeleteTaskCommand,
    EditAssignmentCommand,
    EditDependencyCommand,
    EditTaskFieldCommand,
    RemoveAssignmentCommand,
)
from ganttcraft.core.models import (
    MAX_TASK_PREDECESSORS,
    MAX_TASK_RESOURCES,
    Assignment,
    ConstraintType,
    ContourType,
    Dependency,
    LinkType,
    Project,
    Resource,
    ResourceType,
    ScheduleMode,
    Task,
)
from ganttcraft.core.scheduler import (
    Scheduler,
    clear_leveling_delays,
    detect_overallocations,
    level_resources,
)


class TestScheduler(unittest.TestCase):
    def _make_project(self) -> Project:
        cal = default_standard_calendar()
        return Project(
            title="Test",
            start_date=datetime(2026, 1, 5, 9, 0),  # Monday
            calendars={cal.calendar_id: cal},
        )

    def test_calendar_skips_weekend_and_holiday(self) -> None:
        cal = default_standard_calendar()
        cal.add_holiday("Day Off", date(2026, 1, 12))  # Monday holiday
        start = datetime(2026, 1, 9, 9, 0)  # Friday
        # 2 working days from Fri 09:00 skips Sat/Sun + Mon holiday -> Tue 18:00
        finish = cal.add_working_minutes(start, 960)
        self.assertEqual(finish, datetime(2026, 1, 13, 18, 0))

    def test_critical_path_and_float(self) -> None:
        p = self._make_project()
        p.tasks = [
            Task(id=1, name="Long Path A", duration_minutes=1440),  # 3d
            Task(id=2, name="Long Path B", duration_minutes=960, dependencies=[Dependency(1, LinkType.FS)]),  # 2d
            Task(id=3, name="Short Parallel", duration_minutes=480),  # 1d -> 4d slack
            Task(id=4, name="Finish", duration_minutes=0, milestone=True, dependencies=[Dependency(2), Dependency(3)]),
        ]
        res = Scheduler(p).schedule()
        self.assertIn(1, res.critical_task_ids)
        self.assertIn(2, res.critical_task_ids)
        self.assertIn(4, res.critical_task_ids)
        self.assertNotIn(3, res.critical_task_ids)
        t3 = p.get_task(3)
        assert t3 is not None
        self.assertEqual(t3.total_slack_minutes, 1920)  # 4 days slack

    def test_dependency_types_ss_ff_sf_and_lag_lead(self) -> None:
        p = self._make_project()
        t1 = Task(id=1, name="Alpha", duration_minutes=960)  # Mon-Tue
        t2 = Task(id=2, name="SS+1d", duration_minutes=480, dependencies=[Dependency(1, LinkType.SS, lag_minutes=480)])  # Starts Tue
        t3 = Task(id=3, name="FS-1d lead", duration_minutes=480, dependencies=[Dependency(1, LinkType.FS, lag_minutes=-480)])  # Starts Tue
        t4 = Task(id=4, name="FF", duration_minutes=480, dependencies=[Dependency(1, LinkType.FF)])  # Must finish Tue 18:00
        t5 = Task(id=5, name="SF+1d", duration_minutes=480, dependencies=[Dependency(1, LinkType.SF, lag_minutes=480)])  # Finish >= Tue 09:00
        p.tasks = [t1, t2, t3, t4, t5]
        Scheduler(p).schedule()
        self.assertEqual(t2.early_start, datetime(2026, 1, 6, 9, 0))
        self.assertEqual(t3.early_start, datetime(2026, 1, 6, 9, 0))
        self.assertEqual(t4.early_finish, t1.early_finish)
        # 480 working minutes from Mon 09:00 completes at end of working day Mon 18:00
        self.assertEqual(t5.early_finish, datetime(2026, 1, 5, 18, 0))

    def test_constraint_snet_and_deadline_flag(self) -> None:
        p = self._make_project()
        t = Task(
            id=1,
            name="Delayed Task",
            duration_minutes=960,
            constraint_type=ConstraintType.SNET,
            constraint_date=datetime(2026, 1, 8, 9, 0),  # Thu
            deadline=datetime(2026, 1, 8, 18, 0),        # Thu (misses by 1 day)
        )
        p.tasks = [t]
        Scheduler(p).schedule()
        self.assertEqual(t.early_start, datetime(2026, 1, 8, 9, 0))
        self.assertTrue(t.missed_deadline)

    def test_resource_leveling_resolves_overallocation(self) -> None:
        p = self._make_project()
        r = Resource(id=1, name="Dev", resource_type=ResourceType.WORK, max_units=1.0)
        t_high = Task(id=1, name="High Priority", duration_minutes=480, priority=900)
        t_low = Task(id=2, name="Low Priority", duration_minutes=480, priority=200)
        p.resources = [r]
        p.tasks = [t_high, t_low]
        p.assignments = [
            Assignment(id=1, task_id=1, resource_id=1, units=1.0),
            Assignment(id=2, task_id=2, resource_id=1, units=1.0),
        ]
        Scheduler(p).schedule()
        self.assertEqual(len(detect_overallocations(p)), 1)
        delays = level_resources(p)
        self.assertGreater(delays, 0)
        self.assertEqual(len(detect_overallocations(p)), 0)
        self.assertGreater(t_low.early_start, t_high.early_start)

    def test_effort_mode_and_contour_weights(self) -> None:
        p = self._make_project()
        r = Resource(id=1, name="Engineer", resource_type=ResourceType.WORK, max_units=2.0)
        t = Task(id=1, name="Feature", duration_minutes=960, work_minutes=960, schedule_mode=ScheduleMode.FIXED_WORK)
        a = Assignment(id=1, task_id=1, resource_id=1, units=2.0, contour=ContourType.FRONT_LOADED)
        p.resources = [r]
        p.tasks = [t]
        p.assignments = [a]
        p.recalculate_task_effort(t)
        self.assertEqual(t.duration_minutes, 480)
        weights = a.contour_weights(3)
        self.assertAlmostEqual(sum(weights), 1.0, places=5)
        self.assertGreater(weights[0], weights[-1])

    def test_command_stack_undo_redo(self) -> None:
        p = self._make_project()
        stack = CommandStack()
        t = Task(id=1, name="Initial", duration_minutes=480)
        stack.push(AddTaskCommand(t), p)
        stack.push(EditTaskFieldCommand(1, "name", "Renamed"), p)
        stack.push(DeleteTaskCommand(1), p)
        self.assertEqual(len(p.tasks), 0)
        stack.undo(p)
        self.assertEqual(len(p.tasks), 1)
        self.assertEqual(p.tasks[0].name, "Renamed")
        stack.undo(p)
        self.assertEqual(p.tasks[0].name, "Initial")
        stack.redo(p)
        self.assertEqual(p.tasks[0].name, "Renamed")

    def test_multiple_baselines_and_timestamps(self) -> None:
        p = self._make_project()
        t1 = Task(id=1, name="Alpha", duration_minutes=480)
        t2 = Task(id=2, name="Beta", duration_minutes=960)
        p.tasks = [t1, t2]
        Scheduler(p).schedule()

        ts_main = datetime(2026, 1, 5, 10, 30)
        rec0 = p.save_baseline(0, saved_at=ts_main)
        self.assertEqual(rec0.saved_at, ts_main)
        self.assertEqual(t1.baseline_start, t1.early_start)
        self.assertEqual(p.active_baseline_slot, 0)

        # Save into slot 9 (Baseline 9) for only task 2
        ts_9 = datetime(2026, 1, 6, 14, 15)
        rec9 = p.save_baseline(9, task_ids=[2], set_active=True, saved_at=ts_9)
        self.assertEqual(rec9.saved_at, ts_9)
        self.assertEqual(list(rec9.tasks.keys()), [2])
        self.assertEqual(p.active_baseline_slot, 9)

        # Reject out-of-range slot
        with self.assertRaises(ValueError):
            p.save_baseline(10)

        # Clearing Main Baseline clears legacy task fields but preserves slot 9
        p.clear_baseline(0)
        self.assertNotIn(0, p.baselines)
        self.assertIsNone(t1.baseline_start)
        self.assertIn(9, p.baselines)

    def test_grouped_leveling_undo_and_redo(self) -> None:
        p = self._make_project()
        t1 = Task(id=1, name="Core", duration_minutes=1440, priority=800)  # 3d
        t2 = Task(id=2, name="Docs", duration_minutes=960, priority=200)   # 2d
        t3 = Task(id=3, name="QA", duration_minutes=960, priority=100)     # 2d
        res = Resource(id=1, name="Engineer", max_units=1.0)
        p.tasks = [t1, t2, t3]
        p.resources = [res]
        p.assignments = [
            Assignment(id=1, task_id=1, resource_id=1, units=1.0),
            Assignment(id=2, task_id=2, resource_id=1, units=1.0),
            Assignment(id=3, task_id=3, resource_id=1, units=1.0),
        ]
        stack = CommandStack()

        shifts = level_resources(p, command_stack=stack)
        self.assertGreater(shifts, 1)
        self.assertEqual(len(stack.undo_history), 1)
        self.assertIn("Level Resources", stack.undo_label)
        self.assertEqual(detect_overallocations(p), [])

        leveled_delays = {t.id: t.leveling_delay_minutes for t in p.tasks}
        self.assertGreater(sum(leveled_delays.values()), 0)

        # Single undo reverts the entire multi-iteration leveling run
        stack.undo(p)
        Scheduler(p).schedule()
        self.assertEqual([t.leveling_delay_minutes for t in p.tasks], [0, 0, 0])
        self.assertTrue(detect_overallocations(p))

        # Single redo reapplies the exact grouped shifts
        stack.redo(p)
        Scheduler(p).schedule()
        self.assertEqual({t.id: t.leveling_delay_minutes for t in p.tasks}, leveled_delays)
        self.assertEqual(detect_overallocations(p), [])

        # Clear leveling is also a single grouped undo entry
        cleared = clear_leveling_delays(p, command_stack=stack)
        self.assertGreaterEqual(cleared, 1)
        self.assertEqual(len(stack.undo_history), 2)
        self.assertEqual([t.leveling_delay_minutes for t in p.tasks], [0, 0, 0])
        stack.undo(p)
        self.assertEqual({t.id: t.leveling_delay_minutes for t in p.tasks}, leveled_delays)

    def test_nested_undo_groups_and_cancel(self) -> None:
        p = self._make_project()
        t1 = Task(id=1, name="One", duration_minutes=480)
        p.tasks = [t1]
        stack = CommandStack()

        # Empty group is skipped
        stack.begin_group("Empty")
        self.assertIsNone(stack.end_group())
        self.assertEqual(stack.undo_history, [])

        # Nested group rolls up into one top-level entry
        with stack.group("Outer Batch", p):
            stack.push(EditTaskFieldCommand(1, "name", "Step A"), p)
            with stack.group("Inner Batch", p):
                stack.push(EditTaskFieldCommand(1, "duration_minutes", 960), p)
                stack.push(EditTaskFieldCommand(1, "percent_complete", 50), p)
        self.assertEqual(len(stack.undo_history), 1)
        self.assertEqual(t1.name, "Step A")
        self.assertEqual(t1.duration_minutes, 960)
        self.assertEqual(t1.percent_complete, 50)

        stack.undo(p)
        self.assertEqual(t1.name, "One")
        self.assertEqual(t1.duration_minutes, 480)
        self.assertEqual(t1.percent_complete, 0)

        # Cancelled group rolls back partial work without polluting history
        stack.begin_group("Cancelled")
        stack.push(EditTaskFieldCommand(1, "name", "Partial"), p)
        rolled_back = stack.cancel_group(p)
        self.assertEqual(rolled_back, 1)
        self.assertEqual(t1.name, "One")
        self.assertEqual(len(stack.undo_history), 0)

    def test_assignment_edit_remove_and_max_cap(self) -> None:
        self.assertEqual(MAX_TASK_RESOURCES, 30)
        p = self._make_project()
        t = Task(id=1, name="Build", duration_minutes=480)
        r1 = Resource(id=1, name="Alice", resource_type=ResourceType.WORK)
        r2 = Resource(id=2, name="Bob", resource_type=ResourceType.WORK)
        p.tasks = [t]
        p.resources = [r1, r2]
        stack = CommandStack()

        stack.push(AssignResourceCommand(Assignment(id=1, task_id=1, resource_id=1, units=1.0)), p)
        self.assertEqual(len(p.task_assignments(1)), 1)
        self.assertEqual(t.work_minutes, 480)

        # Edit resource and units via command
        stack.push(EditAssignmentCommand(1, new_resource_id=2, new_units=0.5), p)
        asn = p.task_assignments(1)[0]
        self.assertEqual(asn.resource_id, 2)
        self.assertAlmostEqual(asn.units, 0.5)
        self.assertEqual(t.work_minutes, 240)

        # Undo restores previous resource & units
        stack.undo(p)
        asn = p.task_assignments(1)[0]
        self.assertEqual(asn.resource_id, 1)
        self.assertAlmostEqual(asn.units, 1.0)
        self.assertEqual(t.work_minutes, 480)

        # Remove & undo remove
        stack.push(RemoveAssignmentCommand(1), p)
        self.assertEqual(len(p.task_assignments(1)), 0)
        stack.undo(p)
        self.assertEqual(len(p.task_assignments(1)), 1)
        self.assertEqual(p.task_assignments(1)[0].resource_id, 1)

    def test_predecessor_edit_labels_and_max_cap(self) -> None:
        self.assertEqual(MAX_TASK_PREDECESSORS, 30)
        self.assertEqual(LinkType.FS.label, "Finish-to-Start (FS)")
        self.assertEqual(LinkType.SS.label, "Start-to-Start (SS)")
        self.assertEqual(LinkType.FF.label, "Finish-to-Finish (FF)")
        self.assertEqual(LinkType.SF.label, "Start-to-Finish (SF)")

        p = self._make_project()
        t1 = Task(id=1, name="Alpha", duration_minutes=480)
        t2 = Task(id=2, name="Beta", duration_minutes=480)
        t3 = Task(id=3, name="Gamma", duration_minutes=480)
        p.tasks = [t1, t2, t3]
        stack = CommandStack()

        stack.push(AddDependencyCommand(3, Dependency(predecessor_id=1, link_type=LinkType.FS, lag_minutes=0)), p)
        self.assertEqual(len(t3.dependencies), 1)

        # Edit predecessor ID, relationship type, and negative lag
        stack.push(
            EditDependencyCommand(
                successor_id=3,
                old_predecessor_id=1,
                new_predecessor_id=2,
                new_link_type=LinkType.SS,
                new_lag_minutes=-480,
            ),
            p,
        )
        dep = t3.dependencies[0]
        self.assertEqual(dep.predecessor_id, 2)
        self.assertEqual(dep.link_type, LinkType.SS)
        self.assertEqual(dep.lag_minutes, -480)

        # Undo restores original link
        stack.undo(p)
        dep = t3.dependencies[0]
        self.assertEqual(dep.predecessor_id, 1)
        self.assertEqual(dep.link_type, LinkType.FS)
        self.assertEqual(dep.lag_minutes, 0)


if __name__ == "__main__":
    unittest.main()
