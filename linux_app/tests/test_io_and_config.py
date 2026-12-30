"""Regression tests for MS Project XML/MPX import/export, CSV output, and Ribbon config persistence."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ganttcraft.core.models import LinkType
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
        reimported = import_msp_xml(exported)
        self.assertEqual(reimported.title, project.title)
        self.assertEqual(len(reimported.tasks), len(project.tasks))
        self.assertEqual(reimported.get_task(3).dependencies[0].lag_minutes, 480)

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
        tasks_csv = export_tasks_csv(project)
        res_csv = export_resources_csv(project)
        self.assertIn("Design API", tasks_csv)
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


if __name__ == "__main__":
    unittest.main()
