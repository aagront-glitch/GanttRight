# Architecture & Scheduling Decisions (`DECISIONS.md`)

1. **Internal Time Unit = Working Minutes (int)**
   - Avoids floating-point rounding drift during forward/backward pass and matches MSPDI `LinkLag` precision (tenths of a minute divided by 10).
   - Default standard calendar defines Monday–Friday `09:00–12:00` and `13:00–18:00` (480 working minutes/day).

2. **Calendar Used for Dependency Lag/Lead**
   - Lag/lead evaluates against the **successor task's calendar**, ensuring delayed starts land inside valid working intervals for the team performing the successor task.

3. **SF (Start-to-Finish) & FF Constraints**
   - Backward pass enforces `pred_start + lag <= succ_finish` (SF) and `pred_finish + lag <= succ_finish` (FF). Forward pass converts finish constraints back to earliest start via `subtract_working_minutes`.

4. **ALAP Constraint Semantics**
   - Tasks marked `ALAP` calculate normally during forward/backward passes, then shift displayed `early_start`/`early_finish` to `late_start`/`late_finish` whenever total slack is positive so they align cleanly at the latest permissible window without violating successor links.

5. **Resource Leveling Tie-Breaking**
   - When multiple work tasks overallocate a resource on the same weekday, the task with the **lowest priority** is delayed first (`+1 working day` per iteration), breaking ties by **largest total slack**, then **highest task ID**.

6. **Command-Stack Undo/Redo (No Snapshots)**
   - Every mutation (`AddTaskCommand`, `DeleteTaskCommand`, `EditTaskFieldCommand`, `AddDependencyCommand`, `RemoveDependencyCommand`, `AddResourceCommand`, `AssignResourceCommand`) stores minimal inverse deltas. Memory stays bounded and independent of project size.

7. **Packaging Decision: AppImage**
   - Selected PyInstaller `--onedir` wrapped in **AppImage** over Snap/Flatpak so users download a single self-contained file requiring no daemon or root permissions, with `QT_QPA_PLATFORM="wayland;xcb"` inside `AppRun`.

8. **Legacy MPX Support**
   - Implements a tolerant CSV-based record parser (`30/50/70/75`) supporting comma, semicolon, and tab delimiters plus `FS/SS/FF/SF` lag strings (`2SS+1d`). Export targets MSPDI XML as the modern lossless exchange format.
