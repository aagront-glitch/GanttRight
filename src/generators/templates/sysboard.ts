import type { ProjectConfig, ProjectFile } from '../../types/project';
import { getQtTokens, pyEsc } from './qtCompat';

export function buildSysBoardFiles(config: ProjectConfig): ProjectFile[] {
  const qt = getQtTokens(config.qtBinding);
  const slug = config.packageSlug;

  const procReader = `"""Lightweight Linux /proc telemetry reader using only the Python standard library."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass
class SystemSnapshot:
    cpu_percent: float
    mem_used_gb: float
    mem_total_gb: float
    mem_percent: float
    disk_used_gb: float
    disk_total_gb: float
    disk_percent: float
    load_avg: str
    uptime_text: str


@dataclass
class ProcessEntry:
    pid: int
    name: str
    state: str
    rss_mb: float
    user: str


class ProcReader:
    """Reads CPU, memory, disk, and process statistics from Linux /proc."""

    def __init__(self) -> None:
        self._prev_total = 0
        self._prev_idle = 0
        self._page_size = os.sysconf("SC_PAGE_SIZE")

    def read_cpu_percent(self) -> float:
        stat_path = Path("/proc/stat")
        if not stat_path.exists():
            return 0.0
        first = stat_path.read_text(encoding="utf-8").splitlines()[0].split()
        values = [int(v) for v in first[1:9]]
        idle = values[3] + values[4]
        total = sum(values)
        delta_total = total - self._prev_total
        delta_idle = idle - self._prev_idle
        self._prev_total = total
        self._prev_idle = idle
        if delta_total <= 0:
            return 0.0
        return max(0.0, min(100.0, 100.0 * (1.0 - delta_idle / delta_total)))

    def read_memory(self) -> tuple[float, float, float]:
        mem_path = Path("/proc/meminfo")
        if not mem_path.exists():
            return 0.0, 0.0, 0.0
        info: dict[str, int] = {}
        for line in mem_path.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 2:
                info[parts[0].rstrip(":")] = int(parts[1])
        total_kb = info.get("MemTotal", 1)
        avail_kb = info.get("MemAvailable", info.get("MemFree", 0))
        used_kb = max(0, total_kb - avail_kb)
        total_gb = total_kb / (1024 * 1024)
        used_gb = used_kb / (1024 * 1024)
        pct = 100.0 * used_kb / total_kb if total_kb else 0.0
        return used_gb, total_gb, pct

    def read_snapshot(self) -> SystemSnapshot:
        cpu = self.read_cpu_percent()
        mem_used, mem_total, mem_pct = self.read_memory()
        usage = shutil.disk_usage("/")
        disk_used = usage.used / (1024 ** 3)
        disk_total = usage.total / (1024 ** 3)
        disk_pct = 100.0 * usage.used / usage.total if usage.total else 0.0

        load_avg = "0.00 0.00 0.00"
        load_path = Path("/proc/loadavg")
        if load_path.exists():
            load_avg = " ".join(load_path.read_text(encoding="utf-8").split()[:3])

        uptime_text = "—"
        up_path = Path("/proc/uptime")
        if up_path.exists():
            seconds = int(float(up_path.read_text(encoding="utf-8").split()[0]))
            days, rem = divmod(seconds, 86400)
            hours, rem = divmod(rem, 3600)
            mins, _ = divmod(rem, 60)
            uptime_text = f"{days}d {hours:02d}h {mins:02d}m" if days else f"{hours}h {mins:02d}m"

        return SystemSnapshot(
            cpu_percent=cpu,
            mem_used_gb=mem_used,
            mem_total_gb=mem_total,
            mem_percent=mem_pct,
            disk_used_gb=disk_used,
            disk_total_gb=disk_total,
            disk_percent=disk_pct,
            load_avg=load_avg,
            uptime_text=uptime_text,
        )

    def read_processes(self, limit: int = 120) -> list[ProcessEntry]:
        proc_root = Path("/proc")
        if not proc_root.exists():
            return []

        import pwd

        entries: list[ProcessEntry] = []
        for entry in proc_root.iterdir():
            if not entry.name.isdigit():
                continue
            status_file = entry / "status"
            try:
                raw = status_file.read_text(encoding="utf-8")
            except OSError:
                continue

            name = entry.name
            state = "?"
            rss_kb = 0
            uid = 0
            for line in raw.splitlines():
                if line.startswith("Name:"):
                    name = line.split(":", 1)[1].strip()
                elif line.startswith("State:"):
                    state = line.split(":", 1)[1].strip().split()[0]
                elif line.startswith("VmRSS:"):
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        rss_kb = int(parts[1])
                elif line.startswith("Uid:"):
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        uid = int(parts[1])

            try:
                user = pwd.getpwuid(uid).pw_name
            except KeyError:
                user = str(uid)

            entries.append(
                ProcessEntry(
                    pid=int(entry.name),
                    name=name,
                    state=state,
                    rss_mb=rss_kb / 1024.0,
                    user=user,
                )
            )

        entries.sort(key=lambda item: item.rss_mb, reverse=True)
        return entries[:limit]
`;

  const windowPy = `"""Main window for ${config.appName}."""

from __future__ import annotations

import csv
import os
import signal
from datetime import datetime
from pathlib import Path

from ${qt.pkg}.QtCore import QTimer, Qt${config.includeSettings ? ', QSettings' : ''}
from ${qt.pkg}.${qt.actionImport} import QAction
from ${qt.pkg}.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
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

from . import __app_name__, __version__
from .proc_reader import ProcReader, ProcessEntry


class MetricCard(QFrame):
    """Compact flat metric card displaying a label, numeric value, and progress bar."""

    def __init__(self, title: str, show_bar: bool = True) -> None:
        super().__init__()
        self.setObjectName("surfaceCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("mutedText")
        layout.addWidget(self.title_label)

        self.value_label = QLabel("—")
        self.value_label.setObjectName("metricValue")
        layout.addWidget(self.value_label)

        self.detail_label = QLabel("")
        self.detail_label.setObjectName("mutedText")
        layout.addWidget(self.detail_label)

        self.bar: QProgressBar | None = None
        if show_bar:
            self.bar = QProgressBar()
            self.bar.setRange(0, 100)
            self.bar.setTextVisible(False)
            layout.addWidget(self.bar)

    def update_metric(self, value: str, detail: str, percent: float | None = None) -> None:
        self.value_label.setText(value)
        self.detail_label.setText(detail)
        if self.bar is not None and percent is not None:
            self.bar.setValue(int(round(percent)))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{__app_name__} — Linux System Monitor")
        self.reader = ProcReader()
        self.processes: list[ProcessEntry] = []
        self._paused = False
${config.includeSettings ? `        self.settings = QSettings("${pyEsc(slug)}", "${pyEsc(config.appName)}")` : ''}

        self._build_menu()
        self._build_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_all)
        self.timer.start(2000)
        self.refresh_all()

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("&File")

        export_action = QAction("Export Snapshot as CSV...", self)
        export_action.triggered.connect(self.export_csv)
        file_menu.addAction(export_action)

        file_menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        view_menu = self.menuBar().addMenu("&View")
        refresh_action = QAction("Refresh Now", self)
        refresh_action.setShortcut("F5")
        refresh_action.triggered.connect(self.refresh_all)
        view_menu.addAction(refresh_action)

        self.pause_action = QAction("Pause Polling", self)
        self.pause_action.setCheckable(True)
        self.pause_action.toggled.connect(self._toggle_pause)
        view_menu.addAction(self.pause_action)

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 18, 20, 14)
        root.setSpacing(16)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("${pyEsc(config.appName)}")
        title.setObjectName("pageTitle")
        subtitle = QLabel(f"Live /proc metrics · v{__version__}")
        subtitle.setObjectName("mutedText")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.clicked.connect(lambda: self.pause_action.toggle())
        header.addWidget(self.pause_btn)

        export_btn = QPushButton("Export CSV")
        export_btn.setObjectName("primaryButton")
        export_btn.clicked.connect(self.export_csv)
        header.addWidget(export_btn)
        root.addLayout(header)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        self.cpu_card = MetricCard("CPU Usage")
        self.mem_card = MetricCard("Memory")
        self.disk_card = MetricCard("Root Disk (/)")
        self.load_card = MetricCard("Load Average", show_bar=False)
        for card in (self.cpu_card, self.mem_card, self.disk_card, self.load_card):
            cards_row.addWidget(card)
        root.addLayout(cards_row)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        section = QLabel("Top Processes by Resident Memory")
        section.setObjectName("sectionTitle")
        toolbar.addWidget(section)
        toolbar.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter by name, PID, or user...")
        self.search_input.setFixedWidth(260)
        self.search_input.textChanged.connect(self._render_table)
        toolbar.addWidget(self.search_input)

        self.term_btn = QPushButton("Send SIGTERM")
        self.term_btn.setObjectName("dangerButton")
        self.term_btn.clicked.connect(self.terminate_selected)
        toolbar.addWidget(self.term_btn)
        root.addLayout(toolbar)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["PID", "Process", "User", "State", "Memory (MB)"])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(${qt.selectRows})
        self.table.setSelectionMode(${qt.singleSelection})
        self.table.setEditTriggers(${qt.noEditTriggers})
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, ${qt.resizeContents})
        header_view.setSectionResizeMode(1, ${qt.resizeStretch})
        header_view.setSectionResizeMode(2, ${qt.resizeContents})
        header_view.setSectionResizeMode(3, ${qt.resizeContents})
        header_view.setSectionResizeMode(4, ${qt.resizeContents})
        root.addWidget(self.table)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready")

    def _toggle_pause(self, paused: bool) -> None:
        self._paused = paused
        self.pause_btn.setText("Resume" if paused else "Pause")
        if paused:
            self.timer.stop()
            self.statusBar().showMessage("Polling paused")
        else:
            self.timer.start(2000)
            self.refresh_all()

    def refresh_all(self) -> None:
        snap = self.reader.read_snapshot()
        self.cpu_card.update_metric(
            f"{snap.cpu_percent:.1f}%",
            f"Uptime {snap.uptime_text}",
            snap.cpu_percent,
        )
        self.mem_card.update_metric(
            f"{snap.mem_percent:.1f}%",
            f"{snap.mem_used_gb:.1f} / {snap.mem_total_gb:.1f} GB",
            snap.mem_percent,
        )
        self.disk_card.update_metric(
            f"{snap.disk_percent:.1f}%",
            f"{snap.disk_used_gb:.1f} / {snap.disk_total_gb:.1f} GB",
            snap.disk_percent,
        )
        self.load_card.update_metric(
            snap.load_avg.split()[0],
            f"1m · 5m · 15m: {snap.load_avg}",
        )
        self.processes = self.reader.read_processes()
        self._render_table()
        stamp = datetime.now().strftime("%H:%M:%S")
        self.statusBar().showMessage(f"Updated {stamp} · {len(self.processes)} processes shown")

    def _render_table(self) -> None:
        query = self.search_input.text().strip().lower()
        rows = [
            proc for proc in self.processes
            if not query
            or query in proc.name.lower()
            or query in proc.user.lower()
            or query in str(proc.pid)
        ]
        self.table.setRowCount(len(rows))
        for idx, proc in enumerate(rows):
            pid_item = QTableWidgetItem(str(proc.pid))
            pid_item.setTextAlignment(${qt.alignRight} | ${qt.alignVCenter})
            name_item = QTableWidgetItem(proc.name)
            user_item = QTableWidgetItem(proc.user)
            state_item = QTableWidgetItem(proc.state)
            mem_item = QTableWidgetItem(f"{proc.rss_mb:.1f}")
            mem_item.setTextAlignment(${qt.alignRight} | ${qt.alignVCenter})

            self.table.setItem(idx, 0, pid_item)
            self.table.setItem(idx, 1, name_item)
            self.table.setItem(idx, 2, user_item)
            self.table.setItem(idx, 3, state_item)
            self.table.setItem(idx, 4, mem_item)

    def terminate_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            self.statusBar().showMessage("Select a process first")
            return
        pid = int(self.table.item(row, 0).text())
        name = self.table.item(row, 1).text()
        reply = QMessageBox.question(
            self,
            "Terminate Process",
            f"Send SIGTERM to {name} (PID {pid})?",
            ${qt.msgYes} | ${qt.msgNo},
            ${qt.msgNo},
        )
        if reply != ${qt.msgYes}:
            return
        try:
            os.kill(pid, signal.SIGTERM)
            self.statusBar().showMessage(f"Sent SIGTERM to {name} ({pid})")
            QTimer.singleShot(500, self.refresh_all)
        except OSError as exc:
            QMessageBox.warning(self, "Permission Denied", str(exc))

    def export_csv(self) -> None:
        default_name = str(Path.home() / f"${slug}-snapshot-{datetime.now().strftime('%Y%m%d-%H%M')}.csv")
        target, _ = QFileDialog.getSaveFileName(self, "Export Process Snapshot", default_name, "CSV Files (*.csv)")
        if not target:
            return
        with open(target, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["pid", "name", "user", "state", "rss_mb"])
            for proc in self.processes:
                writer.writerow([proc.pid, proc.name, proc.user, proc.state, f"{proc.rss_mb:.2f}"])
        self.statusBar().showMessage(f"Exported snapshot to {target}")
${
  config.includeSettings
    ? `
    def closeEvent(self, event) -> None:
        self.settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)`
    : ''
}
`;

  return [
    {
      path: `${slug}/proc_reader.py`,
      language: 'python',
      description: 'Stdlib-only Linux /proc reader for CPU, RAM, disk, load average, and processes.',
      content: procReader,
    },
    {
      path: `${slug}/window.py`,
      language: 'python',
      description: 'Main QMainWindow with metric cards, searchable process table, SIGTERM, and CSV export.',
      content: windowPy,
    },
  ];
}
