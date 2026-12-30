# GanttRight 1.1.0 — Linux Release Notes (Baselined)

## Highlights (New in 1.1.0)
- **Direct `.mpp` Import (`ganttcraft/io/mpp.py`):**
  - Added `*.mpp` to **File → Open** (`Ctrl+O`) and recent files.
  - **Tier 1 (Full Project 98–365):** Automatically uses `mpxj` + `jpype1` + local Java JRE (`pip install mpxj`) to convert binary `.mpp` files through GanttRight's strict MSPDI 2007 XML importer.
  - **Tier 2 (No-Java inspection):** Uses `olefile` (included in `requirements.txt`) to validate OLE2 compound files, detect MPP8/9/12/14 versions, flag protected files, and display clear setup guidance.
- **Multi-Level Undo Grouping (`ganttcraft/core/commands.py`):**
  - Added `CompoundCommand`, nested `begin_group()` / `end_group()` / `cancel_group()` / `group()` context manager, `undo_steps()`, and live history inspection.
  - Complex multi-iteration **Resource Leveling** runs and **Clear Leveling Delays** are now grouped atomically so a single `Ctrl+Z` reverses the entire run cleanly.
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
