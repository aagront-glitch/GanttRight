# GanttRight™ (v1.3.0 — Baselined Production Release)

GanttRight is an original, clean-room desktop project management application for Linux built with **Python 3.10+** and **PyQt6**, with **headless CLI support** (`ganttright`) for select scheduling, validation, reporting, leveling, and export/conversion commands. It re-implements core CPM scheduling workflows (tasks, WBS hierarchy, dependencies with lag/lead, working-time calendars, resources, leveling, XML/MPX/CSV/PDF handling) behind a custom-built Fluent-style ribbon interface.

## Legal & Clean-Room Attribution

- No Microsoft code, icons, fonts, or trademarks are included, and no cloud sign-in, OneDrive, or telemetry connections exist.
- The scheduling core is a **clean-room re-implementation** inspired by the documented behavior of the open-source [ProjectLibre](https://github.com/ProjectLibre/ProjectLibre) project. Please verify upstream CPAL/open-source licensing obligations when redistributing derived documentation or sample files.
- The built-in pure-Python MPP14+ reader (`ganttcraft/io/mpp14.py`) adapts binary format layout and decoding rules from `mpp-reader-js` (LGPL-3.0) for native desktop parity with the web workbench.
- Icons are generated procedurally via `QPainter` in `ganttcraft/ui/icons.py`.

## Quick Start (Recommended for Testing)

```bash
# Ubuntu / Debian system libs (one-time)
sudo apt install -y python3-venv python3-pip libxcb-cursor0 libgl1 libxkbcommon-x11-0

chmod +x run.sh ganttright packaging/build_appimage.sh
./run.sh
```

You can also pass a project file directly: `./run.sh path/to/schedule.xml`.

## Task Custom Fields (Up to 30 per Project, Tasks Only)

Open **Project → Properties → Custom Fields** to define up to **30 task-only custom fields** per project (not applied to resources):

- **Custom Field Name:** Format-restricted validation prevents reserved project field names and duplicates within the same file.
- **Summary Rows Pull-Down (Default: `None (Blank)`):** Placed right after the name field with plain-language options:
  - `None (Blank)` (default)
  - `Compute Using Formula`
  - `Sum (Total of Subtasks)`
  - `Average (Mean of Subtasks)`
  - `Minimum (Lowest / Earliest Subtask)`
  - `Maximum (Highest / Latest Subtask)`
  - `Count (Number of Subtasks)`
  - `Any Yes (Yes if Any Subtask is Yes)`
  - `All Yes (Yes if Every Subtask is Yes)`
- **Field Type:** `Date`, `Duration`, `Text`, `Flag`, or `Number`.
- **Field Formula:** Large monospace editor where a leading `=` is optional and ignored during computation. Powered by a safe zero-`eval` parser/evaluator (`ganttcraft/core/custom_fields.py`) supporting standard math, comparison, logical, and text operators, field/function insert menus, live preview, chaining with cycle detection, and standard Microsoft Project custom field functions (Conditional, Project & Date/Time, Conversion, Math, and Text).
- **Columns & Persistence:** Toggle and reorder custom columns in **Columns & Duration**, display rollups on summary rows, save/load definitions inside MSPDI XML (`<GanttRightCustomFields>` including `summary` rollup setting), and export evaluated values to CSV.

## Headless Command-Line Interface (CLI)

CLI mode is **supported for the specific commands listed below** (no display server or PyQt6 import required) for Linux terminal workflows, SSH sessions, scripts, and CI pipelines. Interactive task editing, Gantt chart rendering, and UI customization remain GUI-only:

```bash
./ganttright info samples/sample_schedule.xml               # Schedule summary & span
./ganttright check samples/sample_schedule.xml              # Validate cycles, links, deadlines, overallocations
./ganttright check samples/sample_schedule.xml --strict --json
./ganttright critical samples/sample_schedule.xml           # List critical path tasks
./ganttright tasks samples/sample_schedule.xml --milestones # Filter: --critical, --overdue, --incomplete, --search
./ganttright resources samples/sample_schedule.xml --overallocated
./ganttright usage samples/sample_schedule.xml --mode resource --scale week --csv usage.csv
./ganttright level samples/sample_schedule.xml -o leveled.xml
./ganttright export samples/sample_schedule.xml --format json > schedule.json
./ganttright convert plan.mpp -o plan.xml                   # Auto-detects .xml, .csv, or .json
./ganttright backends                                       # Check local .mpp import backends
```

Shorthand flags `--check`, `--info`, `--export-csv`, `--export-xml`, `--export-json`, and `--version` are also supported. Running with no arguments (or a single `.xml`/`.mpp`/`.mpx` path) opens the desktop GUI.

## Build & Run Manually from Source

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m ganttcraft
```

## Run Unit & Regression Tests

Includes **57 unit & regression tests** (including `tests/test_cli.py` and `tests/test_custom_fields.py`):

```bash
python3 -m unittest discover -s tests -v
# or with pytest:
pytest -v
```

## Linux Packaging (AppImage)

**Chosen Format:** `AppImage` (built from a PyInstaller `--onedir` bundle + `appimagetool`).

**Why AppImage:**
- Zero background daemon or system store dependency (works identically on Debian/Ubuntu, Fedora, Arch, NixOS, and immutable desktops).
- Bundles Python, PyQt6, Qt6 Wayland/XCB plugins, `.desktop` file, AppStream metainfo, and original SVG icon inside a single versioned executable.
- `AppRun` explicitly exports `QT_AUTO_SCREEN_SCALE_FACTOR=1` and `QT_QPA_PLATFORM="wayland;xcb"` for clean High-DPI scaling across both Wayland and X11.

**Reproducible Build:**

```bash
chmod +x packaging/build_appimage.sh
./packaging/build_appimage.sh
```

Output: `GanttRight-1.3.0-<arch>.AppImage` (plus staged `build/GanttRight.AppDir` if `appimagetool` is not installed).

## File Formats

| Format | Import | Export | Notes |
| --- | :---: | :---: | --- |
| Microsoft Project `.mpp` | Yes | — | Built-in zero-Java MPP14+ reader (Project 2010–365, pure Python stdlib). Optional Tier 1: `mpxj` + Java JRE (`pip install mpxj`) for legacy Project 98–2007 `.mpp` files. |
| MS Project XML (MSPDI 2007) | Yes | Yes | Preserves WBS, durations (`PT#H#M#S`), FS/SS/FF/SF links, lag/lead (tenths of min), constraints, deadlines, baselines `0–9`, holiday exceptions, resources, assignments, and `<GanttRightCustomFields>` (formulas & summary row rollups). |
| Legacy MPX | Yes | — | Text-delimited records `30` (project), `50` (resources), `70` (tasks/predecessors), `75` (assignments). |
| CSV | — | Yes | Dynamically exports every exposable Task Sheet column that has values, including evaluated task custom fields. |
| PDF | — | Yes | Rendered via Qt `QPrinter` (`PdfFormat`). |

## Ribbon Customization Guide

Open **File → Options → Customize Ribbon** (or click the Quick Access Toolbar dropdown):
- Show/hide any tab or reorder tabs with **Up / Down**.
- Create custom tabs and groups.
- Add or remove commands and toggle **Large / Small** icon sizing per command.
- Click **Reset Ribbon to Defaults** to restore the factory layout.
- All settings, window dimensions, theme (`light`, `dark`, `colorful`), and recent files persist to `~/.config/ganttcraft/config.json`.

## Feature Parity & Roadmap

- **Implemented in 1.3.0 (Production Release — Baselined):** **Task Custom Fields (up to 30 per project, tasks only)** under **Project → Properties → Custom Fields** (`ganttcraft/core/custom_fields.py`, `ganttcraft/ui/custom_fields_dialog.py`) with format-restricted names, **Summary Rows** pull-down (default `None (Blank)`, plus `Compute Using Formula`, `Sum`, `Average`, `Minimum`, `Maximum`, `Count`, `Any Yes`, `All Yes`), 5 field types (`Date`, `Duration`, `Text`, `Flag`, `Number`), MS Project formula functions (optional leading `=`), live preview, Task Sheet column rendering/reordering, XML (`<GanttRightCustomFields>`) persistence, and CSV export; plus full **headless Linux CLI** (`ganttright` / `python -m ganttcraft`, `ganttcraft/cli.py`) with zero PyQt6 startup overhead: `info`, `check` (`--strict`, `--json`, exit codes `0`/`1`/`2`), `critical`, `tasks` (filters & search), `resources`, `usage` (Day/Week/Month CSV/JSON), `level` (`--clear`, XML save), `export` (`xml`, `csv`, `resources-csv`, `usage-csv`, `json`), `convert`, `backends`, and shorthand flags (`--check`, `--info`, `--export-*`, `--version`).
- **Implemented in 1.2.3:** Time-phased **Resource Usage** & **Task Usage** grids (`ganttcraft/core/timephased.py`, `ganttcraft/ui/usage_grid_widget.py`) with expandable hierarchies, synchronized **Day / Week / Month** timelines, calendar- & contour-aware integer-minute allocation math, **Hours / Units %** toggle, **Overallocated Only** filter, color legend, overallocation highlighting with capacity tooltips, and CSV export; **interactive Gantt bar edge-resizing** with live preview tooltip, `Esc` cancel, and single-step `Ctrl+Z` undo; **auto-save & crash recovery** (atomic 60-second snapshots in `~/.local/share/GanttRight/recovery/`, automatic cleanup on save/close, Restore/Discard prompt); **drag-and-drop column reordering & persistent widths** across Task, Resource Sheet, Resource Usage, and Task Usage views (pinned **ID**, toggleable **WBS**, pinned **Task Name / Resource Name**, splitter persistence, **Reset Columns to Default**); **enlarged compact Fluent Ribbon** (13px buttons/tabs, 12px captions, left-packed groups with no extra horizontal spread); streamlined 3-button Help tab, Narrative Help submenus, splash screen, blank startup schedule with `samples/sample_schedule.xml`, and updated AppImage packaging.
- **Implemented in 1.1.0:** Native zero-Java MPP14+ binary `.mpp` import (`ganttcraft/io/mpp14.py`, Project 2010–365) plus optional `mpxj` support for legacy Project 98–2007 files, **spelled-out Task Constraints** with abbreviations in parentheses and a **Constraint Date** field enabled only for non-ASAP/ALAP constraints, **tabbed Task Information panel** (**General**, **Predecessors** table with 5 initial rows, ID/Task Name/Type abbreviation/Lag `0d` up to 30, and **Resources** rows with 3 initial rows, allocation `%`, up to 30), nested multi-level undo grouping (`CompoundCommand`) for complex resource leveling runs & Clear Leveling Delays, interactive searchable **Help Center (`F1`)** with live `.mpp` backend status and jump-back Undo History, plus everything from baselined 1.0.
- **Planned for 1.3.1+ (Incremental Releases):** Crisp **PNG / SVG Gantt export**, **Quick Task Search & Filter Bar (`Ctrl+F`)**, optional **baseline variance / “Slipped vs. Baseline” indicator & filter**, and **native `.deb` packaging** with MIME associations alongside the AppImage.
- **Deprioritized / out of scope:** EVMS (BCWS/BCWP/ACWP) S-curves and multi-page plotted Gantt printing.
