"""Unit tests for the headless GanttPath™ 1.3 Linux CLI."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from ganttcraft.cli import run_cli, should_run_cli
from ganttcraft.core.models import (
    Assignment,
    Dependency,
    LinkType,
    Project,
    Resource,
    ResourceType,
    Task,
)
from ganttcraft.core.scheduler import Scheduler
from ganttcraft.io.xml_msp import export_msp_xml


def _sample_xml_path() -> Path:
    return Path(__file__).resolve().parent.parent / "samples" / "sample_schedule.xml"


def _make_overallocated_xml(path: Path) -> Path:
    proj = Project(title="Overalloc Test", start_date=datetime(2026, 3, 2, 8, 0))
    proj.resources.append(
        Resource(id=1, name="Alice", resource_type=ResourceType.WORK, max_units=1.0, standard_rate=100.0)
    )
    proj.tasks.append(Task(id=1, name="Task A", duration_minutes=480 * 2, priority=800))
    proj.tasks.append(Task(id=2, name="Task B", duration_minutes=480 * 2, priority=400))
    proj.assignments.append(Assignment(id=1, task_id=1, resource_id=1, units=1.0))
    proj.assignments.append(Assignment(id=2, task_id=2, resource_id=1, units=1.0))
    Scheduler(proj).schedule()
    path.write_text(export_msp_xml(proj), encoding="utf-8")
    return path


def _make_cycle_xml(path: Path) -> Path:
    proj = Project(title="Cycle Test", start_date=datetime(2026, 3, 2, 8, 0))
    t1 = Task(id=1, name="Alpha", duration_minutes=480, dependencies=[Dependency(predecessor_id=2, link_type=LinkType.FS)])
    t2 = Task(id=2, name="Beta", duration_minutes=480, dependencies=[Dependency(predecessor_id=1, link_type=LinkType.FS)])
    proj.tasks.extend([t1, t2])
    path.write_text(export_msp_xml(proj), encoding="utf-8")
    return path


def _make_dangling_xml(path: Path) -> Path:
    proj = Project(title="Dangling Test", start_date=datetime(2026, 3, 2, 8, 0))
    proj.tasks.append(Task(id=1, name="Orphan", duration_minutes=480))
    xml = export_msp_xml(proj).replace(
        "    </Task>\n  </Tasks>",
        "      <PredecessorLink>\n        <PredecessorUID>99</PredecessorUID>\n        <Type>1</Type>\n      </PredecessorLink>\n    </Task>\n  </Tasks>",
    )
    path.write_text(xml, encoding="utf-8")
    return path


class TestCLI(unittest.TestCase):
    def _run(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = run_cli(argv, stdout=out, stderr=err)
        return code, out.getvalue(), err.getvalue()

    def test_routing_gui_vs_cli(self) -> None:
        self.assertFalse(should_run_cli([]))
        self.assertFalse(should_run_cli(["plan.xml"]))
        self.assertFalse(should_run_cli(["gui", "plan.xml"]))
        for argv in (
            ["info", "plan.xml"],
            ["check", "plan.xml"],
            ["critical", "plan.xml"],
            ["tasks", "plan.xml"],
            ["resources", "plan.xml"],
            ["usage", "plan.xml"],
            ["level", "plan.xml"],
            ["export", "plan.xml"],
            ["convert", "plan.mpp", "-o", "plan.xml"],
            ["backends"],
            ["--check", "plan.xml"],
            ["--info", "plan.xml"],
            ["--export-csv", "plan.xml"],
            ["--export-xml", "plan.xml"],
            ["--export-json", "plan.xml"],
            ["--version"],
            ["-V"],
            ["--help"],
        ):
            self.assertTrue(should_run_cli(argv), f"Expected CLI routing for {argv}")

    def test_info_and_legacy_flags(self) -> None:
        sample = str(_sample_xml_path())
        code, out, err = self._run(["info", sample])
        self.assertEqual(code, 0, err)
        self.assertIn("Project:", out)
        self.assertIn("Schedule Span:", out)
        self.assertIn("Critical Path:", out)

        code, out, err = self._run(["--info", sample, "--json"])
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertGreaterEqual(data["tasks_total"], 12)
        self.assertGreaterEqual(data["critical_task_count"], 1)

    def test_check_clean_strict_cycle_and_dangling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # Overallocated schedule passes non-strict check, fails --strict
            ov_path = _make_overallocated_xml(tmp_dir / "overalloc.xml")
            code, out, _ = self._run(["check", str(ov_path)])
            self.assertEqual(code, 0)
            self.assertIn("[WARN]", out)

            code, out, _ = self._run(["--check", str(ov_path), "--strict", "--json"])
            self.assertEqual(code, 1)
            report = json.loads(out)
            self.assertFalse(report["passed"])
            self.assertGreater(len(report["overallocations"]), 0)

            # Cycle fails with exit code 1
            cyc_path = _make_cycle_xml(tmp_dir / "cycle.xml")
            code, out, _ = self._run(["check", str(cyc_path), "--json"])
            self.assertEqual(code, 1)
            self.assertTrue(json.loads(out)["cycle_detected"])

            # Dangling predecessor fails with exit code 1
            dang_path = _make_dangling_xml(tmp_dir / "dangling.xml")
            code, out, _ = self._run(["check", str(dang_path)])
            self.assertEqual(code, 1)
            self.assertIn("missing predecessor ID 99", out)

    def test_critical_tasks_and_resources_filters(self) -> None:
        sample = str(_sample_xml_path())
        code, out, err = self._run(["critical", sample, "--json"])
        self.assertEqual(code, 0, err)
        crit = json.loads(out)
        self.assertTrue(all(t["critical"] for t in crit))

        code, out, err = self._run(["tasks", sample, "--milestones", "--json"])
        self.assertEqual(code, 0, err)
        ms = json.loads(out)
        self.assertTrue(all(t["milestone"] for t in ms))

        code, out, err = self._run(["tasks", sample, "--limit", "3", "--json"])
        self.assertEqual(code, 0, err)
        self.assertLessEqual(len(json.loads(out)), 3)

        code, out, err = self._run(["resources", sample, "--json"])
        self.assertEqual(code, 0, err)
        res = json.loads(out)
        self.assertGreaterEqual(len(res), 1)
        self.assertIn("work_hours", res[0])

    def test_usage_text_json_and_csv(self) -> None:
        sample = str(_sample_xml_path())
        code, out, err = self._run(["usage", sample, "--mode", "resource", "--scale", "week"])
        self.assertEqual(code, 0, err)
        self.assertIn("Resource Name", out)

        code, out, err = self._run(["usage", sample, "--mode", "task", "--scale", "month", "--json"])
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual(data["mode"], "task")
        self.assertEqual(data["timescale"], "month")

        with tempfile.TemporaryDirectory() as tmp:
            csv_out = Path(tmp) / "usage.csv"
            code, _, err = self._run(["usage", sample, "--csv", str(csv_out)])
            self.assertEqual(code, 0, err)
            content = csv_out.read_text(encoding="utf-8")
            self.assertIn("Row Type", content)
            self.assertIn("Total (h)", content)

    def test_level_and_clear(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = _make_overallocated_xml(Path(tmp) / "ov.xml")
            leveled = Path(tmp) / "leveled.xml"
            cleared = Path(tmp) / "cleared.xml"

            code, out, err = self._run(["level", str(src), "-o", str(leveled), "--json"])
            self.assertEqual(code, 0, err)
            data = json.loads(out)
            self.assertGreater(data["overallocations_before"], 0)
            self.assertEqual(data["overallocations_after"], 0)
            self.assertTrue(leveled.exists())

            code, out, err = self._run(["level", str(leveled), "--clear", "-o", str(cleared), "--json"])
            self.assertEqual(code, 0, err)
            c_data = json.loads(out)
            self.assertGreater(c_data["cleared"], 0)
            self.assertGreater(c_data["overallocations_after"], 0)

    def test_export_and_convert_formats(self) -> None:
        sample = str(_sample_xml_path())
        for fmt, needle in (
            ("xml", "<Project"),
            ("csv", "Task Name"),
            ("resources-csv", "StandardRate"),
            ("usage-csv", "Total (h)"),
            ("json", '"tasks"'),
        ):
            code, out, err = self._run(["export", sample, "--format", fmt])
            self.assertEqual(code, 0, err)
            self.assertIn(needle, out)

        with tempfile.TemporaryDirectory() as tmp:
            out_json = Path(tmp) / "out.json"
            out_csv = Path(tmp) / "out.csv"
            code, out, err = self._run(["convert", sample, "-o", str(out_json)])
            self.assertEqual(code, 0, err)
            self.assertIn("Converted", out)
            self.assertIn("tasks", json.loads(out_json.read_text(encoding="utf-8")))

            code, _, err = self._run(["convert", sample, "-o", str(out_csv)])
            self.assertEqual(code, 0, err)
            self.assertIn("Task Name", out_csv.read_text(encoding="utf-8"))

            code, _, err = self._run(["convert", sample, "-o", str(Path(tmp) / "bad.xyz")])
            self.assertEqual(code, 2)
            self.assertIn("Cannot infer", err)

    def test_backends_and_error_handling(self) -> None:
        code, out, err = self._run(["backends", "--json"])
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertIn("builtin_mpp14_ready", data)

        code, _, err = self._run(["info", "/nonexistent/does_not_exist.xml"])
        self.assertEqual(code, 2)
        self.assertIn("File not found", err)

        # Ensure headless CLI invocation never imports PyQt6
        import subprocess

        root = Path(__file__).resolve().parent.parent
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; from ganttcraft.main import main; code = main(['--version']); assert 'PyQt6' not in sys.modules and code == 0",
            ],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)


if __name__ == "__main__":
    unittest.main()
