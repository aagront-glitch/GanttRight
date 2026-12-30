GanttRight
==========

GanttRight is an original, clean-room desktop project management application for Linux built with Python 3.10+ and PyQt6. It re-implements core CPM scheduling workflows (tasks, WBS hierarchy, dependencies with lag/lead, working-time calendars, resources, leveling, XML/MPX/CSV/PDF handling) behind a custom-built Fluent-style ribbon interface.


LEGAL & CLEAN-ROOM ATTRIBUTION
------------------------------

- No Microsoft code, icons, fonts, or trademarks are included, and no cloud sign-in, OneDrive, or telemetry connections exist.
- The scheduling core is a clean-room re-implementation inspired by the documented behavior of the open-source ProjectLibre project (https://github.com/ProjectLibre/ProjectLibre). Please verify upstream CPAL/open-source licensing obligations when redistributing derived documentation or sample files.
- Icons are generated procedurally via QPainter in ganttcraft/ui/icons.py.


QUICK START (RECOMMENDED FOR TESTING)
-------------------------------------

    # Ubuntu / Debian system libs (one-time)
    sudo apt install -y python3-venv python3-pip libxcb-cursor0 libgl1 libxkbcommon-x11-0

    chmod +x run.sh packaging/build_appimage.sh
    ./run.sh

You can also pass a project file directly: ./run.sh path/to/schedule.xml.


BUILD & RUN MANUALLY FROM SOURCE
--------------------------------

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python -m ganttcraft


RUN UNIT & REGRESSION TESTS
---------------------------

    python3 -m unittest discover -s tests -v
    # or with pytest:
    pytest -v


LINUX PACKAGING (APPIMAGE)
--------------------------

Chosen Format: AppImage (built from a PyInstaller --onedir bundle + appimagetool).

Why AppImage:
- Zero background daemon or system store dependency (works identically on Debian/Ubuntu, Fedora, Arch, NixOS, and immutable desktops).
- Bundles Python, PyQt6, Qt6 Wayland/XCB plugins, .desktop file, AppStream metainfo, and original SVG icon inside a single versioned executable.
- AppRun explicitly exports QT_AUTO_SCREEN_SCALE_FACTOR=1 and QT_QPA_PLATFORM="wayland;xcb" for clean High-DPI scaling across both Wayland and X11.

Reproducible Build:

    chmod +x packaging/build_appimage.sh
    ./packaging/build_appimage.sh

Output: GanttRight-1.0.0-<arch>.AppImage (plus staged build/GanttRight.AppDir if appimagetool is not installed).


FILE FORMATS
------------

Format                    Import   Export   Notes
------------------------  ------   ------   --------------------------------------------------------------------
MS Project XML (MSPDI)    Yes      Yes      Preserves WBS, durations (PT#H#M#S), FS/SS/FF/SF links, lag/lead
                                            (tenths of min), constraints, deadlines, resources, assignments.
Legacy MPX                Yes      -        Text-delimited records 30 (project), 50 (resources),
                                            70 (tasks/predecessors), 75 (assignments).
CSV                       -        Yes      Task schedule table and Resource sheet CSV exports.
PDF                       -        Yes      Rendered via Qt QPrinter (PdfFormat).


RIBBON CUSTOMIZATION GUIDE
--------------------------

Open File -> Options -> Customize Ribbon (or click the Quick Access Toolbar dropdown):
- Show/hide any tab or reorder tabs with Up / Down.
- Create custom tabs and groups.
- Add or remove commands and toggle Large / Small icon sizing per command.
- Click Reset Ribbon to Defaults to restore the factory layout.
- All settings, window dimensions, theme (light, dark, colorful), and recent files persist to ~/.config/ganttcraft/config.json.


FEATURE PARITY & KNOWN GAPS
---------------------------

- Implemented: WBS hierarchy & summary rollup, milestones, effort vs. duration task modes (fixed_duration, fixed_units, fixed_work), all 8 constraint types, deadlines, FS/SS/FF/SF dependencies with lag/lead, base & resource calendars with holidays/exceptions, resource contouring, priority-based resource leveling, command-stack undo/redo, custom-painted Gantt with drag-to-link, custom-painted Network Diagram, Resource Sheet, WBS Tree, Report view, Backstage, KeyTips, and persistent ribbon customization.
- Known gaps (roadmap): Binary .mpp import (use MSPDI XML or MPX export), multi-level undo grouping for complex leveling runs, printed multi-page Gantt pagination, earned-value (BCWS/BCWP/ACWP) S-curves, and interactive drag-resizing of task bar duration edges.
