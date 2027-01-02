"""Tests for Task Custom Fields (max 30), validation, MS Project functions, XML/CSV, and ribbon wiring."""

from __future__ import annotations

import unittest
from datetime import datetime

from ganttcraft.core import (
    Assignment,
    CustomFieldDef,
    CustomFieldType,
    MAX_CUSTOM_FIELDS,
    Project,
    Resource,
    ResourceType,
    Scheduler,
    SummaryRowAction,
    Task,
    evaluate_and_format_custom_field,
    evaluate_custom_field,
    next_custom_field_id,
    validate_custom_field_name,
    validate_formula_syntax,
)
from ganttcraft.io.config_store import (
    _ribbon_from_dict,
    default_ribbon_config,
    normalize_visible_columns,
)
from ganttcraft.io.csv_export import export_tasks_csv
from ganttcraft.io.xml_msp import export_msp_xml, import_msp_xml


def _sample_project() -> Project:
    p = Project(title="Custom Fields Test", start_date=datetime(2026, 1, 5, 9, 0))
    t1 = Task(id=1, name="Alpha Phase", duration_minutes=1440, percent_complete=50, priority=600, fixed_cost=250.0)
    t2 = Task(id=2, name="Beta Release", duration_minutes=960, percent_complete=100, priority=500, notes="Ready")
    r1 = Resource(id=1, name="Sam", initials="SM", resource_type=ResourceType.WORK, standard_rate=100.0)
    a1 = Assignment(id=1, task_id=1, resource_id=1, units=1.0)
    p.tasks = [t1, t2]
    p.resources = [r1]
    p.assignments = [a1]
    p.next_task_id = 3
    p.next_resource_id = 2
    p.next_assignment_id = 2
    Scheduler(p).schedule()
    return p


class CustomFieldsTests(unittest.TestCase):
    def test_name_validation_and_reserved_and_duplicates(self) -> None:
        existing = [CustomFieldDef(field_id="cf1", name="Risk Score", field_type=CustomFieldType.NUMBER)]
        self.assertIsNotNone(validate_custom_field_name("", existing))
        self.assertIsNotNone(validate_custom_field_name("123Bad", existing))
        self.assertIsNotNone(validate_custom_field_name("Bad[Name]", existing))
        self.assertIsNotNone(validate_custom_field_name("Bad  Space", existing))
        # Reserved names
        for reserved in ("Duration", "Start", "Task Name", "% Complete", "Cost", "Critical", "ID"):
            self.assertIsNotNone(validate_custom_field_name(reserved, existing), f"Should reject {reserved}")
        # Duplicate (case-insensitive)
        self.assertIsNotNone(validate_custom_field_name("risk score", existing))
        # Allowed when editing the same field
        self.assertIsNone(validate_custom_field_name("Risk Score", existing, editing_id="cf1"))
        # Valid fresh name
        self.assertIsNone(validate_custom_field_name("Health_Status 2", existing))

    def test_max_30_fields_constant_and_ids(self) -> None:
        self.assertEqual(MAX_CUSTOM_FIELDS, 30)
        cfs = [CustomFieldDef(field_id=f"cf{i}", name=f"Field {i}") for i in range(1, 30)]
        self.assertEqual(next_custom_field_id(cfs), "cf30")

    def test_optional_leading_equals_and_math_operators(self) -> None:
        p = _sample_project()
        t = p.tasks[0]
        cf_eq = CustomFieldDef("cf1", "Math Eq", CustomFieldType.NUMBER, "=(10 + 5) * 2 - 4 / 2 + 2 ^ 3")
        cf_no = CustomFieldDef("cf2", "Math No", CustomFieldType.NUMBER, "(10 + 5) * 2 - 4 / 2 + 2 ^ 3")
        self.assertEqual(evaluate_custom_field(cf_eq, t, p), 36.0)
        self.assertEqual(evaluate_custom_field(cf_no, t, p), 36.0)
        self.assertEqual(evaluate_custom_field(CustomFieldDef("cf3", "ModDiv", CustomFieldType.NUMBER, "17 Mod 5 + (17 \\ 5)"), t, p), 5)

    def test_conditional_and_short_circuit_functions(self) -> None:
        p = _sample_project()
        t1, t2 = p.tasks[0], p.tasks[1]
        cf_iif = CustomFieldDef("cf1", "Status Text", CustomFieldType.TEXT, '=IIf([% Complete] = 100, "Done", IIf([% Complete] > 0, "In Progress", "Not Started"))')
        self.assertEqual(evaluate_and_format_custom_field(cf_iif, t1, p), "In Progress")
        self.assertEqual(evaluate_and_format_custom_field(cf_iif, t2, p), "Done")
        # Short-circuit prevents division by zero
        cf_sc = CustomFieldDef("cf2", "SafeDiv", CustomFieldType.NUMBER, "IIf(0 = 1, 10 / 0, 42)")
        self.assertEqual(evaluate_custom_field(cf_sc, t1, p), 42)
        # Switch, Choose, Nz
        self.assertEqual(evaluate_custom_field(CustomFieldDef("cf3", "Sw", CustomFieldType.TEXT, 'Switch([Priority] > 550, "High", True, "Normal")'), t1, p), "High")
        self.assertEqual(evaluate_custom_field(CustomFieldDef("cf4", "Ch", CustomFieldType.TEXT, 'Choose(2, "One", "Two", "Three")'), t1, p), "Two")
        self.assertEqual(evaluate_custom_field(CustomFieldDef("cf5", "NzTest", CustomFieldType.TEXT, 'Nz([Deadline], "None")'), t1, p), "None")

    def test_conversion_math_and_text_functions(self) -> None:
        p = _sample_project()
        t = p.tasks[0]
        self.assertEqual(evaluate_custom_field(CustomFieldDef("c1", "A", CustomFieldType.NUMBER, "Abs(-7) + Round(3.14159, 2) + Int(2.9) + Fix(-2.9) + Sqr(16)"), t, p), 14.14)
        self.assertEqual(evaluate_custom_field(CustomFieldDef("c2", "B", CustomFieldType.NUMBER, "CInt(4.6) + Val('12.5px') + Asc('A')"), t, p), 82.5)
        self.assertEqual(evaluate_custom_field(CustomFieldDef("c3", "C", CustomFieldType.TEXT, 'UCase(Trim(Left([Task Name], 6))) & "-" & StrReverse("ok")'), t, p), "ALPHA-ko")
        self.assertEqual(evaluate_custom_field(CustomFieldDef("c4", "D", CustomFieldType.TEXT, 'Replace("a-b-c", "-", "_") & ":" & Mid("hello", 2, 3)'), t, p), "a_b_c:ell")
        self.assertEqual(evaluate_custom_field(CustomFieldDef("c5", "E", CustomFieldType.NUMBER, 'InStr("GanttPath", "Path") + Len("abc")'), t, p), 9)
        self.assertEqual(evaluate_custom_field(CustomFieldDef("c6", "F", CustomFieldType.TEXT, 'Hex(255) & "/" & Oct(8) & "/" & Chr(66)'), t, p), "FF/10/B")
        self.assertEqual(evaluate_custom_field(CustomFieldDef("c7", "G", CustomFieldType.FLAG, "IsNumeric('42') And IsDate([Start]) And Not IsNull([Task Name])"), t, p), True)

    def test_project_and_date_functions(self) -> None:
        p = _sample_project()
        t = p.tasks[0]
        # Alpha Phase is 3 working days = 1440 min
        dur_mins = evaluate_custom_field(CustomFieldDef("d1", "CalcDur", CustomFieldType.DURATION, "ProjDateDiff([Start], [Finish])"), t, p)
        self.assertEqual(round(float(dur_mins)), 1440)
        self.assertEqual(evaluate_and_format_custom_field(CustomFieldDef("d2", "DurFmt", CustomFieldType.DURATION, "ProjDateDiff([Start], [Finish])"), t, p, duration_unit="days"), "3d")
        self.assertEqual(evaluate_custom_field(CustomFieldDef("d3", "Yr", CustomFieldType.NUMBER, "Year([Start]) + Month([Start]) + Day([Start])"), t, p), 2032)
        self.assertEqual(evaluate_custom_field(CustomFieldDef("d4", "Wday", CustomFieldType.TEXT, "WeekdayName(Weekday(#2026-01-05#))"), t, p), "Monday")
        self.assertEqual(evaluate_custom_field(CustomFieldDef("d5", "AddD", CustomFieldType.DATE, 'DateAdd("d", 5, #2026-01-05#)'), t, p).strftime("%Y-%m-%d"), "2026-01-10")
        self.assertEqual(evaluate_custom_field(CustomFieldDef("d6", "ProjDurV", CustomFieldType.NUMBER, 'ProjDurValue("2d")'), t, p), 960.0)
        self.assertEqual(evaluate_custom_field(CustomFieldDef("d7", "ProjDurC", CustomFieldType.TEXT, 'ProjDurConv(960, "h")'), t, p), "16h")
        self.assertEqual(evaluate_custom_field(CustomFieldDef("d8", "Ser", CustomFieldType.DATE, "DateSerial(2026, 3, 15)"), t, p).strftime("%Y-%m-%d"), "2026-03-15")

    def test_chaining_and_cycle_detection(self) -> None:
        p = _sample_project()
        cf1 = CustomFieldDef("cf1", "Base Score", CustomFieldType.NUMBER, "[Priority] / 100")
        cf2 = CustomFieldDef("cf2", "Weighted Score", CustomFieldType.NUMBER, "[Base Score] * 2")
        p.custom_fields = [cf1, cf2]
        self.assertEqual(evaluate_custom_field(cf2, p.tasks[0], p), 12.0)
        # Circular reference returns #ERR cleanly instead of crashing
        c1 = CustomFieldDef("cf1", "Loop A", CustomFieldType.NUMBER, "[Loop B] + 1")
        c2 = CustomFieldDef("cf2", "Loop B", CustomFieldType.NUMBER, "[Loop A] + 1")
        p.custom_fields = [c1, c2]
        self.assertEqual(evaluate_and_format_custom_field(c1, p.tasks[0], p), "#ERR")

    def test_syntax_validation_rejects_bad_formulas(self) -> None:
        self.assertIsNone(validate_formula_syntax("=IIf([Critical], 1, 0)"))
        self.assertIsNotNone(validate_formula_syntax("IIf([Critical], 1"))
        self.assertIsNotNone(validate_formula_syntax("[Unclosed"))

    def test_xml_round_trip_and_csv_export(self) -> None:
        p = _sample_project()
        p.custom_fields = [
            CustomFieldDef("cf1", "Risk Flag", CustomFieldType.FLAG, "=[Priority] > 550"),
            CustomFieldDef("cf2", "Health Label", CustomFieldType.TEXT, 'IIf([% Complete] = 100, "Done", "Active")'),
        ]
        xml = export_msp_xml(p)
        self.assertNotIn("<GanttPathCustomFields", xml)
        self.assertIn("<ExtendedAttributes>", xml)
        self.assertIn("<?ganttpath-custom-fields ", xml)
        loaded = import_msp_xml(xml)
        self.assertEqual(len(loaded.custom_fields), 2)
        self.assertEqual(loaded.custom_fields[0].name, "Risk Flag")
        self.assertEqual(loaded.custom_fields[0].field_type, CustomFieldType.FLAG)
        self.assertEqual(loaded.custom_fields[0].formula, "=[Priority] > 550")
        csv_text = export_tasks_csv(loaded)
        self.assertIn("Risk Flag", csv_text)
        self.assertIn("Health Label", csv_text)
        self.assertIn("Yes", csv_text)
        self.assertIn("Active", csv_text)

    def test_ribbon_and_visible_columns_support_custom_fields(self) -> None:
        default_rib = default_ribbon_config()
        proj_tab = next(t for t in default_rib.tabs if t.tab_id == "project")
        props = next(g for g in proj_tab.groups if g.group_id == "proj_properties")
        self.assertIn("custom_fields", [it.command_id for it in props.items])
        # Migration adds custom_fields into legacy saved ribbon configs
        legacy = {
            "tabs": [
                {
                    "tab_id": "project",
                    "label": "Project",
                    "keytip": "P",
                    "groups": [
                        {
                            "group_id": "proj_properties",
                            "label": "Properties",
                            "items": [
                                {"command_id": "project_info", "size": "large"},
                                {"command_id": "file_settings", "size": "large"},
                            ],
                        }
                    ],
                }
            ]
        }
        migrated = _ribbon_from_dict(legacy)
        mig_props = next(g for g in migrated.tabs[0].groups if g.group_id == "proj_properties")
        self.assertIn("custom_fields", [it.command_id for it in mig_props.items])
        # normalize_visible_columns preserves cf:* columns after pinned columns
        cols = normalize_visible_columns(["cf:cf1", "name", "duration", "id"])
        self.assertEqual(cols, ["id", "name", "cf:cf1", "duration"])

    def test_summary_row_actions_and_xml_round_trip(self) -> None:
        p = Project(title="Rollup Test", start_date=datetime(2026, 1, 5, 9, 0))
        s = Task(id=1, name="Phase 1", summary=True, outline_level=0)
        t1 = Task(id=2, name="Design", duration_minutes=960, outline_level=1, percent_complete=100, fixed_cost=100.0)
        t2 = Task(id=3, name="Build", duration_minutes=1440, outline_level=1, percent_complete=50, fixed_cost=300.0)
        t3 = Task(id=4, name="Verify", duration_minutes=480, outline_level=1, percent_complete=0, fixed_cost=200.0)
        p.tasks = [s, t1, t2, t3]
        Scheduler(p).schedule()

        # Default is None (Blank) — even for Flag fields
        cf_default = CustomFieldDef("cf1", "Default Flag", CustomFieldType.FLAG, "True")
        self.assertEqual(cf_default.summary_action, SummaryRowAction.NONE)
        self.assertEqual(evaluate_and_format_custom_field(cf_default, s, p), "")

        # Sum / Average / Min / Max / Count on Number field
        self.assertEqual(
            evaluate_and_format_custom_field(
                CustomFieldDef("cf2", "Sum Cost", CustomFieldType.NUMBER, "[Fixed Cost]", SummaryRowAction.SUM), s, p
            ),
            "600",
        )
        self.assertEqual(
            evaluate_and_format_custom_field(
                CustomFieldDef("cf3", "Avg Cost", CustomFieldType.NUMBER, "[Fixed Cost]", SummaryRowAction.AVERAGE), s, p
            ),
            "200",
        )
        self.assertEqual(
            evaluate_and_format_custom_field(
                CustomFieldDef("cf4", "Min Cost", CustomFieldType.NUMBER, "[Fixed Cost]", SummaryRowAction.MIN), s, p
            ),
            "100",
        )
        self.assertEqual(
            evaluate_and_format_custom_field(
                CustomFieldDef("cf5", "Max Cost", CustomFieldType.NUMBER, "[Fixed Cost]", SummaryRowAction.MAX), s, p
            ),
            "300",
        )
        self.assertEqual(
            evaluate_and_format_custom_field(
                CustomFieldDef("cf6", "Cnt", CustomFieldType.NUMBER, "[Fixed Cost]", SummaryRowAction.COUNT), s, p
            ),
            "3",
        )

        # Compute Using Formula runs on the summary task itself
        self.assertEqual(
            evaluate_and_format_custom_field(
                CustomFieldDef("cf7", "FormulaSum", CustomFieldType.TEXT, "[Task Name]", SummaryRowAction.FORMULA), s, p
            ),
            "Phase 1",
        )

        # Flag rollups: Any Yes / All Yes
        self.assertEqual(
            evaluate_and_format_custom_field(
                CustomFieldDef("cf8", "AnyDone", CustomFieldType.FLAG, "[% Complete] = 100", SummaryRowAction.ANY_YES), s, p
            ),
            "Yes",
        )
        self.assertEqual(
            evaluate_and_format_custom_field(
                CustomFieldDef("cf9", "AllDone", CustomFieldType.FLAG, "[% Complete] = 100", SummaryRowAction.ALL_YES), s, p
            ),
            "No",
        )

        # Duration Sum rollup
        self.assertEqual(
            evaluate_and_format_custom_field(
                CustomFieldDef("cf10", "SumDur", CustomFieldType.DURATION, "[Duration]", SummaryRowAction.SUM),
                s,
                p,
                duration_unit="days",
            ),
            "6d",
        )

        # XML round-trip preserves summary_action
        p.custom_fields = [
            CustomFieldDef("cf2", "Sum Cost", CustomFieldType.NUMBER, "[Fixed Cost]", SummaryRowAction.SUM),
            CustomFieldDef("cf8", "AnyDone", CustomFieldType.FLAG, "[% Complete] = 100", SummaryRowAction.ANY_YES),
        ]
        xml = export_msp_xml(p)
        loaded = import_msp_xml(xml)
        self.assertEqual(loaded.custom_fields[0].summary_action, SummaryRowAction.SUM)
        self.assertEqual(loaded.custom_fields[1].summary_action, SummaryRowAction.ANY_YES)


if __name__ == "__main__":
    unittest.main()
