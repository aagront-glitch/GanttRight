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
    format_duration_minutes,
    load_config,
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
            self.assertEqual(fs.visible_columns, ["wbs", "name", "duration", "start", "finish"])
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


if __name__ == "__main__":
    unittest.main()
