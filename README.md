# GanttRight™

**Latest Baselined Release: GanttRight 1.3 (`v1.3.0`)** · *Previous baseline: GanttRight 1.2.3 (`v1.2.3`)* · *Future incremental releases: `1.3.1+`*

GanttRight is a clean-room project management and CPM scheduling application delivered as an **interactive web workbench** (React + TypeScript + Vite) and a **native Linux desktop application** (Python 3.10+ & PyQt6), with **headless Linux CLI support** (`ganttright`) for specific scheduling, validation, reporting, leveling, and export/conversion commands. It combines classic critical-path scheduling—WBS hierarchy, dependencies with lag/lead, working-time calendars, baselines, resource leveling, and Microsoft Project interoperability—with a customizable Fluent-style ribbon interface.

---

## What's New in GanttRight 1.3 (`v1.3.0` — Latest Production Release)

- **Task Custom Fields (Up to 30 per Project, Tasks Only):** Open **Project → Properties → Custom Fields** on both the Web Workbench and Linux Desktop (`ganttcraft/core/custom_fields.py`, `ganttcraft/ui/custom_fields_dialog.py`, `src/ganttcraft/customFields.ts`, `src/components/ganttcraft/CustomFieldsModal.tsx`):
  - **Custom Field Name Validation:** Format-restricted naming that prevents reserved project field names and duplicates within the same file.
  - **Summary Rows Rollup Pull-Down (Default: `None (Blank)`):** Positioned directly after the field name with clear, plain-language options: `None (Blank)`, `Compute Using Formula`, `Sum (Total of Subtasks)`, `Average (Mean of Subtasks)`, `Minimum (Lowest / Earliest Subtask)`, `Maximum (Highest / Latest Subtask)`, `Count (Number of Subtasks)`, `Any Yes (Yes if Any Subtask is Yes)`, and `All Yes (Yes if Every Subtask is Yes)`.
  - **5 Supported Field Types:** `Date`, `Duration`, `Text`, `Flag`, and `Number`.
  - **Formula Editor & MS Project Functions:** Large monospace formula area where an optional leading `=` is accepted and ignored during evaluation. Includes a safe zero-`eval` parser/evaluator supporting standard math, comparison, logical, and text operators, field/function insert menus, live preview, chaining with cycle detection, and standard Microsoft Project custom field functions (Conditional, Project & Date/Time, Conversion, Math, and Text).
  - **Table & File Integration:** Custom fields render as toggleable, reorderable Task Sheet columns (including Project Summary Row rollups), persist in MSPDI XML via `<GanttRightCustomFields>` (including the `summary` rollup setting), and export dynamically to CSV.
- **Headless Linux CLI Support (`ganttright` / `python -m ganttcraft`):** CLI mode is supported for the specific headless commands below (zero display server or PyQt6 import required; interactive editing, Gantt rendering, and layout customization remain in the GUI):
  - `info <file> [--json]` — Project summary, schedule span, task/resource/milestone counts, critical path IDs, overallocations, and missed deadlines.
  - `check <file> [--strict] [--json]` — Schedule validator detecting circular dependencies, dangling/self links, missed deadlines, overallocations, and zero-duration non-milestones (exit codes `0` pass, `1` issues, `2` error).
  - `critical <file> [--units ...] [--json]` — Ordered critical path table.
  - `tasks <file> [--critical|--milestones|--overdue|--incomplete|--summary-only|--search <text>|--limit <n>|--json]` — Task listing and filtering.
  - `resources <file> [--overallocated] [--json]` — Resource workload & overallocation report.
  - `usage <file> [--mode resource|task] [--scale day|week|month] [--overallocated] [--csv [out]] [--json]` — Time-phased usage reports.
  - `level <file> [--clear] [-o out.xml|--in-place] [--json]` — Resource leveling or delay clearing from the command line.
  - `export <file> --format xml|csv|resources-csv|usage-csv|json [-o out|-]` — Pipe-friendly exports to stdout or file.
  - `convert <input> -o <output.{xml,csv,json}>` — Smart format conversion (including `.mpp` → `.xml`/`.csv`/`.json`).
  - `backends [--json]` — Reports local `.mpp` import backend availability.
  - Shorthand flags `--check`, `--info`, `--export-csv`, `--export-xml`, `--export-json`, and `--version` are also supported; running with no arguments or a bare file path launches the desktop GUI.

### Carried Forward from GanttRight 1.2.3 (`v1.2.3`)

- **Time-Phased Usage Grids (Resource Usage & Task Usage):** Expandable parent/assignment hierarchies, synchronized **Day / Week / Month** work-hours grids, integer working-minute calendar & contour math, **Hours / Units %** toggle, **Overallocated Only** filter, color legend, overallocation highlights with capacity tooltips, and direct CSV export.
- **Interactive Gantt Bar Edge Resizing:** Drag the left or right edge of any leaf task bar with a live calendar-snapped preview tooltip, `Esc` to cancel, and single-step `Ctrl+Z` undo via the `CommandStack`.
- **Auto-Save & Crash Recovery:** Quiet atomic recovery snapshots every 60 seconds when unsaved changes exist (`~/.local/share/GanttRight/recovery/`), automatic cleanup on normal save/close, and a Restore / Discard prompt on next launch.
- **Adjustable Column Order & Persistent Widths:** Drag-and-drop column header reordering across Task, Resource Sheet, Resource Usage, and Task Usage views with pinned **ID**, optional toggleable **WBS**, pinned **Task Name / Resource Name**, saved column widths and splitter positions across sessions, and **Reset Columns to Default** per view.
- **Refined Fluent Ribbon & Packaging:** Larger 13px tab/button labels and 12px group captions with taller controls, compact left-packed groups with no extra horizontal spread on wide/maximized windows, streamlined 3-button Help tab, Narrative Help submenus, and updated AppImage packaging with bundled `samples/`.

### Carried Forward from GanttRight 1.1 (`v1.1.0`)

- **Direct Microsoft Project `.mpp` Import:**
  - **Web Workbench:** Client-side binary `.mpp` import for **MPP14+ (Project 2010–365)** via `mpp-reader-js` under **File → Open** (tasks, hierarchy, durations, % complete, priorities, constraints, deadlines, dependencies with lag/lead, resources, assignments, and notes).
  - **Linux Desktop (`ganttcraft/io/mpp.py`, `ganttcraft/io/mpp14.py`):** Native pure-Python **MPP14+ (Project 2010–365)** binary `.mpp` import in **File → Open** (`Ctrl+O`) with **zero Java, Node.js, or extra dependencies required** (tasks, hierarchy, durations, milestones, % complete, priorities, constraints, deadlines, dependencies with lag/lead, resources, assignments, and plain-text notes). Optional `mpxj` + Java JRE (`pip install mpxj`) adds full legacy **Project 98–2007** support.
- **Multi-Level Undo Grouping for Complex Leveling Runs:**
  - Every delay shift applied during a multi-iteration **Resource Leveling** run (and **Clear Leveling Delays**) is wrapped in a single `CompoundCommand`. A single `Ctrl+Z` cleanly reverses the entire leveling run, and `Ctrl+Y` reapplies it.
  - Linux `CommandStack` now supports nested `begin_group()` / `end_group()` / `cancel_group()` / `group()` context managers and `undo_steps()`.
- **Task Information Tabs (General · Predecessors · Resources):**
  - **General:** Task name, duration, priority, **spelled-out Task Constraints** with abbreviations in parentheses (e.g. `As Soon As Possible (ASAP)`), a **Constraint Date** field that is disabled/greyed out for `ASAP` and `ALAP` and editable for all dated constraints, calculated schedule dates/slack, and notes.
  - **Predecessors Tab (Table):** Shows **5 rows initially** with **+ Add Row** up to **30 predecessors** per task. Columns: **ID** dropdown (excluding self and already-linked IDs), read-only auto-populated **Task Name**, **Type** relationship dropdown (full label with abbreviation in the menu, abbreviation only such as `FS`/`SS`/`FF`/`SF` in the cell), and **Lag** in days (defaults to `0d`, accepts negative, zero, or positive values).
  - **Resources Tab (Rows):** Shows **3 rows initially** with **+ Add Row** up to **30 resources** per task. Each row includes a resource dropdown (preventing duplicates), allocation `%` input, and remove button, all wired to undo/redo.
- **Interactive Help Center (`F1`):**
  - Searchable Help panel/dialog accessible from the **Help** tab (**Help Center**, **Shortcuts**, **Undo History**, **About**) or by pressing `F1`.
  - Features interactive Quick-Start action buttons, keyboard shortcuts, scheduling & leveling undo guide, file format reference (with live local `.mpp` backend detection on Linux), jump-back **Undo History**, and the release roadmap.

---

## Core Highlights (Carried Forward from v1.0.0)

- **Fluent-Style Ribbon UI:** Colored header bar, Quick Access Toolbar, KeyTips (`Alt`), Light / Dark / Colorful themes (Colorful green default), and persistent Ribbon customization stored in `~/.config/ganttcraft/config.json`.
- **Interactive Gantt Chart & Synchronized Task Table:** Locked header/row heights, synchronized vertical scrolling, custom-painted 3D rounded bars (configurable radius, height, shading), summary brackets, milestones, dependency arrows routed behind bars and labels, drag-to-link, and zoom controls.
- **Task Information Inspector:** Toggleable right-side panel wired to the **Information** button for live task editing, duration, priority, constraints, calculated dates/slack, predecessors, resource assignments, and notes.
- **File Settings (Project tab → Properties):** Customize bar colors/styles, Task Table fonts/colors/alternating rows, **Show Project Summary Task (`WBS 0`)**, duration units (`m`, `h`, `d`, `w`), visible columns, row height, working-time shifts, holidays, and Gantt display options.
- **Multi-Baseline Support (Save Baseline Popup):** Save, overwrite, clear, and display **Main Baseline** plus **Baselines 1–9**, each with its last-saved timestamp.
- **Dedicated Save Area (File menu):** Active file path, last-saved timestamp, rename, Save (`Ctrl+S`), Save As, XML/CSV/PDF export, and recent files list.
- **Additional Views:** Network Diagram, WBS Tree, Resource Sheet, Report view, and Backstage file menu.

---

## Downloads (Latest Baselined Release: GanttRight 1.3)

You can download **GanttRight 1.3 (`GanttRight-1.3.0-linux-amd64.zip`)** in either of two ways:

- **Direct GitHub Download:** [`linux_app/GanttRight-1.3/GanttRight-1.3.0-linux-amd64.zip`](linux_app/GanttRight-1.3/GanttRight-1.3.0-linux-amd64.zip)
- **From the Web Workbench (`Export Linux App`):** Generates and downloads `GanttRight-1.3.0-linux-amd64.zip` strictly from the **latest baselined release** (`linux_app/GanttRight-1.3/`).

Previous baseline archives: [`linux_app/GanttRight-1.2.3/GanttRight-1.2.3-linux-amd64.zip`](linux_app/GanttRight-1.2.3/GanttRight-1.2.3-linux-amd64.zip), [`linux_app/GanttRight-1.1/GanttRight-1.1.0-linux-amd64.zip`](linux_app/GanttRight-1.1/GanttRight-1.1.0-linux-amd64.zip), and [`linux_app/GanttRight-1.0/GanttRight-1.0.0-linux-amd64.zip`](linux_app/GanttRight-1.0/GanttRight-1.0.0-linux-amd64.zip).

All Linux release archives target **`amd64` (`x86_64`)** and exclude `.zip` files so neither GitHub nor in-app downloads ever contain a nested zip inside itself.

---

## File Interoperability

| Format | Import | Export | Details |
| --- | :---: | :---: | --- |
| **Microsoft Project (`.mpp`)** | Yes | — | **Web:** MPP14+ (Project 2010–365) via `mpp-reader-js`. **Linux:** Native zero-Java MPP14+ reader (Project 2010–365, pure Python stdlib) + optional `mpxj` & Java JRE for Project 98–2007. |
| **MS Project XML (`mspdi_pj12.xsd`)** | Yes | Yes | MS Project 2007 XML schema (`SaveVersion=12`, strict element order, `UID 0` project notes, ISO-8601 durations, tenths-of-minute lag/slack, numeric MSPDI enums, baselines `0–9`, holiday exceptions, and `<GanttRightCustomFields>` definitions including formulas & summary row rollups). |
| **Legacy MPX (`.mpx`)** | Yes *(Linux)* | — | Text-delimited records `30` (project), `50` (resources), `70` (tasks/predecessors), and `75` (assignments). |
| **CSV (`.csv`)** | — | Yes | Dynamically exports every exposable Task Sheet column containing values, including evaluated task custom fields (RFC-4180 escaped, honoring configured duration units). |
| **PDF (`.pdf`)** | — | Yes *(Linux)* | Rendered via Qt `QPrinter` (`PdfFormat`). |

---

## Repository Layout

```text
GanttRight/
├── src/                                # React + TypeScript + Vite web workbench
│   ├── App.tsx                         # Main app state, grouped undo, .mpp/XML/CSV I/O, Help wiring
│   ├── components/ganttcraft/          # Ribbon, Gantt split view, Backstage, File Settings, Custom Fields,
│   │                                   #   Save Baseline, Help Center, Options, alternate views
│   └── ganttcraft/                     # CPM scheduler, customFields.ts, timephased.ts, recovery.ts, mppImport.ts,
│                                       #   MSPDI XML/CSV export, linuxBundle.ts (pinned to GanttRight-1.3)
├── linux_app/                          # Linux desktop releases (organized by version)
│   ├── GanttRight-1.3/                 # LATEST BASELINED PRODUCTION RELEASE (v1.3.0, Desktop + CLI)
│   │   ├── ganttcraft/                 # cli.py, core/ (incl. custom_fields.py), io/, ui/ (incl. custom_fields_dialog.py)
│   │   ├── ganttright                  # Executable headless CLI launcher script
│   │   ├── packaging/                  # AppImage builder (v1.3.0), .desktop, AppStream XML, release notes
│   │   ├── samples/                    # sample_schedule.xml (optional sample to open)
│   │   ├── tests/                      # 57 unit & regression tests (incl. test_cli.py, test_custom_fields.py)
│   │   ├── run.sh                      # One-command virtualenv setup & GUI launcher
│   │   ├── README.md                   # Linux v1.3.0 documentation
│   │   ├── README.txt                  # Plain-text copy of v1.3.0 README.md
│   │   └── GanttRight-1.3.0-linux-amd64.zip  # Ready-to-download v1.3.0 archive (no nested zip)
│   ├── GanttRight-1.2.3/               # Previous baselined release (v1.2.3 — archived)
│   ├── GanttRight-1.2.2/               # Archived pre-release (v1.2.2)
│   ├── GanttRight-1.2.1/               # Archived pre-release (v1.2.1)
│   ├── GanttRight-1.1/                 # Earlier baselined release (v1.1.0 — archived)
│   │   ├── ganttcraft/                 # core/, io/ (incl. mpp.py, mpp14.py), ui/ (incl. help_dialog.py)
│   │   ├── packaging/                  # AppImage builder, .desktop, AppStream XML, release notes
│   │   ├── tests/                      # 20 unit & regression tests (test_scheduler.py, test_io_and_config.py)
│   │   ├── run.sh                      # One-command virtualenv setup & launcher
│   │   ├── README.md                   # Linux v1.1.0 documentation
│   │   ├── README.txt                  # Plain-text copy of v1.1.0 README.md
│   │   └── GanttRight-1.1.0-linux-amd64.zip  # Ready-to-download v1.1.0 archive (no nested zip)
│   └── GanttRight-1.0/                 # Earlier baselined release (v1.0.0 — archived)
│       ├── ganttcraft/
│       ├── packaging/
│       ├── tests/                      # 14 unit & regression tests
│       ├── run.sh
│       ├── README.md
│       ├── README.txt
│       └── GanttRight-1.0.0-linux-amd64.zip  # Ready-to-download v1.0.0 archive (no nested zip)
├── package.json                        # Web app scripts & dependencies
└── vite.config.ts                      # Vite build configuration
```

---

## Running the Web Workbench

Requires **Node.js 18+**.

```bash
npm install
npm run dev       # Development server on http://localhost:3000
npm run lint      # TypeScript check (tsc --noEmit)
npm run build     # Production build into dist/
```

---

## Running the Linux Desktop App & CLI (GanttRight 1.3)

### Quick Start (Ubuntu / Debian)

```bash
# One-time system libraries (GUI only; CLI runs with plain Python 3.10+)
sudo apt install -y python3-venv python3-pip libxcb-cursor0 libgl1 libxkbcommon-x11-0

# Optional for full Project 98–365 binary .mpp import:
sudo apt install -y default-jre-headless

cd linux_app/GanttRight-1.3
chmod +x run.sh ganttright packaging/build_appimage.sh
./ganttright info samples/sample_schedule.xml
./ganttright check samples/sample_schedule.xml
./run.sh
```

You can also open a project file directly:

```bash
./run.sh path/to/schedule.xml
```

### Manual Source Launch

```bash
cd linux_app/GanttRight-1.3
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m ganttcraft
```

### Running the Linux Test Suite

```bash
cd linux_app/GanttRight-1.3
python3 -m unittest discover -s tests -v
```

### Building a Standalone AppImage

```bash
cd linux_app/GanttRight-1.3
chmod +x packaging/build_appimage.sh
./packaging/build_appimage.sh
```

The build script runs the test suite, packages a PyInstaller `--onedir` bundle, stages `build/GanttRight.AppDir`, automatically downloads `appimagetool` into `build/tools/` if not on `PATH`, and executes with `APPIMAGE_EXTRACT_AND_RUN=1` so packaging works without FUSE/`libfuse2`. Output: `GanttRight-1.3.0-<arch>.AppImage` alongside a `.sha256` checksum.

> See [`linux_app/GanttRight-1.3/README.md`](linux_app/GanttRight-1.3/README.md) (or plain-text [`linux_app/GanttRight-1.3/README.txt`](linux_app/GanttRight-1.3/README.txt)) and [`linux_app/GanttRight-1.3/packaging/RELEASE_NOTES.md`](linux_app/GanttRight-1.3/packaging/RELEASE_NOTES.md) for Linux-specific details.

---

## Roadmap

### GanttRight 1.3 *(Current Baselined Production Release)*
- **Task Custom Fields (up to 30 per project, tasks only)** with MS Project formula functions, safe zero-`eval` parser, Summary Rows rollup menu (default `None (Blank)`), XML/CSV persistence, and full **headless Linux CLI** (`ganttright`), alongside time-phased **Resource Usage** & **Task Usage** grids, interactive **Gantt bar edge-resizing** with single-step undo, **auto-save & crash recovery**, **adjustable column order & persistent widths**, enlarged compact **Fluent Ribbon**, streamlined Help Center & Feedback links, and updated AppImage packaging.

### GanttRight 1.3.1+ *(Incremental Future Releases)*
- **Crisp PNG / SVG Gantt export** for sharing timelines directly in Slack, email, wikis, and slide decks.
- **Quick Task Search & Filter Bar (`Ctrl+F`)** and optional **baseline variance / “Slipped vs. Baseline” indicator & filter**.
- **Native `.deb` packaging** with MIME type associations alongside the portable `amd64` AppImage.

### Explicitly Deprioritized / Out of Scope
- **EVMS (BCWS / BCWP / ACWP) & S-curves:** Organizations doing formal earned-value management are better served by dedicated EVMS tools.
- **Multi-page plotted Gantt printing:** Kept intentionally low priority in favor of PNG/SVG export, XML, CSV, and basic PDF sharing.

---

## Legal & Clean-Room Attribution

- Contains no Microsoft code, icons, fonts, trademarks, cloud sign-in, OneDrive integration, or telemetry.
- The scheduling engine is a **clean-room re-implementation** inspired by the documented behavior of [ProjectLibre](https://github.com/ProjectLibre/ProjectLibre).
- Native desktop MPP14+ parsing (`linux_app/GanttRight-1.3/ganttcraft/io/mpp14.py`) adapts binary layout rules from `mpp-reader-js` (LGPL-3.0).
- Desktop icons are procedurally generated with `QPainter` in `linux_app/GanttRight-1.3/ganttcraft/ui/icons.py`; web icons use `lucide-react`.
