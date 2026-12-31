"""Atomic Auto Save snapshots, session sentinel, and crash recovery manager."""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from ..core.models import Project
from .xml_msp import export_msp_xml, import_msp_xml


def default_recovery_dir() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "GanttRight" / "recovery"


def _atomic_write_text(path: Path, text: str) -> None:
    """Write text atomically via temp file + fsync + os.replace so crashes cannot corrupt files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with tmp_path.open("w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_path, path)


def _slugify(title: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", (title or "untitled").strip()).strip("_")
    return (cleaned[:36] or "untitled").lower()


def _pid_is_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


@dataclass
class RecoverySnapshot:
    snapshot_id: str
    title: str
    saved_at: str  # ISO 8601 timestamp
    task_count: int
    source_file: Optional[str]
    file_path: str
    reason: str = "autosave"  # "autosave" | "exit"

    def formatted_time(self) -> str:
        try:
            dt = datetime.fromisoformat(self.saved_at)
            return dt.strftime("%b %d, %Y %I:%M:%S %p")
        except ValueError:
            return self.saved_at


@dataclass
class SessionSentinel:
    pid: int
    title: str
    source_file: Optional[str]
    dirty: bool
    updated_at: str
    snapshot_file: Optional[str]
    task_count: int = 0


class RecoveryManager:
    """Manages atomic auto-save XML snapshots, rolling backups, and crash detection."""

    def __init__(self, recovery_dir: Optional[Path] = None) -> None:
        self.recovery_dir = Path(recovery_dir) if recovery_dir is not None else default_recovery_dir()
        self.backups_dir = self.recovery_dir / "backups"
        self.sentinel_path = self.recovery_dir / "active_session.json"
        self.latest_snapshot_path = self.recovery_dir / "autosave_latest.xml"
        self.manifest_path = self.recovery_dir / "manifest.json"

    def _load_manifest(self) -> List[RecoverySnapshot]:
        if not self.manifest_path.exists():
            return []
        try:
            raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                return []
            items: List[RecoverySnapshot] = []
            for row in raw:
                if not isinstance(row, dict):
                    continue
                fp = str(row.get("file_path", "")).strip()
                if not fp or not Path(fp).exists():
                    continue
                items.append(
                    RecoverySnapshot(
                        snapshot_id=str(row.get("snapshot_id", Path(fp).stem)),
                        title=str(row.get("title", "Untitled Project")),
                        saved_at=str(row.get("saved_at", "")),
                        task_count=int(row.get("task_count", 0)),
                        source_file=str(row["source_file"]) if row.get("source_file") else None,
                        file_path=fp,
                        reason=str(row.get("reason", "autosave")),
                    )
                )
            return items
        except (OSError, ValueError, TypeError):
            return []

    def _save_manifest(self, snapshots: List[RecoverySnapshot]) -> None:
        _atomic_write_text(
            self.manifest_path,
            json.dumps([asdict(s) for s in snapshots], indent=2),
        )

    def write_session_sentinel(
        self,
        title: str,
        source_file: Optional[Path],
        dirty: bool,
        task_count: int,
        snapshot_file: Optional[Path] = None,
    ) -> None:
        sentinel = SessionSentinel(
            pid=os.getpid(),
            title=title or "Untitled Project",
            source_file=str(source_file) if source_file else None,
            dirty=bool(dirty),
            updated_at=datetime.now().isoformat(timespec="seconds"),
            snapshot_file=str(snapshot_file) if snapshot_file else (
                str(self.latest_snapshot_path) if self.latest_snapshot_path.exists() else None
            ),
            task_count=int(task_count),
        )
        _atomic_write_text(self.sentinel_path, json.dumps(asdict(sentinel), indent=2))

    def save_snapshot(
        self,
        project: Project,
        duration_unit: str = "d",
        source_file: Optional[Path] = None,
        keep_backups: int = 5,
        reason: str = "autosave",
        dirty: bool = True,
    ) -> RecoverySnapshot:
        """Atomically write latest auto-save XML and push a rolling backup snapshot."""
        now = datetime.now()
        stamp = now.strftime("%Y%m%d_%H%M%S_%f")
        iso = now.isoformat(timespec="seconds")
        xml_text = export_msp_xml(project, duration_unit=duration_unit)

        self.backups_dir.mkdir(parents=True, exist_ok=True)
        _atomic_write_text(self.latest_snapshot_path, xml_text)

        snap_id = f"{stamp}_{_slugify(project.title)}"
        backup_path = self.backups_dir / f"backup_{snap_id}.xml"
        _atomic_write_text(backup_path, xml_text)

        snap = RecoverySnapshot(
            snapshot_id=snap_id,
            title=project.title or "Untitled Project",
            saved_at=iso,
            task_count=len(project.tasks),
            source_file=str(source_file) if source_file else None,
            file_path=str(backup_path),
            reason=reason,
        )

        max_keep = max(1, min(30, int(keep_backups)))
        existing = self._load_manifest()
        existing.insert(0, snap)
        kept = existing[:max_keep]
        for old in existing[max_keep:]:
            try:
                Path(old.file_path).unlink(missing_ok=True)
            except OSError:
                pass
        self._save_manifest(kept)
        self.write_session_sentinel(
            title=snap.title,
            source_file=source_file,
            dirty=dirty,
            task_count=snap.task_count,
            snapshot_file=backup_path,
        )
        return snap

    def detect_unrecovered_session(self, ignore_current_pid: bool = True) -> Optional[RecoverySnapshot]:
        """Return a RecoverySnapshot if a previous run exited uncleanly with unsaved changes."""
        if not self.sentinel_path.exists():
            return None
        try:
            raw = json.loads(self.sentinel_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return None
        if not isinstance(raw, dict) or not raw.get("dirty"):
            return None
        pid = int(raw.get("pid", -1))
        if ignore_current_pid and pid == os.getpid():
            return None
        if ignore_current_pid and pid != os.getpid() and _pid_is_alive(pid):
            return None

        snap_path_str = str(raw.get("snapshot_file") or "")
        snap_path = Path(snap_path_str) if snap_path_str else self.latest_snapshot_path
        if not snap_path.exists():
            if self.latest_snapshot_path.exists():
                snap_path = self.latest_snapshot_path
            else:
                return None

        return RecoverySnapshot(
            snapshot_id=snap_path.stem,
            title=str(raw.get("title", "Recovered Project")),
            saved_at=str(raw.get("updated_at", "")),
            task_count=int(raw.get("task_count", 0)),
            source_file=str(raw["source_file"]) if raw.get("source_file") else None,
            file_path=str(snap_path),
            reason="autosave",
        )

    def list_snapshots(self) -> List[RecoverySnapshot]:
        return self._load_manifest()

    def load_snapshot_project(self, snapshot: RecoverySnapshot) -> Project:
        xml_text = Path(snapshot.file_path).read_text(encoding="utf-8", errors="replace")
        return import_msp_xml(xml_text)

    def delete_snapshot(self, snapshot_id: str) -> None:
        items = self._load_manifest()
        kept: List[RecoverySnapshot] = []
        for s in items:
            if s.snapshot_id == snapshot_id:
                try:
                    Path(s.file_path).unlink(missing_ok=True)
                except OSError:
                    pass
            else:
                kept.append(s)
        self._save_manifest(kept)

    def clear_all_snapshots(self) -> None:
        for s in self._load_manifest():
            try:
                Path(s.file_path).unlink(missing_ok=True)
            except OSError:
                pass
        try:
            self.manifest_path.unlink(missing_ok=True)
            self.latest_snapshot_path.unlink(missing_ok=True)
        except OSError:
            pass

    def clear_session(self, remove_latest: bool = False) -> None:
        try:
            self.sentinel_path.unlink(missing_ok=True)
            if remove_latest:
                self.latest_snapshot_path.unlink(missing_ok=True)
        except OSError:
            pass
