"""Unit tests for atomic Auto Save snapshots, rolling backups, and crash recovery."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from ganttcraft.core.models import Project, Task
from ganttcraft.io.config_store import AppConfig, load_config, save_config
from ganttcraft.io.recovery import RecoveryManager


class TestRecovery(unittest.TestCase):
    def _make_project(self, title: str = "Launch Plan", task_count: int = 2) -> Project:
        p = Project(title=title, start_date=datetime(2026, 1, 5, 9, 0))
        p.tasks = [
            Task(id=i + 1, name=f"Task {i + 1}", duration_minutes=480)
            for i in range(task_count)
        ]
        return p

    def test_snapshot_round_trip_and_rolling_pruning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = RecoveryManager(recovery_dir=Path(tmp) / "recovery")
            p = self._make_project("Website Redesign", task_count=3)

            snaps = []
            for idx in range(5):
                p.title = f"Website Redesign v{idx + 1}"
                snaps.append(mgr.save_snapshot(p, keep_backups=3, dirty=True))

            listed = mgr.list_snapshots()
            self.assertEqual(len(listed), 3)
            self.assertEqual(listed[0].title, "Website Redesign v5")
            self.assertEqual(listed[2].title, "Website Redesign v3")
            # Pruned files should be removed from disk
            self.assertFalse(Path(snaps[0].file_path).exists())
            self.assertFalse(Path(snaps[1].file_path).exists())
            # Restoring the latest snapshot preserves title and tasks
            restored = mgr.load_snapshot_project(listed[0])
            self.assertEqual(restored.title, "Website Redesign v5")
            self.assertEqual(len(restored.tasks), 3)

            # Deleting one snapshot updates manifest and deletes file
            removed_path = Path(listed[1].file_path)
            mgr.delete_snapshot(listed[1].snapshot_id)
            self.assertFalse(removed_path.exists())
            self.assertEqual(len(mgr.list_snapshots()), 2)

            mgr.clear_all_snapshots()
            self.assertEqual(mgr.list_snapshots(), [])

    def test_crash_detection_and_clean_session_clear(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = RecoveryManager(recovery_dir=Path(tmp) / "recovery")
            p = self._make_project("Quarter Roadmap", task_count=2)
            snap = mgr.save_snapshot(p, keep_backups=5, dirty=True)

            # Current live PID should NOT trigger crash recovery prompt
            self.assertIsNone(mgr.detect_unrecovered_session(ignore_current_pid=True))

            # Simulate crashed process (non-existent PID) leaving dirty=True
            sentinel = json.loads(mgr.sentinel_path.read_text(encoding="utf-8"))
            sentinel["pid"] = 99999999
            sentinel["dirty"] = True
            mgr.sentinel_path.write_text(json.dumps(sentinel), encoding="utf-8")

            detected = mgr.detect_unrecovered_session(ignore_current_pid=True)
            self.assertIsNotNone(detected)
            assert detected is not None
            self.assertEqual(detected.title, "Quarter Roadmap")
            self.assertEqual(detected.task_count, 2)
            self.assertEqual(detected.file_path, snap.file_path)

            # Clean close clears sentinel so next launch won't prompt
            mgr.clear_session(remove_latest=False)
            self.assertIsNone(mgr.detect_unrecovered_session(ignore_current_pid=True))
            # Live PID case explicitly verified via os.getpid()
            mgr.write_session_sentinel("Live", None, dirty=True, task_count=1, snapshot_file=Path(snap.file_path))
            self.assertIsNone(mgr.detect_unrecovered_session(ignore_current_pid=True))
            self.assertEqual(json.loads(mgr.sentinel_path.read_text(encoding="utf-8"))["pid"], os.getpid())

    def test_config_persistence_and_main_window_wiring(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(
                autosave_enabled=False,
                autosave_interval_minutes=10,
                autosave_keep_backups=12,
            )
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            self.assertFalse(loaded.autosave_enabled)
            self.assertEqual(loaded.autosave_interval_minutes, 10)
            self.assertEqual(loaded.autosave_keep_backups, 12)

        self.assertEqual(AppConfig().autosave_interval_minutes, 1)
        from ganttcraft.io.recovery import default_recovery_dir
        from unittest.mock import patch

        with patch.dict(os.environ, {"XDG_DATA_HOME": "/tmp/xdg_data_test"}, clear=False):
            self.assertEqual(default_recovery_dir(), Path("/tmp/xdg_data_test/GanttRight/recovery"))

        root = Path(__file__).resolve().parent.parent
        main_src = (root / "ganttcraft" / "ui" / "main_window.py").read_text(encoding="utf-8")
        for needle in (
            "self.recovery = RecoveryManager()",
            "self._autosave_timer = QTimer(self)",
            "def _on_autosave_tick(",
            "def _check_crash_recovery_on_startup(",
            "def _open_recovery_browser(",
            "CrashRecoveryDialog(",
            "self.status_autosave",
            "self.recovery.clear_session(",
        ):
            self.assertIn(needle, main_src)


if __name__ == "__main__":
    unittest.main()
