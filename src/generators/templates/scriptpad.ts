import type { ProjectConfig, ProjectFile } from '../../types/project';
import { getQtTokens, pyEsc } from './qtCompat';

export function buildScriptPadFiles(config: ProjectConfig): ProjectFile[] {
  const qt = getQtTokens(config.qtBinding);
  const slug = config.packageSlug;

  const presetsPy = `"""Default Linux shell presets persisted in ~/.config/${pyEsc(slug)}/presets.json."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class CommandPreset:
    name: str
    command: str
    description: str


DEFAULT_PRESETS = [
    CommandPreset("System Info", "uname -a && lsb_release -a 2>/dev/null || cat /etc/os-release", "Print kernel and Linux distribution details."),
    CommandPreset("Disk Usage", "df -h -x tmpfs -x devtmpfs", "Show mounted physical filesystem usage."),
    CommandPreset("Listening Ports", "ss -tulpn", "List active TCP and UDP listening sockets."),
    CommandPreset("Recent Journal Errors", "journalctl -p err -n 25 --no-pager", "Inspect the last 25 error log lines from systemd."),
    CommandPreset("Git Status", "git status -sb && git log -n 5 --oneline", "Summarize repository state in the selected directory."),
]


def presets_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    folder = base / "${pyEsc(slug)}"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "presets.json"


def load_presets() -> list[CommandPreset]:
    path = presets_path()
    if not path.exists():
        save_presets(DEFAULT_PRESETS)
        return list(DEFAULT_PRESETS)
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [CommandPreset(**item) for item in raw]


def save_presets(presets: list[CommandPreset]) -> None:
    path = presets_path()
    path.write_text(json.dumps([asdict(p) for p in presets], indent=2), encoding="utf-8")
`;

  const windowPy = `"""Main window for ${config.appName}."""

from __future__ import annotations

from pathlib import Path

from ${qt.pkg}.QtCore import QProcess, Qt
from ${qt.pkg}.QtGui import QFontDatabase
from ${qt.pkg}.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from . import __app_name__
from .presets import CommandPreset, load_presets


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{__app_name__} — Linux Command Runner")
        self.presets: list[CommandPreset] = load_presets()
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self._read_stdout)
        self.process.readyReadStandardError.connect(self._read_stderr)
        self.process.finished.connect(self._on_finished)

        self._build_ui()
        if self.presets:
            self.preset_list.setCurrentRow(0)

    def _build_ui(self) -> None:
        splitter = QSplitter(${qt.horizontal})

        sidebar = QWidget()
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(14, 14, 10, 14)
        side_layout.setSpacing(8)

        label = QLabel("Saved Commands")
        label.setObjectName("sectionTitle")
        side_layout.addWidget(label)

        self.preset_list = QListWidget()
        for preset in self.presets:
            item = QListWidgetItem(preset.name)
            item.setToolTip(preset.description)
            self.preset_list.addItem(item)
        self.preset_list.currentRowChanged.connect(self._select_preset)
        side_layout.addWidget(self.preset_list)

        main_pane = QWidget()
        main_layout = QVBoxLayout(main_pane)
        main_layout.setContentsMargins(14, 14, 16, 14)
        main_layout.setSpacing(10)

        self.desc_label = QLabel("Select a preset or type any Bash command below.")
        self.desc_label.setObjectName("mutedText")
        main_layout.addWidget(self.desc_label)

        cwd_row = QHBoxLayout()
        cwd_row.setSpacing(8)
        self.cwd_input = QLineEdit(str(Path.home()))
        cwd_row.addWidget(QLabel("Working Dir:"))
        cwd_row.addWidget(self.cwd_input, 1)
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self.pick_cwd)
        cwd_row.addWidget(browse_btn)
        main_layout.addLayout(cwd_row)

        cmd_row = QHBoxLayout()
        cmd_row.setSpacing(8)
        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText("Enter a Bash command...")
        self.command_input.returnPressed.connect(self.run_command)
        cmd_row.addWidget(self.command_input, 1)

        self.run_btn = QPushButton("Run")
        self.run_btn.setObjectName("primaryButton")
        self.run_btn.clicked.connect(self.run_command)
        cmd_row.addWidget(self.run_btn)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("dangerButton")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.process.terminate)
        cmd_row.addWidget(self.stop_btn)
        main_layout.addLayout(cmd_row)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(${qt.fixedFont})
        main_layout.addWidget(self.output, 1)

        footer = QHBoxLayout()
        clear_btn = QPushButton("Clear Output")
        clear_btn.clicked.connect(self.output.clear)
        footer.addWidget(clear_btn)
        save_btn = QPushButton("Save Log...")
        save_btn.clicked.connect(self.save_log)
        footer.addWidget(save_btn)
        footer.addStretch()
        main_layout.addLayout(footer)

        splitter.addWidget(sidebar)
        splitter.addWidget(main_pane)
        splitter.setSizes([240, 820])

        self.setCentralWidget(splitter)
        self.statusBar().showMessage("Ready")

    def _select_preset(self, row: int) -> None:
        if 0 <= row < len(self.presets):
            preset = self.presets[row]
            self.command_input.setText(preset.command)
            self.desc_label.setText(preset.description)

    def pick_cwd(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Choose Working Directory", self.cwd_input.text())
        if chosen:
            self.cwd_input.setText(chosen)

    def run_command(self) -> None:
        cmd = self.command_input.text().strip()
        if not cmd or self.process.state() == ${qt.processRunning}:
            return
        cwd = self.cwd_input.text().strip() or str(Path.home())
        self.process.setWorkingDirectory(cwd)
        self.output.appendPlainText(f"$ {cmd}")
        self.run_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.statusBar().showMessage("Running...")
        self.process.start("/usr/bin/env", ["bash", "-lc", cmd])

    def _read_stdout(self) -> None:
        data = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self.output.appendPlainText(data.rstrip("\\n"))

    def _read_stderr(self) -> None:
        data = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
        self.output.appendPlainText(f"[stderr] {data.rstrip(chr(10))}")

    def _on_finished(self, exit_code: int) -> None:
        self.run_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.output.appendPlainText("")
        self.statusBar().showMessage(f"Finished with exit code {exit_code}")

    def save_log(self) -> None:
        target, _ = QFileDialog.getSaveFileName(self, "Save Output Log", str(Path.home() / "${slug}.log"), "Log Files (*.log *.txt)")
        if target:
            Path(target).write_text(self.output.toPlainText(), encoding="utf-8")
            self.statusBar().showMessage(f"Saved log to {target}")
`;

  return [
    {
      path: `${slug}/presets.py`,
      language: 'python',
      description: 'JSON preset loader saved under ~/.config for reusable Linux commands.',
      content: presetsPy,
    },
    {
      path: `${slug}/window.py`,
      language: 'python',
      description: 'QProcess command launcher with live stdout/stderr streaming and log saving.',
      content: windowPy,
    },
  ];
}
