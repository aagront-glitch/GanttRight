import { useState } from 'react';
import { ArrowDown, ArrowUp, Plus, RotateCcw, Trash2, X } from 'lucide-react';
import {
  ALL_COLUMNS,
  ALWAYS_VISIBLE_COLUMN_IDS,
  createDefaultFileSettings,
  normalizeVisibleColumns,
  PINNED_COLUMN_IDS,
  resolveTableFontCss,
  TABLE_FONT_OPTIONS,
  type BarColorSettings,
  type DurationUnit,
  type FileSettings,
  type GanttBarLabelMode,
  type GanttTimescaleMode,
  type ProjectData,
  type TaskColumnId,
  type TaskTableSettings,
  type ThemeTokens,
} from '../../ganttcraft/types';

interface FileSettingsModalProps {
  fileSettings: FileSettings;
  project: ProjectData;
  zoomPxPerDay: number;
  showCritical: boolean;
  tokens: ThemeTokens;
  initialTab?: 'bars' | 'columns' | 'task_table' | 'working_time' | 'gantt';
  onApply: (next: {
    fileSettings: FileSettings;
    projectPatch: Partial<ProjectData>;
    zoomPxPerDay: number;
    showCritical: boolean;
  }) => void;
  onClose: () => void;
}

type SettingsTab = 'bars' | 'columns' | 'task_table' | 'working_time' | 'gantt';

const WEEKDAY_LABELS = [
  { id: 1, short: 'Mon' },
  { id: 2, short: 'Tue' },
  { id: 3, short: 'Wed' },
  { id: 4, short: 'Thu' },
  { id: 5, short: 'Fri' },
  { id: 6, short: 'Sat' },
  { id: 0, short: 'Sun' },
];

export function FileSettingsModal({
  fileSettings,
  project,
  zoomPxPerDay,
  showCritical,
  tokens,
  initialTab = 'bars',
  onApply,
  onClose,
}: FileSettingsModalProps) {
  const [tab, setTab] = useState<SettingsTab>(initialTab);
  const [draft, setDraft] = useState<FileSettings>(() => JSON.parse(JSON.stringify(fileSettings)));
  const [startDate, setStartDate] = useState(project.startDate);
  const [statusDay, setStatusDay] = useState(project.statusDateDay);
  const [holidays, setHolidays] = useState<string[]>([...project.holidays]);
  const [newHoliday, setNewHoliday] = useState('');
  const [zoom, setZoom] = useState(zoomPxPerDay);
  const [critOn, setCritOn] = useState(showCritical);

  const colorRows: { key: keyof BarColorSettings; label: string; fallback: string; desc: string }[] = [
    { key: 'taskBar', label: 'Task Bar', fallback: tokens.taskBar, desc: 'Standard non-critical task bars' },
    { key: 'criticalBar', label: 'Critical Task Bar', fallback: tokens.critical, desc: 'Tasks on the critical path' },
    { key: 'summaryBar', label: 'Summary / Phase Bar', fallback: tokens.summaryBar, desc: 'Parent WBS bracket bars' },
    { key: 'milestone', label: 'Milestone Diamond', fallback: tokens.taskBar, desc: 'Zero-duration milestone markers' },
    { key: 'progressFill', label: 'Progress Fill', fallback: '#111827', desc: '% complete bar overlay' },
    { key: 'dependencyArrow', label: 'Dependency Arrow', fallback: tokens.muted, desc: 'Standard link connectors' },
    { key: 'criticalArrow', label: 'Critical Arrow', fallback: tokens.critical, desc: 'Links leading to critical tasks' },
    { key: 'statusLine', label: 'Status Date Line', fallback: tokens.statusLine, desc: 'Dashed vertical progress line' },
    { key: 'baselineBar', label: 'Baseline Ghost Bar', fallback: '#64748B', desc: 'Saved baseline comparison bars' },
  ];

  const updateBarColor = (key: keyof BarColorSettings, value: string) => {
    setDraft((prev) => ({
      ...prev,
      barColors: { ...prev.barColors, [key]: value },
    }));
  };

  const resetBarColor = (key: keyof BarColorSettings) => {
    setDraft((prev) => {
      const next = { ...prev.barColors };
      delete next[key];
      return { ...prev, barColors: next };
    });
  };

  const [dragColId, setDragColId] = useState<TaskColumnId | null>(null);
  const [dragOverColId, setDragOverColId] = useState<TaskColumnId | null>(null);

  const toggleColumn = (id: TaskColumnId) => {
    if (ALWAYS_VISIBLE_COLUMN_IDS.includes(id)) return;
    setDraft((prev) => {
      const normalized = normalizeVisibleColumns(prev.visibleColumns);
      const exists = normalized.includes(id);
      const next = exists
        ? normalized.filter((c) => c !== id)
        : [...normalized, id];
      return {
        ...prev,
        visibleColumns: normalizeVisibleColumns(next),
      };
    });
  };

  const moveColumn = (id: TaskColumnId, delta: number) => {
    if (PINNED_COLUMN_IDS.includes(id)) return;
    setDraft((prev) => {
      const normalized = normalizeVisibleColumns(prev.visibleColumns);
      const pinned = normalized.filter((c) => PINNED_COLUMN_IDS.includes(c));
      const movable = normalized.filter((c) => !PINNED_COLUMN_IDS.includes(c));
      const idx = movable.indexOf(id);
      const target = idx + delta;
      if (idx < 0 || target < 0 || target >= movable.length) return prev;
      [movable[idx], movable[target]] = [movable[target], movable[idx]];
      return { ...prev, visibleColumns: normalizeVisibleColumns([...pinned, ...movable]) };
    });
  };

  const dropColumnBefore = (sourceId: TaskColumnId, targetId: TaskColumnId) => {
    if (sourceId === targetId || PINNED_COLUMN_IDS.includes(sourceId) || PINNED_COLUMN_IDS.includes(targetId)) {
      return;
    }
    setDraft((prev) => {
      const normalized = normalizeVisibleColumns(prev.visibleColumns);
      const pinned = normalized.filter((c) => PINNED_COLUMN_IDS.includes(c));
      const movable = normalized.filter((c) => !PINNED_COLUMN_IDS.includes(c));
      const fromIdx = movable.indexOf(sourceId);
      const toIdx = movable.indexOf(targetId);
      if (fromIdx < 0 || toIdx < 0) return prev;
      const [item] = movable.splice(fromIdx, 1);
      movable.splice(toIdx, 0, item);
      return { ...prev, visibleColumns: normalizeVisibleColumns([...pinned, ...movable]) };
    });
  };

  const toggleWeekday = (wd: number) => {
    setDraft((prev) => {
      const exists = prev.workingTime.workingWeekdays.includes(wd);
      if (exists && prev.workingTime.workingWeekdays.length <= 1) return prev;
      const nextDays = exists
        ? prev.workingTime.workingWeekdays.filter((d) => d !== wd)
        : [...prev.workingTime.workingWeekdays, wd];
      return {
        ...prev,
        workingTime: {
          ...prev.workingTime,
          workingWeekdays: nextDays,
          daysPerWeek: nextDays.length,
        },
      };
    });
  };

  const addHoliday = () => {
    const clean = newHoliday.trim();
    if (!clean || holidays.includes(clean)) return;
    setHolidays([...holidays, clean].sort());
    setNewHoliday('');
  };

  // Ordered display list: pinned ID/WBS/Task Name first (fixed), then visible adjustable columns in order, then hidden adjustable ones
  const allAvailableColumns = [
    ...ALL_COLUMNS,
    ...(project.customFields ?? []).map((cf) => ({
      id: `cf:${cf.fieldId}` as TaskColumnId,
      label: `${cf.name} (${cf.fieldType})`,
      defaultVisible: true,
      width: 112,
      align: (cf.fieldType === 'number' || cf.fieldType === 'duration' ? 'right' : 'left') as 'left' | 'right',
    })),
  ];
  const normalizedCols = normalizeVisibleColumns(draft.visibleColumns);
  const pinnedDisplay = PINNED_COLUMN_IDS.map((id) => ALL_COLUMNS.find((c) => c.id === id)).filter(
    (c): c is NonNullable<typeof c> => Boolean(c)
  );
  const visibleMovable = normalizedCols
    .filter((id) => !PINNED_COLUMN_IDS.includes(id))
    .map((id) => allAvailableColumns.find((c) => c.id === id))
    .filter((c): c is NonNullable<typeof c> => Boolean(c));
  const hiddenMovable = allAvailableColumns.filter(
    (c) => !PINNED_COLUMN_IDS.includes(c.id) && !normalizedCols.includes(c.id)
  );
  const orderedColumns = [...pinnedDisplay, ...visibleMovable, ...hiddenMovable];
  const movableIds = normalizedCols.filter((id) => !PINNED_COLUMN_IDS.includes(id));

  const handleSave = () => {
    onApply({
      fileSettings: {
        ...draft,
        visibleColumns: normalizeVisibleColumns(draft.visibleColumns),
      },
      projectPatch: {
        startDate,
        statusDateDay: Math.max(0, Number(statusDay) || 0),
        holidays,
      },
      zoomPxPerDay: zoom,
      showCritical: critOn,
    });
  };

  const previewTaskColor = draft.barColors.taskBar ?? tokens.taskBar;

  return (
    <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4">
      <div
        className="w-full max-w-4xl max-h-[88vh] rounded-lg border shadow-2xl flex flex-col overflow-hidden"
        style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
      >
        <div
          className="px-5 py-3.5 border-b flex items-center justify-between gap-4"
          style={{ borderColor: tokens.border }}
        >
          <div>
            <h2 className="text-sm font-semibold">File Settings</h2>
            <p className="text-[11px]" style={{ color: tokens.muted }}>
              Customize bar colors, duration units, visible columns, working time, and Gantt display options.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close File Settings"
            className="p-1 rounded hover:bg-black/10 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex flex-1 min-h-0 overflow-hidden">
          {/* Sidebar Navigation */}
          <aside
            className="w-48 shrink-0 border-r p-3 space-y-1"
            style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
          >
            {(
              [
                { id: 'bars', label: 'Bar Colors & Style' },
                { id: 'task_table', label: 'Task Table' },
                { id: 'columns', label: 'Columns & Duration' },
                { id: 'working_time', label: 'Working Time' },
                { id: 'gantt', label: 'Gantt Display Area' },
              ] as const
            ).map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className="w-full text-left px-3 py-2 text-xs rounded cursor-pointer font-medium transition-colors"
                style={{
                  background: tab === item.id ? tokens.hover : 'transparent',
                  color: tab === item.id ? tokens.accent : tokens.text,
                }}
              >
                {item.label}
              </button>
            ))}

            <div className="pt-4 mt-4 border-t" style={{ borderColor: tokens.border }}>
              <button
                type="button"
                onClick={() => {
                  setDraft(createDefaultFileSettings());
                  setCritOn(true);
                  setZoom(34);
                }}
                className="w-full px-3 py-1.5 text-[11px] rounded border inline-flex items-center justify-center gap-1.5 cursor-pointer hover:bg-black/5"
                style={{ borderColor: tokens.border, color: tokens.muted }}
              >
                <RotateCcw className="w-3 h-3" aria-hidden="true" />
                Reset Defaults
              </button>
            </div>
          </aside>

          {/* Main Tab Content */}
          <div className="flex-1 p-5 overflow-auto space-y-5">
            {tab === 'bars' && (
              <div className="space-y-5">
                {/* Live Bar Style Preview */}
                <div
                  className="rounded-md border p-4 space-y-2.5"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                >
                  <div className="text-[11px] font-semibold" style={{ color: tokens.muted }}>
                    Live Task Bar Preview
                  </div>
                  <svg width="100%" height={40} className="block">
                    <defs>
                      <linearGradient id="fs-prev-3d" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.32" />
                        <stop offset="40%" stopColor="#FFFFFF" stopOpacity="0.08" />
                        <stop offset="100%" stopColor="#000000" stopOpacity="0.32" />
                      </linearGradient>
                    </defs>
                    <rect
                      x={4}
                      y={20 - draft.barHeight / 2}
                      width={210}
                      height={draft.barHeight}
                      rx={draft.barRadius}
                      fill={previewTaskColor}
                    />
                    {draft.bar3D && (
                      <rect
                        x={4}
                        y={20 - draft.barHeight / 2}
                        width={210}
                        height={draft.barHeight}
                        rx={draft.barRadius}
                        fill="url(#fs-prev-3d)"
                        stroke="rgba(0,0,0,0.28)"
                        strokeWidth={0.85}
                      />
                    )}
                    {draft.showProgressOverlay && (
                      <rect
                        x={6}
                        y={20 + draft.barHeight / 2 - 7}
                        width={118}
                        height={4.6}
                        rx={2.3}
                        fill={draft.barColors.progressFill ?? '#000000'}
                        fillOpacity={draft.barColors.progressFill ? 0.85 : 0.45}
                      />
                    )}
                    {draft.showArrows && (
                      <g>
                        <line
                          x1={214}
                          y1={20}
                          x2={239}
                          y2={20}
                          stroke={draft.barColors.criticalArrow ?? tokens.critical}
                          strokeWidth={1.5}
                        />
                        <polygon
                          points="244,20 237,16.5 237,23.5"
                          fill={draft.barColors.criticalArrow ?? tokens.critical}
                        />
                      </g>
                    )}
                    <rect
                      x={244}
                      y={20 - draft.barHeight / 2}
                      width={160}
                      height={draft.barHeight}
                      rx={draft.barRadius}
                      fill={draft.barColors.criticalBar ?? tokens.critical}
                    />
                    {draft.bar3D && (
                      <rect
                        x={244}
                        y={20 - draft.barHeight / 2}
                        width={160}
                        height={draft.barHeight}
                        rx={draft.barRadius}
                        fill="url(#fs-prev-3d)"
                        stroke="rgba(0,0,0,0.28)"
                        strokeWidth={0.85}
                      />
                    )}
                    <polygon
                      points="436,12 444,20 436,28 428,20"
                      fill={draft.barColors.milestone ?? draft.barColors.taskBar ?? tokens.taskBar}
                    />
                    <text x={454} y={24} fontSize={11} fill={tokens.muted}>
                      Milestone
                    </text>
                  </svg>
                </div>

                {/* Geometry & Shading Controls */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                  <label className="space-y-1">
                    <span className="font-medium">Corner Radius ({draft.barRadius}px)</span>
                    <input
                      type="range"
                      min={0}
                      max={10}
                      value={draft.barRadius}
                      onChange={(e) => setDraft({ ...draft, barRadius: Number(e.target.value) })}
                      className="w-full"
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-medium">Bar Height ({draft.barHeight}px)</span>
                    <input
                      type="range"
                      min={12}
                      max={24}
                      value={draft.barHeight}
                      onChange={(e) => setDraft({ ...draft, barHeight: Number(e.target.value) })}
                      className="w-full"
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-medium">Bar Right Label</span>
                    <select
                      value={draft.barLabelMode}
                      onChange={(e) =>
                        setDraft({ ...draft, barLabelMode: e.target.value as GanttBarLabelMode })
                      }
                      className="w-full px-2 py-1.5 border rounded"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      <option value="resources">Resource Initials</option>
                      <option value="name">Task Name</option>
                      <option value="duration">Duration</option>
                      <option value="percent">% Complete</option>
                      <option value="none">None</option>
                    </select>
                  </label>
                  <label className="flex items-center gap-2 pt-4 cursor-pointer font-medium">
                    <input
                      type="checkbox"
                      checked={draft.bar3D}
                      onChange={(e) => setDraft({ ...draft, bar3D: e.target.checked })}
                    />
                    3D Rounded Shading
                  </label>
                </div>

                <label
                  className="flex items-center gap-2.5 px-3.5 py-2.5 rounded-md border cursor-pointer text-xs"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                >
                  <input
                    type="checkbox"
                    checked={draft.showArrows}
                    onChange={(e) => setDraft({ ...draft, showArrows: e.target.checked })}
                  />
                  <div>
                    <div className="font-semibold">Show Dependency Lines / Arrows in Gantt Chart</div>
                    <div className="text-[11px]" style={{ color: tokens.muted }}>
                      Toggle connector lines and arrowheads between linked tasks (synced with Gantt Display Area).
                    </div>
                  </div>
                </label>

                {/* Color Pickers for Every Bar Type */}
                <div className="divide-y border rounded-md" style={{ borderColor: tokens.border }}>
                  {colorRows.map((row) => {
                    const value = draft.barColors[row.key] ?? row.fallback;
                    const customized = Boolean(draft.barColors[row.key]);
                    return (
                      <div
                        key={row.key}
                        className="px-4 py-2.5 flex items-center justify-between gap-4 text-xs"
                        style={{ borderColor: tokens.border }}
                      >
                        <div className="min-w-0">
                          <div className="font-medium">{row.label}</div>
                          <div className="text-[11px]" style={{ color: tokens.muted }}>
                            {row.desc}
                          </div>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <input
                            type="color"
                            value={value}
                            onChange={(e) => updateBarColor(row.key, e.target.value)}
                            aria-label={`${row.label} color`}
                            className="w-8 h-7 rounded border cursor-pointer bg-transparent"
                            style={{ borderColor: tokens.border }}
                          />
                          <input
                            type="text"
                            value={value}
                            onChange={(e) => updateBarColor(row.key, e.target.value)}
                            className="w-20 px-2 py-1 font-mono text-[11px] border rounded"
                            style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                          />
                          {customized && (
                            <button
                              type="button"
                              onClick={() => resetBarColor(row.key)}
                              className="text-[11px] underline cursor-pointer"
                              style={{ color: tokens.muted }}
                            >
                              Theme
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {tab === 'columns' && (
              <div className="space-y-5">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <label className="block space-y-1.5 text-xs">
                    <span className="font-semibold">Duration Column Unit</span>
                    <select
                      value={draft.durationUnit}
                      onChange={(e) =>
                        setDraft({ ...draft, durationUnit: e.target.value as DurationUnit })
                      }
                      className="w-full px-3 py-2 border rounded"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      <option value="minutes">Minutes (m)</option>
                      <option value="hours">Hours (h)</option>
                      <option value="days">Days (d)</option>
                      <option value="weeks">Weeks (w)</option>
                    </select>
                    <p className="text-[11px]" style={{ color: tokens.muted }}>
                      Converts using {draft.workingTime.hoursPerDay}h/day and {draft.workingTime.daysPerWeek}d/week.
                    </p>
                  </label>

                  <label className="block space-y-1.5 text-xs">
                    <span className="font-semibold">Table &amp; Gantt Row Height ({draft.rowHeight}px)</span>
                    <input
                      type="range"
                      min={26}
                      max={44}
                      value={draft.rowHeight}
                      onChange={(e) => setDraft({ ...draft, rowHeight: Number(e.target.value) })}
                      className="w-full mt-2"
                    />
                  </label>
                </div>

                <div className="space-y-2">
                  <div className="text-xs font-semibold">Show, Hide &amp; Reorder Columns</div>
                  <div className="text-[11px]" style={{ color: tokens.muted }}>
                    ID, WBS (toggleable), and Task Name stay fixed at the front. Drag rows or use arrows to reorder all other columns.
                  </div>
                  <div className="border rounded-md divide-y" style={{ borderColor: tokens.border }}>
                    {orderedColumns.map((col) => {
                      const isPinned = PINNED_COLUMN_IDS.includes(col.id);
                      const isLockedVisible = ALWAYS_VISIBLE_COLUMN_IDS.includes(col.id);
                      const visible = isLockedVisible || normalizedCols.includes(col.id);
                      const mIdx = movableIds.indexOf(col.id);
                      const canReorder = !isPinned && visible;
                      return (
                        <div
                          key={col.id}
                          draggable={canReorder}
                          onDragStart={() => {
                            if (canReorder) setDragColId(col.id);
                          }}
                          onDragOver={(e) => {
                            if (canReorder && dragColId && dragColId !== col.id) {
                              e.preventDefault();
                              setDragOverColId(col.id);
                            }
                          }}
                          onDragLeave={() => {
                            if (dragOverColId === col.id) setDragOverColId(null);
                          }}
                          onDrop={(e) => {
                            e.preventDefault();
                            if (dragColId && canReorder) {
                              dropColumnBefore(dragColId, col.id);
                            }
                            setDragColId(null);
                            setDragOverColId(null);
                          }}
                          onDragEnd={() => {
                            setDragColId(null);
                            setDragOverColId(null);
                          }}
                          className={`px-4 py-2 flex items-center justify-between text-xs ${
                            canReorder ? 'cursor-grab active:cursor-grabbing' : ''
                          }`}
                          style={{
                            borderColor: tokens.border,
                            borderTop: dragOverColId === col.id ? `2px solid ${tokens.accent}` : undefined,
                            background: isPinned ? tokens.surfaceAlt : undefined,
                          }}
                        >
                          <label
                            className={`flex items-center gap-2.5 ${
                              isLockedVisible ? 'cursor-not-allowed' : 'cursor-pointer'
                            }`}
                          >
                            <input
                              type="checkbox"
                              checked={visible}
                              disabled={isLockedVisible}
                              onChange={() => toggleColumn(col.id)}
                            />
                            <span
                              className={visible ? 'font-medium' : ''}
                              style={{ opacity: visible ? 1 : 0.6 }}
                            >
                              {col.label}
                            </span>
                            {isPinned && (
                              <span
                                className="text-[10px] px-1.5 py-0.5 rounded border font-normal"
                                style={{ borderColor: tokens.border, color: tokens.muted }}
                              >
                                {isLockedVisible ? 'Fixed · Always shown' : 'Fixed position'}
                              </span>
                            )}
                          </label>
                          {canReorder && (
                            <div className="flex items-center gap-1">
                              <button
                                type="button"
                                disabled={mIdx <= 0}
                                onClick={() => moveColumn(col.id, -1)}
                                className="p-1 rounded border disabled:opacity-30 cursor-pointer"
                                style={{ borderColor: tokens.border }}
                                aria-label={`Move ${col.label} left`}
                              >
                                <ArrowUp className="w-3 h-3" />
                              </button>
                              <button
                                type="button"
                                disabled={mIdx >= movableIds.length - 1}
                                onClick={() => moveColumn(col.id, 1)}
                                className="p-1 rounded border disabled:opacity-30 cursor-pointer"
                                style={{ borderColor: tokens.border }}
                                aria-label={`Move ${col.label} right`}
                              >
                                <ArrowDown className="w-3 h-3" />
                              </button>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            )}

            {tab === 'working_time' && (
              <div className="space-y-5 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  <label className="space-y-1">
                    <span className="font-medium">Project Start Date</span>
                    <input
                      type="date"
                      value={startDate}
                      onChange={(e) => setStartDate(e.target.value)}
                      className="w-full px-2.5 py-1.5 border rounded font-mono"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-medium">Status Date (Work Day #)</span>
                    <input
                      type="number"
                      min={0}
                      max={365}
                      value={statusDay}
                      onChange={(e) => setStatusDay(Number(e.target.value))}
                      className="w-full px-2.5 py-1.5 border rounded font-mono tabular-nums"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-medium">Hours per Day</span>
                    <input
                      type="number"
                      min={1}
                      max={24}
                      value={draft.workingTime.hoursPerDay}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          workingTime: {
                            ...draft.workingTime,
                            hoursPerDay: Math.max(1, Math.min(24, Number(e.target.value) || 8)),
                          },
                        })
                      }
                      className="w-full px-2.5 py-1.5 border rounded font-mono tabular-nums"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-medium">Days per Week</span>
                    <input
                      type="number"
                      min={1}
                      max={7}
                      value={draft.workingTime.daysPerWeek}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          workingTime: {
                            ...draft.workingTime,
                            daysPerWeek: Math.max(1, Math.min(7, Number(e.target.value) || 5)),
                          },
                        })
                      }
                      className="w-full px-2.5 py-1.5 border rounded font-mono tabular-nums"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                  </label>
                </div>

                <div className="space-y-2">
                  <div className="font-semibold">Working Days</div>
                  <div className="flex flex-wrap gap-2">
                    {WEEKDAY_LABELS.map((wd) => {
                      const active = draft.workingTime.workingWeekdays.includes(wd.id);
                      return (
                        <button
                          key={wd.id}
                          type="button"
                          onClick={() => toggleWeekday(wd.id)}
                          className="px-3.5 py-1.5 rounded border font-medium cursor-pointer transition-colors"
                          style={{
                            borderColor: active ? tokens.accent : tokens.border,
                            background: active ? tokens.accent : tokens.surfaceAlt,
                            color: active ? '#FFFFFF' : tokens.text,
                          }}
                        >
                          {wd.short}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <label className="space-y-1">
                    <span className="font-medium">Shift 1 Start</span>
                    <input
                      type="time"
                      value={draft.workingTime.morningStart}
                      onChange={(e) =>
                        setDraft({ ...draft, workingTime: { ...draft.workingTime, morningStart: e.target.value } })
                      }
                      className="w-full px-2 py-1.5 border rounded font-mono"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-medium">Shift 1 End</span>
                    <input
                      type="time"
                      value={draft.workingTime.morningEnd}
                      onChange={(e) =>
                        setDraft({ ...draft, workingTime: { ...draft.workingTime, morningEnd: e.target.value } })
                      }
                      className="w-full px-2 py-1.5 border rounded font-mono"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-medium">Shift 2 Start</span>
                    <input
                      type="time"
                      value={draft.workingTime.afternoonStart}
                      onChange={(e) =>
                        setDraft({ ...draft, workingTime: { ...draft.workingTime, afternoonStart: e.target.value } })
                      }
                      className="w-full px-2 py-1.5 border rounded font-mono"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-medium">Shift 2 End</span>
                    <input
                      type="time"
                      value={draft.workingTime.afternoonEnd}
                      onChange={(e) =>
                        setDraft({ ...draft, workingTime: { ...draft.workingTime, afternoonEnd: e.target.value } })
                      }
                      className="w-full px-2 py-1.5 border rounded font-mono"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                  </label>
                </div>

                <div className="space-y-2 pt-2 border-t" style={{ borderColor: tokens.border }}>
                  <div className="font-semibold">Holiday / Non-Working Exceptions</div>
                  <div className="flex items-center gap-2">
                    <input
                      type="date"
                      value={newHoliday}
                      onChange={(e) => setNewHoliday(e.target.value)}
                      className="px-2.5 py-1.5 border rounded font-mono"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                    <button
                      type="button"
                      onClick={addHoliday}
                      className="px-3 py-1.5 rounded text-white font-semibold inline-flex items-center gap-1 cursor-pointer"
                      style={{ background: tokens.accent }}
                    >
                      <Plus className="w-3.5 h-3.5" aria-hidden="true" />
                      Add Holiday
                    </button>
                  </div>
                  <div className="divide-y border rounded-md" style={{ borderColor: tokens.border }}>
                    {holidays.length === 0 ? (
                      <div className="px-3 py-3" style={{ color: tokens.muted }}>
                        No custom holidays configured.
                      </div>
                    ) : (
                      holidays.map((h) => (
                        <div
                          key={h}
                          className="px-3 py-2 flex items-center justify-between font-mono"
                          style={{ borderColor: tokens.border }}
                        >
                          <span>{h}</span>
                          <button
                            type="button"
                            onClick={() => setHolidays(holidays.filter((x) => x !== h))}
                            className="text-red-600 hover:underline inline-flex items-center gap-1 font-sans cursor-pointer"
                          >
                            <Trash2 className="w-3 h-3" aria-hidden="true" />
                            Remove
                          </button>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}

            {tab === 'gantt' && (
              <div className="space-y-5 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <label className="space-y-1.5">
                    <span className="font-semibold">Timescale Labels</span>
                    <select
                      value={draft.timescaleMode}
                      onChange={(e) =>
                        setDraft({ ...draft, timescaleMode: e.target.value as GanttTimescaleMode })
                      }
                      className="w-full px-3 py-2 border rounded"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      <option value="week_day">Week Dates / Day Numbers (D1, D2)</option>
                      <option value="month_week">Month / Short Dates</option>
                      <option value="week_index">Week Index (W1, W2) / Day</option>
                    </select>
                  </label>

                  <label className="space-y-1.5">
                    <span className="font-semibold">Timeline Zoom ({zoom} px/day)</span>
                    <input
                      type="range"
                      min={16}
                      max={72}
                      value={zoom}
                      onChange={(e) => setZoom(Number(e.target.value))}
                      className="w-full mt-2"
                    />
                  </label>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {[
                    {
                      label: 'Highlight Critical Path',
                      checked: critOn,
                      onChange: (v: boolean) => setCritOn(v),
                    },
                    {
                      label: 'Show Vertical Day Gridlines',
                      checked: draft.showVerticalGrid,
                      onChange: (v: boolean) => setDraft({ ...draft, showVerticalGrid: v }),
                    },
                    {
                      label: 'Show Horizontal Row Lines',
                      checked: draft.showHorizontalGrid,
                      onChange: (v: boolean) => setDraft({ ...draft, showHorizontalGrid: v }),
                    },
                    {
                      label: 'Alternating Row Shading',
                      checked: draft.showAlternatingRows,
                      onChange: (v: boolean) => setDraft({ ...draft, showAlternatingRows: v }),
                    },
                    {
                      label: 'Show Dependency Lines / Arrows',
                      checked: draft.showArrows,
                      onChange: (v: boolean) => setDraft({ ...draft, showArrows: v }),
                    },
                    {
                      label: 'Show Status Date Line',
                      checked: draft.showStatusLine,
                      onChange: (v: boolean) => setDraft({ ...draft, showStatusLine: v }),
                    },
                    {
                      label: 'Show Baseline Ghost Bars',
                      checked: draft.showBaselineBars,
                      onChange: (v: boolean) => setDraft({ ...draft, showBaselineBars: v }),
                    },
                    {
                      label: 'Show Progress Overlay Inside Bars',
                      checked: draft.showProgressOverlay,
                      onChange: (v: boolean) => setDraft({ ...draft, showProgressOverlay: v }),
                    },
                    {
                      label: 'Non-Working Column Shading',
                      checked: draft.showNonWorkingShading,
                      onChange: (v: boolean) => setDraft({ ...draft, showNonWorkingShading: v }),
                    },
                  ].map((item) => (
                    <label
                      key={item.label}
                      className="flex items-center gap-2.5 p-3 rounded border cursor-pointer"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      <input
                        type="checkbox"
                        checked={item.checked}
                        onChange={(e) => item.onChange(e.target.checked)}
                      />
                      <span className="font-medium">{item.label}</span>
                    </label>
                  ))}
                </div>
              </div>
            )}

            {tab === 'task_table' && (() => {
              const tt = draft.taskTable ?? createDefaultFileSettings().taskTable;
              const patchTable = (patch: Partial<TaskTableSettings>) =>
                setDraft((prev) => ({
                  ...prev,
                  taskTable: { ...(prev.taskTable ?? createDefaultFileSettings().taskTable), ...patch },
                }));
              const tableColorFields: {
                key: 'fontColor' | 'headerBg' | 'headerTextColor' | 'rowBg' | 'alternateRowBg' | 'summaryRowBg';
                label: string;
                fallback: string;
                desc: string;
              }[] = [
                { key: 'fontColor', label: 'Text Color', fallback: tokens.text, desc: 'Default text color for task cells' },
                { key: 'headerBg', label: 'Header Background', fallback: tokens.surfaceAlt, desc: 'Column header row background' },
                { key: 'headerTextColor', label: 'Header Text', fallback: tokens.muted, desc: 'Column header label color' },
                { key: 'rowBg', label: 'Primary Row Color', fallback: tokens.surface, desc: 'Background for standard rows (and odd rows)' },
                { key: 'alternateRowBg', label: 'Alternate Row Color', fallback: tokens.surfaceAlt, desc: 'Background for even rows when alternating is on' },
                { key: 'summaryRowBg', label: 'Summary Row Color', fallback: tokens.surfaceAlt, desc: 'Background for phase & Project Summary rows' },
              ];
              const previewFontCss = resolveTableFontCss(tt.fontFamily);
              const previewHeaderBg = tt.headerBg || tokens.surfaceAlt;
              const previewHeaderFg = tt.headerTextColor || tokens.muted;
              const previewRowBg = tt.rowBg || tokens.surface;
              const previewAltBg = draft.showAlternatingRows ? (tt.alternateRowBg || tokens.surfaceAlt) : previewRowBg;
              const previewSumBg = tt.summaryRowBg || tokens.surfaceAlt;
              const previewFg = tt.fontColor || tokens.text;

              return (
                <div className="space-y-5 text-xs">
                  {/* Live Table Preview */}
                  <div className="rounded-md border overflow-hidden" style={{ borderColor: tokens.border }}>
                    <table
                      className="w-full border-collapse"
                      style={{ fontFamily: previewFontCss, fontSize: tt.fontSize, color: previewFg }}
                    >
                      <thead>
                        <tr style={{ background: previewHeaderBg, color: previewHeaderFg }}>
                          <th className="py-1.5 px-2.5 text-left border-b border-r w-12 font-semibold" style={{ borderColor: tokens.border }}>WBS</th>
                          <th className="py-1.5 px-2.5 text-left border-b border-r font-semibold" style={{ borderColor: tokens.border }}>Task Name</th>
                          <th className="py-1.5 px-2.5 text-right border-b font-semibold w-20" style={{ borderColor: tokens.border }}>Duration</th>
                        </tr>
                      </thead>
                      <tbody>
                        {tt.showProjectSummaryTask && (
                          <tr style={{ background: previewSumBg, fontWeight: 700 }}>
                            <td className="py-1.5 px-2.5 border-b border-r font-mono" style={{ borderColor: tokens.border }}>0</td>
                            <td className="py-1.5 px-2.5 border-b border-r" style={{ borderColor: tokens.border }}>{project.title}</td>
                            <td className="py-1.5 px-2.5 border-b text-right font-mono tabular-nums" style={{ borderColor: tokens.border }}>15d</td>
                          </tr>
                        )}
                        <tr style={{ background: previewRowBg }}>
                          <td className="py-1.5 px-2.5 border-b border-r font-mono" style={{ borderColor: tokens.border }}>1.1</td>
                          <td className="py-1.5 px-2.5 border-b border-r" style={{ borderColor: tokens.border }}>Project Kickoff</td>
                          <td className="py-1.5 px-2.5 border-b text-right font-mono tabular-nums" style={{ borderColor: tokens.border }}>2d</td>
                        </tr>
                        <tr style={{ background: previewAltBg }}>
                          <td className="py-1.5 px-2.5 border-b border-r font-mono" style={{ borderColor: tokens.border }}>1.2</td>
                          <td className="py-1.5 px-2.5 border-b border-r" style={{ borderColor: tokens.border }}>Design &amp; Architecture</td>
                          <td className="py-1.5 px-2.5 border-b text-right font-mono tabular-nums" style={{ borderColor: tokens.border }}>5d</td>
                        </tr>
                        <tr style={{ background: previewRowBg }}>
                          <td className="py-1.5 px-2.5 border-r font-mono" style={{ borderColor: tokens.border }}>1.3</td>
                          <td className="py-1.5 px-2.5 border-r" style={{ borderColor: tokens.border }}>Implementation</td>
                          <td className="py-1.5 px-2.5 text-right font-mono tabular-nums">8d</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>

                  {/* Behavior Toggles */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <label
                      className="flex items-center gap-2.5 p-3 rounded border cursor-pointer"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      <input
                        type="checkbox"
                        checked={tt.showProjectSummaryTask}
                        onChange={(e) => patchTable({ showProjectSummaryTask: e.target.checked })}
                      />
                      <div>
                        <div className="font-semibold">Show Project Summary Task</div>
                        <div className="text-[10.5px]" style={{ color: tokens.muted }}>
                          Display top-level row (WBS 0) spanning the entire project
                        </div>
                      </div>
                    </label>
                    <label
                      className="flex items-center gap-2.5 p-3 rounded border cursor-pointer"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      <input
                        type="checkbox"
                        checked={draft.showAlternatingRows}
                        onChange={(e) => setDraft({ ...draft, showAlternatingRows: e.target.checked })}
                      />
                      <div>
                        <div className="font-semibold">Alternate Row Colors</div>
                        <div className="text-[10.5px]" style={{ color: tokens.muted }}>
                          Stripe rows using Primary &amp; Alternate row colors
                        </div>
                      </div>
                    </label>
                  </div>

                  {/* Typography */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <label className="space-y-1.5">
                      <span className="font-semibold">Font Family</span>
                      <select
                        value={tt.fontFamily}
                        onChange={(e) => patchTable({ fontFamily: e.target.value })}
                        className="w-full px-3 py-2 border rounded"
                        style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                      >
                        {TABLE_FONT_OPTIONS.map((f) => (
                          <option key={f.id} value={f.id}>
                            {f.label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="space-y-1.5">
                      <span className="font-semibold">Font Size ({tt.fontSize}px)</span>
                      <input
                        type="range"
                        min={10}
                        max={16}
                        step={1}
                        value={tt.fontSize}
                        onChange={(e) => patchTable({ fontSize: Number(e.target.value) })}
                        className="w-full mt-2"
                      />
                    </label>
                  </div>

                  {/* Row & Header Colors */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {tableColorFields.map((field) => {
                      const val = tt[field.key];
                      const effective = val || field.fallback;
                      return (
                        <div
                          key={field.key}
                          className="p-2.5 rounded border flex items-center justify-between gap-3"
                          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                        >
                          <div className="min-w-0">
                            <div className="font-semibold truncate">{field.label}</div>
                            <div className="text-[10.5px] truncate" style={{ color: tokens.muted }}>
                              {field.desc}
                            </div>
                          </div>
                          <div className="flex items-center gap-1.5 shrink-0">
                            <input
                              type="color"
                              value={/^#[0-9a-fA-F]{6}$/.test(effective) ? effective : '#888888'}
                              onChange={(e) => patchTable({ [field.key]: e.target.value.toUpperCase() })}
                              className="w-8 h-6 rounded border cursor-pointer bg-transparent"
                              style={{ borderColor: tokens.border }}
                              aria-label={field.label}
                            />
                            {val && (
                              <button
                                type="button"
                                onClick={() => patchTable({ [field.key]: '' })}
                                className="px-1.5 py-0.5 text-[10px] rounded border cursor-pointer hover:bg-black/5"
                                style={{ borderColor: tokens.border, color: tokens.muted }}
                              >
                                Theme
                              </button>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })()}
          </div>
        </div>

        <div
          className="px-5 py-3 border-t flex items-center justify-end gap-2"
          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
        >
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 text-xs rounded border cursor-pointer"
            style={{ borderColor: tokens.border, background: tokens.surface }}
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleSave}
            className="px-4 py-1.5 text-xs font-semibold rounded text-white cursor-pointer"
            style={{ background: tokens.accent }}
          >
            Apply Settings
          </button>
        </div>
      </div>
    </div>
  );
}
