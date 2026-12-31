# GanttRight 1.1.0 — Linux Release Notes (Baselined)

## Highlights (New in 1.1.0)
- **Direct `.mpp` Import (`ganttcraft/io/mpp.py` & `ganttcraft/io/mpp14.py`):**
  - Added `*.mpp` to **File → Open** (`Ctrl+O`) and recent files.
  - **Built-in MPP14+ Reader (Zero Java / Zero Node):** Pure-Python stdlib CFBF + MPP14+ parser decodes Microsoft Project 2010–365 `.mpp` files natively on Linux (project metadata, WBS hierarchy, tasks, durations, milestones, % complete, priorities, constraints, deadlines, RTF-stripped notes, dependencies with lag/lead, resources, and assignments) with zero external runtime dependencies.
  - **Optional Tier 1 (Legacy Project 98–2007):** Automatically uses `mpxj` + `jpype1` + local Java JRE (`pip install mpxj`) when installed for full Project 98–365 conversion through GanttRight's strict MSPDI 2007 XML importer.
- **Multi-Level Undo Grouping (`ganttcraft/core/commands.py`):**
  - Added `CompoundCommand`, nested `begin_group()` / `end_group()` / `cancel_group()` / `group()` context manager, `undo_steps()`, and live history inspection.
  - Complex multi-iteration **Resource Leveling** runs and **Clear Leveling Delays** are now grouped atomically so a single `Ctrl+Z` reverses the entire run cleanly.
- **Task Information Tabs & Spelled-Out Constraints (`ganttcraft/ui/task_inspector.py`):**
  - Reorganized into **General**, **Predecessors**, and **Resources** tabs with undoable commands (`EditDependencyCommand`, `EditAssignmentCommand`, `RemoveAssignmentCommand`).
  - Task Constraints spell out the full name with abbreviation in parentheses (e.g. `As Soon As Possible (ASAP)`), and **Constraint Date** is greyed out and uneditable unless a constraint other than `ASAP`/`ALAP` is chosen.
  - **Predecessors** tab is a 5-row initial table (+ Add Row up to 30) with **ID** dropdown, read-only **Task Name**, **Type** dropdown (full label in menu, abbreviation only in cell), and **Lag** in days (default `0d`, negative/zero/positive).
  - **Resources** tab starts with 3 rows (+ Add Row up to 30) with resource dropdown, allocation `%`, and remove button.
- **Interactive Help Center (`ganttcraft/ui/help_dialog.py`):**
  - Press **`F1`** or open the **Help** tab (**Help Center**, **Shortcuts**, **Undo History**, **About**).
  - Includes live topic filtering, interactive Quick-Start action buttons, keyboard shortcut reference, live `.mpp` backend detection status, jump-back Undo History list, and the 1.0 / 1.1 / 1.2.x roadmap.

## Quick Test on Linux
```bash
# Ubuntu / Debian system libraries (one-time)
sudo apt install -y python3-venv python3-pip libxcb-cursor0 libgl1 libxkbcommon-x11-0

# Optional for full Project 98–365 binary .mpp import:
sudo apt install -y default-jre-headless

cd linux_app/GanttRight-1.1
chmod +x run.sh packaging/build_appimage.sh
./run.sh
```

## Build Standalone AppImage
```bash
./packaging/build_appimage.sh
```
Produces `GanttRight-1.1.0-<arch>.AppImage` alongside a `.sha256` checksum.
