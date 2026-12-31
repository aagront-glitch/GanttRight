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
        csv_text = export_usage_csv(grid)
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertEqual(rows[0][:5], ["Row Type", "Code", "Name", "Detail", "Total (h)"])
        self.assertEqual(rows[1][0], "Resource")
        self.assertEqual(rows[1][2], "Sam")
        self.assertEqual(rows[1][4], "8.00")
        self.assertEqual(rows[2][0], "Assignment")
        self.assertEqual(rows[-1][0], "Total")
        self.assertEqual(rows[-1][4], "8.00")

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
        self.assertEqual(rows[0][5], "2026-01-05")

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
        self.assertIn("hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)", widget_src)
        self.assertIn("hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)", widget_src)
        self.assertIn("hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)", widget_src)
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
                    "resource_usage": ["info"],
                    "task_usage": ["work"],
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


if __name__ == "__main__":
    unittest.main()
