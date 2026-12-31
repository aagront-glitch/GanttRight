"""Unit tests for the time-phased Resource Usage and Task Usage allocation engine."""

from __future__ import annotations

import csv
import io
import unittest
from datetime import date, datetime

from ganttcraft.core.calendar import default_standard_calendar
from ganttcraft.core.models import (
    Assignment,
    ContourType,
    Project,
    Resource,
    ResourceType,
    Task,
)
from ganttcraft.core.scheduler import Scheduler
from ganttcraft.core.timephased import (
    TimeScale,
    build_timephased_grid,
    export_usage_csv,
    format_hours,
    format_utilization_pct,
    generate_buckets,
)


class TestTimePhasedGrid(unittest.TestCase):
    def _make_project(self) -> Project:
        cal = default_standard_calendar()
        return Project(
            title="Usage Test",
            start_date=datetime(2026, 1, 5, 9, 0),  # Monday
            calendars={cal.calendar_id: cal},
        )

    def test_empty_project_returns_empty_grid(self) -> None:
        p = self._make_project()
        for mode in ("resource", "task"):
            grid = build_timephased_grid(p, mode=mode, timescale=TimeScale.DAY)
            self.assertEqual(grid.buckets, [])
            self.assertEqual(grid.rows, [])
            self.assertEqual(grid.grand_total_minutes, 0)
            self.assertEqual(grid.overallocated_cell_count, 0)

    def test_daily_allocation_skips_weekends_and_holidays(self) -> None:
        p = self._make_project()
        p.calendars["standard"].add_holiday("Holiday", date(2026, 1, 12))  # Monday
        r = Resource(id=1, name="Alice", initials="AL", resource_type=ResourceType.WORK, max_units=1.0)
        # Fri Jan 9 (8h) + skips Sat/Sun + skips Mon Jan 12 holiday + Tue Jan 13 (8h)
        t = Task(id=1, name="Build API", duration_minutes=960)
        p.start_date = datetime(2026, 1, 9, 9, 0)
        p.resources = [r]
        p.tasks = [t]
        p.assignments = [Assignment(id=1, task_id=1, resource_id=1, units=1.0)]
        Scheduler(p).schedule()

        grid = build_timephased_grid(p, mode="resource", timescale=TimeScale.DAY)
        by_key = {b.key: idx for idx, b in enumerate(grid.buckets)}
        row = grid.rows[0]
        self.assertEqual(row.total_minutes, 960)
        self.assertEqual(row.bucket_minutes[by_key["2026-01-09"]], 480)
        self.assertEqual(row.bucket_minutes[by_key["2026-01-10"]], 0)  # Sat
        self.assertEqual(row.bucket_minutes[by_key["2026-01-11"]], 0)  # Sun
        self.assertEqual(row.bucket_minutes[by_key["2026-01-12"]], 0)  # Holiday
        self.assertEqual(row.bucket_minutes[by_key["2026-01-13"]], 480)
        self.assertFalse(row.has_overallocation)

    def test_weekly_and_monthly_rollups_match_daily_total(self) -> None:
        p = self._make_project()
        r = Resource(id=1, name="Bob", resource_type=ResourceType.WORK, max_units=1.0)
        t = Task(id=1, name="Long Phase", duration_minutes=480 * 25)  # 25 working days spanning Jan -> Feb
        p.resources = [r]
        p.tasks = [t]
        p.assignments = [Assignment(id=1, task_id=1, resource_id=1, units=0.5)]
        Scheduler(p).schedule()

        g_day = build_timephased_grid(p, mode="resource", timescale=TimeScale.DAY)
        g_wk = build_timephased_grid(p, mode="resource", timescale=TimeScale.WEEK)
        g_mo = build_timephased_grid(p, mode="resource", timescale=TimeScale.MONTH)

        expected = 480 * 25 // 2
        self.assertEqual(g_day.grand_total_minutes, expected)
        self.assertEqual(g_wk.grand_total_minutes, expected)
        self.assertEqual(g_mo.grand_total_minutes, expected)
        self.assertEqual(sum(g_wk.bucket_totals_minutes), expected)
        self.assertEqual(sum(g_mo.bucket_totals_minutes), expected)
        self.assertEqual(len(g_mo.buckets), 2)  # Jan 2026 & Feb 2026

    def test_contours_preserve_exact_total_minutes(self) -> None:
        for contour in (
            ContourType.FLAT,
            ContourType.FRONT_LOADED,
            ContourType.BACK_LOADED,
            ContourType.BELL,
        ):
            p = self._make_project()
            r = Resource(id=1, name="Dev", resource_type=ResourceType.WORK, max_units=1.0)
            t = Task(id=1, name="Contour Task", duration_minutes=480 * 5)  # 5 working days
            p.resources = [r]
            p.tasks = [t]
            p.assignments = [
                Assignment(id=1, task_id=1, resource_id=1, units=1.0, work_minutes=1001, contour=contour)
            ]
            Scheduler(p).schedule()

            grid = build_timephased_grid(p, mode="resource", timescale=TimeScale.DAY)
            row = grid.rows[0]
            self.assertEqual(row.total_minutes, 1001)
            self.assertEqual(sum(row.bucket_minutes), 1001)
            if contour == ContourType.FRONT_LOADED:
                self.assertGreater(row.bucket_minutes[0], row.bucket_minutes[-1])
            elif contour == ContourType.BACK_LOADED:
                self.assertGreater(row.bucket_minutes[-1], row.bucket_minutes[0])
            elif contour == ContourType.BELL:
                self.assertGreater(row.bucket_minutes[2], row.bucket_minutes[0])
                self.assertGreater(row.bucket_minutes[2], row.bucket_minutes[-1])

    def test_overallocation_detection_and_filter(self) -> None:
        p = self._make_project()
        r1 = Resource(id=1, name="Overloaded", resource_type=ResourceType.WORK, max_units=1.0)
        r2 = Resource(id=2, name="Fine", resource_type=ResourceType.WORK, max_units=2.0)
        t1 = Task(id=1, name="Task A", duration_minutes=960)  # Mon-Tue
        t2 = Task(id=2, name="Task B", duration_minutes=480)  # Mon
        p.resources = [r1, r2]
        p.tasks = [t1, t2]
        p.assignments = [
            Assignment(id=1, task_id=1, resource_id=1, units=1.0),
            Assignment(id=2, task_id=2, resource_id=1, units=0.5),  # Mon = 150% > 100%
            Assignment(id=3, task_id=1, resource_id=2, units=1.0),  # 100% <= 200%
            Assignment(id=4, task_id=2, resource_id=2, units=1.0),  # Mon = 200% <= 200%
        ]
        Scheduler(p).schedule()

        full = build_timephased_grid(p, mode="resource", timescale=TimeScale.DAY)
        self.assertEqual(full.overallocated_cell_count, 1)
        self.assertTrue(full.rows[0].has_overallocation)
        self.assertTrue(full.rows[0].overallocated_buckets[0])   # Mon
        self.assertFalse(full.rows[0].overallocated_buckets[1])  # Tue
        self.assertFalse(full.rows[1].has_overallocation)

        filtered = build_timephased_grid(
            p, mode="resource", timescale=TimeScale.DAY, overallocated_only=True
        )
        self.assertEqual([r.name for r in filtered.rows], ["Overloaded"])

        # Task Usage mode mirrors overallocation flags on both tasks active on Mon
        task_grid = build_timephased_grid(p, mode="task", timescale=TimeScale.DAY)
        self.assertEqual(task_grid.grand_total_minutes, full.grand_total_minutes)
        self.assertTrue(task_grid.rows[0].overallocated_buckets[0])
        self.assertTrue(task_grid.rows[1].overallocated_buckets[0])

    def test_hours_and_utilization_formatting_and_csv_export(self) -> None:
        self.assertEqual(format_hours(0), "")
        self.assertEqual(format_hours(0, blank_zero=False), "0h")
        self.assertEqual(format_hours(480), "8h")
        self.assertEqual(format_hours(270), "4.5h")
        self.assertEqual(format_hours(75), "1.25h")
        self.assertEqual(format_utilization_pct(0, 480), "")
        self.assertEqual(format_utilization_pct(720, 480), "150%")

        p = self._make_project()
        r = Resource(id=1, name="Sam", initials="SM", resource_type=ResourceType.WORK, max_units=1.0)
        t = Task(id=1, name="Design", duration_minutes=480)
        p.resources = [r]
        p.tasks = [t]
        p.assignments = [Assignment(id=1, task_id=1, resource_id=1, units=1.0)]
        Scheduler(p).schedule()

        grid = build_timephased_grid(p, mode="resource", timescale=TimeScale.DAY)
        csv_text = export_usage_csv(grid, detail_rows=["work"])
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertEqual(rows[0][:6], ["ID", "Row Type", "Name", "Metric", "Info", "Total (h)"])
        self.assertEqual(rows[1][0], "RES-001")
        self.assertEqual(rows[1][1], "Resource")
        self.assertEqual(rows[1][2], "Sam")
        self.assertEqual(rows[1][3], "Work")
        self.assertEqual(rows[1][5], "8.00")
        self.assertEqual(rows[2][0], "1")
        self.assertEqual(rows[2][1], "Assignment")
        self.assertEqual(rows[-1][1], "Total")
        self.assertEqual(rows[-1][5], "8.00")

    def test_generate_buckets_edge_cases(self) -> None:
        self.assertEqual(generate_buckets(date(2026, 1, 5), date(2026, 1, 4), TimeScale.DAY), [])
        wks = generate_buckets(date(2026, 1, 5), date(2026, 1, 18), TimeScale.WEEK)
        self.assertEqual(len(wks), 2)

    def test_date_format_options_and_header_formatting(self) -> None:
        from ganttcraft.core.timephased import (
            date_format_options,
            format_bucket_header,
            resolve_date_format,
            suggested_column_width,
        )

        # Every timescale has multiple standard format options
        day_b = generate_buckets(date(2026, 1, 5), date(2026, 1, 5), TimeScale.DAY)[0]
        wk_b = generate_buckets(date(2026, 1, 5), date(2026, 1, 11), TimeScale.WEEK)[0]
        mo_b = generate_buckets(date(2026, 1, 1), date(2026, 1, 31), TimeScale.MONTH)[0]

        for ts, bucket in (
            (TimeScale.DAY, day_b),
            (TimeScale.WEEK, wk_b),
            (TimeScale.MONTH, mo_b),
        ):
            opts = date_format_options(ts)
            self.assertGreaterEqual(len(opts), 5)
            for key, _label in opts:
                hdr = format_bucket_header(bucket, ts, key)
                self.assertTrue(bool(hdr.strip()))
                self.assertGreaterEqual(suggested_column_width(ts, key), 44)

        self.assertEqual(format_bucket_header(day_b, TimeScale.DAY, "iso"), "2026-01-05")
        self.assertEqual(format_bucket_header(day_b, TimeScale.DAY, "mm_dd"), "01/05")
        self.assertEqual(format_bucket_header(wk_b, TimeScale.WEEK, "range_short"), "Jan 5–11")
        self.assertEqual(format_bucket_header(mo_b, TimeScale.MONTH, "month_full"), "January 2026")
        self.assertEqual(format_bucket_header(mo_b, TimeScale.MONTH, "yyyy_mm"), "2026-01")
        # Invalid key gracefully falls back to timescale default
        self.assertEqual(resolve_date_format(TimeScale.WEEK, "bogus"), "week_iso")

        # CSV export uses the chosen date format
        p = self._make_project()
        r = Resource(id=1, name="Lee", resource_type=ResourceType.WORK, max_units=1.0)
        t = Task(id=1, name="Spec", duration_minutes=480)
        p.resources = [r]
        p.tasks = [t]
        p.assignments = [Assignment(id=1, task_id=1, resource_id=1, units=1.0)]
        Scheduler(p).schedule()
        grid = build_timephased_grid(p, mode="resource", timescale=TimeScale.DAY)
        rows = list(csv.reader(io.StringIO(export_usage_csv(grid, date_format="iso"))))
        self.assertEqual(rows[0][6], "2026-01-05")

    def test_usage_config_persistence_and_interactive_left_columns(self) -> None:
        import tempfile
        from pathlib import Path
        from ganttcraft.io.config_store import AppConfig, load_config, save_config

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(
                usage_timescale="week",
                usage_date_formats={"day": "iso", "week": "week_of", "month": "month_full"},
                usage_left_col_widths=[260, 84, 150],
            )
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded.usage_timescale, "week")
            self.assertEqual(loaded.usage_date_formats["day"], "iso")
            self.assertEqual(loaded.usage_date_formats["week"], "week_of")
            self.assertEqual(loaded.usage_date_formats["month"], "month_full")
            self.assertEqual(loaded.usage_left_col_widths, [260, 84, 150])

        root = Path(__file__).resolve().parent.parent
        widget_src = (root / "ganttcraft" / "ui" / "usage_grid_widget.py").read_text(encoding="utf-8")
        self.assertIn("setStretchLastSection(False)", widget_src)
        self.assertIn("for c in range(5):", widget_src)
        self.assertIn("hdr.setSectionResizeMode(c, QHeaderView.ResizeMode.Interactive)", widget_src)
        self.assertIn("sectionResized.connect", widget_src)

        ribbon_src = (root / "ganttcraft" / "ui" / "ribbon.py").read_text(encoding="utf-8")
        self.assertIn('group.group_id == "view_zoom" and self._usage_zoom_active', ribbon_src)
        self.assertIn("View by:", ribbon_src)
        self.assertIn("Date format:", ribbon_src)
        self.assertIn("QTimer.singleShot(0,", ribbon_src)

    def test_table_columns_ribbon_migration_and_persistence(self) -> None:
        import json
        import tempfile
        from pathlib import Path
        from ganttcraft.io.config_store import AppConfig, default_ribbon_config, load_config, save_config

        # Default ribbon includes table_columns inside View -> Data
        rib = default_ribbon_config()
        view_tab = next(t for t in rib.tabs if t.tab_id == "view")
        data_grp = next(g for g in view_tab.groups if g.group_id == "view_data")
        self.assertTrue(any(it.command_id == "table_columns" for it in data_grp.items))

        # Older configs without table_columns migrate automatically, and hidden columns persist
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(
                table_hidden_columns={
                    "resources": ["group"],
                    "wbs": ["work", "critical"],
                    "resource_usage": ["id", "name", "info"],
                    "task_usage": ["id", "work"],
                }
            )
            save_config(cfg, cfg_path)
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            for t in raw["ribbon"]["tabs"]:
                if t["tab_id"] == "view":
                    for g in t["groups"]:
                        if g["group_id"] == "view_data":
                            g["items"] = [it for it in g["items"] if it["command_id"] != "table_columns"]
            cfg_path.write_text(json.dumps(raw), encoding="utf-8")

            loaded = load_config(cfg_path)
            lv_tab = next(t for t in loaded.ribbon.tabs if t.tab_id == "view")
            ld_grp = next(g for g in lv_tab.groups if g.group_id == "view_data")
            self.assertTrue(any(it.command_id == "table_columns" for it in ld_grp.items))
            self.assertEqual(loaded.table_hidden_columns["resources"], ["group"])
            self.assertEqual(loaded.table_hidden_columns["wbs"], ["work", "critical"])
            self.assertEqual(loaded.table_hidden_columns["resource_usage"], ["info"])
            self.assertEqual(loaded.table_hidden_columns["task_usage"], ["work"])

        root = Path(__file__).resolve().parent.parent
        ribbon_src = (root / "ganttcraft" / "ui" / "ribbon.py").read_text(encoding="utf-8")
        self.assertIn('"table_columns": "Table Columns"', ribbon_src)
        self.assertIn("def set_table_columns_enabled", ribbon_src)
        main_src = (root / "ganttcraft" / "ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertIn("self.ribbon.set_table_columns_enabled(idx in (0, 2, 3, 5, 6))", main_src)
        self.assertIn("def open_table_columns", main_src)
        self.assertEqual(main_src.count('("id", "ID", True)'), 2)
        usage_src = (root / "ganttcraft" / "ui" / "usage_grid_widget.py").read_text(encoding="utf-8")
        self.assertIn("hdr.setSectionsMovable(True)", usage_src)
        self.assertIn("for pinned in (0, 1):", usage_src)
        self.assertIn("self.tree.setColumnHidden(0, False)", usage_src)
        self.assertIn("self.tree.setColumnHidden(1, False)", usage_src)
        self.assertIn("def _on_left_col_moved(", usage_src)
        web_root = root.parent.parent / "src"
        if web_root.is_dir():
            app_src = (web_root / "App.tsx").read_text(encoding="utf-8")
            self.assertEqual(app_src.count("{ id: 'id', label: 'ID', locked: true }"), 2)
            self.assertIn("onResetDefaults=", app_src)
            usage_web_src = (web_root / "components" / "ganttcraft" / "UsageGridView.tsx").read_text(encoding="utf-8")
            self.assertNotIn("showIdCol", usage_web_src)
            self.assertIn("dropOptionalCol", usage_web_src)

    def test_ids_actual_remaining_editing_effort_driven_and_task_dialog(self) -> None:
        import tempfile
        from pathlib import Path
        from ganttcraft.core.models import ScheduleMode
        from ganttcraft.core.timephased import (
            apply_assignment_bucket_work_edit,
            format_resource_id,
            format_task_id,
        )
        from ganttcraft.io.config_store import AppConfig, load_config, save_config

        # 1. ID formatting rules
        self.assertEqual(format_resource_id(1), "RES-001")
        self.assertEqual(format_resource_id(42), "RES-042")
        self.assertEqual(format_resource_id(123), "RES-123")
        self.assertEqual(format_task_id(1), "1")
        self.assertEqual(format_task_id(12), "12")

        # 2. Stacked Work / Actual Work / Remaining Work split chronologically from percent_complete
        p = self._make_project()
        r = Resource(id=7, name="Maya", resource_type=ResourceType.WORK, max_units=1.0)
        t = Task(id=3, name="Build API", duration_minutes=960, percent_complete=50)  # 2 days = 16h
        p.resources = [r]
        p.tasks = [t]
        p.assignments = [Assignment(id=1, task_id=3, resource_id=7, units=1.0)]
        Scheduler(p).schedule()

        grid = build_timephased_grid(p, mode="resource", timescale=TimeScale.DAY)
        parent = grid.rows[0]
        self.assertEqual(parent.display_id, "RES-007")
        self.assertEqual(parent.total_minutes, 960)
        self.assertEqual(parent.actual_total_minutes, 480)
        self.assertEqual(parent.remaining_total_minutes, 480)
        child = parent.children[0]
        self.assertEqual(child.display_id, "3")
        # Day 1 is strictly completed (8h actual, 0h rem) -> Work locked, Remaining still editable
        self.assertFalse(child.bucket_can_edit_work[0])
        self.assertTrue(child.bucket_can_edit_remaining[0])
        # Day 2 is future (0h actual, 8h rem) -> both editable
        self.assertTrue(child.bucket_can_edit_work[1])
        self.assertTrue(child.bucket_can_edit_remaining[1])

        # Attempting to edit Work on strictly completed day 1 returns None
        self.assertIsNone(
            apply_assignment_bucket_work_edit(p, 1, child.bucket_iso_dates[0], "work", 12.0)
        )

        # Editing Remaining Work on future day 2 from 8h -> 12h updates task % complete (8 / 20 = 40%)
        edited = apply_assignment_bucket_work_edit(p, 1, child.bucket_iso_dates[1], "remaining_work", 12.0)
        self.assertIsNotNone(edited)
        task_id, next_rem, new_pct = edited  # type: ignore[misc]
        self.assertEqual(task_id, 3)
        self.assertEqual(next_rem[child.bucket_iso_dates[1][0]], 720)
        self.assertEqual(new_pct, 40)

        # 3. Effort-driven vs schedule-driven resource scaling
        p2 = self._make_project()
        r1 = Resource(id=1, name="A", resource_type=ResourceType.WORK, max_units=1.0)
        r2 = Resource(id=2, name="B", resource_type=ResourceType.WORK, max_units=1.0)
        t_eff = Task(id=1, name="Effort", duration_minutes=960, work_minutes=960, effort_driven=True, schedule_mode=ScheduleMode.FIXED_WORK)
        t_sch = Task(id=2, name="Sched", duration_minutes=960, work_minutes=960, effort_driven=False, schedule_mode=ScheduleMode.FIXED_DURATION)
        p2.resources = [r1, r2]
        p2.tasks = [t_eff, t_sch]
        p2.assignments = [
            Assignment(id=1, task_id=1, resource_id=1, units=1.0),
            Assignment(id=2, task_id=1, resource_id=2, units=1.0),
            Assignment(id=3, task_id=2, resource_id=1, units=1.0),
            Assignment(id=4, task_id=2, resource_id=2, units=1.0),
        ]
        p2.recalculate_task_effort(t_eff)
        p2.recalculate_task_effort(t_sch)
        self.assertEqual(t_eff.duration_minutes, 480)  # 2 resources halve duration
        self.assertEqual(t_sch.duration_minutes, 960)  # fixed duration stays 2 days
        self.assertEqual(t_sch.work_minutes, 1920)

        # 4. Config persistence of usage_detail_rows and usage_left_col_widths_5
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(
                usage_left_col_widths_5=[80, 230, 90, 76, 140],
                usage_detail_rows=["work", "remaining_work"],
            )
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded.usage_left_col_widths_5, [80, 230, 90, 76, 140])
            self.assertEqual(loaded.usage_detail_rows, ["work", "remaining_work"])

        # 5. MainWindow opens floating, moveable, modeless TaskDetailsDialog on usage task click
        root = Path(__file__).resolve().parent.parent
        dlg_src = (root / "ganttcraft" / "ui" / "task_details_dialog.py").read_text(encoding="utf-8")
        self.assertIn("self.setModal(False)", dlg_src)
        self.assertIn("Qt.WindowType.Tool", dlg_src)
        self.assertIn("_HeaderDragFilter", dlg_src)
        main_src = (root / "ganttcraft" / "ui" / "main_window.py").read_text(encoding="utf-8")
        usage_handler = main_src.split("def _on_usage_task_selected", 1)[1].split("def _export_usage_csv", 1)[0]
        self.assertIn("dlg = TaskDetailsDialog(", usage_handler)
        self.assertIn("self._usage_task_dialog.show()", usage_handler)
        self.assertNotIn("dlg.exec()", usage_handler)
        self.assertIn("_on_usage_bucket_work_edited", main_src)

    def test_interactive_bar_resizing_and_handlers(self) -> None:
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent
        gw_src = (root / "ganttcraft" / "ui" / "gantt_widget.py").read_text(encoding="utf-8")
        for sig in (
            "duration_resized = pyqtSignal(int, int)",
            "bar_moved = pyqtSignal(int, str, object, int)",
            "progress_dragged = pyqtSignal(int, int)",
        ):
            self.assertIn(sig, gw_src)
        for token in (
            "def _hit_zone(",
            "def _link_dot_center(",
            "def _progress_tip_x(",
            "def _cancel_drag(",
            "def keyPressEvent(",
            "Qt.Key.Key_Escape",
            '"resize_end"',
            '"resize_start"',
            '"move"',
            '"progress"',
            '"link"',
            "ConstraintType.MSO",
            "ConstraintType.SNET",
        ):
            self.assertIn(token, gw_src)

        main_src = (root / "ganttcraft" / "ui" / "main_window.py").read_text(encoding="utf-8")
        for wire in (
            "self.gantt_chart.duration_resized.connect(self._on_bar_duration_resized)",
            "self.gantt_chart.bar_moved.connect(self._on_bar_moved)",
            "self.gantt_chart.progress_dragged.connect(self._on_bar_progress_dragged)",
            "def _on_bar_duration_resized(",
            "def _on_bar_moved(",
            "def _on_bar_progress_dragged(",
            "with self.commands.group(",
        ):
            self.assertIn(wire, main_src)

        # Verify edge-resize command group behaves as a single Ctrl+Z undo step & updates CPM
        from datetime import datetime
        from ganttcraft.core.commands import CommandStack, EditTaskFieldCommand
        from ganttcraft.core.models import ConstraintType, Dependency, LinkType, Project, Task
        from ganttcraft.core.scheduler import Scheduler

        proj = Project(title="Resize Test", start_date=datetime(2026, 1, 5, 9, 0))
        t1 = Task(id=1, name="Build", duration_minutes=480)
        t2 = Task(
            id=2,
            name="Verify",
            duration_minutes=480,
            dependencies=[Dependency(predecessor_id=1, link_type=LinkType.FS)],
        )
        proj.tasks = [t1, t2]
        Scheduler(proj).schedule()
        orig_t1_start = t1.early_start
        orig_t2_finish = t2.early_finish

        stack = CommandStack()
        new_start = datetime(2026, 1, 6, 9, 0)
        with stack.group("Resize Task Start", proj):
            stack.push(EditTaskFieldCommand(1, "constraint_type", ConstraintType.SNET), proj)
            stack.push(EditTaskFieldCommand(1, "constraint_date", new_start), proj)
            stack.push(EditTaskFieldCommand(1, "duration_minutes", 960), proj)
        Scheduler(proj).schedule()
        self.assertEqual(len(stack.undo_history), 1)
        self.assertEqual(t1.early_start, new_start)
        self.assertEqual(t1.duration_minutes, 960)
        self.assertGreater(t2.early_finish, orig_t2_finish)

        stack.undo(proj)
        Scheduler(proj).schedule()
        self.assertEqual(t1.early_start, orig_t1_start)
        self.assertEqual(t1.duration_minutes, 480)
        self.assertEqual(t1.constraint_type, ConstraintType.ASAP)
        self.assertEqual(t2.early_finish, orig_t2_finish)


if __name__ == "__main__":
    unittest.main()
