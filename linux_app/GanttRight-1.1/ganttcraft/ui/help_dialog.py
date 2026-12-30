"""Interactive Help Center dialog with live search, action shortcuts, and .mpp backend status."""

from __future__ import annotations

from typing import Callable, List, Optional, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

from .. import APP_NAME, APP_VERSION
from ..io.mpp import get_mpp_backend_status


QUICK_START_ITEMS: List[Tuple[str, str, str, str]] = [
    (
        "Add tasks, summaries & milestones",
        "Insert tasks from the Task tab and organize WBS hierarchy with Indent / Outdent.",
        "Add Task",
        "insert_task",
    ),
    (
        "Import .mpp, MS Project XML, or MPX",
        "Open binary .mpp (Project 2010–365 natively, zero Java; Project 98–2007 with optional MPXJ), MSPDI 2007 .xml, or legacy .mpx files.",
        "Open File",
        "open",
    ),
    (
        "Customize colors, fonts & working time",
        "Change Gantt bar colors, 3D shading, Task Table fonts, columns, duration unit, and shifts.",
        "File Settings",
        "file_settings",
    ),
    (
        "Save Main Baseline + Baselines 1–9",
        "Capture up to 10 dated baselines across the entire project or selected tasks.",
        "Save Baseline",
        "set_baseline",
    ),
    (
        "Run resource leveling (grouped undo)",
        "Automatically delay conflicting lower-priority tasks. Press Ctrl+Z once to undo the entire run.",
        "Level Resources",
        "level_all",
    ),
    (
        "Toggle Task Information pane",
        "Show or hide the right-side Task Information inspector from the Information button.",
        "Information",
        "inspect_task",
    ),
]

SHORTCUT_ROWS: List[Tuple[str, str]] = [
    ("F1", "Open the interactive Help Center"),
    ("Ctrl + Z", "Undo last edit or entire grouped leveling run"),
    ("Ctrl + Y", "Redo last undone edit or leveling run"),
    ("Ctrl + S", "Save MS Project XML (MSPDI 2007)"),
    ("Ctrl + O", "Open .xml, .mpp, or .mpx file"),
    ("Alt", "Toggle ribbon KeyTips badges"),
]


class HelpDialog(QDialog):
    """Searchable native Help Center dialog wired to main-window commands."""

    def __init__(
        self,
        parent: QWidget,
        on_command: Optional[Callable[[str], None]] = None,
        undo_history: Optional[List[str]] = None,
        redo_history: Optional[List[str]] = None,
        on_undo_steps: Optional[Callable[[int], None]] = None,
        initial_page: int = 0,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION} — Interactive Help Center")
        self.resize(820, 560)
        self._on_command = on_command
        self._undo_history = list(undo_history or [])
        self._redo_history = list(redo_history or [])
        self._on_undo_steps = on_undo_steps

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Header + Search
        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title = QLabel(f"{APP_NAME} Interactive Help Center")
        title.setStyleSheet("font-size: 15px; font-weight: 700;")
        subtitle = QLabel(f"Version {APP_VERSION} · Press F1 anytime · Click action buttons to jump straight to features")
        subtitle.setStyleSheet("color: #6B7280; font-size: 11px;")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col, 1)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter topics (e.g. mpp, undo, xml)...")
        self.search_input.setFixedWidth(250)
        self.search_input.textChanged.connect(self._apply_filter)
        header.addWidget(self.search_input)
        root.addLayout(header)

        # Split body
        body = QHBoxLayout()
        self.nav = QListWidget()
        self.nav.setFixedWidth(185)
        for label in (
            "Getting Started",
            "Keyboard Shortcuts",
            "Scheduling & Undo",
            "File Formats & .mpp",
            f"Undo History ({len(self._undo_history)})",
            "Release Roadmap",
        ):
            self.nav.addItem(QListWidgetItem(label))
        self.nav.currentRowChanged.connect(self._on_nav_changed)
        body.addWidget(self.nav)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_quick_start())
        self.pages.addWidget(self._build_shortcuts())
        self.pages.addWidget(self._build_scheduling())
        self.pages.addWidget(self._build_formats())
        self.pages.addWidget(self._build_history())
        self.pages.addWidget(self._build_roadmap())
        body.addWidget(self.pages, 1)
        root.addLayout(body, 1)

        # Footer
        footer = QHBoxLayout()
        footer.addStretch(1)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        root.addLayout(footer)

        self._search_cards: List[Tuple[str, QWidget]] = []
        self._collect_searchable()
        self.nav.setCurrentRow(max(0, min(initial_page, self.pages.count() - 1)))

    def _collect_searchable(self) -> None:
        pass

    def _on_nav_changed(self, row: int) -> None:
        if 0 <= row < self.pages.count():
            self.pages.setCurrentIndex(row)

    def _apply_filter(self, text: str) -> None:
        q = text.strip().lower()
        if not q:
            return
        if any(k in q for k in ("mpp", "xml", "mpx", "csv", "pdf", "import", "export")):
            self.nav.setCurrentRow(3)
        elif any(k in q for k in ("key", "shortcut", "ctrl", "alt", "f1")):
            self.nav.setCurrentRow(1)
        elif any(k in q for k in ("history", "undo stack", "redo")):
            self.nav.setCurrentRow(4)
        elif any(k in q for k in ("level", "undo", "slack", "critical", "constraint", "fs", "ss")):
            self.nav.setCurrentRow(2)
        elif any(k in q for k in ("road", "1.0", "1.1", "1.2", "custom")):
            self.nav.setCurrentRow(5)
        else:
            self.nav.setCurrentRow(0)

    def _trigger(self, cmd: str) -> None:
        if self._on_command is not None:
            self.accept()
            self._on_command(cmd)

    def _build_quick_start(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(8)
        intro = QLabel("<b>Quick-Start Guide</b> — jump directly to common actions:")
        layout.addWidget(intro)
        for title, desc, btn_label, cmd in QUICK_START_ITEMS:
            row = QHBoxLayout()
            col = QVBoxLayout()
            t_lbl = QLabel(f"<b>{title}</b>")
            d_lbl = QLabel(desc)
            d_lbl.setWordWrap(True)
            d_lbl.setStyleSheet("color: #5B6470; font-size: 11px;")
            col.addWidget(t_lbl)
            col.addWidget(d_lbl)
            row.addLayout(col, 1)
            btn = QPushButton(btn_label)
            btn.clicked.connect(lambda _=False, c=cmd: self._trigger(c))
            row.addWidget(btn)
            layout.addLayout(row)
        layout.addStretch(1)
        return w

    def _build_shortcuts(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.addWidget(QLabel("<b>Keyboard Shortcuts</b>"))
        table = QTableWidget(len(SHORTCUT_ROWS), 2)
        table.setHorizontalHeaderLabels(["Shortcut", "Action"])
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for r, (keys, desc) in enumerate(SHORTCUT_ROWS):
            k_item = QTableWidgetItem(keys)
            f = k_item.font()
            f.setBold(True)
            k_item.setFont(f)
            table.setItem(r, 0, k_item)
            table.setItem(r, 1, QTableWidgetItem(desc))
        layout.addWidget(table, 1)
        return w

    def _build_scheduling(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(10)
        for heading, text in (
            (
                "Dependencies & Lag / Lead (Predecessors Tab)",
                "Use the Predecessors tab table (5 initial rows, up to 30) to select a task ID, auto-populate "
                "Task Name, choose Finish-to-Start (FS), Start-to-Start (SS), Finish-to-Finish (FF), or "
                "Start-to-Finish (SF), and enter negative, zero, or positive lag days (default 0d).",
            ),
            (
                "Task Constraints & Constraint Date",
                "Supports As Soon As Possible (ASAP), As Late As Possible (ALAP), Must Start On (MSO), "
                "Must Finish On (MFO), Start No Earlier Than (SNET), Start No Later Than (SNLT), "
                "Finish No Earlier Than (FNET), and Finish No Later Than (FNLT). Constraint Date is disabled "
                "for ASAP/ALAP and editable for all other constraint types.",
            ),
            (
                "Grouped Multi-Level Undo for Leveling",
                "Every delay shift applied during a complex resource leveling run is wrapped inside a single "
                "CompoundCommand. Pressing Ctrl+Z once cleanly reverses all shifts from that run together, and "
                "Clear Leveling Delays is also a single grouped undo entry.",
            ),
            (
                "Critical Path & Total Slack",
                "Tasks with zero total slack are highlighted on the Critical Path because delaying them shifts "
                "the project finish date.",
            ),
        ):
            lbl = QLabel(f"<b>{heading}</b><br><span style='color:#5B6470;'>{text}</span>")
            lbl.setWordWrap(True)
            layout.addWidget(lbl)
        layout.addStretch(1)
        return w

    def _build_formats(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(10)
        status = get_mpp_backend_status()
        status_lbl = QLabel(f"<b>Local .mpp Backend Status:</b><br>{status.summary()}")
        status_lbl.setWordWrap(True)
        layout.addWidget(status_lbl)

        for heading, text in (
            (
                "Microsoft Project Binary (.mpp) — Import",
                "Built-in pure-Python reader decodes MPP14+ (Project 2010–365) natively with zero Java or Node.js "
                "required. When optional MPXJ + Java JRE are installed (pip install mpxj), GanttRight also converts "
                "legacy Project 98–2007 .mpp files through the MSPDI 2007 XML pipeline.",
            ),
            (
                "MS Project 2007 XML (mspdi_pj12.xsd) — Import / Export",
                "Strict element ordering, SaveVersion=12, synthetic UID 0 project summary task, holiday "
                "exceptions, baselines 0–9, ISO-8601 durations, and tenths-of-minute lag/slack.",
            ),
            (
                "Legacy MPX (.mpx) — Import",
                "Parses text-delimited records 30 (project), 50 (resources), 70 (tasks), and 75 (assignments).",
            ),
            (
                "CSV (.csv) & PDF (.pdf) — Export",
                "CSV dynamically exports every populated Task Sheet column. PDF exports via Qt QPrinter.",
            ),
        ):
            lbl = QLabel(f"<b>{heading}</b><br><span style='color:#5B6470;'>{text}</span>")
            lbl.setWordWrap(True)
            layout.addWidget(lbl)

        open_btn = QPushButton("Open .mpp / .xml / .mpx File...")
        open_btn.clicked.connect(lambda: self._trigger("open"))
        layout.addWidget(open_btn, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        return w

    def _build_history(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.addWidget(QLabel("<b>Undo Stack</b> (grouped leveling runs appear as one entry)"))
        if not self._undo_history:
            layout.addWidget(QLabel("No edits recorded yet."))
        else:
            for idx, desc in enumerate(self._undo_history):
                row = QHBoxLayout()
                row.addWidget(QLabel(f"{idx + 1}. {desc}"), 1)
                btn = QPushButton("Undo Here" if idx == 0 else f"Undo {idx + 1}")
                btn.clicked.connect(lambda _=False, n=idx + 1: self._undo_to(n))
                row.addWidget(btn)
                layout.addLayout(row)
        if self._redo_history:
            layout.addWidget(QLabel("<b>Redo Stack</b>"))
            for desc in self._redo_history:
                lbl = QLabel(f"• {desc}")
                lbl.setStyleSheet("color: #6B7280;")
                layout.addWidget(lbl)
        layout.addStretch(1)
        return w

    def _undo_to(self, count: int) -> None:
        if self._on_undo_steps is not None:
            self._on_undo_steps(count)
        self.accept()

    def _build_roadmap(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(10)
        for heading, text in (
            (
                "GanttRight 1.1 (Latest Baselined Release)",
                "Direct binary .mpp import on both Web & Linux (native zero-Java MPP14+ reader + optional MPXJ for "
                "Project 98–2007), spelled-out task constraints with Constraint Date toggling, tabbed Task Information "
                "(General, Predecessors table 5–30 rows, Resources rows 3–30 rows), multi-level grouped undo for "
                "complex leveling runs, and this interactive Help Center.",
            ),
            (
                "GanttRight 1.0 (Previous Baselined Release)",
                "Core CPM scheduler, Fluent ribbon, File Settings, Main + 9 Baselines, Task Information "
                "inspector, MS Project 2007 XML, dynamic CSV export, and AppImage packaging.",
            ),
            (
                "GanttRight 1.2 (Next Planned: 1.2.1, 1.2.2, ...)",
                "Interactive drag-resizing of task bar duration edges and incremental custom columns/fields "
                "for tasks rolled out across sub-builds (1.2.1, 1.2.2, etc.).",
            ),
        ):
            lbl = QLabel(f"<b>{heading}</b><br><span style='color:#5B6470;'>{text}</span>")
            lbl.setWordWrap(True)
            layout.addWidget(lbl)
        layout.addStretch(1)
        return w
