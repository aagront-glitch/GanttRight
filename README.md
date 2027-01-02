# GanttPath™

**Latest Production Release: GanttPath 1.3 (`v1.3.0`)** · Linux & macOS (from source) Desktop (PyQt6) & Headless CLI

GanttPath is a modern, bloat-free project management and Critical Path Method (CPM) scheduling application for **Linux and macOS**. It gives you the scheduling tools you actually use—WBS hierarchies, dependencies with lag/lead, working-time calendars, resource leveling, baselines, task custom fields, and Microsoft Project `.mpp` interoperability—without Java runtimes, cloud sign-ins, telemetry, or enterprise bloat.

![GanttPath 1.3 Desktop Screenshot](https://github.com/aagront-glitch/GanttPath/blob/main/public/assets/aistudio/Screenshot_GanttPath_1-3.png?raw=true)

---

## Why GanttPath?

* **Native Desktop Experience (Linux & macOS):** Built with Python 3.10+ & PyQt6 (not Java Swing), so text is sharp on High-DPI / Retina screens, Linux Wayland/X11 and macOS Cocoa work cleanly, and Light/Dark/Colorful themes look right at home.
* **Zero-Java `.mpp` Import:** Opens modern Microsoft Project files (`.mpp` for Project 2010–365) out of the box using pure Python—no JVM or extra runtime required. Optional `mpxj` + Java adds legacy Project 98–2007 support.
* **No Bloat, No Tracking:** Fully offline-first. No cloud account, no OneDrive integration, no telemetry, and no root/Snap/Flatpak overhead required.
* **Scriptable Headless CLI:** Validate schedules, inspect the critical path, check overallocations, level resources, and convert `.mpp` files straight from your terminal or CI/CD pipeline on Linux or macOS.

---

## Key Features (v1.3.0)

### Desktop App (`PyQt6`)
* **Multi-Language Support (8 Built-In Languages):** Built right in with no download or separate install required: **English (`en`)**, **German (`de`)**, **Spanish (`es`)**, **Simplified Chinese (`zh_CN`)**, **Japanese (`ja`)**, **Brazilian Portuguese (`pt_BR`)**, **French (`fr`)**, and **Korean (`ko`)**. Auto-detects your system language on first launch, and can be switched anytime in **File → Options → Language** or via the CLI (`--lang` / `ganttpath lang`).
* **Interactive Gantt Chart & Task Table:** Synchronized scrolling, drag-to-link dependencies, drag-and-drop bar edge resizing with live calendar-snapped tooltips, 3D rounded bars, summary brackets, milestones, and toggleable dependency arrows.
* **Task Custom Fields (Up to 30 per Project, Tasks Only):** Open **Project → Properties → Custom Fields** to create up to 30 custom task columns (`Date`, `Duration`, `Text`, `Flag`, or `Number`) with format-restricted name validation, a **Summary Rows** rollup pull-down (defaulting to `None (Blank)`, plus `Compute Using Formula`, `Sum`, `Average`, `Minimum`, `Maximum`, `Count`, `Any Yes`, and `All Yes`), and a safe zero-`eval` formula editor supporting Microsoft Project custom field functions with an optional leading `=`.
* **Time-Phased Usage Grids:** Dedicated **Resource Usage** and **Task Usage** views with Day/Week/Month scales, Hours/Units % toggle, overallocation highlights, capacity tooltips, and CSV export.
* **Ergonomic Editing & Undo:** Collapsible right-hand **Task Information** pane (General, Predecessors, Resources tabs) so you can edit without modal pop-up fatigue, plus single-step `Ctrl+Z` undo for entire **Resource Leveling** runs and a jump-back **Undo History** dialog.
* **Customization & Persistence:** Light, Dark, and Colorful (green) themes; customizable fonts, bar geometry, row heights, duration units (`m`/`h`/`d`/`w`), optional WBS 0 project summary row, and drag-and-drop column reordering saved across sessions.
* **Auto-Save & Crash Recovery:** Atomic recovery snapshots every 60 seconds when unsaved changes exist (`~/.local/share/GanttPath/recovery/`), with a Restore / Discard prompt on next launch.
* **Multi-Baseline & Alternate Views:** Main Baseline plus Baselines 1–9 with timestamps, Network Diagram, WBS Tree, Resource Sheet, Report view, and an interactive searchable Help Center (`F1`).

### Headless CLI (`ganttpath`) — Linux & macOS
Runs with zero display server or PyQt6 import required—ideal for automation, scripts, and CI/CD pipelines:

| Command | Description |
| :--- | :--- |
| `info <file> [--json]` | Project summary, span, counts, critical path IDs, overallocations, and missed deadlines. |
| `check <file> [--strict] [--json]` | Schedule validator for circular/dangling/self links, missed deadlines, overallocations, and zero-duration tasks (exit codes: `0` pass, `1` issues, `2` error). |
| `critical <file> [--units ...] [--json]` | Ordered critical path table. |
| `tasks <file> [filters] [--json]` | List and filter tasks (`--critical`, `--milestones`, `--overdue`, `--incomplete`, `--summary-only`, `--search`, `--limit`). |
| `resources <file> [--overallocated] [--json]` | Resource workload and overallocation report. |
| `usage <file> [--mode resource\|task] [--scale day\|week\|month]` | Time-phased usage reports with `--overallocated`, `--csv [out]`, and `--json`. |
| `level <file> [--clear] [-o out.xml \| --in-place] [--json]` | Run resource leveling or clear delays from the command line. |
| `export <file> --format xml\|csv\|resources-csv\|usage-csv\|json` | Pipe-friendly exports to stdout or file (`-o out\|-`). |
| `convert <input> -o <output.{xml,csv,json}>` | Convert schedules across formats (including `.mpp` → `.xml`/`.csv`/`.json`). |
| `backends [--json]` | Check local `.mpp` import backend availability. |
| `lang [list\|set\|install]` | List built-in/custom languages, persist the default language (`auto` or code), or install a custom JSON pack. |

*(Running `ganttpath` with no arguments or a bare file path launches the desktop GUI. Global flag `--lang <code>` overrides language for a single run, e.g. `./ganttpath --lang es info samples/sample_schedule.xml`. Shorthand flags `--check`, `--info`, `--export-csv`, `--export-xml`, `--export-json`, and `--version` are also supported.)*

---

## Downloads

* **Latest Release (v1.3.0):** [GanttPath-1.3.0-linux-amd64.zip](https://github.com/aagront-glitch/GanttPath/blob/main/linux_app/GanttPath-1.3/GanttPath-1.3.0-linux-amd64.zip) *(works on **Linux** and **macOS from source**; recommended: also attach this and the Linux AppImage to GitHub **Releases**)*
* **Archived Baselines:** Previous archives (`v1.2.3`, `v1.1.0`, `v1.0.0`) remain available under `linux_app/`.

The standalone AppImage targets Linux `amd64` (`x86_64`). **macOS (Apple Silicon M1–M4 & Intel)** runs directly from the same Python source archive via `./run.sh` and `./ganttpath`—no `.dmg` installer is required (see **Quick Start (macOS)** below).

---

## Languages & Localization (No Extra Install Required)

All **8 languages** are bundled inside both the `.zip` archive and the AppImage—they work **100% offline** with no separate download or installer step:

| Code | Language | Native Name |
| :--- | :--- | :--- |
| `en` | English *(default / fallback)* | English |
| `de` | German | Deutsch |
| `es` | Spanish | Español |
| `zh_CN` | Simplified Chinese | 简体中文 |
| `ja` | Japanese | 日本語 |
| `pt_BR` | Brazilian Portuguese | Português (Brasil) |
| `fr` | French | Français |
| `ko` | Korean | 한국어 |

**How to switch languages:**
* **Automatic (default):** GanttPath reads your system locale (`GANTTPATH_LANG`, `LC_ALL`, `LC_MESSAGES`, or `LANG`) on launch.
* **Desktop GUI:** Open **File → Options → General & Theme → Language**, select a language (or **Auto-detect**), and click **OK**. Changes apply immediately and are saved to `~/.config/ganttcraft/config.json`.
* **Headless CLI:**
  ```bash
  ./ganttpath lang list                                 # Show all languages & active setting
  ./ganttpath lang set es                               # Save Spanish as default for CLI & GUI
  ./ganttpath --lang de info samples/sample_schedule.xml  # One-off override (keeps JSON keys English)
  ./ganttpath lang set auto                             # Return to system auto-detection
  ```
* **Optional custom/community packs:** Drop any `<code>.json` catalog into `~/.config/ganttcraft/locales/` or install it with `./ganttpath lang install path/to/it.json`. Missing keys automatically fall back to English. *(XML tags, formula function names like `IIf`/`ProjDateDiff`, CLI commands, and `--json` keys stay in English so project files and scripts remain portable worldwide.)*

---

## File Interoperability

| Format | Import | Export | Details |
| :--- | :---: | :---: | :--- |
| **Microsoft Project (`.mpp`)** | Yes | — | Native zero-Java MPP14+ reader (Project 2010–365). Optional `mpxj` + Java JRE adds legacy Project 98–2007 support. |
| **MS Project XML (`mspdi_pj12.xsd`)** | Yes | Yes | Strict MS Project 2007 XML schema (`SaveVersion=12`, baselines 0–9, `<Exceptions>` holiday exceptions, ISO-8601 durations, standard `<ExtendedAttributes>` custom fields + lossless formula/rollup metadata via XML processing instruction). |
| **Legacy MPX (`.mpx`)** | Yes | — | Text-delimited records 30, 50, 70, and 75. |
| **CSV (`.csv`)** | — | Yes | Exports all populated Task Sheet columns including evaluated task custom fields (RFC-4180 escaped, honors configured duration units). |
| **PDF (`.pdf`)** | — | Yes | Rendered via Qt `QPrinter`. |

---

## Quick Start (Linux — Ubuntu / Debian)

```bash
# One-time system libraries (GUI only; CLI runs with plain Python 3.10+)
sudo apt install -y python3-venv python3-pip libxcb-cursor0 libgl1 libxkbcommon-x11-0

# Optional: legacy Project 98–2007 binary .mpp support
sudo apt install -y default-jre-headless

cd linux_app/GanttPath-1.3
chmod +x run.sh ganttpath packaging/build_appimage.sh

# Try the headless CLI on the bundled sample schedule
./ganttpath info samples/sample_schedule.xml
./ganttpath check samples/sample_schedule.xml

# Launch the desktop GUI
./run.sh
```

You can also pass a file directly: `./run.sh path/to/schedule.xml`

## Quick Start (macOS — Apple Silicon & Intel, Run from Source)

GanttPath 1.3 runs natively on macOS directly from Python source (no `.dmg` needed, and no Apple Gatekeeper warning to bypass):

```bash
# One-time setup: install Python 3.10+ via Homebrew (if not already installed)
brew install python@3.12

# Optional: legacy Project 98–2007 binary .mpp support
# brew install openjdk

# Clone the repo (or unzip GanttPath-1.3.0-linux-amd64.zip and cd into it)
cd linux_app/GanttPath-1.3
chmod +x run.sh ganttpath

# Try the headless CLI on the bundled sample schedule
./ganttpath info samples/sample_schedule.xml
./ganttpath check samples/sample_schedule.xml

# Launch the desktop GUI (creates .venv & installs PyQt6 on first run)
./run.sh
```

You can also pass a file directly: `./run.sh path/to/schedule.xml`.

**macOS Notes:**
* On first launch, `./run.sh` automatically creates a local `.venv` and installs `PyQt6` and `olefile`, then starts the app using Qt's native Cocoa backend.
* Settings, custom language packs, and auto-save recovery snapshots are stored in `~/.config/ganttcraft/` and `~/.local/share/GanttPath/recovery/` (same paths as Linux).
* On macOS, Qt automatically maps standard editing shortcuts to `⌘ Cmd` (e.g., `⌘+Z`, `⌘+S`, `⌘+O`, `⌘+C`, `⌘+V`).
* Optional: you can also run without `run.sh` after activating `.venv` via `python3 -m ganttcraft`.

### Building a Standalone Linux AppImage

```bash
cd linux_app/GanttPath-1.3
chmod +x packaging/build_appimage.sh
./packaging/build_appimage.sh
```

This runs the 63-test suite, creates a PyInstaller bundle, downloads `appimagetool` if needed, and outputs `GanttPath-1.3.0-<arch>.AppImage` alongside a `.sha256` checksum.

### Running Tests

```bash
cd linux_app/GanttPath-1.3
python3 -m unittest discover -s tests -v
```

---

## Repository Layout

```text
GanttPath/
├── linux_app/
│   ├── GanttPath-1.3/           # Latest production release (v1.3.0, Desktop + CLI)
│   │   ├── ganttcraft/          # cli.py, core/ (incl. custom_fields.py, i18n.py), io/, ui/, locales/
│   │   ├── ganttpath            # Headless CLI launcher
│   │   ├── packaging/           # AppImage builder, .desktop, AppStream XML, release notes
│   │   ├── samples/             # Bundled sample_schedule.xml
│   │   ├── tests/               # 63 unit & regression tests (incl. test_cli.py, test_custom_fields.py, test_i18n.py)
│   │   └── run.sh               # Virtualenv setup & GUI launcher
│   └── ...                      # Archived baseline releases (v1.0.0 – v1.2.3)
└── src/                         # Internal React + TypeScript companion workbench
```

*(Note: A React + TypeScript companion workbench lives in `src/` for internal development and testing. The public, supported release is the Python/PyQt6 desktop app and CLI for Linux and macOS (from source).)*

---

## Roadmap

### Planned for 1.3.1+
* Crisp PNG / SVG Gantt chart export for Slack, email, wikis, and slides
* Quick Task Search & Filter Bar (`Ctrl+F`)
* Optional baseline variance / "Slipped vs. Baseline" indicator & filter
* Native `.deb` packaging with MIME type associations

### Explicitly Out of Scope
To keep GanttPath fast and focused, the following are intentionally deprioritized:
* **EVMS (BCWS / BCWP / ACWP) & S-curves:** Better served by dedicated earned-value management tools.
* **Multi-page plotted Gantt printing:** Prioritized below PNG/SVG export, XML, CSV, and basic PDF sharing.

---

## Legal & Clean-Room Attribution

* Contains **no Microsoft code, icons, fonts, trademarks, cloud sign-in, OneDrive integration, or telemetry**.
* The scheduling engine is a clean-room re-implementation inspired by the documented behavior of [ProjectLibre](https://github.com/ProjectLibre/ProjectLibre).
* Native desktop MPP14+ parsing (`ganttcraft/io/mpp14.py`) adapts binary layout rules from `mpp-reader-js` (LGPL-3.0).
* Desktop icons are procedurally generated with `QPainter` in `ganttcraft/ui/icons.py`.
