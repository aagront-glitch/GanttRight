import type { ProjectConfig, ProjectFile } from '../../types/project';
import { getQtTokens, pyEsc } from './qtCompat';

export function buildFileTidyFiles(config: ProjectConfig): ProjectFile[] {
  const qt = getQtTokens(config.qtBinding);
  const slug = config.packageSlug;

  const workerPy = `"""Background QThread scanner for batch file organization and duplicate hashing."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ${qt.pkg}.QtCore import QThread, pyqtSignal

CATEGORY_MAP = {
    "Images": {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif"},
    "Documents": {".pdf", ".docx", ".doc", ".odt", ".txt", ".md", ".csv", ".xlsx"},
    "Archives": {".zip", ".tar", ".gz", ".xz", ".7z", ".bz2"},
    "Audio": {".mp3", ".flac", ".wav", ".ogg", ".m4a"},
    "Video": {".mp4", ".mkv", ".webm", ".mov"},
    "Code": {".py", ".rs", ".go", ".c", ".cpp", ".h", ".ts", ".js", ".json", ".toml", ".sh"},
}


@dataclass
class PlannedMove:
    source: Path
    destination: Path
    size_bytes: int
    reason: str
    is_duplicate: bool = False


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


class ScanWorker(QThread):
    completed = pyqtSignal(list)
    progress = pyqtSignal(int, int)

    def __init__(self, folder: Path, mode: str, detect_dupes: bool) -> None:
        super().__init__()
        self.folder = folder
        self.mode = mode
        self.detect_dupes = detect_dupes

    def run(self) -> None:
        files = [p for p in self.folder.iterdir() if p.is_file() and not p.name.startswith(".")]
        total = len(files)
        seen_hashes: dict[str, Path] = {}
        moves: list[PlannedMove] = []

        for index, path in enumerate(sorted(files), start=1):
            stat = path.stat()
            is_dup = False
            reason = self._classify_reason(path, stat.st_mtime)
            target_dir = self.folder / reason

            if self.detect_dupes:
                try:
                    digest = sha256_file(path)
                except OSError:
                    digest = ""
                if digest and digest in seen_hashes:
                    is_dup = True
                    reason = "Duplicates"
                    target_dir = self.folder / "Duplicates"
                elif digest:
                    seen_hashes[digest] = path

            moves.append(
                PlannedMove(
                    source=path,
                    destination=target_dir / path.name,
                    size_bytes=stat.st_size,
                    reason=reason,
                    is_duplicate=is_dup,
                )
            )
            self.progress.emit(index, total)

        self.completed.emit(moves)

    def _classify_reason(self, path: Path, mtime: float) -> str:
        if self.mode == "date":
            return datetime.fromtimestamp(mtime).strftime("%Y/%m")
        ext = path.suffix.lower()
        for category, extensions in CATEGORY_MAP.items():
            if ext in extensions:
                return category
        return "Other"
`;

  const windowPy = `"""Main window for ${config.appName}."""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from ${qt.pkg}.QtCore import Qt
from ${qt.pkg}.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import __app_name__
from .worker import PlannedMove, ScanWorker


def format_size(num_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num_bytes < 1024:
            return f"{num_bytes:.0f} {unit}" if unit == "B" else f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{__app_name__} — Batch File Organizer")
        self.moves: list[PlannedMove] = []
        self.worker: ScanWorker | None = None
        self.last_manifest: Path | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 18, 20, 14)
        root.setSpacing(14)

        title = QLabel("${pyEsc(config.appName)}")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Preview rule-based moves and SHA-256 duplicates before touching any file.")
        subtitle.setObjectName("mutedText")
        root.addWidget(title)
        root.addWidget(subtitle)

        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        self.dir_input = QLineEdit(str(Path.home() / "Downloads"))
        self.dir_input.setPlaceholderText("Choose a Linux directory...")
        path_row.addWidget(self.dir_input, 1)

        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self.pick_directory)
        path_row.addWidget(browse_btn)
        root.addLayout(path_row)

        options_row = QHBoxLayout()
        options_row.setSpacing(12)
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Sort by file category", "category")
        self.mode_combo.addItem("Sort by modified date (YYYY/MM)", "date")
        options_row.addWidget(self.mode_combo)

        self.dupe_checkbox = QCheckBox("Flag SHA-256 duplicates")
        self.dupe_checkbox.setChecked(True)
        options_row.addWidget(self.dupe_checkbox)
        options_row.addStretch()

        self.scan_btn = QPushButton("Run Dry-Run Scan")
        self.scan_btn.setObjectName("primaryButton")
        self.scan_btn.clicked.connect(self.start_scan)
        options_row.addWidget(self.scan_btn)

        self.apply_btn = QPushButton("Apply Moves")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self.apply_moves)
        options_row.addWidget(self.apply_btn)

        self.undo_btn = QPushButton("Undo Last")
        self.undo_btn.setEnabled(False)
        self.undo_btn.clicked.connect(self.undo_last)
        options_row.addWidget(self.undo_btn)
        root.addLayout(options_row)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        root.addWidget(self.progress)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["File", "Planned Destination", "Rule", "Size"])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(${qt.selectRows})
        self.table.setEditTriggers(${qt.noEditTriggers})
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, ${qt.resizeStretch})
        header.setSectionResizeMode(1, ${qt.resizeStretch})
        header.setSectionResizeMode(2, ${qt.resizeContents})
        header.setSectionResizeMode(3, ${qt.resizeContents})
        root.addWidget(self.table)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Choose a folder and run a dry-run scan")

    def pick_directory(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Select Folder", self.dir_input.text())
        if chosen:
            self.dir_input.setText(chosen)

    def start_scan(self) -> None:
        folder = Path(self.dir_input.text()).expanduser()
        if not folder.exists() or not folder.is_dir():
            QMessageBox.warning(self, "Invalid Folder", f"Folder does not exist:\\n{folder}")
            return
        self.scan_btn.setEnabled(False)
        self.apply_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.worker = ScanWorker(
            folder=folder,
            mode=self.mode_combo.currentData(),
            detect_dupes=self.dupe_checkbox.isChecked(),
        )
        self.worker.progress.connect(self._on_progress)
        self.worker.completed.connect(self._on_completed)
        self.worker.start()

    def _on_progress(self, current: int, total: int) -> None:
        self.progress.setMaximum(max(total, 1))
        self.progress.setValue(current)

    def _on_completed(self, moves: list[PlannedMove]) -> None:
        self.moves = moves
        self.scan_btn.setEnabled(True)
        self.apply_btn.setEnabled(bool(moves))
        self.progress.setVisible(False)

        self.table.setRowCount(len(moves))
        base = Path(self.dir_input.text()).expanduser()
        dupes = sum(1 for m in moves if m.is_duplicate)
        for row, move in enumerate(moves):
            self.table.setItem(row, 0, QTableWidgetItem(move.source.name))
            rel_dest = str(move.destination.relative_to(base))
            self.table.setItem(row, 1, QTableWidgetItem(rel_dest))
            self.table.setItem(row, 2, QTableWidgetItem(move.reason))
            size_item = QTableWidgetItem(format_size(move.size_bytes))
            size_item.setTextAlignment(${qt.alignRight} | ${qt.alignVCenter})
            self.table.setItem(row, 3, size_item)

        self.statusBar().showMessage(f"Planned {len(moves)} moves ({dupes} duplicates flagged)")

    def apply_moves(self) -> None:
        if not self.moves:
            return
        reply = QMessageBox.question(
            self,
            "Confirm Moves",
            f"Move {len(self.moves)} files into their destination subfolders?",
            ${qt.msgYes} | ${qt.msgNo},
            ${qt.msgNo},
        )
        if reply != ${qt.msgYes}:
            return

        folder = Path(self.dir_input.text()).expanduser()
        journal: list[dict[str, str]] = []
        moved = 0
        for move in self.moves:
            move.destination.parent.mkdir(parents=True, exist_ok=True)
            target = move.destination
            counter = 1
            while target.exists():
                target = target.with_name(f"{move.source.stem}_{counter}{move.source.suffix}")
                counter += 1
            shutil.move(str(move.source), str(target))
            journal.append({"from": str(move.source), "to": str(target)})
            moved += 1

        manifest = folder / f".${slug}-undo-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
        manifest.write_text(json.dumps(journal, indent=2), encoding="utf-8")
        self.last_manifest = manifest
        self.undo_btn.setEnabled(True)
        self.apply_btn.setEnabled(False)
        self.statusBar().showMessage(f"Moved {moved} files · Undo journal saved")

    def undo_last(self) -> None:
        if not self.last_manifest or not self.last_manifest.exists():
            return
        journal = json.loads(self.last_manifest.read_text(encoding="utf-8"))
        restored = 0
        for entry in reversed(journal):
            src = Path(entry["to"])
            dst = Path(entry["from"])
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst))
                restored += 1
        self.last_manifest.unlink(missing_ok=True)
        self.undo_btn.setEnabled(False)
        self.statusBar().showMessage(f"Restored {restored} files to original locations")
`;

  return [
    {
      path: `${slug}/worker.py`,
      language: 'python',
      description: 'Non-blocking QThread worker classifying files and hashing SHA-256 duplicates.',
      content: workerPy,
    },
    {
      path: `${slug}/window.py`,
      language: 'python',
      description: 'Dry-run table, move confirmation, and JSON undo manifest support.',
      content: windowPy,
    },
  ];
}
