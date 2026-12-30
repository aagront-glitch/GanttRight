import { useMemo, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  ChevronRight,
  Compass,
  ExternalLink,
  FileSpreadsheet,
  History,
  Info,
  Keyboard,
  Layers,
  MessageSquare,
  Search,
  SlidersHorizontal,
  X,
} from 'lucide-react';
import type { ThemeTokens } from '../../ganttcraft/types';

export type HelpSectionId =
  | 'start'
  | 'customizations'
  | 'shortcuts'
  | 'scheduling'
  | 'formats'
  | 'history'
  | 'about'
  | 'feedback';

interface HelpPanelProps {
  initialSection?: HelpSectionId;
  tokens: ThemeTokens;
  undoHistory: string[];
  redoHistory: string[];
  onClose: () => void;
  onAction: (action: string) => void;
  onUndoSteps: (count: number) => void;
}

interface NarrativeTopic {
  id: string;
  section: 'start' | 'customizations' | 'scheduling' | 'formats';
  sectionLabel: string;
  title: string;
  subtitle?: string;
  keywords: string;
  narrative: string[];
  detailsTitle: string;
  details: string[];
  actionLabel?: string;
  actionId?: string;
}

const GETTING_STARTED_TOPICS: NarrativeTopic[] = [
  {
    id: 'step_add',
    section: 'start',
    sectionLabel: 'Getting Started',
    title: 'Add a Task, Summary, or Milestone',
    subtitle: 'Task Tab → Tasks & Schedule Groups',
    keywords: 'task milestone summary wbs indent outdent insert add hierarchy',
    narrative: [
      'Every schedule begins by building your work breakdown structure (WBS). You can add standard tasks for work that takes time, zero-duration milestones to mark key approvals or deliverables, and summary rows that automatically roll up the start date, finish date, duration, and completion percentage of their subtasks.',
      'Use Indent and Outdent in the Task tab to organize tasks into nested phases. Whenever you move a task into or out of a summary group, GanttRight recalculates WBS numbering and summary rollup bars immediately.',
    ],
    detailsTitle: 'How to work with tasks',
    details: [
      'Insert a new task or milestone directly from the Task tab on the ribbon.',
      'Double-click or edit directly inside the Task Table to rename tasks, change durations, or update % Complete.',
      'Use Indent and Outdent to build multi-level WBS phases and summary rows.',
      'Select any task to edit full details, predecessors, and resources in the Task Information pane.',
    ],
    actionLabel: 'Add Task',
    actionId: 'insert_task',
  },
  {
    id: 'step_import',
    section: 'start',
    sectionLabel: 'Getting Started',
    title: 'Import .mpp, MS Project XML, or JSON',
    subtitle: 'File → Open',
    keywords: 'import mpp xml json open project file microsoft binary',
    narrative: [
      'You can bring existing schedules straight into GanttRight without re-typing tasks or dependencies. The web workbench reads Microsoft Project 2010–365 binary .mpp files directly in your browser using mpp-reader-js, so your file stays local and loads quickly.',
      'GanttRight also imports and exports standard MS Project 2007 XML (MSPDI 2007) files for round-trip compatibility, plus lossless GanttRight JSON snapshots that preserve custom colors, baselines, and project metadata.',
    ],
    detailsTitle: 'What gets imported',
    details: [
      'Tasks, WBS outline levels, summaries, milestones, and completion percentages.',
      'Predecessor dependencies (FS, SS, FF, SF) with lag or lead time.',
      'Resources, assignments, constraints, constraint dates, and calendar metadata when present.',
      'Saved baselines (Main Baseline + Baselines 1–9) from XML and JSON snapshots.',
    ],
    actionLabel: 'Open File',
    actionId: 'open_backstage_open',
  },
  {
    id: 'step_customize',
    section: 'start',
    sectionLabel: 'Getting Started',
    title: 'Customize Colors, Fonts, Columns & Working Time',
    subtitle: 'Project Tab → File Settings',
    keywords: 'file settings colors fonts columns duration unit working time calendar style',
    narrative: [
      'File Settings puts all visual and calendar controls in one tabbed window. From here you can match company color palettes, choose readable Task Table fonts, decide which columns appear, pick your global duration unit, and define realistic working shifts and holiday exceptions.',
      'Visual changes update the live preview inside File Settings before you apply them, and every color field includes a Theme button so you can revert individual overrides back to the active workspace theme at any time.',
    ],
    detailsTitle: 'Tabs inside File Settings',
    details: [
      'Bar Colors & Style: corner radius, bar height, 3D shading, right-side labels, arrow visibility, and colors.',
      'Task Table: font family, font size, row/header colors, alternating shading, and WBS 0 summary row.',
      'Columns & Duration: visible column checkboxes, column order, duration unit (m/h/d/w), and row height.',
      'Working Time: start date, status date, working days/hours, shift windows, and holiday exceptions.',
      'Gantt Display Area: timescale format, zoom slider, gridlines, shading, baseline bars, and dependency arrows.',
    ],
    actionLabel: 'Open File Settings',
    actionId: 'file_settings',
  },
  {
    id: 'step_baseline',
    section: 'start',
    sectionLabel: 'Getting Started',
    title: 'Capture Main Baseline + Baselines 1–9',
    subtitle: 'Project Tab → Save Baseline',
    keywords: 'baseline save compare variance snapshot slip schedule',
    narrative: [
      'A baseline freezes a dated snapshot of your current schedule so you can compare planned dates against actual progress as the project evolves. GanttRight supports up to 10 independent baseline slots: the Main Baseline (slot 0) plus numbered Baselines 1 through 9.',
      'When baseline ghost bars are enabled in File Settings, each task bar displays its saved baseline underneath the live scheduled bar, making schedule slip or acceleration obvious at a glance.',
    ],
    detailsTitle: 'Baseline capabilities',
    details: [
      'Save a Main Baseline or pick any slot from Baseline 1 through Baseline 9.',
      'Capture the entire project or only the currently selected task.',
      'Each saved baseline records a timestamp so you can track when snapshots were taken.',
      'Toggle baseline ghost bar visibility in File Settings → Gantt Display Area.',
    ],
    actionLabel: 'Save Baseline',
    actionId: 'set_baseline',
  },
  {
    id: 'step_level',
    section: 'start',
    sectionLabel: 'Getting Started',
    title: 'Level Overallocated Resources (Grouped Undo)',
    subtitle: 'Resource Tab → Level All',
    keywords: 'level resources overallocation undo group ctrl+z priority delay',
    narrative: [
      'When the same resource is assigned to overlapping tasks that exceed their maximum available units, GanttRight flags an overallocation. Running Level All automatically shifts lower-priority conflicting tasks forward in time until the resource conflict is resolved.',
      'Every individual delay shift applied during a leveling run is grouped into a single undo entry. If you do not like the leveled dates, press Ctrl + Z once—or use Undo History—to reverse the entire leveling run in one step.',
    ],
    detailsTitle: 'Tips for leveling',
    details: [
      'Assign task Priority (0–1000) in the Task Information pane to influence which tasks delay last.',
      'The entire multi-iteration leveling run appears as one grouped entry in Undo History.',
      'Use Clear Leveling Delays to remove previously applied leveling delays in one grouped undo step.',
    ],
    actionLabel: 'Level Resources',
    actionId: 'level_all',
  },
  {
    id: 'step_critical',
    section: 'start',
    sectionLabel: 'Getting Started',
    title: 'Highlight the Critical Path',
    subtitle: 'Project Tab → Critical Path',
    keywords: 'critical path slack float highlight toggle finish date',
    narrative: [
      'The critical path is the longest chain of dependent tasks that determines your project finish date. Tasks on this path have zero total slack, meaning any delay to one of them pushes out the entire project end date.',
      'Toggling Critical Path highlighting paints critical task bars and dependency arrows in the critical color (customizable in File Settings) so you can focus attention on the tasks that cannot afford to slip.',
    ],
    detailsTitle: 'What toggling Critical Path shows',
    details: [
      'Highlights zero-slack tasks on the Gantt chart and in the Task Table name column.',
      'Highlights dependency arrows connecting critical tasks.',
      'Works seamlessly with custom Critical Task Bar and Critical Arrow colors.',
    ],
    actionLabel: 'Toggle Critical Path',
    actionId: 'toggle_critical',
  },
];

const CUSTOMIZATION_TOPICS: NarrativeTopic[] = [
  {
    id: 'cust_menus',
    section: 'customizations',
    sectionLabel: 'Customizations Guide',
    title: 'Menus, Ribbon Tabs & Quick Access Toolbar',
    subtitle: 'File → Options → Customize Ribbon',
    keywords: 'menu ribbon tab group customize toolbar qat icon size theme light dark colorful keytip alt options',
    narrative: [
      'GanttRight lets you tailor the ribbon interface to match your workflow. You can declutter rarely used tabs, promote your favorite scheduling commands to the top Quick Access Toolbar, and arrange custom tab groups exactly how you prefer to work.',
      'Visual themes apply across the ribbon, task table, Gantt chart, and inspector panes simultaneously. If you ever want to start fresh after experimenting with layouts, you can reset the ribbon and toolbar back to factory defaults in one click.',
    ],
    detailsTitle: 'What you can customize',
    details: [
      'Show, hide, or reorder built-in ribbon tabs (Task, Resource, Project, View, Report, Help).',
      'Create custom tabs and custom command groups.',
      'Add or remove individual commands and switch buttons between Large and Small icon sizes.',
      'Pin frequently used actions to the Quick Access Toolbar at the top of the window.',
      'Switch between Colorful, Light, and Dark workspace themes.',
      'Press Alt anytime to display KeyTip keyboard badges on tabs and buttons.',
    ],
    actionLabel: 'Open Customize Ribbon',
    actionId: 'open_options',
  },
  {
    id: 'cust_bar_styles',
    section: 'customizations',
    sectionLabel: 'Customizations Guide',
    title: 'Gantt Bar Styles, Shapes & Labels',
    subtitle: 'File Settings → Bar Colors & Style',
    keywords: 'bar style shape radius height 3d rounded label shading preview gantt',
    narrative: [
      'Control how individual task bars appear across the timeline without changing your underlying schedule data. A live preview strip at the top of the dialog updates immediately as you adjust shape, height, and shading so you can see the final look before clicking Save.',
      'Right-side bar labels keep key context visible directly on the chart—such as who owns a task, how long it takes, or its completion percentage—without requiring you to look back at the Task Table.',
    ],
    detailsTitle: 'What you can customize',
    details: [
      'Corner Radius (px): dial bars from crisp square corners up to smooth pill-shaped ends.',
      'Bar Height (px): thicken or slim down bars to fit your preferred visual density.',
      '3D Rounded Shading & Sheen: toggle glossy gradient depth and subtle drop shadows on or off.',
      'Right-Side Bar Label: display Task Name, Assigned Resources, Duration, % Complete, or None.',
    ],
    actionLabel: 'Open Bar Colors & Style',
    actionId: 'file_settings_bars',
  },
  {
    id: 'cust_bar_colors',
    section: 'customizations',
    sectionLabel: 'Customizations Guide',
    title: 'Bar Colors & Theme Fallbacks',
    subtitle: 'File Settings → Bar Colors & Style',
    keywords: 'color picker hex bar color critical summary milestone progress arrow status baseline theme reset fallback',
    narrative: [
      'Every visual element on the Gantt chart can be assigned its own custom color using the color picker or an exact hex code. This is especially useful when matching corporate branding, improving visual contrast, or making critical-path items stand out for presentations and exported schedules.',
      'Each color slot supports independent theme fallbacks. If you customize a color and later want it to adapt automatically when switching between Colorful, Light, and Dark themes, click the Theme button beside that color to clear the override and restore the active theme default.',
    ],
    detailsTitle: 'What you can customize',
    details: [
      'Standard Task Bar and Critical Task Bar fills.',
      'Summary / Phase bracket bars and Milestone diamonds.',
      'Task completion Progress Fill overlay.',
      'Standard Dependency Arrows and Critical Path Arrows.',
      'Status Date vertical reference line and Baseline ghost bars.',
      'Per-color Theme reset button to restore automatic theme defaults, plus Reset Defaults for all settings.',
    ],
    actionLabel: 'Open Bar Colors & Style',
    actionId: 'file_settings_bars',
  },
  {
    id: 'cust_arrows',
    section: 'customizations',
    sectionLabel: 'Customizations Guide',
    title: 'Dependency Lines / Arrows Visibility',
    subtitle: 'File Settings → Gantt Display Area (also synced in Bar Colors & Style)',
    keywords: 'dependency line arrow connector hide show toggle checkbox gantt display',
    narrative: [
      'On large or densely linked schedules, dependency arrows can make the timeline feel busy—especially when reviewing high-level phases or printing executive summaries. You can hide dependency lines and arrows at any time without deleting any underlying task links.',
      'The toggle is available in both Bar Colors & Style and Gantt Display Area, and both checkboxes stay automatically synchronized. Toggling the checkbox updates the live bar preview immediately so you can confirm how the chart will look before saving.',
    ],
    detailsTitle: 'What you can customize',
    details: [
      'Show or hide all predecessor/successor dependency lines and arrowheads in the Gantt chart.',
      'Synced across both File Settings → Bar Colors & Style and File Settings → Gantt Display Area.',
      'Preserves every Finish-to-Start, Start-to-Start, Finish-to-Finish, and Start-to-Finish link in the schedule.',
      'Live preview updates instantly inside File Settings when toggled.',
    ],
    actionLabel: 'Open Gantt Display Area',
    actionId: 'file_settings_gantt',
  },
  {
    id: 'cust_table',
    section: 'customizations',
    sectionLabel: 'Customizations Guide',
    title: 'Task Table Fonts, Row Colors & WBS 0 Summary',
    subtitle: 'File Settings → Task Table',
    keywords: 'task table font size family color header row alternating summary wbs 0',
    narrative: [
      'Style the left-hand Task Table to maximize readability for long workbooks or screenshots. You can choose a cleaner sans-serif or monospace font, increase text size for presentations, and tune background contrast across headers, primary rows, alternating rows, and summary rows.',
      'You can also display or hide the top-level Project Summary Task (WBS 0) row, which rolls up overall project duration, completion percentage, start date, and finish date across all child tasks.',
    ],
    detailsTitle: 'What you can customize',
    details: [
      'Toggle the top-level Project Summary Task (WBS 0) rollup row.',
      'Enable or disable alternating row shading (kept synced with Gantt Display Area).',
      'Select custom Font Family and Font Size.',
      'Override Text Color, Header Background, and Header Text color.',
      'Set custom Primary Row, Alternate Row, and Summary Row background colors (with Theme fallback buttons).',
    ],
    actionLabel: 'Open Task Table Settings',
    actionId: 'file_settings_task_table',
  },
  {
    id: 'cust_columns',
    section: 'customizations',
    sectionLabel: 'Customizations Guide',
    title: 'Columns, Duration Units & Row Height',
    subtitle: 'File Settings → Columns & Duration',
    keywords: 'columns show hide reorder duration unit minutes hours days weeks row height',
    narrative: [
      'Tailor the exact set of task columns shown in the schedule sheet so your team only sees the data they need. Columns can be turned on or off individually and reordered up or down to match your reporting convention.',
      'Global duration units immediately recalculate how Duration and Total Slack are displayed across the Task Table, Task Information pane, and exports—while Row Height keeps both the Task Table rows and Gantt bars vertically aligned.',
    ],
    detailsTitle: 'What you can customize',
    details: [
      'Check or uncheck visible Task Table columns (ID, WBS, Task Name, Duration, % Complete, Predecessors, Start, Finish, Slack, Priority, Resources, Constraint).',
      'Move columns up or down to customize left-to-right order.',
      'Switch global Duration Unit between Minutes (m), Hours (h), Days (d), and Weeks (w).',
      'Adjust shared Table & Gantt Row Height (px) to show more tasks or give bars extra breathing room.',
    ],
    actionLabel: 'Open Columns & Duration',
    actionId: 'file_settings_columns',
  },
  {
    id: 'cust_calendar',
    section: 'customizations',
    sectionLabel: 'Customizations Guide',
    title: 'Working Time, Shifts & Holidays',
    subtitle: 'File Settings → Working Time',
    keywords: 'working time calendar shift hours days weekend holiday exception start status date',
    narrative: [
      'The scheduling engine uses your Working Time settings to calculate task start dates, finish dates, durations, and critical path slack accurately. Defining realistic shift windows and weekends ensures durations skip non-working time automatically.',
      'You can also record custom holiday exceptions—such as company shutdowns or public holidays—so scheduled tasks automatically bridge around non-working dates on both the calendar and Gantt shading.',
    ],
    detailsTitle: 'What you can customize',
    details: [
      'Set Project Start Date and vertical Status Date marker.',
      'Define Hours per Working Day and Days per Working Week.',
      'Check which weekdays are active working days (Mon–Sun).',
      'Configure Morning Shift and Afternoon Shift start/end times.',
      'Add or remove custom Holiday Exception dates.',
    ],
    actionLabel: 'Open Working Time',
    actionId: 'edit_calendars',
  },
  {
    id: 'cust_inspector',
    section: 'customizations',
    sectionLabel: 'Customizations Guide',
    title: 'Task Information Window (Tabs & Quick Close)',
    subtitle: 'Task Tab → Information (or top-right × button to close)',
    keywords: 'task information inspector close button x tabs general predecessors resources 30',
    narrative: [
      'The right-hand Task Information pane gives you structured tabbed access to every detail of the currently selected task without leaving the Gantt view. You can keep it open for rapid schedule editing or dismiss it whenever you want full-width space for the Task Table and timeline.',
      'When you are done editing a task, click the small × button in the top-right corner of the Task Information header to close the pane immediately—no need to return to the Task ribbon tab.',
    ],
    detailsTitle: 'What you can customize & manage',
    details: [
      'General tab: edit Task Name, Duration, Priority, spelled-out Constraint type, Constraint Date (enabled for all types except ASAP/ALAP), and Notes.',
      'Predecessors tab: tabular editor starting with 5 rows (expandable up to 30) with ID dropdown, auto-populated Task Name, relationship dropdown (FS/SS/FF/SF), and lag in days.',
      'Resources tab: row-based assignment editor starting with 3 rows (expandable up to 30) with resource picker, allocation units %, and quick remove buttons.',
      'Quick × button in the top-right header to hide the pane anytime; re-open via Task → Information or View → Details Pane.',
    ],
    actionLabel: 'Toggle Task Information Pane',
    actionId: 'toggle_inspector',
  },
];

const SCHEDULING_TOPICS: NarrativeTopic[] = [
  {
    id: 'sched_links',
    section: 'scheduling',
    sectionLabel: 'Scheduling & Undo',
    title: 'Dependency Types & Lag / Lead (Predecessors Tab)',
    subtitle: 'Task Information → Predecessors Tab',
    keywords: 'dependency predecessor fs ss ff sf lag lead link tab table finish start',
    narrative: [
      'Dependencies define the logical sequence between tasks so the CPM scheduler knows when each task can begin or finish. Use the Predecessors tab inside Task Information to manage links cleanly in a structured table that shows 5 rows initially and expands up to 30 predecessors per task.',
      'When selecting a relationship type from the dropdown, GanttRight spells out the full name alongside its abbreviation in parentheses—while displaying only the compact abbreviation inside the table cell so columns stay easy to scan. Lag values default to 0d and support positive lag (waiting time) or negative lead (overlap) in days.',
    ],
    detailsTitle: 'Supported relationship types',
    details: [
      'Finish-to-Start (FS): successor begins after the predecessor finishes (most common).',
      'Start-to-Start (SS): successor begins once the predecessor starts.',
      'Finish-to-Finish (FF): successor finishes once the predecessor finishes.',
      'Start-to-Finish (SF): successor cannot finish until the predecessor starts.',
      'Lag / Lead: enter any negative, zero, or positive number of days (e.g., -2d, 0d, 3d).',
    ],
  },
  {
    id: 'sched_constraints',
    section: 'scheduling',
    sectionLabel: 'Scheduling & Undo',
    title: 'Task Constraints & Constraint Date',
    subtitle: 'Task Information → General Tab',
    keywords: 'constraint date as soon as possible as late as possible must start finish earlier later asap alap mso mfo snet snlt fnet fnlt',
    narrative: [
      'Constraints let you anchor a task to a calendar date or control whether it schedules as early or as late as possible within its dependency network. Every constraint dropdown lists the full spelled-out name followed by its abbreviation in parentheses so there is no guesswork.',
      'The Constraint Date field automatically stays grayed out and uneditable when As Soon As Possible (ASAP) or As Late As Possible (ALAP) is selected. Choosing any of the other six date-based constraints enables the Constraint Date picker immediately.',
    ],
    detailsTitle: 'All 8 constraint types',
    details: [
      'As Soon As Possible (ASAP) — flexible; Constraint Date disabled.',
      'As Late As Possible (ALAP) — flexible; Constraint Date disabled.',
      'Must Start On (MSO) — pins the task start to Constraint Date.',
      'Must Finish On (MFO) — pins the task finish to Constraint Date.',
      'Start No Earlier Than (SNET) — prevents starting before Constraint Date.',
      'Start No Later Than (SNLT) — prevents starting after Constraint Date.',
      'Finish No Earlier Than (FNET) — prevents finishing before Constraint Date.',
      'Finish No Later Than (FNLT) — prevents finishing after Constraint Date.',
    ],
  },
  {
    id: 'sched_undo',
    section: 'scheduling',
    sectionLabel: 'Scheduling & Undo',
    title: 'Grouped Multi-Level Undo for Leveling',
    subtitle: 'Undo History & Ctrl + Z / Ctrl + Y',
    keywords: 'leveling undo group compound command history revert redo ctrl+z ctrl+y',
    narrative: [
      'Complex resource leveling runs can shift many tasks across multiple iterations. Instead of cluttering your undo stack with dozens of separate delay edits, GanttRight wraps every shift from a single leveling run inside one grouped CompoundCommand.',
      'That means pressing Ctrl + Z once restores every shifted task back to its pre-leveling schedule together, and pressing Ctrl + Y reapplies the entire run cleanly. Clearing leveling delays is also grouped into a single undoable action.',
    ],
    detailsTitle: 'How grouped undo works',
    details: [
      'Each Level All run creates one single entry inside Undo History.',
      'Clear Leveling Delays also records as a single grouped undo entry.',
      'Changing a constraint type and seeding or clearing its Constraint Date is grouped into one undo step.',
      'Use Undo History in the Help ribbon tab to jump back multiple steps in one click.',
    ],
    actionLabel: 'Open Undo History',
    actionId: 'open_history',
  },
  {
    id: 'sched_slack',
    section: 'scheduling',
    sectionLabel: 'Scheduling & Undo',
    title: 'Critical Path & Total Slack',
    subtitle: 'CPM Forward & Backward Pass',
    keywords: 'critical path total slack float early late finish forward backward pass',
    narrative: [
      'Every time you edit a task duration, link, constraint, or calendar, GanttRight runs a Critical Path Method (CPM) forward and backward pass across your project. The forward pass determines Early Start and Early Finish dates; the backward pass computes Late Start and Late Finish dates.',
      'Total Slack (float) equals the difference between a task’s Late Finish and Early Finish. Tasks with zero total slack lie directly on the Critical Path—delaying them by even a single working day shifts the overall project finish date.',
    ],
    detailsTitle: 'Key scheduling terms',
    details: [
      'Early Start / Early Finish: earliest dates a task can occur given predecessors and working time.',
      'Late Start / Late Finish: latest dates a task can occur without delaying the project finish.',
      'Total Slack: buffer time available before a task delays the project finish date.',
      'Critical Task: any task with zero total slack (highlighted when Critical Path is enabled).',
    ],
  },
];

const FORMAT_TOPICS: NarrativeTopic[] = [
  {
    id: 'fmt_mpp',
    section: 'formats',
    sectionLabel: 'File Formats',
    title: 'Microsoft Project Binary (.mpp) — Import',
    subtitle: 'Direct Local Import',
    keywords: 'mpp microsoft project binary import mpxj zero java 2010 365 98 2007',
    narrative: [
      'GanttRight supports direct import of binary Microsoft Project (.mpp) files without requiring you to convert them manually in Microsoft Project first. On the web workbench, MPP14+ files (Project 2010 through 365) are parsed completely client-side inside your browser via mpp-reader-js.',
      'On the Linux desktop app, GanttRight ships with a built-in pure-Python MPP14+ reader that requires zero Java or Node.js. If you also need to open legacy Project 98–2007 .mpp files on desktop, optional MPXJ + Java JRE support is automatically detected when installed.',
    ],
    detailsTitle: 'Format details',
    details: [
      'Direction: Import only.',
      'Web support: Project 2010–365 (MPP14+) parsed locally in the browser.',
      'Linux desktop support: built-in zero-Java MPP14+ reader, plus optional MPXJ for Project 98–2007.',
      'Tip: After importing, save to MS Project XML or GanttRight JSON to preserve local edits.',
    ],
    actionLabel: 'Open .mpp File',
    actionId: 'open_backstage_open',
  },
  {
    id: 'fmt_xml',
    section: 'formats',
    sectionLabel: 'File Formats',
    title: 'MS Project XML (mspdi_pj12.xsd) — Import / Export',
    subtitle: 'Standard Round-Trip Format',
    keywords: 'xml mspdi 2007 schema import export save round trip',
    narrative: [
      'MS Project 2007 XML (SaveVersion=12) is the recommended interchange format for moving schedules cleanly between GanttRight, Microsoft Project, and other project management tools. GanttRight generates strict mspdi_pj12.xsd element ordering so imported files open reliably without schema warnings.',
      'XML files carry full project structure including the synthetic UID 0 project summary task, task hierarchy, dependencies with lag/lead in tenths of a minute, ISO-8601 durations, holiday calendar exceptions, resource assignments, and baselines 0 through 9.',
    ],
    detailsTitle: 'Format details',
    details: [
      'Direction: Full Import and Export.',
      'Schema compliance: MSPDI 2007 (mspdi_pj12.xsd, SaveVersion=12).',
      'Preserves baselines 0–9, holiday exceptions, WBS outline levels, and UID 0 notes.',
      'Press Ctrl + S anytime to export MS Project XML.',
    ],
    actionLabel: 'Open XML File',
    actionId: 'open_backstage_open',
  },
  {
    id: 'fmt_mpx',
    section: 'formats',
    sectionLabel: 'File Formats',
    title: 'Legacy MPX (.mpx) — Import (Linux Desktop)',
    subtitle: 'Text-Delimited Exchange Format',
    keywords: 'mpx legacy import linux text delimited records',
    narrative: [
      'Legacy Microsoft Project Exchange (.mpx) files store schedule data in plain text-delimited records. The GanttRight Linux desktop application includes an MPX importer so older archives can still be reviewed and converted into modern XML schedules.',
      'The importer reads the core project, resource, task, and assignment record types and immediately runs the CPM scheduler to compute current dates and critical path slack.',
    ],
    detailsTitle: 'Format details',
    details: [
      'Direction: Import on GanttRight Linux desktop.',
      'Supported record types: 30 (project header), 50 (resources), 70 (tasks), and 75 (assignments).',
      'Recommended workflow: import in Linux desktop and re-save as MS Project 2007 XML.',
    ],
  },
  {
    id: 'fmt_csv',
    section: 'formats',
    sectionLabel: 'File Formats',
    title: 'Comma-Separated Values (.csv) — Export',
    subtitle: 'Spreadsheet & Reporting Export',
    keywords: 'csv spreadsheet excel export columns rfc 4180',
    narrative: [
      'Use CSV export whenever you want to bring task schedules into spreadsheet software, BI dashboards, or custom reporting scripts. Rather than hardcoding a fixed column set, GanttRight dynamically exports every exposable Task Table column that contains values.',
      'Duration values automatically respect your configured global duration unit (Minutes, Hours, Days, or Weeks), and fields containing commas or quotes are properly escaped using RFC-4180 rules.',
    ],
    detailsTitle: 'Format details',
    details: [
      'Direction: Export only.',
      'Dynamic columns: automatically includes populated Task Sheet columns.',
      'Respects configured duration unit and uses RFC-4180 quoting/escaping.',
      'Accessible anytime from Report Tab → Export CSV.',
    ],
  },
  {
    id: 'fmt_json',
    section: 'formats',
    sectionLabel: 'File Formats',
    title: 'GanttRight JSON (.gantt.json) — Import / Export',
    subtitle: 'Lossless Local Snapshot',
    keywords: 'json snapshot save local backup lossless metadata colors',
    narrative: [
      'GanttRight JSON snapshots provide a fast, lossless backup of your entire project inside the web workbench. Unlike external interchange formats that may omit application-specific styling, JSON captures your tasks, baselines, and project metadata exactly as they appear.',
      'Snapshots are ideal for keeping local versioned copies of a schedule while iterating on plans before exporting a final XML or CSV deliverable.',
    ],
    detailsTitle: 'Format details',
    details: [
      'Direction: Full Import and Export.',
      'Preserves baselines, task metadata, resource assignments, and schedule settings.',
      'Human-readable UTF-8 JSON stored completely locally.',
    ],
    actionLabel: 'Open JSON File',
    actionId: 'open_backstage_open',
  },
];

const SHORTCUTS: { keys: string; desc: string; keywords: string }[] = [
  { keys: 'F1', desc: 'Open / focus the interactive Help Center', keywords: 'help f1 docs' },
  { keys: 'Ctrl + Z', desc: 'Undo last edit or entire grouped leveling run', keywords: 'undo revert history' },
  { keys: 'Ctrl + Y', desc: 'Redo last undone edit or leveling run', keywords: 'redo reapply history' },
  { keys: 'Ctrl + S', desc: 'Export MS Project XML (MSPDI 2007)', keywords: 'save export xml' },
  { keys: 'Alt', desc: 'Toggle ribbon KeyTips badges', keywords: 'alt keytips ribbon keyboard' },
  { keys: 'Esc', desc: 'Close active Help panel, Backstage, or KeyTips', keywords: 'escape close cancel' },
];

const ALL_NARRATIVE_TOPICS: NarrativeTopic[] = [
  ...GETTING_STARTED_TOPICS,
  ...CUSTOMIZATION_TOPICS,
  ...SCHEDULING_TOPICS,
  ...FORMAT_TOPICS,
];

const NAV_ITEMS: { id: HelpSectionId; label: string; icon: typeof Compass }[] = [
  { id: 'start', label: 'Getting Started', icon: Compass },
  { id: 'customizations', label: 'Customizations', icon: SlidersHorizontal },
  { id: 'shortcuts', label: 'Shortcuts', icon: Keyboard },
  { id: 'scheduling', label: 'Scheduling & Undo', icon: Layers },
  { id: 'formats', label: 'File Formats', icon: FileSpreadsheet },
  { id: 'history', label: 'Undo History', icon: History },
  { id: 'about', label: 'About This Release', icon: Info },
  { id: 'feedback', label: 'Feedback', icon: MessageSquare },
];

function TopicList({
  heading,
  subtitle,
  topics,
  tokens,
  onSelect,
}: {
  heading: string;
  subtitle: string;
  topics: NarrativeTopic[];
  tokens: ThemeTokens;
  onSelect: (topicId: string) => void;
}) {
  return (
    <div className="space-y-3">
      <div>
        <h3 className="text-base font-bold">{heading}</h3>
        <p className="text-xs mt-0.5" style={{ color: tokens.muted }}>
          {subtitle}
        </p>
      </div>
      <div
        className="rounded-md border overflow-hidden divide-y"
        style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
      >
        {topics.map((topic) => (
          <button
            key={topic.id}
            type="button"
            onClick={() => onSelect(topic.id)}
            className="w-full px-4 py-3 flex items-center justify-between gap-3 text-left text-xs font-semibold cursor-pointer hover:bg-black/5 transition-colors"
            style={{ borderColor: tokens.border, color: tokens.text }}
          >
            <span>{topic.title}</span>
            <ChevronRight className="w-4 h-4 shrink-0" style={{ color: tokens.muted }} aria-hidden="true" />
          </button>
        ))}
      </div>
    </div>
  );
}

export function HelpPanel({
  initialSection = 'start',
  tokens,
  undoHistory,
  redoHistory,
  onClose,
  onAction,
  onUndoSteps,
}: HelpPanelProps) {
  const [section, setSection] = useState<HelpSectionId>(initialSection);
  const [selectedTopicId, setSelectedTopicId] = useState<string | null>(null);
  const [query, setQuery] = useState('');

  const selectedTopic = useMemo(
    () => ALL_NARRATIVE_TOPICS.find((t) => t.id === selectedTopicId) ?? null,
    [selectedTopicId]
  );

  const q = query.trim().toLowerCase();

  const searchResults = useMemo(() => {
    if (!q) return null;
    const matchedNarrative = ALL_NARRATIVE_TOPICS.filter(
      (t) =>
        t.title.toLowerCase().includes(q) ||
        t.keywords.toLowerCase().includes(q) ||
        t.narrative.some((p) => p.toLowerCase().includes(q)) ||
        t.details.some((d) => d.toLowerCase().includes(q))
    );
    const matchedShortcuts = SHORTCUTS.filter(
      (s) =>
        s.keys.toLowerCase().includes(q) ||
        s.desc.toLowerCase().includes(q) ||
        s.keywords.toLowerCase().includes(q)
    );
    return { matchedNarrative, matchedShortcuts };
  }, [q]);

  const handleOpenAction = (actionId: string) => {
    onAction(actionId);
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/45"
      role="dialog"
      aria-modal="true"
      aria-label="GanttRight Interactive Help Center"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="w-full max-w-4xl h-[min(640px,88vh)] rounded-lg border shadow-2xl flex flex-col overflow-hidden"
        style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
      >
        {/* Header */}
        <div
          className="px-5 py-3.5 border-b flex items-center gap-3 shrink-0"
          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
        >
          {selectedTopic ? (
            <>
              <button
                type="button"
                onClick={() => setSelectedTopicId(null)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded border text-xs font-semibold cursor-pointer hover:opacity-90 shrink-0"
                style={{
                  borderColor: tokens.border,
                  background: tokens.surface,
                  color: tokens.text,
                }}
              >
                <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
                Back to Help Center
              </button>
              <div className="min-w-0">
                <h2 className="text-sm font-bold leading-tight truncate">{selectedTopic.title}</h2>
                <p className="text-[11px] truncate" style={{ color: tokens.muted }}>
                  {selectedTopic.sectionLabel} · Narrative Help
                </p>
              </div>
              <div className="flex-1" />
            </>
          ) : (
            <>
              <BookOpen className="w-5 h-5 shrink-0" style={{ color: tokens.accent }} aria-hidden="true" />
              <div className="min-w-0">
                <h2 className="text-sm font-bold leading-tight">GanttRight Interactive Help Center</h2>
                <p className="text-[11px]" style={{ color: tokens.muted }}>
                  v1.2.1 (in progress · latest baseline v1.1.0) · Press F1 anytime
                </p>
              </div>
              <div className="flex-1" />
              <div className="relative w-56">
                <Search
                  className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none"
                  style={{ color: tokens.muted }}
                  aria-hidden="true"
                />
                <input
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search bars, colors, mpp, undo..."
                  className="w-full pl-8 pr-2.5 py-1.5 text-xs rounded border outline-none"
                  style={{
                    background: tokens.surface,
                    borderColor: tokens.border,
                    color: tokens.text,
                  }}
                />
              </div>
            </>
          )}
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Help Center"
            className="p-1.5 rounded hover:bg-black/10 cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        {selectedTopic ? (
          <div className="flex-1 p-6 overflow-auto">
            <div className="max-w-2xl mx-auto space-y-5">
              <div className="space-y-1.5 border-b pb-4" style={{ borderColor: tokens.border }}>
                <div className="text-[11px] font-semibold uppercase tracking-wide" style={{ color: tokens.accent }}>
                  {selectedTopic.sectionLabel}
                </div>
                <h3 className="text-lg font-bold leading-snug">{selectedTopic.title}</h3>
                {selectedTopic.subtitle && (
                  <p className="text-xs" style={{ color: tokens.muted }}>
                    Where to find it:{' '}
                    <span className="font-medium" style={{ color: tokens.text }}>
                      {selectedTopic.subtitle}
                    </span>
                  </p>
                )}
              </div>

              <div className="space-y-3">
                {selectedTopic.narrative.map((para, idx) => (
                  <p key={idx} className="text-sm leading-relaxed" style={{ color: tokens.text }}>
                    {para}
                  </p>
                ))}
              </div>

              <div
                className="rounded-md border p-4 space-y-2"
                style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
              >
                <div className="text-xs font-bold uppercase tracking-wide" style={{ color: tokens.muted }}>
                  {selectedTopic.detailsTitle}
                </div>
                <ul className="space-y-1.5 text-xs leading-relaxed list-disc pl-5">
                  {selectedTopic.details.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>

              <div className="pt-2 flex flex-wrap items-center justify-between gap-3">
                <button
                  type="button"
                  onClick={() => setSelectedTopicId(null)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded border cursor-pointer"
                  style={{
                    borderColor: tokens.border,
                    background: tokens.surfaceAlt,
                    color: tokens.text,
                  }}
                >
                  <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
                  Back to Help Center
                </button>
                {selectedTopic.actionId && selectedTopic.actionLabel && (
                  <button
                    type="button"
                    onClick={() => handleOpenAction(selectedTopic.actionId!)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold rounded text-white cursor-pointer"
                    style={{ background: tokens.accent }}
                  >
                    {selectedTopic.actionLabel}
                    <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                )}
              </div>
            </div>
          </div>
        ) : (
          <div className="flex flex-1 min-h-0">
            {/* Sidebar */}
            <nav
              className="w-48 shrink-0 border-r p-2 space-y-0.5 overflow-auto"
              style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
            >
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = !searchResults && section === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setQuery('');
                      setSelectedTopicId(null);
                      setSection(item.id);
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 rounded text-xs font-medium text-left cursor-pointer transition-colors"
                    style={{
                      background: active ? tokens.accent : 'transparent',
                      color: active ? '#FFFFFF' : tokens.text,
                    }}
                  >
                    <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                    <span className="truncate">{item.label}</span>
                    {item.id === 'history' && undoHistory.length > 0 && (
                      <span
                        className="ml-auto text-[10px] font-semibold tabular-nums px-1.5 py-0.2 rounded"
                        style={{
                          background: active ? 'rgba(255,255,255,0.25)' : 'rgba(0,0,0,0.08)',
                        }}
                      >
                        {undoHistory.length}
                      </span>
                    )}
                  </button>
                );
              })}
            </nav>

            {/* Main Content */}
            <div className="flex-1 p-5 overflow-auto space-y-4">
              {searchResults ? (
                <div className="space-y-3">
                  <div className="text-xs font-semibold" style={{ color: tokens.muted }}>
                    {searchResults.matchedNarrative.length + searchResults.matchedShortcuts.length} result
                    {searchResults.matchedNarrative.length + searchResults.matchedShortcuts.length === 1 ? '' : 's'}{' '}
                    for &ldquo;{query}&rdquo;
                  </div>
                  {searchResults.matchedNarrative.length === 0 &&
                    searchResults.matchedShortcuts.length === 0 && (
                      <p className="text-sm" style={{ color: tokens.muted }}>
                        No matching topics found. Try searching for <code>mpp</code>, <code>undo</code>,{' '}
                        <code>colors</code>, or <code>arrows</code>.
                      </p>
                    )}
                  {searchResults.matchedNarrative.length > 0 && (
                    <div
                      className="rounded-md border overflow-hidden divide-y"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      {searchResults.matchedNarrative.map((t) => (
                        <button
                          key={t.id}
                          type="button"
                          onClick={() => setSelectedTopicId(t.id)}
                          className="w-full px-4 py-3 flex items-center justify-between gap-3 text-left cursor-pointer hover:bg-black/5 transition-colors"
                          style={{ borderColor: tokens.border, color: tokens.text }}
                        >
                          <div className="min-w-0">
                            <div className="text-[10px] font-semibold uppercase tracking-wide" style={{ color: tokens.accent }}>
                              {t.sectionLabel}
                            </div>
                            <div className="text-xs font-semibold truncate">{t.title}</div>
                          </div>
                          <ChevronRight className="w-4 h-4 shrink-0" style={{ color: tokens.muted }} aria-hidden="true" />
                        </button>
                      ))}
                    </div>
                  )}
                  {searchResults.matchedShortcuts.length > 0 && (
                    <div
                      className="rounded-md border overflow-hidden divide-y"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      {searchResults.matchedShortcuts.map((s) => (
                        <div
                          key={s.keys}
                          className="px-4 py-2.5 flex items-center justify-between gap-3 text-xs"
                          style={{ borderColor: tokens.border }}
                        >
                          <span className="font-mono font-semibold whitespace-nowrap">{s.keys}</span>
                          <span className="text-right" style={{ color: tokens.muted }}>
                            {s.desc}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : section === 'start' ? (
                <TopicList
                  heading="Getting Started"
                  subtitle="Select a topic to read how it works and jump directly to that workflow when available."
                  topics={GETTING_STARTED_TOPICS}
                  tokens={tokens}
                  onSelect={setSelectedTopicId}
                />
              ) : section === 'customizations' ? (
                <TopicList
                  heading="Customizations Guide"
                  subtitle="Select a customization area to read what can be configured and open its menu."
                  topics={CUSTOMIZATION_TOPICS}
                  tokens={tokens}
                  onSelect={setSelectedTopicId}
                />
              ) : section === 'shortcuts' ? (
                <div className="space-y-3">
                  <h3 className="text-base font-bold">Keyboard Shortcuts</h3>
                  <div className="border rounded-md overflow-hidden" style={{ borderColor: tokens.border }}>
                    <table className="w-full text-xs">
                      <thead>
                        <tr style={{ background: tokens.surfaceAlt }}>
                          <th className="text-left px-3 py-2 font-semibold border-b" style={{ borderColor: tokens.border }}>
                            Shortcut
                          </th>
                          <th className="text-left px-3 py-2 font-semibold border-b" style={{ borderColor: tokens.border }}>
                            Action
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {SHORTCUTS.map((s) => (
                          <tr key={s.keys} className="border-b last:border-b-0" style={{ borderColor: tokens.border }}>
                            <td className="px-3 py-2 font-mono font-semibold whitespace-nowrap">{s.keys}</td>
                            <td className="px-3 py-2" style={{ color: tokens.muted }}>
                              {s.desc}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : section === 'scheduling' ? (
                <TopicList
                  heading="Scheduling Engine & Grouped Leveling Undo"
                  subtitle="Select a scheduling topic to read how dependencies, constraints, critical path, and grouped undo work."
                  topics={SCHEDULING_TOPICS}
                  tokens={tokens}
                  onSelect={setSelectedTopicId}
                />
              ) : section === 'formats' ? (
                <TopicList
                  heading="Supported File Formats"
                  subtitle="Select a file format to read import/export details and supported features."
                  topics={FORMAT_TOPICS}
                  tokens={tokens}
                  onSelect={setSelectedTopicId}
                />
              ) : section === 'history' ? (
                <div className="space-y-4">
                  <div>
                    <h3 className="text-base font-bold">Undo / Redo History</h3>
                    <p className="text-xs mt-0.5" style={{ color: tokens.muted }}>
                      Complex leveling runs are grouped into a single history entry. Click any item to undo back through that step.
                    </p>
                  </div>
                  <div className="space-y-1.5">
                    <div className="text-[11px] font-bold uppercase tracking-wide" style={{ color: tokens.muted }}>
                      Undo Stack ({undoHistory.length})
                    </div>
                    {undoHistory.length === 0 ? (
                      <p className="text-xs" style={{ color: tokens.muted }}>
                        No edits recorded yet.
                      </p>
                    ) : (
                      undoHistory.map((label, idx) => (
                        <div
                          key={`${idx}-${label}`}
                          className="px-3 py-2 rounded border flex items-center justify-between gap-2 text-xs"
                          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                        >
                          <span className="truncate">{label}</span>
                          <button
                            type="button"
                            onClick={() => {
                              onUndoSteps(idx + 1);
                              onClose();
                            }}
                            className="text-[11px] font-semibold cursor-pointer shrink-0"
                            style={{ color: tokens.accent }}
                          >
                            Undo {idx === 0 ? 'this step' : `${idx + 1} steps`}
                          </button>
                        </div>
                      ))
                    )}
                  </div>
                  {redoHistory.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="text-[11px] font-bold uppercase tracking-wide" style={{ color: tokens.muted }}>
                        Redo Stack ({redoHistory.length})
                      </div>
                      {redoHistory.map((label, idx) => (
                        <div
                          key={`r-${idx}-${label}`}
                          className="px-3 py-1.5 rounded border text-xs opacity-75"
                          style={{ borderColor: tokens.border }}
                        >
                          {label}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : section === 'about' ? (
                <div className="space-y-4 max-w-2xl">
                  <div className="space-y-1 border-b pb-3" style={{ borderColor: tokens.border }}>
                    <div className="text-[11px] font-semibold uppercase tracking-wide" style={{ color: tokens.accent }}>
                      About This Release
                    </div>
                    <h3 className="text-lg font-bold">GanttRight 1.2.1 (In Progress — Not Yet Baselined)</h3>
                    <p className="text-xs" style={{ color: tokens.muted }}>
                      Compared against the previous baselined release: GanttRight 1.1 (v1.1.0)
                    </p>
                  </div>

                  <p className="text-sm leading-relaxed">
                    GanttRight 1.2.1 focuses on making application help, visual customization discovery, and daily
                    workspace navigation clearer and faster—building directly on the scheduling and Task Information
                    improvements introduced in GanttRight 1.1.
                  </p>

                  <p className="text-sm leading-relaxed">
                    The Help ribbon tab has been streamlined down to three equal-sized large controls—Help Center,
                    Undo History, and About—removing the extra Customizations and Shortcuts buttons from the ribbon
                    while keeping every topic inside the Help Center. Across Getting Started, Customizations,
                    Scheduling &amp; Undo, and File Formats, each menu now presents a clean list of topics that opens
                    a dedicated Narrative Help submenu with full explanations, a link directly to the matching menu
                    when applicable, and a Back button to return to the Help Center main menu.
                  </p>

                  <div
                    className="rounded-md border p-4 space-y-2"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  >
                    <div className="text-xs font-bold uppercase tracking-wide" style={{ color: tokens.muted }}>
                      What Is New in 1.2.1 Over 1.1
                    </div>
                    <ul className="space-y-1.5 text-xs leading-relaxed list-disc pl-5">
                      <li>
                        <strong>Streamlined Help Ribbon Tab:</strong> displays only three matching large buttons—Help
                        Center, Undo History, and About (also normalized for previously saved ribbon layouts).
                      </li>
                      <li>
                        <strong>Narrative Help Submenus:</strong> Getting Started, Customizations, Scheduling &amp;
                        Undo, and File Formats now show clean topic lists that open dedicated narrative screens with
                        direct menu links (where applicable) and a Back to Help Center button.
                      </li>
                      <li>
                        <strong>Dedicated Customizations Guide:</strong> explains menus &amp; ribbon customization,
                        Gantt bar styles, bar colors &amp; theme fallbacks, dependency arrow visibility, Task Table
                        fonts/colors &amp; WBS 0 summary row, columns/duration units/row height, working time &amp;
                        holidays, and the Task Information pane.
                      </li>
                      <li>
                        <strong>Synced Dependency Lines / Arrows Toggle:</strong> File Settings now surfaces a clearly
                        labeled “Show dependency lines / arrows in Gantt chart” checkbox in both Bar Colors &amp;
                        Style and Gantt Display Area, updating the live bar preview immediately.
                      </li>
                      <li>
                        <strong>Task Information Quick Close:</strong> added a compact × close button in the top-right
                        header of the Task Information pane so it can be dismissed without switching to the Task tab.
                      </li>
                      <li>
                        <strong>About This Release Page:</strong> replaced the Release Roadmap tab with this full
                        narrative summary of what the current release introduces over version 1.1.
                      </li>
                      <li>
                        <strong>Feedback Menu Item:</strong> added a dedicated Feedback page with a product overview
                        and direct links to GitHub Discussions for New Ideas and Bugs &amp; Fixes.
                      </li>
                    </ul>
                  </div>

                  <p className="text-xs leading-relaxed" style={{ color: tokens.muted }}>
                    <strong>Note on baseline status:</strong> GanttRight 1.2.1 is currently in progress and has not
                    yet been baselined. GanttRight 1.1 (v1.1.0)—which introduced direct binary .mpp import,
                    spelled-out constraints with Constraint Date toggling, tabbed Task Information (Predecessors 5–30
                    rows and Resources 3–30 rows), and grouped leveling undo—remains the latest baselined release and
                    download bundle until you choose to baseline 1.2.1.
                  </p>
                </div>
              ) : (
                <div className="space-y-4 max-w-2xl">
                  <div className="space-y-1 border-b pb-3" style={{ borderColor: tokens.border }}>
                    <div className="text-[11px] font-semibold uppercase tracking-wide" style={{ color: tokens.accent }}>
                      Feedback
                    </div>
                    <h3 className="text-lg font-bold">Share Your Feedback on GanttRight</h3>
                  </div>

                  <p className="text-sm leading-relaxed">
                    Thank you for trying <strong>GanttRight</strong>! Your time, real-world testing, and feedback help
                    shape every release and keep the app practical, dependable, and easy to use.
                  </p>

                  <p className="text-sm leading-relaxed" style={{ color: tokens.muted }}>
                    GanttRight is a clean-room project management and Critical Path Method (CPM) scheduling workbench
                    available on both the Web and Linux Desktop. It lets you plan WBS hierarchies, manage dependencies
                    and constraints, track baselines, level overallocated resources with grouped undo, customize the
                    Gantt view, and import/export schedules including Microsoft Project (.mpp) and MS Project XML.
                  </p>

                  <div className="space-y-3 pt-1">
                    <div
                      className="rounded-md border p-4 flex flex-wrap items-center justify-between gap-3"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      <div className="space-y-1 max-w-md">
                        <div className="text-xs font-bold">New Ideas &amp; Feature Requests</div>
                        <p className="text-xs leading-relaxed" style={{ color: tokens.muted }}>
                          Have an idea for a new feature, customization, or workflow improvement? Share it on GitHub
                          Discussions.
                        </p>
                        <div className="text-[11px] font-mono break-all" style={{ color: tokens.accent }}>
                          https://github.com/aagront-glitch/GanttRight/discussions/2
                        </div>
                      </div>
                      <a
                        href="https://github.com/aagront-glitch/GanttRight/discussions/2"
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded text-white shrink-0"
                        style={{ background: tokens.accent }}
                      >
                        Submit New Idea
                        <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                      </a>
                    </div>

                    <div
                      className="rounded-md border p-4 flex flex-wrap items-center justify-between gap-3"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      <div className="space-y-1 max-w-md">
                        <div className="text-xs font-bold">Bugs or Requested Fixes</div>
                        <p className="text-xs leading-relaxed" style={{ color: tokens.muted }}>
                          Found unexpected behavior, a display glitch, or an import/export issue? Let us know so we
                          can investigate and fix it.
                        </p>
                        <div className="text-[11px] font-mono break-all" style={{ color: tokens.accent }}>
                          https://github.com/aagront-glitch/GanttRight/discussions/3
                        </div>
                      </div>
                      <a
                        href="https://github.com/aagront-glitch/GanttRight/discussions/3"
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded text-white shrink-0"
                        style={{ background: tokens.accent }}
                      >
                        Report Bug / Fix
                        <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                      </a>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
