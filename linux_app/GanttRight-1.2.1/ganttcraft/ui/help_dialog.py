"""Interactive Help Center dialog with narrative submenus, live search, and .mpp backend status."""

from __future__ import annotations

from typing import Callable, List, Optional, Tuple

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_VERSION
from ..io.mpp import get_mpp_backend_status


GETTING_STARTED_TOPICS: List[dict] = [
    {
        "section_label": "GETTING STARTED",
        "title": "Add a Task, Summary, or Milestone",
        "menu_path": "Task Tab → Tasks & Schedule Groups",
        "btn_label": "Add Task",
        "cmd": "insert_task",
        "narrative": [
            "Every schedule begins by building your work breakdown structure (WBS). You can add standard tasks for "
            "work that takes time, zero-duration milestones to mark key approvals or deliverables, and summary rows "
            "that automatically roll up start date, finish date, duration, and completion percentage from child tasks.",
            "Use Indent and Outdent in the Task tab to organize tasks into nested phases. Whenever you move a task "
            "into or out of a summary group, GanttRight recalculates WBS numbering and summary brackets immediately.",
        ],
        "details_title": "How to work with tasks",
        "details": [
            "Insert a new task or milestone directly from the Task tab on the ribbon.",
            "Edit directly inside the Task Table to rename tasks, change durations, or update % Complete.",
            "Use Indent and Outdent to build multi-level WBS phases and summary rows.",
            "Select any task to edit full details, predecessors, and resources in the Task Information pane.",
        ],
    },
    {
        "section_label": "GETTING STARTED",
        "title": "Import .mpp, MS Project XML, or MPX",
        "menu_path": "File → Open (Ctrl + O)",
        "btn_label": "Open File",
        "cmd": "open",
        "narrative": [
            "Bring existing schedules straight into GanttRight without re-typing tasks or dependencies. The Linux "
            "desktop application includes a built-in pure-Python MPP14+ reader (Project 2010–365) with zero Java or "
            "Node.js required, and also detects optional MPXJ + Java for legacy Project 98–2007 .mpp files.",
            "GanttRight also supports full round-trip MS Project 2007 XML (MSPDI 2007) files and legacy text-delimited "
            "MPX imports so older project archives can be reviewed and saved as modern XML.",
        ],
        "details_title": "What gets imported",
        "details": [
            "Tasks, WBS outline levels, summaries, milestones, and completion percentages.",
            "Predecessor dependencies (FS, SS, FF, SF) with lag or lead time.",
            "Resources, assignments, constraints, constraint dates, and calendar metadata when present.",
            "Saved baselines (Main Baseline + Baselines 1–9) from MS Project XML files.",
        ],
    },
    {
        "section_label": "GETTING STARTED",
        "title": "Customize Colors, Fonts, Columns & Working Time",
        "menu_path": "Project Tab → File Settings",
        "btn_label": "Open File Settings",
        "cmd": "file_settings",
        "narrative": [
            "File Settings puts all visual and calendar controls in one tabbed window. From here you can match company "
            "color palettes, choose readable Task Table fonts, decide which columns appear, pick your global duration "
            "unit, and define realistic working shifts and holiday exceptions.",
            "Visual changes update the live preview inside File Settings before you click OK, and every color field "
            "includes a Theme button so you can revert individual overrides back to the active theme default.",
        ],
        "details_title": "Tabs inside File Settings",
        "details": [
            "Bar Colors & Style: corner radius, bar height, 3D shading, right-side labels, arrow visibility, and colors.",
            "Task Table: font family, font size, row/header colors, alternating shading, and WBS 0 summary row.",
            "Columns & Duration: visible column checkboxes, column order, duration unit (m/h/d/w), and row height.",
            "Working Time: start date, status date, working days/hours, shift windows, and holiday exceptions.",
            "Gantt Display Area: timescale format, zoom slider, gridlines, shading, baseline bars, and dependency arrows.",
        ],
    },
    {
        "section_label": "GETTING STARTED",
        "title": "Capture Main Baseline + Baselines 1–9",
        "menu_path": "Project Tab → Save Baseline",
        "btn_label": "Save Baseline",
        "cmd": "set_baseline",
        "narrative": [
            "A baseline freezes a dated snapshot of your current schedule so you can compare planned dates against "
            "actual progress as the project evolves. GanttRight supports up to 10 independent baseline slots: the Main "
            "Baseline (slot 0) plus numbered Baselines 1 through 9.",
            "When baseline ghost bars are enabled in File Settings, each task bar displays its saved baseline "
            "underneath the live scheduled bar, making schedule slip or acceleration obvious at a glance.",
        ],
        "details_title": "Baseline capabilities",
        "details": [
            "Save a Main Baseline or pick any slot from Baseline 1 through Baseline 9.",
            "Capture the entire project or only the currently selected task.",
            "Each saved baseline records a timestamp so you can track when snapshots were taken.",
            "Toggle baseline ghost bar visibility in File Settings → Gantt Display Area.",
        ],
    },
    {
        "section_label": "GETTING STARTED",
        "title": "Level Overallocated Resources (Grouped Undo)",
        "menu_path": "Resource Tab → Level All",
        "btn_label": "Level Resources",
        "cmd": "level_all",
        "narrative": [
            "When the same resource is assigned to overlapping tasks that exceed their maximum available units, "
            "GanttRight flags an overallocation. Running Level All automatically shifts lower-priority conflicting "
            "tasks forward in time until the resource conflict is resolved.",
            "Every individual delay shift applied during a leveling run is grouped into a single undo entry. Press "
            "Ctrl + Z once—or use Undo History—to reverse the entire leveling run in one step.",
        ],
        "details_title": "Tips for leveling",
        "details": [
            "Assign task Priority (0–1000) in the Task Information pane to influence which tasks delay last.",
            "The entire multi-iteration leveling run appears as one grouped entry in Undo History.",
            "Use Clear Leveling Delays to remove previously applied leveling delays in one grouped undo step.",
        ],
    },
    {
        "section_label": "GETTING STARTED",
        "title": "Toggle Task Information Pane",
        "menu_path": "Task Tab → Information (or top-right × button to close)",
        "btn_label": "Toggle Information Pane",
        "cmd": "inspect_task",
        "narrative": [
            "The right-hand Task Information pane provides tabbed access to General details, Predecessors (5–30 rows), "
            "and Resources (3–30 rows) for the selected task without leaving the Gantt Chart.",
            "Whenever you want more room for the Task Table and timeline, click the small × button at the top-right "
            "corner of the Task Information header to close it immediately.",
        ],
        "details_title": "Opening & closing the pane",
        "details": [
            "Toggle visibility from Task Tab → Information or View Tab → Details Pane.",
            "Close quickly anytime using the × button inside the Task Information header.",
        ],
    },
]

CUSTOMIZATION_TOPICS: List[dict] = [
    {
        "section_label": "CUSTOMIZATIONS GUIDE",
        "title": "Menus, Ribbon Tabs & Quick Access Toolbar",
        "menu_path": "File → Options → Customize Ribbon",
        "btn_label": "Open Customize Ribbon",
        "cmd": "open_options",
        "narrative": [
            "GanttRight lets you tailor the ribbon interface to match your workflow. You can declutter rarely used tabs, "
            "promote your favorite scheduling commands to the top Quick Access Toolbar, and arrange custom tab groups "
            "exactly how you prefer to work.",
            "Visual themes apply across the ribbon, task table, Gantt chart, and inspector panes simultaneously. If you "
            "ever want to start fresh after experimenting with layouts, you can reset the ribbon and toolbar back to "
            "factory defaults in one click.",
        ],
        "details_title": "What you can customize",
        "details": [
            "Show, hide, or reorder built-in ribbon tabs (Task, Resource, Project, View, Report, Help).",
            "Create custom tabs and custom command groups.",
            "Add or remove individual commands and switch buttons between Large and Small icon sizes.",
            "Pin frequently used actions to the Quick Access Toolbar at the top of the window.",
            "Switch between Colorful, Light, and Dark workspace themes.",
            "Press Alt anytime to display KeyTip keyboard badges on tabs and buttons.",
        ],
    },
    {
        "section_label": "CUSTOMIZATIONS GUIDE",
        "title": "Gantt Bar Styles, Shapes & Labels",
        "menu_path": "File Settings → Bar Colors & Style",
        "btn_label": "Open Bar Colors & Style",
        "cmd": "file_settings_bars",
        "narrative": [
            "Control how individual task bars appear across the timeline without changing your underlying schedule data. "
            "A live preview strip at the top of the dialog updates immediately as you adjust shape, height, and shading "
            "so you can see the final look before clicking OK.",
            "Right-side bar labels keep key context visible directly on the chart—such as who owns a task, how long it "
            "takes, or its completion percentage—without requiring you to look back at the Task Table.",
        ],
        "details_title": "What you can customize",
        "details": [
            "Corner Radius (px): dial bars from crisp square corners up to smooth pill-shaped ends.",
            "Bar Height (px): thicken or slim down bars to fit your preferred visual density.",
            "3D Rounded Shading & Sheen: toggle glossy gradient depth and subtle drop shadows on or off.",
            "Right-Side Bar Label: display Task Name, Assigned Resources, Duration, % Complete, or None.",
        ],
    },
    {
        "section_label": "CUSTOMIZATIONS GUIDE",
        "title": "Bar Colors & Theme Fallbacks",
        "menu_path": "File Settings → Bar Colors & Style",
        "btn_label": "Open Bar Colors & Style",
        "cmd": "file_settings_bars",
        "narrative": [
            "Every visual element on the Gantt chart can be assigned its own custom color using the color picker. This "
            "is especially useful when matching corporate branding, improving visual contrast, or making critical-path "
            "items stand out for presentations and exported schedules.",
            "Each color slot supports independent theme fallbacks. If you customize a color and later want it to adapt "
            "automatically when switching between Colorful, Light, and Dark themes, click the Theme button beside that "
            "color to clear the override and restore the active theme default.",
        ],
        "details_title": "What you can customize",
        "details": [
            "Standard Task Bar and Critical Task Bar fills.",
            "Summary / Phase bracket bars and Milestone diamonds.",
            "Task completion Progress Fill overlay.",
            "Standard Dependency Arrows and Critical Path Arrows.",
            "Status Date vertical reference line and Baseline ghost bars.",
            "Per-color Theme reset button to restore automatic theme defaults, plus Reset Defaults for all settings.",
        ],
    },
    {
        "section_label": "CUSTOMIZATIONS GUIDE",
        "title": "Dependency Lines / Arrows Visibility",
        "menu_path": "File Settings → Gantt Display Area (also synced in Bar Colors & Style)",
        "btn_label": "Open Gantt Display Area",
        "cmd": "file_settings_gantt",
        "narrative": [
            "On large or densely linked schedules, dependency arrows can make the timeline feel busy—especially when "
            "reviewing high-level phases or printing reports. You can hide dependency lines and arrows at any time "
            "without deleting any underlying task links.",
            "The toggle is available in both Bar Colors & Style and Gantt Display Area, and both checkboxes stay "
            "automatically synchronized. Toggling the checkbox updates the live bar preview immediately.",
        ],
        "details_title": "What you can customize",
        "details": [
            "Show or hide all predecessor/successor dependency lines and arrowheads in the Gantt chart.",
            "Synced across both File Settings → Bar Colors & Style and File Settings → Gantt Display Area.",
            "Preserves every Finish-to-Start, Start-to-Start, Finish-to-Finish, and Start-to-Finish link.",
            "Live preview updates instantly inside File Settings when toggled.",
        ],
    },
    {
        "section_label": "CUSTOMIZATIONS GUIDE",
        "title": "Task Table Fonts, Row Colors & WBS 0 Summary",
        "menu_path": "File Settings → Task Table",
        "btn_label": "Open Task Table Settings",
        "cmd": "file_settings_task_table",
        "narrative": [
            "Style the left-hand Task Table to maximize readability for long schedules or presentations. You can choose "
            "a different font family, adjust font size, and tune background contrast across headers, primary rows, "
            "alternating rows, and summary rows.",
            "You can also display or hide the top-level Project Summary Task (WBS 0) row, which rolls up overall project "
            "duration, completion percentage, start date, and finish date across all child tasks.",
        ],
        "details_title": "What you can customize",
        "details": [
            "Toggle the top-level Project Summary Task (WBS 0) rollup row.",
            "Enable or disable alternating row shading (kept synced with Gantt Display Area).",
            "Select custom Font Family and Font Size (pt).",
            "Override Text Color, Header Background, and Header Text color.",
            "Set custom Primary Row, Alternate Row, and Summary Row background colors (with Theme fallback buttons).",
        ],
    },
    {
        "section_label": "CUSTOMIZATIONS GUIDE",
        "title": "Columns, Duration Units & Row Height",
        "menu_path": "File Settings → Columns & Duration",
        "btn_label": "Open Columns & Duration",
        "cmd": "file_settings_columns",
        "narrative": [
            "Tailor the exact set of task columns shown in the schedule sheet so your team only sees the data they need. "
            "Columns can be turned on or off individually and reordered up or down to match your reporting convention.",
            "Global duration units immediately recalculate how Duration and Total Slack are displayed across the Task "
            "Table, Task Information pane, and exports—while Row Height keeps both table rows and Gantt bars aligned.",
        ],
        "details_title": "What you can customize",
        "details": [
            "Check or uncheck visible Task Table columns (ID, WBS, Task Name, Duration, % Complete, Predecessors, Start, Finish, Slack, Priority, Resources, Constraint).",
            "Move columns up or down to customize left-to-right order.",
            "Switch global Duration Unit between Minutes (m), Hours (h), Days (d), and Weeks (w).",
            "Adjust shared Table & Gantt Row Height (px).",
        ],
    },
    {
        "section_label": "CUSTOMIZATIONS GUIDE",
        "title": "Working Time, Shifts & Holidays",
        "menu_path": "File Settings → Working Time",
        "btn_label": "Open Working Time",
        "cmd": "edit_calendars",
        "narrative": [
            "The scheduling engine uses your Working Time settings to calculate task start dates, finish dates, "
            "durations, and critical path slack accurately. Defining realistic shift windows and weekends ensures "
            "durations skip non-working time automatically.",
            "You can also record custom holiday exceptions—such as company shutdowns or public holidays—so scheduled "
            "tasks automatically bridge around non-working dates on both the calendar and Gantt shading.",
        ],
        "details_title": "What you can customize",
        "details": [
            "Set Project Start Date and vertical Status Date marker.",
            "Define Hours per Working Day and Days per Working Week.",
            "Check which weekdays are active working days (Mon–Sun).",
            "Configure Morning Shift and Afternoon Shift start/end times.",
            "Add or remove custom Holiday Exception dates.",
        ],
    },
    {
        "section_label": "CUSTOMIZATIONS GUIDE",
        "title": "Task Information Window (Tabs & Quick Close)",
        "menu_path": "Task Tab → Information (or top-right × button to close)",
        "btn_label": "Toggle Task Information Pane",
        "cmd": "toggle_inspector",
        "narrative": [
            "The right-hand Task Information pane gives you structured tabbed access to every detail of the currently "
            "selected task without leaving the Gantt view. Keep it open for rapid schedule editing or dismiss it "
            "whenever you want full-width space for the Task Table and timeline.",
            "When you finish editing a task, click the small × button in the top-right corner of the Task Information "
            "header to close the pane immediately—no need to return to the Task ribbon tab.",
        ],
        "details_title": "What you can customize & manage",
        "details": [
            "General tab: edit Task Name, Duration, Priority, spelled-out Constraint type, Constraint Date (enabled except ASAP/ALAP), and Notes.",
            "Predecessors tab: table starting with 5 rows (up to 30) with ID dropdown, auto-populated Task Name, relationship dropdown (FS/SS/FF/SF), and lag in days.",
            "Resources tab: row-based assignment editor starting with 3 rows (up to 30) with resource picker, allocation units %, and remove buttons.",
            "Quick × button in the top-right header to hide the pane anytime; re-open via Task → Information or View → Details Pane.",
        ],
    },
]

SCHEDULING_TOPICS: List[dict] = [
    {
        "section_label": "SCHEDULING & UNDO",
        "title": "Dependency Types & Lag / Lead (Predecessors Tab)",
        "menu_path": "Task Information → Predecessors Tab",
        "btn_label": "",
        "cmd": "",
        "narrative": [
            "Dependencies define the logical sequence between tasks so the CPM scheduler knows when each task can begin "
            "or finish. Use the Predecessors tab inside Task Information to manage links in a structured table that "
            "starts with 5 visible rows and expands up to 30 predecessors per task.",
            "When selecting a relationship type from the dropdown, GanttRight spells out the full name followed by its "
            "abbreviation in parentheses—while displaying only the compact abbreviation inside the closed cell. Lag "
            "values default to 0d and accept negative (lead), zero, or positive (lag) days.",
        ],
        "details_title": "Supported relationship types",
        "details": [
            "Finish-to-Start (FS): successor begins after the predecessor finishes.",
            "Start-to-Start (SS): successor begins once the predecessor starts.",
            "Finish-to-Finish (FF): successor finishes once the predecessor finishes.",
            "Start-to-Finish (SF): successor cannot finish until the predecessor starts.",
            "Lag / Lead: enter any negative, zero, or positive number of days (e.g., -2d, 0d, 3d).",
        ],
    },
    {
        "section_label": "SCHEDULING & UNDO",
        "title": "Task Constraints & Constraint Date",
        "menu_path": "Task Information → General Tab",
        "btn_label": "",
        "cmd": "",
        "narrative": [
            "Constraints let you anchor a task to a calendar date or control whether it schedules as early or as late "
            "as possible within its dependency network. Every constraint dropdown lists the full spelled-out name "
            "followed by its abbreviation in parentheses.",
            "The Constraint Date field stays grayed out and uneditable whenever As Soon As Possible (ASAP) or As Late "
            "As Possible (ALAP) is selected. Choosing any other constraint type enables the Constraint Date picker.",
        ],
        "details_title": "All 8 constraint types",
        "details": [
            "As Soon As Possible (ASAP) — flexible; Constraint Date disabled.",
            "As Late As Possible (ALAP) — flexible; Constraint Date disabled.",
            "Must Start On (MSO) — pins task start to Constraint Date.",
            "Must Finish On (MFO) — pins task finish to Constraint Date.",
            "Start No Earlier Than (SNET) — prevents starting before Constraint Date.",
            "Start No Later Than (SNLT) — prevents starting after Constraint Date.",
            "Finish No Earlier Than (FNET) — prevents finishing before Constraint Date.",
            "Finish No Later Than (FNLT) — prevents finishing after Constraint Date.",
        ],
    },
    {
        "section_label": "SCHEDULING & UNDO",
        "title": "Grouped Multi-Level Undo for Leveling",
        "menu_path": "Undo History & Ctrl + Z / Ctrl + Y",
        "btn_label": "Open Undo History",
        "cmd": "open_history",
        "narrative": [
            "Complex resource leveling runs can shift many tasks across multiple iterations. Instead of cluttering your "
            "undo stack with dozens of separate delay edits, GanttRight wraps every shift from a single leveling run "
            "inside one grouped CompoundCommand.",
            "Pressing Ctrl + Z once cleanly reverses every shifted task from that run together, and Ctrl + Y reapplies "
            "it. Clearing leveling delays is also grouped into one undoable action.",
        ],
        "details_title": "How grouped undo works",
        "details": [
            "Each Level All run creates one single entry inside Undo History.",
            "Clear Leveling Delays records as a single grouped undo entry.",
            "Changing a constraint type and seeding/clearing its Constraint Date is grouped into one undo step.",
            "Use Undo History on the Help ribbon tab to jump back multiple steps in one click.",
        ],
    },
    {
        "section_label": "SCHEDULING & UNDO",
        "title": "Critical Path & Total Slack",
        "menu_path": "CPM Forward & Backward Pass",
        "btn_label": "",
        "cmd": "",
        "narrative": [
            "Whenever you edit a task duration, link, constraint, or calendar, GanttRight runs a Critical Path Method "
            "(CPM) forward and backward pass across your project. The forward pass determines Early Start and Early "
            "Finish dates; the backward pass computes Late Start and Late Finish dates.",
            "Total Slack (float) is the difference between a task's Late Finish and Early Finish. Tasks with zero total "
            "slack lie directly on the Critical Path—delaying them shifts the overall project finish date.",
        ],
        "details_title": "Key scheduling terms",
        "details": [
            "Early Start / Early Finish: earliest dates a task can occur given predecessors and working time.",
            "Late Start / Late Finish: latest dates a task can occur without delaying the project finish.",
            "Total Slack: buffer time available before a task delays the project finish date.",
            "Critical Task: any task with zero total slack (highlighted when Critical Path is enabled).",
        ],
    },
]

FORMAT_TOPICS: List[dict] = [
    {
        "section_label": "FILE FORMATS & .MPP",
        "title": "Microsoft Project Binary (.mpp) — Import",
        "menu_path": "File → Open (Ctrl + O)",
        "btn_label": "Open .mpp / .xml / .mpx File",
        "cmd": "open",
        "narrative": [
            "The Linux desktop app includes a built-in pure-Python reader that decodes MPP14+ (Project 2010–365) "
            "files natively with zero Java or Node.js required. When optional MPXJ + Java JRE are installed "
            "(pip install mpxj), GanttRight also converts legacy Project 98–2007 .mpp files through its MSPDI 2007 "
            "XML pipeline.",
        ],
        "details_title": "Format details",
        "details": [
            "Direction: Import only.",
            "Native built-in support: Project 2010–365 (MPP14+) with zero external dependencies.",
            "Optional MPXJ support: legacy Project 98–2007 .mpp files.",
        ],
    },
    {
        "section_label": "FILE FORMATS & .MPP",
        "title": "MS Project 2007 XML (mspdi_pj12.xsd) — Import / Export",
        "menu_path": "File → Open / Save (Ctrl + O / Ctrl + S)",
        "btn_label": "Open .mpp / .xml / .mpx File",
        "cmd": "open",
        "narrative": [
            "MS Project 2007 XML (SaveVersion=12) is the recommended round-trip format for sharing schedules between "
            "GanttRight, Microsoft Project, and other scheduling tools. GanttRight enforces strict element ordering "
            "compatible with mspdi_pj12.xsd.",
        ],
        "details_title": "Format details",
        "details": [
            "Direction: Full Import and Export.",
            "Includes synthetic UID 0 project summary task, holiday exceptions, and baselines 0–9.",
            "Stores ISO-8601 durations and tenths-of-minute lag/slack values.",
        ],
    },
    {
        "section_label": "FILE FORMATS & .MPP",
        "title": "Legacy MPX (.mpx) — Import",
        "menu_path": "File → Open (Ctrl + O)",
        "btn_label": "Open .mpp / .xml / .mpx File",
        "cmd": "open",
        "narrative": [
            "Legacy Microsoft Project Exchange (.mpx) files store project data in plain text-delimited records. "
            "GanttRight imports them directly and schedules every loaded task so older archives can be reviewed "
            "and saved as modern MS Project XML.",
        ],
        "details_title": "Format details",
        "details": [
            "Direction: Import only.",
            "Parses record types 30 (project), 50 (resources), 70 (tasks), and 75 (assignments).",
        ],
    },
    {
        "section_label": "FILE FORMATS & .MPP",
        "title": "CSV (.csv) & PDF (.pdf) — Export",
        "menu_path": "Report Tab → Export CSV / Export PDF",
        "btn_label": "",
        "cmd": "",
        "narrative": [
            "Export schedules to CSV for spreadsheet analysis or PDF for print-ready summaries. CSV export dynamically "
            "includes every populated Task Sheet column while respecting your configured duration unit, and PDF export "
            "renders report summaries directly through Qt QPrinter.",
        ],
        "details_title": "Format details",
        "details": [
            "Direction: Export only.",
            "CSV dynamically exports all populated columns with RFC-4180 escaping.",
            "PDF export uses Qt QPrinter for crisp desktop output.",
        ],
    },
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
    """Searchable native Help Center dialog with titles-only menus and Narrative Help submenus."""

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
        self.resize(840, 580)
        self._on_command = on_command
        self._undo_history = list(undo_history or [])
        self._redo_history = list(redo_history or [])
        self._on_undo_steps = on_undo_steps

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        self._root_stack = QStackedWidget()
        root.addWidget(self._root_stack, 1)

        # Page 0: Help Center Main Menu
        main_page = QWidget()
        main_layout = QVBoxLayout(main_page)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(10)

        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title = QLabel(f"{APP_NAME} Interactive Help Center")
        title.setStyleSheet("font-size: 15px; font-weight: 700;")
        subtitle = QLabel(
            f"v{APP_VERSION} (in progress · latest baseline v1.1.0) · Press F1 anytime"
        )
        subtitle.setStyleSheet("color: #6B7280; font-size: 11px;")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col, 1)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search bars, colors, mpp, undo...")
        self.search_input.setFixedWidth(250)
        self.search_input.textChanged.connect(self._apply_filter)
        header.addWidget(self.search_input)
        main_layout.addLayout(header)

        body = QHBoxLayout()
        self.nav = QListWidget()
        self.nav.setFixedWidth(185)
        for label in (
            "Getting Started",
            "Customizations",
            "Keyboard Shortcuts",
            "Scheduling & Undo",
            "File Formats & .mpp",
            f"Undo History ({len(self._undo_history)})",
            "About This Release",
            "Feedback",
        ):
            self.nav.addItem(QListWidgetItem(label))
        self.nav.currentRowChanged.connect(self._on_nav_changed)
        body.addWidget(self.nav)

        self.pages = QStackedWidget()
        self.pages.addWidget(
            self._build_topic_list(
                "Getting Started",
                "Select a topic to read how it works and jump directly to that workflow when available.",
                GETTING_STARTED_TOPICS,
            )
        )
        self.pages.addWidget(
            self._build_topic_list(
                "Customizations Guide",
                "Select a customization area to read what can be configured and open its menu.",
                CUSTOMIZATION_TOPICS,
            )
        )
        self.pages.addWidget(self._build_shortcuts())
        self.pages.addWidget(
            self._build_topic_list(
                "Scheduling Engine & Grouped Leveling Undo",
                "Select a scheduling topic to read how dependencies, constraints, critical path, and grouped undo work.",
                SCHEDULING_TOPICS,
            )
        )
        self.pages.addWidget(self._build_formats())
        self.pages.addWidget(self._build_history())
        self.pages.addWidget(self._build_about_release())
        self.pages.addWidget(self._build_feedback())
        body.addWidget(self.pages, 1)
        main_layout.addLayout(body, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        main_layout.addLayout(footer)

        self._root_stack.addWidget(main_page)

        # Page 1: Narrative Help Submenu
        self._narrative_page = self._build_narrative_submenu()
        self._root_stack.addWidget(self._narrative_page)

        self.nav.setCurrentRow(max(0, min(initial_page, self.pages.count() - 1)))

    def _on_nav_changed(self, row: int) -> None:
        if 0 <= row < self.pages.count():
            self.pages.setCurrentIndex(row)

    def _apply_filter(self, text: str) -> None:
        q = text.strip().lower()
        if not q:
            return
        if any(
            k in q
            for k in (
                "custom", "menu", "ribbon", "bar", "color", "colour", "arrow", "line",
                "font", "column", "unit", "radius", "3d", "sheen", "theme", "holiday",
                "shift", "working", "calendar", "row height", "close", "connector",
            )
        ):
            self.nav.setCurrentRow(1)
        elif any(k in q for k in ("mpp", "xml", "mpx", "csv", "pdf", "import", "export", "format")):
            self.nav.setCurrentRow(4)
        elif any(k in q for k in ("key", "shortcut", "ctrl", "alt", "f1")):
            self.nav.setCurrentRow(2)
        elif any(k in q for k in ("history", "undo stack", "redo")):
            self.nav.setCurrentRow(5)
        elif any(k in q for k in ("level", "undo", "slack", "critical", "constraint", "fs", "ss")):
            self.nav.setCurrentRow(3)
        elif any(k in q for k in ("feedback", "idea", "bug", "fix", "github", "discussion", "comment")):
            self.nav.setCurrentRow(7)
        elif any(k in q for k in ("about", "release", "1.0", "1.1", "1.2", "baseline", "new")):
            self.nav.setCurrentRow(6)
        else:
            self.nav.setCurrentRow(0)

    def _trigger(self, cmd: str) -> None:
        if cmd and self._on_command is not None:
            self.accept()
            self._on_command(cmd)

    def _build_topic_list(
        self,
        heading: str,
        subtitle: str,
        topics: List[dict],
        header_note: str = "",
    ) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(2, 2, 8, 6)
        layout.setSpacing(6)

        intro = QLabel(f"<b>{heading}</b><br><span style='color:#6B7280; font-size:11px;'>{subtitle}</span>")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        if header_note:
            note = QLabel(header_note)
            note.setWordWrap(True)
            note.setStyleSheet(
                "background-color: #F3F4F6; color: #374151; font-size: 11px; "
                "padding: 8px 10px; border: 1px solid #E5E7EB; border-radius: 5px;"
            )
            layout.addWidget(note)

        for topic in topics:
            btn = QPushButton(f"{topic['title']}   ›")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { text-align: left; padding: 10px 14px; font-weight: 600; "
                "border: 1px solid #D1D5DB; border-radius: 6px; }"
                "QPushButton:hover { border-color: #1D6F42; }"
            )
            btn.clicked.connect(lambda _=False, t=topic: self._open_narrative(t))
            layout.addWidget(btn)
        layout.addStretch(1)
        scroll.setWidget(w)
        return scroll

    def _build_formats(self) -> QWidget:
        status = get_mpp_backend_status()
        return self._build_topic_list(
            "Supported File Formats",
            "Select a file format to read import/export details and supported features.",
            FORMAT_TOPICS,
            header_note=f"<b>Local .mpp Backend Status:</b> {status.summary()}",
        )

    def _build_narrative_submenu(self) -> QWidget:
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(12)

        top_bar = QHBoxLayout()
        back_top_btn = QPushButton("← Back to Help Center")
        back_top_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        back_top_btn.clicked.connect(self._back_to_main_menu)
        top_bar.addWidget(back_top_btn)
        top_bar.addStretch(1)
        close_top_btn = QPushButton("Close")
        close_top_btn.clicked.connect(self.accept)
        top_bar.addWidget(close_top_btn)
        outer.addLayout(top_bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(8, 4, 8, 8)
        body.setSpacing(10)

        self._narr_kicker = QLabel("NARRATIVE HELP")
        self._narr_kicker.setStyleSheet("font-size: 10px; font-weight: 700; color: #1D6F42;")
        body.addWidget(self._narr_kicker)

        self._narr_title = QLabel("")
        self._narr_title.setWordWrap(True)
        self._narr_title.setStyleSheet("font-size: 17px; font-weight: 700;")
        body.addWidget(self._narr_title)

        self._narr_path = QLabel("")
        self._narr_path.setWordWrap(True)
        self._narr_path.setStyleSheet("font-size: 11px; color: #6B7280;")
        body.addWidget(self._narr_path)

        self._narr_body = QLabel("")
        self._narr_body.setWordWrap(True)
        self._narr_body.setStyleSheet("font-size: 12px; line-height: 1.5;")
        body.addWidget(self._narr_body)

        self._narr_details_hdr = QLabel("")
        self._narr_details_hdr.setStyleSheet("font-size: 12px; font-weight: 700; margin-top: 4px;")
        body.addWidget(self._narr_details_hdr)

        self._narr_options = QLabel("")
        self._narr_options.setWordWrap(True)
        self._narr_options.setStyleSheet("font-size: 12px; color: #374151;")
        body.addWidget(self._narr_options)

        body.addStretch(1)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        footer = QHBoxLayout()
        back_btm_btn = QPushButton("← Back to Help Center")
        back_btm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        back_btm_btn.clicked.connect(self._back_to_main_menu)
        footer.addWidget(back_btm_btn)
        footer.addStretch(1)
        self._narr_action_btn = QPushButton("Open Settings →")
        self._narr_action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._narr_action_btn.setStyleSheet(
            "QPushButton { background-color: #1D6F42; color: #FFFFFF; font-weight: 600; "
            "padding: 7px 14px; border-radius: 5px; border: none; }"
            "QPushButton:hover { background-color: #165934; }"
        )
        self._narr_action_cmd = ""
        self._narr_action_btn.clicked.connect(lambda: self._trigger(self._narr_action_cmd))
        footer.addWidget(self._narr_action_btn)
        outer.addLayout(footer)
        return w

    def _open_narrative(self, topic: dict) -> None:
        self._narr_kicker.setText(f"{topic.get('section_label', 'HELP')} · NARRATIVE HELP")
        self._narr_title.setText(str(topic["title"]))
        menu_path = str(topic.get("menu_path", ""))
        self._narr_path.setVisible(bool(menu_path))
        if menu_path:
            self._narr_path.setText(f"Where to find it: <b>{menu_path}</b>")
        paragraphs = "".join(f"<p style='margin-bottom:8px;'>{p}</p>" for p in topic["narrative"])
        self._narr_body.setText(paragraphs)
        self._narr_details_hdr.setText(str(topic.get("details_title", "Details")))
        bullets = "".join(f"<li style='margin-bottom:4px;'>{o}</li>" for o in topic["details"])
        self._narr_options.setText(f"<ul style='margin-top:2px; margin-left:16px;'>{bullets}</ul>")

        cmd = str(topic.get("cmd", ""))
        btn_label = str(topic.get("btn_label", ""))
        self._narr_action_cmd = cmd
        has_action = bool(cmd and btn_label)
        self._narr_action_btn.setVisible(has_action)
        if has_action:
            self._narr_action_btn.setText(f"{btn_label} →")
        self._root_stack.setCurrentIndex(1)

    def _back_to_main_menu(self) -> None:
        self._root_stack.setCurrentIndex(0)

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

    def _build_about_release(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(4, 2, 10, 8)
        layout.setSpacing(10)

        kicker = QLabel("ABOUT THIS RELEASE")
        kicker.setStyleSheet("font-size: 10px; font-weight: 700; color: #1D6F42;")
        layout.addWidget(kicker)

        heading = QLabel(f"{APP_NAME} {APP_VERSION} (In Progress — Not Yet Baselined)")
        heading.setStyleSheet("font-size: 16px; font-weight: 700;")
        layout.addWidget(heading)

        sub = QLabel("Compared against the previous baselined release: GanttRight 1.1 (v1.1.0)")
        sub.setStyleSheet("color: #6B7280; font-size: 11px;")
        layout.addWidget(sub)

        narrative = QLabel(
            "<p style='margin-bottom:8px;'>GanttRight 1.2.1 focuses on making application help, visual customization "
            "discovery, and daily workspace navigation clearer and faster—building directly on the scheduling and Task "
            "Information improvements introduced in GanttRight 1.1.</p>"
            "<p style='margin-bottom:8px;'>The Help ribbon tab has been streamlined down to three equal-sized large "
            "controls—<b>Help Center</b>, <b>Undo History</b>, and <b>About</b>—removing the extra Customizations and "
            "Shortcuts buttons from the ribbon while keeping every topic inside the Help Center. Across Getting Started, "
            "Customizations, Scheduling &amp; Undo, and File Formats, each menu now presents a clean list of topics that "
            "opens a dedicated Narrative Help submenu with full explanations, a link directly to the matching menu when "
            "applicable, and a Back button to return to the Help Center main menu.</p>"
        )
        narrative.setWordWrap(True)
        narrative.setStyleSheet("font-size: 12px;")
        layout.addWidget(narrative)

        changes_hdr = QLabel("<b>What Is New in 1.2.1 Over 1.1</b>")
        changes_hdr.setStyleSheet("font-size: 12px;")
        layout.addWidget(changes_hdr)

        changes = QLabel(
            "<ul style='margin-left:16px;'>"
            "<li style='margin-bottom:4px;'><b>Streamlined Help Ribbon Tab:</b> displays only three matching large "
            "buttons—Help Center, Undo History, and About (also normalized for saved config files).</li>"
            "<li style='margin-bottom:4px;'><b>Narrative Help Submenus:</b> Getting Started, Customizations, Scheduling "
            "&amp; Undo, and File Formats now show clean topic lists that open dedicated narrative screens with direct "
            "menu links (where applicable) and Back to Help Center buttons.</li>"
            "<li style='margin-bottom:4px;'><b>Dedicated Customizations Guide:</b> explains menus &amp; ribbon "
            "customization, Gantt bar styles, bar colors &amp; theme fallbacks, dependency arrow visibility, Task Table "
            "fonts/colors &amp; WBS 0 summary row, columns/duration units/row height, working time &amp; holidays, and "
            "the Task Information pane.</li>"
            "<li style='margin-bottom:4px;'><b>Synced Dependency Lines / Arrows Toggle:</b> File Settings now surfaces "
            "a clearly labeled “Show dependency lines / arrows in Gantt chart” checkbox in both Bar Colors &amp; Style "
            "and Gantt Display Area, updating the live bar preview immediately.</li>"
            "<li style='margin-bottom:4px;'><b>Task Information Quick Close:</b> added a compact × close button in the "
            "top-right header of the Task Information pane so it can be dismissed without switching to the Task tab.</li>"
            "<li style='margin-bottom:4px;'><b>About This Release Page:</b> replaced the Release Roadmap tab with this "
            "full narrative summary of what the current release introduces over version 1.1.</li>"
            "<li style='margin-bottom:4px;'><b>Feedback Menu Item:</b> added a dedicated Feedback page with a product "
            "overview and direct links to GitHub Discussions for New Ideas and Bugs &amp; Fixes.</li>"
            "<li style='margin-bottom:4px;'><b>Linux Desktop Startup &amp; Sample Schedule:</b> added a 6-second "
            "GanttRight splash screen matching the logo color, switched startup and File → New to open a blank "
            "schedule, and bundled <code>samples/sample_schedule.xml</code> for optional import.</li>"
            "</ul>"
        )
        changes.setWordWrap(True)
        changes.setStyleSheet("font-size: 12px; color: #374151;")
        layout.addWidget(changes)

        baseline_note = QLabel(
            "<b>Note on baseline status:</b> GanttRight 1.2.1 is currently in progress and has not yet been baselined. "
            "GanttRight 1.1 (v1.1.0)—which introduced direct binary .mpp import, spelled-out constraints with Constraint "
            "Date toggling, tabbed Task Information (Predecessors 5–30 rows and Resources 3–30 rows), and grouped "
            "leveling undo—remains the latest baselined release and download bundle until you choose to baseline 1.2.1."
        )
        baseline_note.setWordWrap(True)
        baseline_note.setStyleSheet("font-size: 11px; color: #6B7280;")
        layout.addWidget(baseline_note)

        layout.addStretch(1)
        scroll.setWidget(w)
        return scroll

    def _build_feedback(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(4, 2, 10, 8)
        layout.setSpacing(12)

        kicker = QLabel("FEEDBACK")
        kicker.setStyleSheet("font-size: 10px; font-weight: 700; color: #1D6F42;")
        layout.addWidget(kicker)

        heading = QLabel("Share Your Feedback on GanttRight")
        heading.setStyleSheet("font-size: 16px; font-weight: 700;")
        layout.addWidget(heading)

        thanks = QLabel(
            "Thank you for trying <b>GanttRight</b>! Your time, real-world testing, and feedback help shape every "
            "release and keep the app practical, dependable, and easy to use."
        )
        thanks.setWordWrap(True)
        thanks.setStyleSheet("font-size: 12px;")
        layout.addWidget(thanks)

        overview = QLabel(
            "GanttRight is a clean-room project management and Critical Path Method (CPM) scheduling workbench "
            "available on both the Web and Linux Desktop. It lets you plan WBS hierarchies, manage dependencies and "
            "constraints, track baselines, level overallocated resources with grouped undo, customize the Gantt view, "
            "and import/export schedules including Microsoft Project (.mpp) and MS Project XML."
        )
        overview.setWordWrap(True)
        overview.setStyleSheet("font-size: 12px; color: #4B5563;")
        layout.addWidget(overview)

        links = (
            (
                "New Ideas & Feature Requests",
                "Have an idea for a new feature, customization, or workflow improvement? Share it on GitHub Discussions.",
                "https://github.com/aagront-glitch/GanttRight/discussions/2",
                "Submit New Idea →",
            ),
            (
                "Bugs or Requested Fixes",
                "Found unexpected behavior, a display glitch, or an import/export issue? Let us know so we can investigate and fix it.",
                "https://github.com/aagront-glitch/GanttRight/discussions/3",
                "Report Bug / Fix →",
            ),
        )
        for title_text, desc_text, url, btn_text in links:
            card = QWidget()
            card.setStyleSheet(
                "QWidget#feedbackCard { background-color: #F3F4F6; border: 1px solid #D1D5DB; border-radius: 6px; }"
            )
            card.setObjectName("feedbackCard")
            row = QHBoxLayout(card)
            row.setContentsMargins(14, 12, 14, 12)
            row.setSpacing(12)

            col = QVBoxLayout()
            col.setSpacing(3)
            t_lbl = QLabel(f"<b>{title_text}</b>")
            t_lbl.setStyleSheet("font-size: 12px; background: transparent; border: none;")
            d_lbl = QLabel(desc_text)
            d_lbl.setWordWrap(True)
            d_lbl.setStyleSheet("font-size: 11px; color: #4B5563; background: transparent; border: none;")
            u_lbl = QLabel(f"<a href='{url}' style='color:#1D6F42;'>{url}</a>")
            u_lbl.setOpenExternalLinks(True)
            u_lbl.setWordWrap(True)
            u_lbl.setStyleSheet("font-size: 11px; background: transparent; border: none;")
            col.addWidget(t_lbl)
            col.addWidget(d_lbl)
            col.addWidget(u_lbl)
            row.addLayout(col, 1)

            btn = QPushButton(btn_text)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background-color: #1D6F42; color: #FFFFFF; font-weight: 600; "
                "padding: 7px 14px; border-radius: 5px; border: none; }"
                "QPushButton:hover { background-color: #165934; }"
            )
            btn.clicked.connect(lambda _=False, target=url: QDesktopServices.openUrl(QUrl(target)))
            row.addWidget(btn, 0, Qt.AlignmentFlag.AlignVCenter)
            layout.addWidget(card)

        layout.addStretch(1)
        scroll.setWidget(w)
        return scroll

