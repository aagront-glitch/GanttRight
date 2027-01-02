# GanttPath™ 1.3.0 — Linux & macOS Release Notes (Baselined Production Release)

## Highlights (New in 1.3.0)
- **Task Custom Fields — Up to 30 per Project (`ganttcraft/core/custom_fields.py`, `ganttcraft/ui/custom_fields_dialog.py`):**
  - Available under **Project → Properties → Custom Fields** for tasks only (not resources).
  - **Custom Field Name:** Format-restricted validation rejects reserved project field names and duplicates within the file.
  - **Summary Rows Pull-Down (Default: `None (Blank)`):** Placed directly after the name field with plain-language options: `None (Blank)`, `Compute Using Formula`, `Sum (Total of Subtasks)`, `Average (Mean of Subtasks)`, `Minimum (Lowest / Earliest Subtask)`, `Maximum (Highest / Latest Subtask)`, `Count (Number of Subtasks)`, `Any Yes (Yes if Any Subtask is Yes)`, and `All Yes (Yes if Every Subtask is Yes)`.
  - **Field Types:** `Date`, `Duration`, `Text`, `Flag`, and `Number`.
  - **Formula Engine:** Safe zero-`eval` parser/evaluator with optional leading `=`, standard arithmetic/comparison/logical/text operators, MS Project custom field functions (Conditional, Project & Date/Time, Conversion, Math, Text), field/function insert menus, live preview, and cycle detection.
  - **Persistence & Columns:** Toggleable/reorderable Task Sheet columns with summary row rollups, saved in strict MSPDI 2007 XML (`<ExtendedAttributes>` values + lossless XML processing instruction for formulas & `summary` rollups), and exported to CSV.
- **Linux & macOS (Run from Source) Support (`run.sh`, `ganttcraft/main.py`):**
  - Runs natively on **Linux** (Wayland/X11 + standalone AppImage) and **macOS** (Apple Silicon M1–M4 & Intel, running directly from Python source via `./run.sh` with Qt's native Cocoa backend—no `.dmg` required).
- **Headless CLI — Linux & macOS (`ganttpath`, `ganttcraft/cli.py`):**
  - Zero display server or PyQt6 import required for supported commands: `info`, `check` (`--strict`, `--json`, exit codes `0`/`1`/`2`), `critical`, `tasks`, `resources`, `usage`, `level`, `export`, `convert`, `backends`, `lang`, and shorthand flags (`--check`, `--info`, `--export-*`, `--version`).
  - Running with no arguments or a bare project path launches the desktop GUI.
- **Built-In Multi-Language Localization — 8 Languages (`ganttcraft/core/i18n.py`, `ganttcraft/locales/*.json`):**
  - Bundled offline inside both the `.zip` and Linux AppImage (no extra download/install needed): **English (`en`)**, **German (`de`)**, **Spanish (`es`)**, **Simplified Chinese (`zh_CN`)**, **Japanese (`ja`)**, **Brazilian Portuguese (`pt_BR`)**, **French (`fr`)**, and **Korean (`ko`)**.
  - Auto-detects the system locale on startup; switch anytime in **File → Options → Language** or via CLI (`./ganttpath --lang es info plan.xml`, `./ganttpath lang list`, `./ganttpath lang set <code>`).
  - Optional custom/community JSON packs can be installed with `./ganttpath lang install <file.json>` into `~/.config/ganttcraft/locales/` (missing keys fall back to English).
  - File schema tags, formula function names, CLI command names, and `--json` keys stay in English for portability.
- **Verification:** `64/64` unit & regression tests passing (including `tests/test_cli.py`, `tests/test_custom_fields.py`, `tests/test_i18n.py`, and strict MSPDI Microsoft Project compatibility checks in `tests/test_io_and_config.py`).

## Carried Forward from 1.2.3 & 1.1.0
- Time-phased **Resource Usage** & **Task Usage** grids (Day / Week / Month, Hours / Units %, overallocation filter, CSV export).
- Interactive **Gantt bar edge-resizing** with live calendar-snapped preview and single-step undo.
- **Auto-save & crash recovery** (atomic 60-second snapshots with Restore / Discard prompt).
- **Adjustable column order & persistent widths** across views, compact enlarged **Fluent Ribbon**.
- Native zero-Java **MPP14+ binary `.mpp` import** (plus optional `mpxj` for Project 98–2007), multi-level **CompoundCommand** leveling undo, tabbed **Task Information**, and searchable **Help Center (`F1`)**.

## Quick Start on Linux
```bash
# Ubuntu / Debian system libraries (GUI only; CLI runs with plain Python 3.10+)
sudo apt install -y python3-venv python3-pip libxcb-cursor0 libgl1 libxkbcommon-x11-0

# Optional for full Project 98–365 binary .mpp import:
sudo apt install -y default-jre-headless

cd linux_app/GanttPath-1.3
chmod +x run.sh ganttpath packaging/build_appimage.sh
./ganttpath info samples/sample_schedule.xml
./run.sh
```

## Quick Start on macOS (Apple Silicon & Intel — Run from Source)
```bash
# One-time: install Python 3.10+ via Homebrew (if not already installed)
brew install python@3.12

# Optional for legacy Project 98–2007 binary .mpp import:
# brew install openjdk

cd linux_app/GanttPath-1.3
chmod +x run.sh ganttpath
./ganttpath info samples/sample_schedule.xml
./run.sh
```
*(No `.dmg` needed. `./run.sh` creates `.venv`, installs `PyQt6` and `olefile`, and launches with Qt's native Cocoa backend. Standard shortcuts map to `⌘ Cmd` automatically.)*

## Build Standalone Linux AppImage
```bash
./packaging/build_appimage.sh
```
Produces `GanttPath-1.3.0-<arch>.AppImage` alongside a `.sha256` checksum.
