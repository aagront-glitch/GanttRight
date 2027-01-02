"""Regression tests for MS Project XML/MPX import/export, CSV output, and Ribbon config persistence."""

from __future__ import annotations

import csv
import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from ganttcraft.core.models import ConstraintType, LinkType, ResourceType, ScheduleMode
from ganttcraft.io.config_store import (
    AppConfig,
    FileSettingsConfig,
    RibbonGroupConfig,
    RibbonItemConfig,
    RibbonTabConfig,
    default_ribbon_config,
    default_visible_columns,
    format_duration_minutes,
    load_config,
    normalize_resource_col_order,
    normalize_usage_left_col_order,
    normalize_visible_columns,
    save_config,
    unit_to_minutes,
)
from ganttcraft.io.csv_export import export_resources_csv, export_tasks_csv
from ganttcraft.io.mpx import import_mpx_text
from ganttcraft.io.xml_msp import export_msp_xml, import_msp_xml

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class TestIoAndConfig(unittest.TestCase):
    def test_msp_xml_fixture_round_trip(self) -> None:
        raw_xml = (FIXTURES / "sample_msp.xml").read_text(encoding="utf-8")
        project = import_msp_xml(raw_xml)
        self.assertEqual(project.title, "Fixture Release Schedule")
        self.assertEqual(len(project.tasks), 4)
        self.assertEqual(len(project.resources), 1)
        self.assertEqual(len(project.assignments), 2)

        t3 = project.get_task(3)
        assert t3 is not None
        self.assertEqual(t3.dependencies[0].predecessor_id, 2)
        self.assertEqual(t3.dependencies[0].link_type, LinkType.FS)
        self.assertEqual(t3.dependencies[0].lag_minutes, 480)  # 4800 tenths -> 480 min

        exported = export_msp_xml(project)
        self.assertIn('http://schemas.microsoft.com/project/2007/mspdi_pj12.xsd', exported)
        self.assertIn('<SaveVersion>12</SaveVersion>', exported)
        reimported = import_msp_xml(exported)
        self.assertEqual(reimported.title, project.title)
        self.assertEqual(len(reimported.tasks), len(project.tasks))
        self.assertEqual(reimported.get_task(3).dependencies[0].lag_minutes, 480)

    def test_mspdi_2007_element_order_and_enum_translations(self) -> None:
        raw_xml = (FIXTURES / "sample_msp.xml").read_text(encoding="utf-8")
        project = import_msp_xml(raw_xml)
        t2 = project.get_task(2)
        assert t2 is not None
        t2.constraint_type = ConstraintType.SNET
        t2.schedule_mode = ScheduleMode.FIXED_WORK
        t2.notes = "Check <xml> & escaping"
        project.resources[0].resource_type = ResourceType.MATERIAL

        exported = export_msp_xml(project, duration_unit="hours")
        root = ET.fromstring(exported)
        local = lambda tag: tag.split("}", 1)[1] if "}" in tag else tag  # noqa: E731

        # Verify strict top-level ordering in mspdi_pj12.xsd
        top_tags = [local(el.tag) for el in root]
        self.assertLess(top_tags.index("Company" if "Company" in top_tags else "SaveVersion"), top_tags.index("Author"))
        self.assertLess(top_tags.index("StartDate"), top_tags.index("FinishDate"))
        self.assertLess(top_tags.index("Calendars"), top_tags.index("Tasks"))
        self.assertLess(top_tags.index("Tasks"), top_tags.index("Resources"))
        self.assertLess(top_tags.index("Resources"), top_tags.index("Assignments"))
        self.assertNotIn("Notes", top_tags)  # Project Notes must live on UID 0 task in MSPDI 2007

        # Verify synthetic UID 0 summary task exists first
        tasks_el = next(el for el in root if local(el.tag) == "Tasks")
        first_uid = next(c.text for c in tasks_el[0] if local(c.tag) == "UID")
        self.assertEqual(first_uid, "0")

        # Verify translated enums round-trip accurately
        t2_el = tasks_el[2]
        t2_tags = [local(el.tag) for el in t2_el]
        self.assertLess(t2_tags.index("Duration"), t2_tags.index("DurationFormat"))
        self.assertLess(t2_tags.index("TotalSlack"), t2_tags.index("PercentComplete"))
        self.assertLess(t2_tags.index("PercentComplete"), t2_tags.index("ConstraintType"))
        self.assertLess(t2_tags.index("ConstraintType"), t2_tags.index("Notes"))

        reimported = import_msp_xml(exported)
        rt2 = reimported.get_task(2)
        assert rt2 is not None
        self.assertEqual(rt2.constraint_type, ConstraintType.SNET)
        self.assertEqual(rt2.schedule_mode, ScheduleMode.FIXED_WORK)
        self.assertEqual(rt2.notes, "Check <xml> & escaping")
        self.assertEqual(reimported.resources[0].resource_type, ResourceType.MATERIAL)

    def test_strict_mspdi_microsoft_project_compatibility(self) -> None:
        from datetime import date, datetime
        from ganttcraft.core.custom_fields import CustomFieldDef, CustomFieldType, SummaryRowAction
        from ganttcraft.core.models import Assignment, Dependency, Task

        raw_xml = (FIXTURES / "sample_msp.xml").read_text(encoding="utf-8")
        project = import_msp_xml(raw_xml)
        project.custom_holidays.append(date(2026, 1, 19))
        project.custom_fields = [
            CustomFieldDef("cf1", "Risk Level", CustomFieldType.TEXT, '"High"', SummaryRowAction.NONE),
            CustomFieldDef("cf2", "Score", CustomFieldType.NUMBER, "=[Priority] / 100", SummaryRowAction.SUM),
            CustomFieldDef("cf3", "Flagged", CustomFieldType.FLAG, "[Priority] > 600", SummaryRowAction.ANY_YES),
        ]
        # Inject nasty edge cases MS Project rejects if unguarded:
        # 1. Control chars in name/notes
        t2 = project.get_task(2)
        assert t2 is not None
        t2.name = "Design\x00 API\x07"
        t2.notes = "Line1\x0bLine2"
        # 2. Constrained task missing ConstraintDate + ASAP task with stale ConstraintDate
        t3 = project.get_task(3)
        assert t3 is not None
        t3.constraint_type = ConstraintType.SNET
        t3.constraint_date = None
        t2.constraint_type = ConstraintType.ASAP
        t2.constraint_date = datetime(2026, 1, 10, 9, 0)
        # 3. OutlineLevel jump (+2) + dangling predecessor + self-link
        t3.outline_level = 5
        t3.dependencies.append(Dependency(predecessor_id=999, link_type=LinkType.FS))
        t3.dependencies.append(Dependency(predecessor_id=3, link_type=LinkType.FS))
        # 4. Assignment with Cost + dangling assignment
        project.assignments[0].fixed_cost = 250.0
        project.assignments.append(Assignment(id=99, task_id=999, resource_id=1, units=1.0))

        exported = export_msp_xml(project)
        self.assertTrue(exported.startswith('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'))
        self.assertNotIn("<GanttPathCustomFields", exported)
        self.assertNotIn("\x00", exported)
        self.assertNotIn("\x07", exported)
        self.assertNotIn("\x0b", exported)

        root = ET.fromstring(exported)
        local = lambda tag: tag.split("}", 1)[1] if "}" in tag else tag  # noqa: E731
        top_tags = [local(el.tag) for el in root]
        self.assertEqual(top_tags[-1], "Assignments")
        self.assertLess(top_tags.index("ExtendedAttributes"), top_tags.index("Calendars"))
        self.assertLess(top_tags.index("Calendars"), top_tags.index("Tasks"))
        # Zero unknown top-level tags outside MSPDI 2007 schema
        allowed_top = {
            "SaveVersion", "Name", "Title", "Company", "Author", "CreationDate", "LastSaved",
            "ScheduleFromStart", "StartDate", "FinishDate", "FYStartDate", "CriticalSlackLimit",
            "CurrencyDigits", "CurrencySymbol", "CalendarUID", "DefaultStartTime", "DefaultFinishTime",
            "MinutesPerDay", "MinutesPerWeek", "DaysPerMonth", "DefaultTaskType", "DurationFormat",
            "WorkFormat", "EditableActualCosts", "HonorConstraints", "StatusDate",
            "ExtendedAttributes", "Calendars", "Tasks", "Resources", "Assignments",
        }
        self.assertTrue(set(top_tags).issubset(allowed_top), f"Unexpected top tags: {set(top_tags) - allowed_top}")

        # Holidays exported in MSPDI 2007 <Exceptions><Exception> block (not DayType=0)
        cal_el = next(el for el in root if local(el.tag) == "Calendars")[0]
        cal_tags = [local(el.tag) for el in cal_el]
        self.assertIn("Exceptions", cal_tags)
        self.assertLess(cal_tags.index("WeekDays"), cal_tags.index("Exceptions"))
        wdays_el = next(el for el in cal_el if local(el.tag) == "WeekDays")
        day_types = [next(c.text for c in wd if local(c.tag) == "DayType") for wd in wdays_el]
        self.assertNotIn("0", day_types)

        # Assignment <Cost> must precede <Units> and <WorkContour>; dangling assignment omitted
        asns_el = next(el for el in root if local(el.tag) == "Assignments")
        self.assertEqual(len(list(asns_el)), 2)
        a0_tags = [local(el.tag) for el in asns_el[0]]
        self.assertLess(a0_tags.index("Cost"), a0_tags.index("Units"))
        self.assertLess(a0_tags.index("Units"), a0_tags.index("WorkContour"))

        # Check task guards: OutlineLevel jump clamped, ConstraintDate rules, no dangling/self links,
        # and ExtendedAttribute placed between PredecessorLink and Baseline
        tasks_el = next(el for el in root if local(el.tag) == "Tasks")
        prev_lvl = 0
        for t_el in list(tasks_el)[1:]:
            lvl = int(next(c.text for c in t_el if local(c.tag) == "OutlineLevel"))
            self.assertLessEqual(lvl, prev_lvl + 1)
            prev_lvl = lvl
            uid = next(c.text for c in t_el if local(c.tag) == "UID")
            child_tags = [local(c.tag) for c in t_el]
            if uid == "2":
                self.assertNotIn("ConstraintDate", child_tags)
            if uid == "3":
                self.assertIn("ConstraintDate", child_tags)
                preds = [
                    next(p.text for p in c if local(p.tag) == "PredecessorUID")
                    for c in t_el if local(c.tag) == "PredecessorLink"
                ]
                self.assertNotIn("999", preds)
                self.assertNotIn("3", preds)
                self.assertLess(child_tags.index("PredecessorLink"), child_tags.index("ExtendedAttribute"))

        # Full round-trip preserves holidays + all 3 custom fields losslessly
        reimported = import_msp_xml(exported)
        self.assertIn(date(2026, 1, 19), reimported.custom_holidays)
        self.assertEqual(len(reimported.custom_fields), 3)
        self.assertEqual([cf.name for cf in reimported.custom_fields], ["Risk Level", "Score", "Flagged"])

    def test_mpx_fixture_import(self) -> None:
        raw_mpx = (FIXTURES / "sample_legacy.mpx").read_text(encoding="utf-8")
        project = import_mpx_text(raw_mpx)
        self.assertEqual(project.title, "Legacy MPX Fixture")
        self.assertEqual(len(project.tasks), 4)
        self.assertEqual(len(project.resources), 1)
        qa_task = project.tasks[2]
        self.assertEqual(qa_task.dependencies[0].link_type, LinkType.SS)
        self.assertEqual(qa_task.dependencies[0].lag_minutes, 480)

    def test_csv_export(self) -> None:
        raw_xml = (FIXTURES / "sample_msp.xml").read_text(encoding="utf-8")
        project = import_msp_xml(raw_xml)
        project.get_task(2).notes = "Kickoff, API spec"
        tasks_csv = export_tasks_csv(project)
        res_csv = export_resources_csv(project)
        rows = list(csv.reader(io.StringIO(tasks_csv)))
        headers = rows[0]
        # Populated columns must be present
        for expected in ("ID", "WBS", "Task Name", "Duration", "% Complete", "Predecessors", "Resources", "Notes"):
            self.assertIn(expected, headers)
        # Empty exposable columns must be omitted automatically
        for empty_col in ("Deadline", "Fixed Cost", "Leveling Delay", "Baseline Start"):
            self.assertNotIn(empty_col, headers)
        self.assertIn("Design API", tasks_csv)
        self.assertIn("Alex Rivera", tasks_csv)
        self.assertIn("Kickoff, API spec", tasks_csv)
        self.assertIn("As Soon As Possible (ASAP)", tasks_csv)
        self.assertEqual(ConstraintType.SNET.label, "Start No Earlier Than (SNET)")
        self.assertFalse(ConstraintType.ASAP.requires_date)
        self.assertFalse(ConstraintType.ALAP.requires_date)
        for ct in (
            ConstraintType.MSO,
            ConstraintType.MFO,
            ConstraintType.SNET,
            ConstraintType.SNLT,
            ConstraintType.FNET,
            ConstraintType.FNLT,
        ):
            self.assertTrue(ct.requires_date)
        self.assertIn("Alex Rivera", res_csv)

    def test_ribbon_customization_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(theme="colorful", accent_color="#1D6F42", recent_files=["/tmp/demo.xml"])
            cfg.ribbon = default_ribbon_config()
            cfg.ribbon.tabs[0].visible = False
            cfg.ribbon.tabs.append(
                RibbonTabConfig(
                    tab_id="custom_ops",
                    label="Operations",
                    keytip="O",
                    custom=True,
                    groups=[
                        RibbonGroupConfig(
                            group_id="ops_grp",
                            label="Checks",
                            items=[RibbonItemConfig("recalculate", "small")],
                        )
                    ],
                )
            )
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded.theme, "colorful")
            self.assertFalse(loaded.ribbon.tabs[0].visible)
            custom = loaded.ribbon.tabs[-1]
            self.assertEqual(custom.label, "Operations")
            self.assertTrue(custom.custom)
            self.assertEqual(custom.groups[0].items[0].size, "small")

    def test_file_settings_persistence_and_units(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig()
            cfg.file_settings = FileSettingsConfig(
                duration_unit="hours",
                visible_columns=["wbs", "name", "duration", "start", "finish"],
                bar_colors={"task_bar": "#118844", "critical_bar": "#CC2233"},
                bar_radius=9,
                bar_height=22,
                bar_3d=False,
                bar_label_mode="duration",
                row_height=36,
                timescale_mode="month_week",
                show_arrows=False,
                hours_per_day=7.5,
                days_per_week=6,
                working_weekdays=[0, 1, 2, 3, 4, 5],
                table_font_family="Inter",
                table_font_size=13,
                table_row_bg="#FFFFFF",
                table_alternate_row_bg="#F1F5F9",
                table_summary_row_bg="#E2E8F0",
                show_project_summary_task=True,
            )
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            fs = loaded.file_settings
            self.assertEqual(fs.duration_unit, "hours")
            self.assertEqual(fs.visible_columns, ["id", "wbs", "name", "duration", "start", "finish"])
            self.assertEqual(fs.bar_colors["task_bar"], "#118844")
            self.assertEqual(fs.bar_radius, 9)
            self.assertFalse(fs.bar_3d)
            self.assertFalse(fs.show_arrows)
            self.assertEqual(fs.working_weekdays, [0, 1, 2, 3, 4, 5])
            self.assertEqual(fs.table_font_family, "Inter")
            self.assertEqual(fs.table_font_size, 13)
            self.assertEqual(fs.table_alternate_row_bg, "#F1F5F9")
            self.assertTrue(fs.show_project_summary_task)
            self.assertEqual(format_duration_minutes(480, "hours", 8.0, 5), "8h")
            self.assertEqual(unit_to_minutes(2.0, "weeks", 8.0, 5), 4800)

    def test_mpp_detection_and_conversion_handoff(self) -> None:
        from ganttcraft.io.mpp import (
            MppBackendStatus,
            MppImportError,
            OLE2_MAGIC,
            detect_mpp_format,
            import_mpp_file,
        )

        self.assertIsNone(detect_mpp_format(b"not an mpp file"))
        self.assertEqual(
            detect_mpp_format(OLE2_MAGIC + b"   114" + b"\x00" * 16),
            "MPP14 (Project 2010–365)",
        )
        self.assertEqual(
            detect_mpp_format(OLE2_MAGIC + "   112".encode("utf-16le") + b"\x00" * 16),
            "MPP12 (Project 2003–2007)",
        )

        sample_xml = Path(__file__).parent / "fixtures" / "sample_msp.xml"
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "bad.mpp"
            bad_path.write_bytes(b"plain text")
            with self.assertRaises(MppImportError):
                import_mpp_file(bad_path)

            mpp_path = Path(tmp) / "demo.mpp"
            mpp_path.write_bytes(OLE2_MAGIC + b"   114" + b"\x00" * 64)

            # Without MPXJ/olefile, raise clear actionable guidance
            with patch(
                "ganttcraft.io.mpp.get_mpp_backend_status",
                return_value=MppBackendStatus(False, False, False, False),
            ):
                with self.assertRaises(MppImportError) as ctx:
                    import_mpp_file(mpp_path)
                self.assertIn("MPXJ", str(ctx.exception))

            # With MPXJ mocked, handoff flows cleanly through import_msp_xml
            with (
                patch(
                    "ganttcraft.io.mpp.get_mpp_backend_status",
                    return_value=MppBackendStatus(True, True, True, False),
                ),
                patch(
                    "ganttcraft.io.mpp._convert_with_mpxj",
                    return_value=sample_xml.read_text(encoding="utf-8"),
                ),
            ):
                project = import_mpp_file(mpp_path)
                self.assertGreater(len(project.tasks), 0)

    def test_native_mpp14_binary_import_without_java(self) -> None:
        from ganttcraft.io.mpp import MppBackendStatus, MppImportError, import_mpp_file

        mpp_bytes = _build_sample_mpp14()
        with tempfile.TemporaryDirectory() as tmp:
            mpp_path = Path(tmp) / "native_release.mpp"
            mpp_path.write_bytes(mpp_bytes)

            with patch(
                "ganttcraft.io.mpp.get_mpp_backend_status",
                return_value=MppBackendStatus(False, False, False, False),
            ):
                project = import_mpp_file(mpp_path)

        self.assertEqual(project.title, "Native MPP14 Plan")
        self.assertEqual(project.author, "Ada Lovelace")
        self.assertEqual(project.company, "Analytical Engines")
        self.assertEqual(project.start_date.strftime("%Y-%m-%d"), "2026-03-02")
        self.assertEqual(project.minutes_per_day, 480)
        self.assertEqual(len(project.tasks), 4)

        summary = project.get_task(1)
        t2 = project.get_task(2)
        t3 = project.get_task(3)
        ms = project.get_task(4)
        assert summary and t2 and t3 and ms
        self.assertTrue(summary.summary)
        self.assertEqual(summary.name, "Release Phase")
        self.assertEqual(t2.name, "Build Core")
        self.assertEqual(t2.duration_minutes, 960)  # 2 days
        self.assertEqual(t2.percent_complete, 50)
        self.assertEqual(t2.priority, 600)
        self.assertEqual(t2.constraint_type, ConstraintType.SNET)
        self.assertIsNotNone(t2.constraint_date)
        self.assertEqual(t2.constraint_date.strftime("%Y-%m-%d"), "2026-03-02")
        self.assertEqual(t2.notes, "Ship native parser")
        self.assertEqual(t2.outline_level, 1)

        self.assertEqual(t3.name, "Verify Build")
        self.assertEqual(t3.duration_minutes, 480)  # 1 day
        self.assertEqual(len(t3.dependencies), 1)
        self.assertEqual(t3.dependencies[0].predecessor_id, 2)
        self.assertEqual(t3.dependencies[0].link_type, LinkType.FS)
        self.assertEqual(t3.dependencies[0].lag_minutes, 480)  # 1 day lag

        self.assertTrue(ms.milestone)
        self.assertEqual(ms.duration_minutes, 0)
        self.assertEqual(ms.dependencies[0].predecessor_id, 3)

        # Resources and assignments
        self.assertEqual(len(project.resources), 2)
        r1 = project.get_resource(1)
        r2 = project.get_resource(2)
        assert r1 and r2
        self.assertEqual(r1.name, "Grace Hopper")
        self.assertEqual(r1.resource_type, ResourceType.WORK)
        self.assertAlmostEqual(r1.max_units, 1.0)
        self.assertAlmostEqual(r1.standard_rate, 125.0)
        self.assertEqual(r1.email, "grace@example.org")
        self.assertEqual(r2.name, "Cloud Budget")
        self.assertEqual(r2.resource_type, ResourceType.COST)

        self.assertEqual(len(project.assignments), 1)
        self.assertEqual(project.assignments[0].task_id, 2)
        self.assertEqual(project.assignments[0].resource_id, 1)
        self.assertAlmostEqual(project.assignments[0].units, 0.5)

        # Scheduler ran cleanly and computed early/late dates
        self.assertIsNotNone(t2.early_start)
        self.assertIsNotNone(t3.early_finish)
        self.assertGreater(t3.early_start, t2.early_finish)

        # Password-protected MPP14 raises clear error
        pw_bytes = _build_sample_mpp14(password_protected=True)
        with tempfile.TemporaryDirectory() as tmp:
            pw_path = Path(tmp) / "locked.mpp"
            pw_path.write_bytes(pw_bytes)
            with self.assertRaises(MppImportError) as ctx:
                import_mpp_file(pw_path)
            self.assertIn("password", str(ctx.exception).lower())

        # Legacy MPP12 without MPXJ gives clear guidance mentioning MPP14+ and MPXJ
        old_bytes = _build_sample_mpp14(format_identity="MSProject.MPP12")
        with tempfile.TemporaryDirectory() as tmp:
            old_path = Path(tmp) / "legacy.mpp"
            old_path.write_bytes(old_bytes)
            with patch(
                "ganttcraft.io.mpp.get_mpp_backend_status",
                return_value=MppBackendStatus(False, False, False, False),
            ):
                with self.assertRaises(MppImportError) as ctx:
                    import_mpp_file(old_path)
                self.assertIn("MPXJ", str(ctx.exception))
                self.assertIn("MPP14", str(ctx.exception))

    def test_blank_project_and_sample_schedule_file(self) -> None:
        import re
        from ganttcraft.core.scheduler import Scheduler
        from ganttcraft.io.sample_project import create_blank_project

        blank = create_blank_project()
        self.assertEqual(blank.title, "Untitled Project")
        self.assertEqual(len(blank.tasks), 0)
        self.assertEqual(len(blank.resources), 0)
        self.assertEqual(len(blank.assignments), 0)
        result = Scheduler(blank).schedule()
        self.assertEqual(result.critical_task_ids, [])
        self.assertEqual(result.overallocations, [])

        root = Path(__file__).resolve().parent.parent
        sample_path = root / "samples" / "sample_schedule.xml"
        self.assertTrue(sample_path.is_file(), f"Missing {sample_path}")
        loaded = import_msp_xml(sample_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(loaded.tasks), 12)
        self.assertGreaterEqual(len(loaded.resources), 4)
        self.assertGreaterEqual(len(loaded.assignments), 8)

        # Verify splash screen matches SVG logo primary fill color and ~6s duration
        svg_text = (root / "assets" / "io.ganttcraft.Desktop.svg").read_text(encoding="utf-8")
        match = re.search(r'fill="(#[0-9A-Fa-f]{6})"', svg_text)
        self.assertIsNotNone(match)
        splash_src = (root / "ganttcraft" / "ui" / "splash.py").read_text(encoding="utf-8")
        self.assertIn(f'SPLASH_BG_COLOR = "{match.group(1)}"', splash_src)
        self.assertIn("SPLASH_DURATION_MS = 6000", splash_src)
        self.assertIn("WA_TranslucentBackground", splash_src)
        self.assertIn("SPLASH_CORNER_RADIUS", splash_src)
        self.assertIn("setItalic(True)", splash_src)
        self.assertIn('QLabel("™")', splash_src)

    def test_pyqt6_qstyle_enum_safety(self) -> None:
        root = Path(__file__).resolve().parent.parent
        for py_file in (root / "ganttcraft").rglob("*.py"):
            src = py_file.read_text(encoding="utf-8")
            self.assertNotIn("QStyle.Control.", src, f"Invalid PyQt6 enum QStyle.Control in {py_file}")
        inspector_src = (root / "ganttcraft" / "ui" / "task_inspector.py").read_text(encoding="utf-8")
        self.assertIn("QStyle.ControlElement.CE_ComboBoxLabel", inspector_src)
        self.assertIn("painter.end()", inspector_src)

    def test_normalize_visible_columns_and_pinned_headers(self) -> None:
        self.assertEqual(
            normalize_visible_columns(["duration", "name", "slack", "percent", "wbs", "slack", "unknown"]),
            ["id", "wbs", "name", "duration", "slack", "percent"],
        )
        self.assertEqual(
            normalize_visible_columns(["finish", "start"]),
            ["id", "name", "finish", "start"],
        )
        self.assertEqual(
            default_visible_columns()[:3],
            ["id", "wbs", "name"],
        )

        root = Path(__file__).resolve().parent.parent
        main_src = (root / "ganttcraft" / "ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertIn("_on_task_column_moved", main_src)
        self.assertIn("_enforce_pinned_header_prefix", main_src)
        self.assertIn("resource_table.horizontalHeader().setSectionsMovable(True)", main_src)

        fs_src = (root / "ganttcraft" / "ui" / "file_settings_dialog.py").read_text(encoding="utf-8")
        self.assertIn("Fixed · Always shown", fs_src)
        self.assertIn("Fixed position", fs_src)

        web_root = root.parent.parent / "src"
        if web_root.is_dir():
            gantt_src = (web_root / "components" / "ganttcraft" / "GanttSplitView.tsx").read_text(encoding="utf-8")
            self.assertIn("PINNED_COLUMN_IDS", gantt_src)
            other_src = (web_root / "components" / "ganttcraft" / "OtherViews.tsx").read_text(encoding="utf-8")
            self.assertIn("Fixed column position", other_src)
            modal_src = (web_root / "components" / "ganttcraft" / "TableColumnsModal.tsx").read_text(encoding="utf-8")
            self.assertIn("Reset Columns to Default", modal_src)

        self.assertEqual(
            normalize_resource_col_order(["group", "type", "group", "bogus"]),
            ["group", "type", "maxUnits", "standardRate"],
        )
        self.assertEqual(
            normalize_usage_left_col_order(["info", "details", "bogus"]),
            ["info", "details", "work"],
        )
        dlg_src = (root / "ganttcraft" / "ui" / "table_columns_dialog.py").read_text(encoding="utf-8")
        self.assertIn("Reset Columns to Default", dlg_src)
        self.assertIn("self.reset_requested", dlg_src)
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(
                resource_col_order=["group", "standardRate", "maxUnits", "type"],
                usage_left_col_order=["work", "info", "details"],
                task_col_widths={"id": 52, "name": 260, "duration": 95},
                resource_col_widths={"name": 240, "type": 110, "group": 160},
                gantt_split_sizes=[510, 690],
                usage_split_sizes=[580, 680],
            )
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded.resource_col_order, ["group", "standardRate", "maxUnits", "type"])
            self.assertEqual(loaded.usage_left_col_order, ["work", "info", "details"])
            self.assertEqual(loaded.task_col_widths, {"id": 52, "name": 260, "duration": 95})
            self.assertEqual(loaded.resource_col_widths, {"name": 240, "type": 110, "group": 160})
            self.assertEqual(loaded.gantt_split_sizes, [510, 690])
            self.assertEqual(loaded.usage_split_sizes, [580, 680])

        themes_src = (root / "ganttcraft" / "ui" / "themes.py").read_text(encoding="utf-8")
        self.assertIn("font-size: 13px;", themes_src)
        self.assertIn("font-size: 12px;", themes_src.split("QLabel#groupCaption", 1)[1].split("}}", 1)[0])
        appimage_src = (root / "packaging" / "build_appimage.sh").read_text(encoding="utf-8")
        self.assertIn('VERSION="1.3.0"', appimage_src)
        self.assertIn("def _capture_layout_config(", main_src)
        ribbon_src = (root / "ganttcraft" / "ui" / "ribbon.py").read_text(encoding="utf-8")
        self.assertNotIn("QSizePolicy.Policy.MinimumExpanding", ribbon_src)
        self.assertIn("wrap.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Expanding)", ribbon_src)
        self.assertIn("self.body_layout.addStretch(1)", ribbon_src)
        self.assertIn("self.tab_layout.addStretch(1)", ribbon_src)


# ---------------------------------------------------------------------------
# Minimal CFBF (OLE2 v3) + MPP14 binary fixture builders for tests
# ---------------------------------------------------------------------------


def _pack_props(entries: list[tuple[int, bytes]]) -> bytes:
    buf = bytearray(16)
    for key, payload in entries:
        buf += __import__("struct").pack("<III", len(payload), key, 0)
        buf += payload
        if len(payload) & 1:
            buf += b"\x00"
    return bytes(buf)


def _pack_compobj(app: str, fmt: str, cls: str) -> bytes:
    import struct

    def s(val: str) -> bytes:
        raw = val.encode("utf-8") + b"\x00"
        return struct.pack("<I", len(raw)) + raw

    return b"\x00" * 28 + s(app) + s(fmt) + s(cls)


def _pack_compact_ts(year: int, month: int, day: int, hour: int = 9, minute: int = 0) -> bytes:
    import datetime as dt
    import struct

    days = (dt.date(year, month, day) - dt.date(1983, 12, 31)).days
    tenths = (hour * 60 + minute) * 10
    return struct.pack("<HH", tenths, days)


def _pack_fixed_meta(rows: list[tuple[int, bytes]]) -> bytes:
    import struct

    buf = bytearray(struct.pack("<IIII", 0xFADFADBA, 0, len(rows), 0))
    for offset, row in rows:
        r = bytearray(row)
        struct.pack_into("<I", r, 4, offset)
        buf += r
    return bytes(buf)


def _pack_var_meta_and_data(items: list[tuple[int, int, bytes]]) -> tuple[bytes, bytes]:
    import struct

    meta = bytearray(struct.pack("<IIIIII", 0xFADFADBA, 0, len(items), 0, 0, 0))
    data = bytearray()
    for owner, key, payload in items:
        off = len(data)
        data += struct.pack("<I", len(payload)) + payload
        meta += struct.pack("<IIHH", owner, off, key, 0)
    struct.pack_into("<I", meta, 20, len(data))
    return bytes(meta), bytes(data)


def _build_sample_mpp14(
    *,
    password_protected: bool = False,
    format_identity: str = "MSProject.MPP14",
) -> bytes:
    import struct

    def utf16z(text: str) -> bytes:
        return text.encode("utf-16le") + b"\x00\x00"

    compobj = _pack_compobj("Microsoft.Project 14.0", format_identity, "MSProject.Project.9")

    root_entries = [(893_386_752, struct.pack("<h", 1 if password_protected else 0))]
    if password_protected:
        root_entries.append((893_386_756, b"\x01\x02\x03\x04"))
    props14 = _pack_props(root_entries)

    proj_props = _pack_props(
        [
            (37_748_744, utf16z("Native MPP14 Plan")),
            (37_748_748, utf16z("Ada Lovelace")),
            (37_748_736, utf16z("Analytical Engines")),
            (37_748_738, _pack_compact_ts(2026, 3, 2, 9, 0)),
            (37_748_765, struct.pack("<i", 480)),
        ]
    )

    # Tasks: 3 admin rows + 4 real tasks (fallback field map offsets)
    task_fixed = bytearray()
    task_meta_rows: list[tuple[int, bytes]] = []
    task_sec = bytearray()
    task_sec_rows: list[tuple[int, bytes]] = []
    task_var_items: list[tuple[int, int, bytes]] = []

    def add_null_admin() -> None:
        off = len(task_fixed)
        task_fixed.extend(b"\x00" * 16)
        task_meta_rows.append((off, bytes(47)))
        soff = len(task_sec)
        task_sec.extend(b"\x00" * 24)
        task_sec_rows.append((soff, bytes(92)))

    for _ in range(3):
        add_null_admin()

    def add_task(
        uid: int,
        display_id: int,
        parent: int,
        outline: int,
        name: str,
        wbs: str,
        dur_tenths: int,
        *,
        pct: int = 0,
        prio: int = 500,
        ctype: int = 0,
        cdate: bytes | None = None,
        milestone: bool = False,
        notes: str = "",
    ) -> None:
        rec = bytearray(160)
        struct.pack_into("<i", rec, 0, uid)
        struct.pack_into("<i", rec, 4, display_id)
        struct.pack_into("<i", rec, 36, parent)
        struct.pack_into("<h", rec, 40, outline)
        struct.pack_into("<i", rec, 42, dur_tenths)
        struct.pack_into("<h", rec, 46, 7)  # days
        struct.pack_into("<h", rec, 56, ctype)
        if cdate:
            rec[80:84] = cdate
        struct.pack_into("<h", rec, 88, prio)
        struct.pack_into("<h", rec, 90, pct)
        struct.pack_into("<h", rec, 94, 1)  # fixed_duration
        off = len(task_fixed)
        task_fixed.extend(rec)

        mrow = bytearray(47)
        if milestone:
            mrow[8] = 0x20
        task_meta_rows.append((off, bytes(mrow)))

        srec = bytearray(64)
        struct.pack_into("<II", srec, 16, display_id, 0)
        soff = len(task_sec)
        task_sec.extend(srec)
        task_sec_rows.append((soff, bytes(92)))

        task_var_items.append((uid, 14, utf16z(name)))
        task_var_items.append((uid, 16, utf16z(wbs)))
        if notes:
            task_var_items.append((uid, 15, notes.encode("cp1252")))

    add_task(1, 1, 0, 1, "Release Phase", "1", 14400)
    add_task(
        2,
        2,
        1,
        2,
        "Build Core",
        "1.1",
        9600,
        pct=50,
        prio=600,
        ctype=4,  # SNET
        cdate=_pack_compact_ts(2026, 3, 2, 9, 0),
        notes=r"{\rtf1\ansi{\fonttbl{\f0 Arial;}}Ship native parser\par}",
    )
    add_task(3, 3, 1, 2, "Verify Build", "1.2", 4800)
    add_task(4, 4, 1, 2, "Ship Gate", "1.3", 0, milestone=True)
    t_var_meta, t_var_data = _pack_var_meta_and_data(task_var_items)

    # Relations (v14 layout: lag at +16, unit at +14)
    rel_data = bytearray()
    rel_meta_rows: list[tuple[int, bytes]] = []
    for rid, pred, succ, kind, lag_tenths in [
        (1, 2, 3, 1, 4800),  # FS + 1 day
        (2, 3, 4, 1, 0),     # FS + 0
    ]:
        off = len(rel_data)
        rel_data.extend(struct.pack("<iiiHhi", rid, pred, succ, kind, 7, lag_tenths))
        rel_meta_rows.append((off, bytes(10)))

    # Resources (v14: work bit primary_meta[9] & 0x02; cost bit secondary_meta[8] & 0x10)
    rsc_fixed = bytearray()
    rsc_meta_rows: list[tuple[int, bytes]] = []
    rsc_sec = bytearray()
    rsc_sec_rows: list[tuple[int, bytes]] = []
    rsc_var_items: list[tuple[int, int, bytes]] = []

    def add_rsc(uid: int, name: str, is_work: bool, is_cost: bool, max_units: float, rate: float, email: str = "") -> None:
        rec = bytearray(96)
        struct.pack_into("<ii", rec, 0, uid, uid)
        struct.pack_into("<hh", rec, 8, 2, 2)  # hours
        struct.pack_into("<d", rec, 28, rate)
        struct.pack_into("<d", rec, 44, max_units * 10_000.0)
        off = len(rsc_fixed)
        rsc_fixed.extend(rec)
        mrow = bytearray(37)
        if is_work:
            mrow[9] = 0x02
        rsc_meta_rows.append((off, bytes(mrow)))

        soff = len(rsc_sec)
        rsc_sec.extend(bytes(24))
        smrow = bytearray(50)
        if is_cost:
            smrow[8] = 0x10
        rsc_sec_rows.append((soff, bytes(smrow)))

        rsc_var_items.append((uid, 1, utf16z(name)))
        if email:
            rsc_var_items.append((uid, 35, utf16z(email)))

    add_rsc(1, "Grace Hopper", True, False, 1.0, 125.0, "grace@example.org")
    add_rsc(2, "Cloud Budget", False, True, 1.0, 0.0)
    r_var_meta, r_var_data = _pack_var_meta_and_data(rsc_var_items)

    # Assignment: task 2 -> resource 1 at 50%
    assn_rec = bytearray(110)
    struct.pack_into("<iii", assn_rec, 0, 1, 2, 1)
    struct.pack_into("<d", assn_rec, 46, 5000.0)  # 50%
    struct.pack_into("<d", assn_rec, 54, 480_000.0)  # 8h
    a_meta = _pack_fixed_meta([(0, bytes(34))])
    a_var_meta, a_var_data = _pack_var_meta_and_data([(1, 1, b"\x00")])

    tree = {
        "\x01CompObj": compobj,
        "Props14": props14,
        "   114": {
            "Props": proj_props,
            "TBkndTask": {
                "FixedMeta": _pack_fixed_meta(task_meta_rows),
                "FixedData": bytes(task_fixed),
                "Fixed2Meta": _pack_fixed_meta(task_sec_rows),
                "Fixed2Data": bytes(task_sec),
                "VarMeta": t_var_meta,
                "Var2Data": t_var_data,
            },
            "TBkndCons": {
                "FixedMeta": _pack_fixed_meta(rel_meta_rows),
                "FixedData": bytes(rel_data),
            },
            "TBkndRsc": {
                "FixedMeta": _pack_fixed_meta(rsc_meta_rows),
                "FixedData": bytes(rsc_fixed),
                "Fixed2Meta": _pack_fixed_meta(rsc_sec_rows),
                "Fixed2Data": bytes(rsc_sec),
                "VarMeta": r_var_meta,
                "Var2Data": r_var_data,
            },
            "TBkndAssn": {
                "FixedMeta": a_meta,
                "FixedData": bytes(assn_rec),
                "VarMeta": a_var_meta,
                "Var2Data": a_var_data,
            },
        },
    }
    return _build_cfb_v3(tree)


def _build_cfb_v3(tree: dict) -> bytes:
    """Minimal CFBF/OLE2 v3 writer producing valid BST directory trees & mini-streams."""
    import struct

    SEC = 512
    MINI = 64
    CUTOFF = 4096
    END = 0xFFFFFFFE
    FREE = 0xFFFFFFFF
    FAT_MARK = 0xFFFFFFFD

    def cmp_key(name: str) -> tuple[int, str]:
        return (len(name), name.upper())

    entries: list[dict] = [
        {"name": "Root Entry", "type": 5, "left": FREE, "right": FREE, "child": FREE, "start": 0, "size": 0, "data": b""}
    ]

    def build_bst(ids: list[int]) -> int:
        if not ids:
            return FREE
        ids = sorted(ids, key=lambda i: cmp_key(entries[i]["name"]))
        mid = len(ids) // 2
        nid = ids[mid]
        entries[nid]["left"] = build_bst(ids[:mid])
        entries[nid]["right"] = build_bst(ids[mid + 1 :])
        return nid

    def add_node(node: dict) -> int:
        child_ids: list[int] = []
        for name, val in node.items():
            if isinstance(val, dict):
                idx = len(entries)
                entries.append(
                    {"name": name, "type": 1, "left": FREE, "right": FREE, "child": FREE, "start": 0, "size": 0, "data": b""}
                )
                entries[idx]["child"] = add_node(val)
            else:
                idx = len(entries)
                entries.append(
                    {"name": name, "type": 2, "left": FREE, "right": FREE, "child": FREE, "start": 0, "size": len(val), "data": val}
                )
            child_ids.append(idx)
        return build_bst(child_ids)

    entries[0]["child"] = add_node(tree)

    sectors: list[bytes] = []
    fat: list[int] = []

    def alloc_stream(raw: bytes) -> tuple[int, int]:
        if not raw:
            return END, 0
        start = len(sectors)
        chunks = [raw[i : i + SEC] for i in range(0, len(raw), SEC)]
        for i, ch in enumerate(chunks):
            sectors.append(ch.ljust(SEC, b"\x00"))
            fat.append(start + i + 1 if i + 1 < len(chunks) else END)
        return start, len(raw)

    mini_stream = bytearray()
    mini_fat: list[int] = []
    for e in entries[1:]:
        if e["type"] != 2 or e["size"] == 0:
            e["start"] = END if e["type"] == 2 else 0
            continue
        if e["size"] < CUTOFF:
            mstart = len(mini_fat)
            mchunks = [e["data"][i : i + MINI] for i in range(0, e["size"], MINI)]
            for i, ch in enumerate(mchunks):
                mini_stream.extend(ch.ljust(MINI, b"\x00"))
                mini_fat.append(mstart + i + 1 if i + 1 < len(mchunks) else END)
            e["start"] = mstart
        else:
            start, _ = alloc_stream(e["data"])
            e["start"] = start

    if mini_stream:
        ms_start, ms_size = alloc_stream(bytes(mini_stream))
        entries[0]["start"] = ms_start
        entries[0]["size"] = ms_size
    else:
        entries[0]["start"] = END
        entries[0]["size"] = 0

    mf_start = END
    mf_count = 0
    if mini_fat:
        mf_raw = struct.pack(f"<{len(mini_fat)}I", *mini_fat)
        mf_start, _ = alloc_stream(mf_raw)
        mf_count = (len(mf_raw) + SEC - 1) // SEC

    # Pack directory
    while len(entries) % 4 != 0:
        entries.append({"name": "", "type": 0, "left": FREE, "right": FREE, "child": FREE, "start": 0, "size": 0})
    dir_raw = bytearray()
    for e in entries:
        item = bytearray(128)
        if e["type"] != 0:
            nb = e["name"].encode("utf-16le") + b"\x00\x00"
            item[: len(nb)] = nb
            struct.pack_into("<H", item, 64, len(nb))
        item[66] = e["type"]
        item[67] = 1  # black
        struct.pack_into("<III", item, 68, e["left"], e["right"], e["child"])
        struct.pack_into("<II", item, 116, e["start"], e["size"])
        dir_raw.extend(item)
    dir_start, _ = alloc_stream(bytes(dir_raw))

    # Allocate FAT sectors (supports up to 109 FAT sectors easily)
    fat_sectors: list[int] = []
    while True:
        needed = (len(fat) + len(fat_sectors) + 127) // 128
        if needed == len(fat_sectors):
            break
        while len(fat_sectors) < needed:
            idx = len(sectors)
            sectors.append(b"\x00" * SEC)
            fat.append(FAT_MARK)
            fat_sectors.append(idx)
    while len(fat) % 128 != 0:
        fat.append(FREE)
    for i, fsec in enumerate(fat_sectors):
        sectors[fsec] = struct.pack("<128I", *fat[i * 128 : (i + 1) * 128])

    header = bytearray(SEC)
    header[:8] = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    struct.pack_into("<HHHHH", header, 24, 0x003E, 3, 0xFFFE, 9, 6)
    struct.pack_into("<I", header, 44, len(fat_sectors))
    struct.pack_into("<I", header, 48, dir_start)
    struct.pack_into("<I", header, 56, CUTOFF)
    struct.pack_into("<II", header, 60, mf_start, mf_count)
    struct.pack_into("<II", header, 68, END, 0)
    difat = fat_sectors + [FREE] * (109 - len(fat_sectors))
    struct.pack_into("<109I", header, 76, *difat)

    return bytes(header) + b"".join(sectors)


if __name__ == "__main__":
    unittest.main()
