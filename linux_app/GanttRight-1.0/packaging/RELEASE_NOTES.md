# GanttRight 1.0.0 — Linux Release Notes

## Highlights
- **Fluent-style Ribbon UI** with Quick Access Toolbar, KeyTips (`Alt`), Light/Dark/Colorful themes, and persistent Ribbon customization (`~/.config/ganttcraft/config.json`).
- **3D Rounded Gantt Bars** with drop shadow, vertical specular sheen, and customizable colors/corner radius/height while keeping summary bracket bars crisp.
- **File Settings** (Project tab → Properties):
  - **Bar Colors & Style:** Custom colors for task, critical, summary, milestone, progress overlay, dependency/critical arrows, status date line, and baseline ghost bars; 3D shading toggle; right-side label mode.
  - **Task Table:** Custom font family & size, text/header/row/alternate/summary row colors, alternating row toggle, and **Show Project Summary Task** (WBS 0 row + bracket bar).
  - **Columns & Duration:** Switch Duration units (`m`, `h`, `d`, `w`), show/hide/reorder columns, and adjust row height.
  - **Working Time & Display Area:** Start/status dates, hours/day, days/week, active weekdays, shift times, holiday exceptions, timescale format, zoom, and grid/arrow/baseline toggles.
- **Save Baseline Popup** (Project tab → Insert): Save, overwrite, clear, and display **Main Baseline** plus **Baseline 1–9**, each with its last-saved timestamp and full-project or selected-task scope.
- **Dedicated Save Area** (File menu): Active file path, last-saved timestamp, rename project, Save (`Ctrl+S`), Save As, CSV/PDF export, and double-clickable recent files.
- **CPM Scheduling & IO:** FS/SS/FF/SF links with lag/lead, constraints, deadlines, resource leveling, undo/redo command stack, MS Project XML round-trip, legacy MPX import, CSV, and PDF output.

## Quick Test on Linux
```bash
# Ubuntu / Debian system libraries (one-time)
sudo apt install -y python3-venv python3-pip libxcb-cursor0 libgl1 libxkbcommon-x11-0

# 1. Unzip and run immediately
unzip GanttRight-1.0.0-linux.zip
cd GanttRight-1.0.0-linux
chmod +x run.sh packaging/build_appimage.sh
./run.sh
```

## Build Standalone AppImage
```bash
./packaging/build_appimage.sh
```
This runs the 13-test verification suite, compiles a PyInstaller `--onedir` bundle, stages `build/GanttRight.AppDir`, and (when `appimagetool` is installed) produces `GanttRight-1.0.0-<arch>.AppImage` with a `.sha256` checksum.
