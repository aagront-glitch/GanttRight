# GanttRight

**Latest Baselined Release: GanttRight 1.0 (`v1.0.0`)** · *Next planned release: GanttRight 1.1*

GanttRight is a clean-room project management and CPM scheduling application delivered as both an **interactive web workbench** (React + TypeScript + Vite) and a **native Linux desktop application** (Python 3.10+ & PyQt6). It combines classic critical-path scheduling—WBS hierarchy, dependencies with lag/lead, working-time calendars, baselines, resource leveling, and Microsoft Project XML interoperability—with a customizable Fluent-style ribbon interface.

---

## Highlights (v1.0.0)

- **Fluent-Style Ribbon UI:** Colored header bar, Quick Access Toolbar, KeyTips (`Alt`), Light / Dark / Colorful themes (Colorful green default), and persistent Ribbon customization stored in `~/.config/ganttcraft/config.json`.
- **Interactive Gantt Chart & Synchronized Task Table:** Locked header/row heights, synchronized vertical scrolling, custom-painted 3D rounded bars (with configurable corner radius, bar height, and shading), summary brackets, milestones, dependency arrows routed cleanly behind bars and labels, drag-to-link, and zoom controls.
- **Task Information Inspector:** Right-side panel toggled from the **Information** button (or Details Pane toggle) with live editing for task name, duration (unit-aware, disabled on summaries), priority, constraint type, calculated Start/Finish/Total Slack dates, predecessor links, resource assignments, and notes.
- **File Settings (Project tab → Properties):**
  - **Bar Colors & Style:** Customize colors for normal, critical, summary, milestone, progress overlay, dependency/critical arrows, status date line, and baseline ghost bars; toggle 3D shading and right-side bar labels.
  - **Task Table:** Custom font family and size, text/header/row/alternating/summary row colors, alternating row striping, and **Show Project Summary Task** (`WBS 0`).
  - **Columns & Duration:** Switch duration units (`m`, `h`, `d`, `w`), show/hide/reorder columns, and adjust row height.
  - **Working Time & Display Area:** Project start/status dates, hours/day, days/week, active weekdays, shift windows, holiday exceptions, timescale format, zoom, and grid/arrow/baseline toggles.
- **Multi-Baseline Support (Save Baseline Popup):** Save, overwrite, clear, and display **Main Baseline** plus **Baselines 1–9**, each tracking its last-saved timestamp with full-project or selected-task scope.
- **Dedicated Save Area (File menu):** Active file path, last-saved timestamp, project rename, Save (`Ctrl+S`), Save As, XML/CSV/PDF export, recent files list, and Linux bundle export (`GanttRight-1.0.0-linux.zip`) from the web UI.
- **Additional Views:** Network Diagram, WBS Tree, Resource Sheet, Report view, and Backstage file menu.

---

## Scheduling & File Interoperability

| Format | Import | Export | Details |
| --- | :---: | :---: | --- |
| **MS Project XML (`mspdi_pj12.xsd`)** | Yes | Yes | Follows the Microsoft Project 2007 XML schema (`SaveVersion=12`, ordered `Calendars` → `Tasks` → `Resources` → `Assignments`, synthetic `UID 0` project summary task, ISO-8601 durations, tenths-of-minute lag/slack, numeric MSPDI enums, baselines `0–9`, holiday exceptions). |
| **Legacy MPX** | Yes | — | Text-delimited records `30` (project), `50` (resources), `70` (tasks/predecessors), and `75` (assignments). |
| **CSV** | — | Yes | Dynamically exports every exposable Task Sheet column that contains at least one populated value (RFC-4180 escaped, honoring configured duration units). |
| **PDF** *(Linux desktop)* | — | Yes | Rendered via Qt `QPrinter` (`PdfFormat`). |

Core scheduling features include WBS summary rollups, milestones, effort/duration task modes (`fixed_duration`, `fixed_units`, `fixed_work`), all 8 constraint types (`ASAP` through `FNLT`), deadlines, `FS`/`SS`/`FF`/`SF` dependencies with lag/lead, base and resource calendars with shift exceptions, resource contouring, priority-based resource leveling, and command-stack undo/redo.

---

## Repository Layout

```text
GanttRight/
├── src/                        # React + TypeScript + Vite web workbench
│   ├── App.tsx                 # Main application state, commands, and I/O wiring
│   ├── components/ganttcraft/  # Ribbon, Gantt split view, Backstage, File Settings,
│   │                           #   Save Baseline, Options, and alternate views
│   └── ganttcraft/             # CPM scheduler, MSPDI XML / CSV export, Linux zip bundler
├── linux_app/                      # Linux desktop releases (organized by version)
│   └── GanttRight-1.0/             # Latest baselined release (v1.0.0, Python + PyQt6)
│       ├── ganttcraft/
│       │   ├── core/               # Project models, CPM scheduler, calendar, leveling, commands
│       │   ├── io/                 # MSPDI XML, MPX, CSV export, config store, sample project
│       │   └── ui/                 # Main window, ribbon, Gantt chart, inspector, dialogs, themes
│       ├── packaging/              # AppImage builder, .desktop entry, AppStream metainfo, release notes
│       ├── tests/                  # Unit & regression tests (test_scheduler.py, test_io_and_config.py)
│       ├── run.sh                  # One-command virtualenv setup & launcher
│       ├── README.md               # Linux bundle documentation
│       ├── README.txt              # Plain-text copy of GanttRight 1.0 README.md
│       └── GanttRight-1.0.0-linux.zip  # Ready-to-download release archive (no nested zip)
│   # Future releases will be added alongside it (e.g., linux_app/GanttRight-1.1/)
├── package.json                # Web app scripts & dependencies
└── vite.config.ts              # Vite build configuration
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

You can download **GanttRight 1.0 (`GanttRight-1.0.0-linux.zip`)** in either of two ways:

- **From GitHub:** Download `linux_app/GanttRight-1.0/GanttRight-1.0.0-linux.zip` directly from the release folder.
- **From the web workbench (**File → Export Linux App**):** Generates and downloads `GanttRight-1.0.0-linux.zip` strictly from the **latest baselined release** (`linux_app/GanttRight-1.0/`), never from newer in-progress release folders.

Both archives exclude `.zip` files so neither download ever contains a nested zip inside itself.

---

## Running the Linux Desktop App (GanttRight 1.0)

### Quick Start (Ubuntu / Debian)

```bash
# One-time system libraries
sudo apt install -y python3-venv python3-pip libxcb-cursor0 libgl1 libxkbcommon-x11-0

cd linux_app/GanttRight-1.0
chmod +x run.sh packaging/build_appimage.sh
./run.sh
```

You can also open a project file directly:

```bash
./run.sh path/to/schedule.xml
```

### Manual Source Launch

```bash
cd linux_app/GanttRight-1.0
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m ganttcraft
```

### Running the Linux Test Suite

```bash
cd linux_app/GanttRight-1.0
python3 -m unittest discover -s tests -v
```

### Building a Standalone AppImage

```bash
cd linux_app/GanttRight-1.0
chmod +x packaging/build_appimage.sh
./packaging/build_appimage.sh
```

The build script runs the test suite, packages a PyInstaller `--onedir` bundle, stages `build/GanttRight.AppDir`, automatically downloads `appimagetool` into `build/tools/` if not already on `PATH`, and executes with `APPIMAGE_EXTRACT_AND_RUN=1` so packaging works without FUSE/`libfuse2`. Output: `GanttRight-1.0.0-<arch>.AppImage` alongside a `.sha256` checksum.

> See [`linux_app/GanttRight-1.0/README.md`](linux_app/GanttRight-1.0/README.md) (or plain-text [`linux_app/GanttRight-1.0/README.txt`](linux_app/GanttRight-1.0/README.txt)) and [`linux_app/GanttRight-1.0/packaging/RELEASE_NOTES.md`](linux_app/GanttRight-1.0/packaging/RELEASE_NOTES.md) for Linux-specific details.

---

## Roadmap — GanttRight 1.1

- Direct binary **`.mpp` import** (read-only import via open-source parser evaluation: MPXJ for full Project 98–365 coverage, or lightweight no-Java MPP14+ options for Project 2010+).
- Multi-level undo grouping for complex resource leveling runs.
- Multi-page Gantt pagination for PDF export/printing.
- Earned-value (BCWS / BCWP / ACWP) S-curves.
- Interactive drag-resizing of task bar duration edges.

---

## Legal & Clean-Room Attribution

- Contains no Microsoft code, icons, fonts, trademarks, cloud sign-in, OneDrive integration, or telemetry.
- The scheduling engine is a **clean-room re-implementation** inspired by the documented behavior of [ProjectLibre](https://github.com/ProjectLibre/ProjectLibre).
- Desktop icons are procedurally generated with `QPainter` in `linux_app/GanttRight-1.0/ganttcraft/ui/icons.py`; web icons use `lucide-react`.
