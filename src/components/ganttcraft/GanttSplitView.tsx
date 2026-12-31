import { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, Plus, X } from 'lucide-react';
import {
  addWorkingDaysToDate,
  fmtShortDate,
  type OverallocationSlot,
} from '../../ganttcraft/scheduler';
import {
  evaluateAndFormatCustomField,
  evaluateSummaryRollup,
  type CustomFieldDef,
} from '../../ganttcraft/customFields';
import {
  ALL_COLUMNS,
  CONSTRAINT_LABELS,
  constraintRequiresDate,
  createDefaultFileSettings,
  daysToUnit,
  durationUnitSuffix,
  formatConstraintLabel,
  formatDuration,
  isCustomColumnId,
  LINK_TYPE_LABELS,
  MAX_TASK_PREDECESSORS,
  MAX_TASK_RESOURCES,
  normalizeVisibleColumns,
  PINNED_COLUMN_IDS,
  resolveTableFontCss,
  unitToDays,
  type ColumnDefinition,
  type ConstraintType,
  type FileSettings,
  type LinkType,
  type ProjectData,
  type TaskColumnId,
  type TaskItem,
  type ThemeTokens,
} from '../../ganttcraft/types';

interface GanttSplitViewProps {
  project: ProjectData;
  overallocations: OverallocationSlot[];
  selectedTaskId: number | null;
  zoomPxPerDay: number;
  showCritical: boolean;
  showInspector: boolean;
  fileSettings: FileSettings;
  tokens: ThemeTokens;
  onSelectTask: (id: number) => void;
  onEditTask: (id: number, patch: Partial<TaskItem>) => void;
  onAddLink: (predId: number, succId: number, linkType: LinkType, lagDays?: number) => void;
  onUpdateLink: (
    succId: number,
    oldPredId: number,
    patch: { predecessorId?: number; linkType?: LinkType; lagDays?: number }
  ) => void;
  onRemoveLink: (succId: number, predId: number) => void;
  onAssignResource: (taskId: number, resourceId: number, units: number) => void;
  onUpdateAssignment: (assignmentId: number, patch: { resourceId?: number; units?: number }) => void;
  onRemoveAssignment: (assignmentId: number) => void;
  onReorderColumns?: (nextCols: TaskColumnId[]) => void;
  onCloseInspector: () => void;
}

const HEADER_H = 44;

function formatLagDays(lagDays: number): string {
  const clean = Number.isFinite(lagDays) ? Math.round(lagDays * 100) / 100 : 0;
  return `${clean === 0 ? 0 : clean}d`;
}

function parseLagDays(raw: string): number | null {
  const cleaned = raw.trim().replace(/d(ays?)?$/i, '').trim();
  if (cleaned === '') return 0;
  const num = Number(cleaned);
  return Number.isFinite(num) ? Math.round(num * 100) / 100 : null;
}

function LagInput({
  valueDays,
  disabled,
  tokens,
  ariaLabel,
  onCommit,
}: {
  valueDays: number;
  disabled: boolean;
  tokens: ThemeTokens;
  ariaLabel: string;
  onCommit: (days: number) => void;
}) {
  const [draft, setDraft] = useState(formatLagDays(valueDays));
  const [focused, setFocused] = useState(false);

  useEffect(() => {
    if (!focused) {
      setDraft(formatLagDays(valueDays));
    }
  }, [valueDays, focused]);

  const commit = () => {
    const parsed = parseLagDays(draft);
    if (parsed !== null) {
      setDraft(formatLagDays(parsed));
      if (parsed !== valueDays) {
        onCommit(parsed);
      }
    } else {
      setDraft(formatLagDays(valueDays));
    }
  };

  return (
    <input
      type="text"
      inputMode="decimal"
      aria-label={ariaLabel}
      disabled={disabled}
      value={disabled ? '0d' : draft}
      onFocus={() => {
        setFocused(true);
        setDraft(String(valueDays === 0 ? 0 : Math.round(valueDays * 100) / 100));
      }}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={() => {
        setFocused(false);
        commit();
      }}
      onKeyDown={(e) => {
        if (e.key === 'Enter') {
          (e.target as HTMLInputElement).blur();
        } else if (e.key === 'Escape') {
          setDraft(formatLagDays(valueDays));
          (e.target as HTMLInputElement).blur();
        }
      }}
      className={`w-full px-1.5 py-1 border rounded font-mono text-[11px] tabular-nums text-right ${
        disabled ? 'opacity-45 cursor-not-allowed' : ''
      }`}
      style={{
        borderColor: tokens.border,
        background: disabled ? tokens.ribbonBg : tokens.surfaceAlt,
        color: disabled ? tokens.muted : tokens.text,
      }}
      title="Lag in days (negative, zero, or positive)"
    />
  );
}

export function GanttSplitView({
  project,
  selectedTaskId,
  zoomPxPerDay,
  showCritical,
  showInspector,
  fileSettings,
  tokens,
  onSelectTask,
  onEditTask,
  onAddLink,
  onUpdateLink,
  onRemoveLink,
  onAssignResource,
  onUpdateAssignment,
  onRemoveAssignment,
  onReorderColumns,
  onCloseInspector,
}: GanttSplitViewProps) {
  const [dragPredId, setDragPredId] = useState<number | null>(null);
  const [dragPoint, setDragPoint] = useState<{ x: number; y: number } | null>(null);
  const [hoveredTaskId, setHoveredTaskId] = useState<number | null>(null);
  const [dragHeaderCol, setDragHeaderCol] = useState<TaskColumnId | null>(null);
  const [dragOverHeaderCol, setDragOverHeaderCol] = useState<TaskColumnId | null>(null);
  const [barDrag, setBarDrag] = useState<{
    taskId: number;
    mode: 'resize_end' | 'resize_start' | 'move' | 'progress';
    startX: number;
    origStartDay: number;
    origFinishDay: number;
    origDurationDays: number;
    origPercent: number;
    milestone: boolean;
    curStartDay: number;
    curFinishDay: number;
    curDurationDays: number;
    curPercent: number;
    clientX: number;
    clientY: number;
  } | null>(null);
  const [inspectorTab, setInspectorTab] = useState<'general' | 'predecessors' | 'resources'>('general');
  const [predecessorRowCounts, setPredecessorRowCounts] = useState<Record<number, number>>({});
  const [resourceRowCounts, setResourceRowCounts] = useState<Record<number, number>>({});
  const svgRef = useRef<SVGSVGElement | null>(null);

  const rowH = Math.max(26, Math.min(44, fileSettings.rowHeight || 32));
  const barH = Math.max(12, Math.min(rowH - 6, fileSettings.barHeight || 19));
  const barR = Math.max(0, Math.min(barH / 2, fileSettings.barRadius ?? 7));
  const wt = fileSettings.workingTime;
  const durSuffix = durationUnitSuffix(fileSettings.durationUnit);

  // Resolved bar colors (custom overrides fall back cleanly to active theme tokens)
  const colTaskBar = fileSettings.barColors.taskBar ?? tokens.taskBar;
  const colCritBar = fileSettings.barColors.criticalBar ?? tokens.critical;
  const colSummary = fileSettings.barColors.summaryBar ?? tokens.summaryBar;
  const colMilestone = fileSettings.barColors.milestone ?? colTaskBar;
  const colMilestoneCrit = fileSettings.barColors.milestone ?? colCritBar;
  const colProgress = fileSettings.barColors.progressFill;
  const colArrow = fileSettings.barColors.dependencyArrow ?? tokens.muted;
  const colArrowCrit = fileSettings.barColors.criticalArrow ?? tokens.critical;
  const colStatusLine = fileSettings.barColors.statusLine ?? tokens.statusLine;
  const colBaseline = fileSettings.barColors.baselineBar ?? '#64748B';

  const customFieldByColId = useMemo(() => {
    const map = new Map<string, CustomFieldDef>();
    for (const cf of project.customFields ?? []) {
      map.set(`cf:${cf.fieldId}`, cf);
    }
    return map;
  }, [project.customFields]);

  const visibleColumns = useMemo(() => {
    const normalized = normalizeVisibleColumns(fileSettings.visibleColumns);
    return normalized
      .map((id): ColumnDefinition | undefined => {
        const builtIn = ALL_COLUMNS.find((c) => c.id === id);
        if (builtIn) return builtIn;
        const cf = customFieldByColId.get(id);
        if (!cf) return undefined;
        return {
          id,
          label: cf.name,
          defaultVisible: true,
          width: 112,
          align: cf.fieldType === 'number' || cf.fieldType === 'duration' ? 'right' : 'left',
        };
      })
      .filter((c): c is ColumnDefinition => Boolean(c));
  }, [fileSettings.visibleColumns, customFieldByColId]);

  const tt = fileSettings.taskTable ?? createDefaultFileSettings().taskTable;
  const tableFontCss = resolveTableFontCss(tt.fontFamily);
  const tableFontSize = Math.max(10, Math.min(18, tt.fontSize || 12));
  const tableTextColor = tt.fontColor || tokens.text;
  const tableHeaderBg = tt.headerBg || tokens.surfaceAlt;
  const tableHeaderFg = tt.headerTextColor || tokens.muted;
  const tableRowBg = tt.rowBg || tokens.surface;
  const tableAltRowBg = tt.alternateRowBg || tokens.surfaceAlt;
  const tableSummaryBg = tt.summaryRowBg || tokens.surfaceAlt;
  const showProjectSummary = Boolean(tt.showProjectSummaryTask);
  const summaryOffset = showProjectSummary ? 1 : 0;

  const projectSummary = useMemo(() => {
    if (project.tasks.length === 0) {
      return { startDay: 0, finishDay: 0, durationDays: 0, percentComplete: 0 };
    }
    const startDay = Math.min(...project.tasks.map((t) => t.earlyStartDay));
    const finishDay = Math.max(...project.tasks.map((t) => t.earlyFinishDay));
    const leafTasks = project.tasks.filter((t) => !t.summary && !t.milestone);
    const totalDur = leafTasks.reduce((acc, t) => acc + Math.max(0, t.durationDays), 0);
    const weightedPct =
      totalDur > 0
        ? Math.round(
            leafTasks.reduce((acc, t) => acc + t.percentComplete * Math.max(0, t.durationDays), 0) / totalDur
          )
        : 0;
    return {
      startDay,
      finishDay,
      durationDays: Math.max(0, Math.round((finishDay - startDay) * 100) / 100),
      percentComplete: weightedPct,
    };
  }, [project.tasks]);

  const totalDays = useMemo(() => {
    const maxFinish = Math.max(14, ...project.tasks.map((t) => t.earlyFinishDay));
    return Math.ceil(maxFinish) + 6;
  }, [project.tasks]);

  const svgWidth = Math.max(680, totalDays * zoomPxPerDay + 80);
  const svgHeight = Math.max(360, HEADER_H + (project.tasks.length + summaryOffset) * rowH + 36);

  const selectedTask = project.tasks.find((t) => t.id === selectedTaskId) ?? null;

  const barGeometry = useMemo(() => {
    const map = new Map<number, { x1: number; x2: number; y: number; cy: number }>();
    project.tasks.forEach((task, row) => {
      const y = HEADER_H + (row + summaryOffset) * rowH;
      const x1 = task.earlyStartDay * zoomPxPerDay + 12;
      const x2 = task.milestone
        ? x1
        : Math.max(x1 + 10, task.earlyFinishDay * zoomPxPerDay + 12);
      map.set(task.id, { x1, x2, y, cy: y + rowH / 2 });
    });
    return map;
  }, [project.tasks, zoomPxPerDay, rowH, summaryOffset]);

  const toSvgCoords = (clientX: number, clientY: number) => {
    const rect = svgRef.current?.getBoundingClientRect();
    if (!rect) return { x: 0, y: 0 };
    return { x: clientX - rect.left, y: clientY - rect.top };
  };

  const toIsoDate = (d: Date) => {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  };

  const computePredecessorMinStart = (task: TaskItem) => {
    let minStart = 0;
    for (const dep of task.dependencies) {
      const pred = project.tasks.find((t) => t.id === dep.predecessorId);
      if (!pred || pred.summary) continue;
      if (dep.linkType === 'FS') minStart = Math.max(minStart, pred.earlyFinishDay + dep.lagDays);
      else if (dep.linkType === 'SS') minStart = Math.max(minStart, pred.earlyStartDay + dep.lagDays);
      else if (dep.linkType === 'FF') minStart = Math.max(minStart, pred.earlyFinishDay + dep.lagDays - task.durationDays);
      else minStart = Math.max(minStart, pred.earlyStartDay + dep.lagDays - task.durationDays);
    }
    return minStart;
  };

  useEffect(() => {
    if (!barDrag) return;
    const snapDays = (val: number, fine: boolean) => {
      const step = fine ? 0.25 : 0.5;
      return Math.round(val / step) * step;
    };

    const onMove = (e: MouseEvent) => {
      const dx = e.clientX - barDrag.startX;
      const deltaDays = dx / zoomPxPerDay;
      const fine = e.shiftKey;
      const minDur = fine ? 0.25 : 0.5;

      setBarDrag((prev) => {
        if (!prev) return null;
        if (prev.mode === 'resize_end') {
          const nextDur = Math.max(minDur, snapDays(prev.origDurationDays + deltaDays, fine));
          return {
            ...prev,
            curDurationDays: nextDur,
            curFinishDay: prev.origStartDay + nextDur,
            clientX: e.clientX,
            clientY: e.clientY,
          };
        }
        if (prev.mode === 'resize_start') {
          const rawStart = Math.max(0, snapDays(prev.origStartDay + deltaDays, fine));
          const maxStart = Math.max(0, prev.origFinishDay - minDur);
          const nextStart = Math.min(rawStart, maxStart);
          const nextDur = Math.max(minDur, Math.round((prev.origFinishDay - nextStart) * 100) / 100);
          return {
            ...prev,
            curStartDay: nextStart,
            curDurationDays: nextDur,
            clientX: e.clientX,
            clientY: e.clientY,
          };
        }
        if (prev.mode === 'move') {
          const nextStart = Math.max(0, snapDays(prev.origStartDay + deltaDays, fine));
          return {
            ...prev,
            curStartDay: nextStart,
            curFinishDay: prev.milestone ? nextStart : nextStart + prev.origDurationDays,
            clientX: e.clientX,
            clientY: e.clientY,
          };
        }
        // progress drag
        const barPx = Math.max(14, (prev.origFinishDay - prev.origStartDay) * zoomPxPerDay);
        const pctRaw = prev.origPercent + (dx / Math.max(10, barPx - 4)) * 100;
        const step = fine ? 1 : 5;
        const nextPct = Math.max(0, Math.min(100, Math.round(pctRaw / step) * step));
        return {
          ...prev,
          curPercent: nextPct,
          clientX: e.clientX,
          clientY: e.clientY,
        };
      });
    };

    const onUp = () => {
      setBarDrag((cur) => {
        if (!cur) return null;
        const task = project.tasks.find((t) => t.id === cur.taskId);
        if (!task) return null;
        if (cur.mode === 'resize_end') {
          if (Math.abs(cur.curDurationDays - cur.origDurationDays) >= 0.01) {
            onEditTask(task.id, { durationDays: cur.curDurationDays, milestone: false });
          }
        } else if (cur.mode === 'resize_start') {
          if (
            Math.abs(cur.curStartDay - cur.origStartDay) >= 0.01 ||
            Math.abs(cur.curDurationDays - cur.origDurationDays) >= 0.01
          ) {
            const predMin = computePredecessorMinStart(task);
            const targetDate = addWorkingDaysToDate(
              project.startDate,
              Math.round(cur.curStartDay),
              project.holidays,
              wt.workingWeekdays
            );
            onEditTask(task.id, {
              durationDays: cur.curDurationDays,
              constraintType: cur.curStartDay < predMin - 0.01 ? 'MSO' : 'SNET',
              constraintDate: toIsoDate(targetDate),
            });
          }
        } else if (cur.mode === 'move') {
          if (Math.abs(cur.curStartDay - cur.origStartDay) >= 0.01) {
            const predMin = computePredecessorMinStart(task);
            const targetDate = addWorkingDaysToDate(
              project.startDate,
              Math.round(cur.curStartDay),
              project.holidays,
              wt.workingWeekdays
            );
            onEditTask(task.id, {
              constraintType: cur.curStartDay < predMin - 0.01 ? 'MSO' : 'SNET',
              constraintDate: toIsoDate(targetDate),
            });
          }
        } else if (cur.mode === 'progress') {
          if (cur.curPercent !== cur.origPercent) {
            onEditTask(task.id, { percentComplete: cur.curPercent });
          }
        }
        return null;
      });
    };

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setBarDrag(null);
      }
    };

    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
      window.removeEventListener('keydown', onKey);
    };
  }, [barDrag !== null, zoomPxPerDay, project, wt.workingWeekdays, onEditTask]);

  const renderCell = (task: TaskItem, colId: TaskColumnId, borderStyle: React.CSSProperties) => {
    const predsText = task.dependencies
      .map((d) => `${d.predecessorId}${d.linkType}${d.lagDays ? `${d.lagDays > 0 ? '+' : ''}${d.lagDays}d` : ''}`)
      .join(', ');
    const assignedText = project.assignments
      .filter((a) => a.taskId === task.id)
      .map((a) => project.resources.find((r) => r.id === a.resourceId)?.initials)
      .filter(Boolean)
      .join(', ');

    switch (colId) {
      case 'id':
        return (
          <td key={colId} className="px-2.5 border-b border-r font-mono text-[11px] tabular-nums" style={{ ...borderStyle, color: tokens.muted }}>
            {task.id}
          </td>
        );
      case 'wbs':
        return (
          <td key={colId} className="px-2.5 border-b border-r font-mono text-[11px] tabular-nums" style={{ ...borderStyle, color: tokens.muted }}>
            {task.wbs}
          </td>
        );
      case 'name':
        return (
          <td key={colId} className="px-2 border-b border-r" style={borderStyle}>
            <input
              value={task.name}
              onChange={(e) => onEditTask(task.id, { name: e.target.value })}
              onClick={(e) => e.stopPropagation()}
              style={{
                paddingLeft: task.outlineLevel * 14,
                fontFamily: tableFontCss,
                fontSize: tableFontSize,
                fontWeight: task.summary || task.bold ? 700 : 400,
                fontStyle: task.italic ? 'italic' : 'normal',
                color: showCritical && task.critical && !task.summary ? colCritBar : tableTextColor,
              }}
              className="w-full bg-transparent focus:outline-none focus:ring-1 rounded px-1"
            />
          </td>
        );
      case 'duration': {
        const displayVal = task.milestone
          ? 0
          : daysToUnit(task.durationDays, fileSettings.durationUnit, wt);
        return (
          <td key={colId} className="px-1.5 border-b border-r text-right" style={borderStyle}>
            {task.summary ? (
              <span className="font-mono text-[11px] tabular-nums" style={{ color: tokens.muted }}>
                {formatDuration(task.durationDays, fileSettings.durationUnit, wt)}
              </span>
            ) : (
              <div className="inline-flex items-center justify-end gap-0.5 w-full">
                <input
                  type="number"
                  step={fileSettings.durationUnit === 'weeks' ? 0.2 : fileSettings.durationUnit === 'days' ? 0.5 : 1}
                  min={0}
                  value={displayVal}
                  onChange={(e) => {
                    const num = Math.max(0, Number(e.target.value) || 0);
                    const days = Math.round(unitToDays(num, fileSettings.durationUnit, wt) * 100) / 100;
                    onEditTask(task.id, { durationDays: days, milestone: days === 0 });
                  }}
                  onClick={(e) => e.stopPropagation()}
                  className="w-12 text-right bg-transparent font-mono text-[11px] tabular-nums focus:outline-none"
                />
                <span className="font-mono text-[10px]" style={{ color: tokens.muted }}>
                  {durSuffix}
                </span>
              </div>
            )}
          </td>
        );
      }
      case 'percent':
        return (
          <td key={colId} className="px-1.5 border-b border-r text-right" style={borderStyle}>
            {task.summary ? (
              <span className="font-mono text-[11px] tabular-nums" style={{ color: tokens.muted }}>
                {task.percentComplete}%
              </span>
            ) : (
              <input
                type="number"
                min={0}
                max={100}
                value={task.percentComplete}
                onChange={(e) =>
                  onEditTask(task.id, {
                    percentComplete: Math.max(0, Math.min(100, Number(e.target.value) || 0)),
                  })
                }
                onClick={(e) => e.stopPropagation()}
                className="w-full text-right bg-transparent font-mono text-[11px] tabular-nums focus:outline-none"
              />
            )}
          </td>
        );
      case 'predecessors':
        return (
          <td
            key={colId}
            className="px-2 border-b border-r font-mono text-[10.5px] truncate max-w-[100px]"
            style={{ ...borderStyle, color: tokens.muted }}
            title={predsText}
          >
            {predsText || '—'}
          </td>
        );
      case 'start':
        return (
          <td key={colId} className="px-2 border-b border-r font-mono text-[10.5px] whitespace-nowrap" style={{ ...borderStyle, color: tokens.muted }}>
            {fmtShortDate(project.startDate, task.earlyStartDay, project.holidays, wt.workingWeekdays)}
          </td>
        );
      case 'finish':
        return (
          <td key={colId} className="px-2 border-b border-r font-mono text-[10.5px] whitespace-nowrap" style={{ ...borderStyle, color: tokens.muted }}>
            {fmtShortDate(project.startDate, task.earlyFinishDay, project.holidays, wt.workingWeekdays)}
          </td>
        );
      case 'slack':
        return (
          <td
            key={colId}
            className="px-2 border-b border-r text-right font-mono text-[10.5px] tabular-nums whitespace-nowrap"
            style={{ ...borderStyle, color: task.critical ? colCritBar : tokens.muted }}
          >
            {formatDuration(task.totalSlackDays, fileSettings.durationUnit, wt)}
          </td>
        );
      case 'priority':
        return (
          <td key={colId} className="px-2 border-b border-r text-right font-mono text-[10.5px] tabular-nums" style={{ ...borderStyle, color: tokens.muted }}>
            {task.priority}
          </td>
        );
      case 'resources':
        return (
          <td key={colId} className="px-2 border-b border-r text-[10.5px] truncate max-w-[100px]" style={{ ...borderStyle, color: tokens.muted }}>
            {assignedText || '—'}
          </td>
        );
      case 'constraint':
        return (
          <td
            key={colId}
            className="px-2 border-b border-r text-[10.5px] whitespace-nowrap"
            style={{ ...borderStyle, color: tokens.muted }}
          >
            {formatConstraintLabel(task.constraintType)}
          </td>
        );
      default: {
        if (isCustomColumnId(colId)) {
          const cf = customFieldByColId.get(colId);
          if (cf) {
            const val = evaluateAndFormatCustomField(
              cf,
              task,
              project,
              fileSettings.durationUnit,
              wt.hoursPerDay,
              wt.daysPerWeek,
              wt.workingWeekdays,
            );
            const isNum = cf.fieldType === 'number' || cf.fieldType === 'duration';
            const isFlag = cf.fieldType === 'flag';
            return (
              <td
                key={colId}
                className={`px-2 border-b border-r text-[11px] whitespace-nowrap ${
                  isNum ? 'text-right font-mono tabular-nums' : isFlag ? 'text-center font-medium' : 'truncate max-w-[160px]'
                }`}
                style={{
                  ...borderStyle,
                  color: val === '#ERR' ? '#C50F1F' : undefined,
                }}
                title={cf.formula ? `${cf.name}: ${val}` : cf.name}
              >
                {val}
              </td>
            );
          }
        }
        return null;
      }
    }
  };

  return (
    <div className="flex flex-1 min-h-0 overflow-hidden" style={{ background: tokens.windowBg }}>
      {/* Left Editable Task Table */}
      <div
        className="w-[46%] min-w-[360px] max-w-[680px] border-r overflow-auto shrink-0"
        style={{ background: tableRowBg, borderColor: tokens.border }}
      >
        <table
          className="w-full border-collapse"
          style={{ fontFamily: tableFontCss, fontSize: tableFontSize, color: tableTextColor }}
        >
          <thead className="sticky top-0 z-10">
            <tr style={{ background: tableHeaderBg, color: tableHeaderFg, height: HEADER_H }}>
              {visibleColumns.map((col) => {
                const isPinned = PINNED_COLUMN_IDS.includes(col.id);
                const canDrag = !isPinned && Boolean(onReorderColumns);
                return (
                  <th
                    key={col.id}
                    draggable={canDrag}
                    title={
                      canDrag
                        ? 'Drag to reorder column'
                        : 'Fixed column position'
                    }
                    onDragStart={() => {
                      if (canDrag) setDragHeaderCol(col.id);
                    }}
                    onDragOver={(e) => {
                      if (canDrag && dragHeaderCol && dragHeaderCol !== col.id) {
                        e.preventDefault();
                        setDragOverHeaderCol(col.id);
                      }
                    }}
                    onDragLeave={() => {
                      if (dragOverHeaderCol === col.id) setDragOverHeaderCol(null);
                    }}
                    onDrop={(e) => {
                      e.preventDefault();
                      if (canDrag && dragHeaderCol && dragHeaderCol !== col.id && onReorderColumns) {
                        const normalized = normalizeVisibleColumns(fileSettings.visibleColumns);
                        const pinned = normalized.filter((c) => PINNED_COLUMN_IDS.includes(c));
                        const movable = normalized.filter((c) => !PINNED_COLUMN_IDS.includes(c));
                        const fromIdx = movable.indexOf(dragHeaderCol);
                        const toIdx = movable.indexOf(col.id);
                        if (fromIdx >= 0 && toIdx >= 0) {
                          const [moved] = movable.splice(fromIdx, 1);
                          movable.splice(toIdx, 0, moved);
                          onReorderColumns(normalizeVisibleColumns([...pinned, ...movable]));
                        }
                      }
                      setDragHeaderCol(null);
                      setDragOverHeaderCol(null);
                    }}
                    onDragEnd={() => {
                      setDragHeaderCol(null);
                      setDragOverHeaderCol(null);
                    }}
                    className={`font-semibold px-2.5 border-b border-r whitespace-nowrap select-none ${
                      col.align === 'right' ? 'text-right' : 'text-left'
                    } ${canDrag ? 'cursor-grab active:cursor-grabbing' : ''}`}
                    style={{
                      borderColor: tokens.border,
                      borderLeft: dragOverHeaderCol === col.id ? `2px solid ${tokens.accent}` : undefined,
                      minWidth: col.width,
                    }}
                  >
                    {col.id === 'duration' ? `Dur (${durSuffix})` : col.label}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {showProjectSummary && (
              <tr
                key="project-summary-row"
                style={{
                  height: rowH,
                  background: tableSummaryBg,
                  color: tableTextColor,
                  fontWeight: 700,
                }}
              >
                {visibleColumns.map((col) => {
                  const baseStyle = { borderColor: tokens.border };
                  if (col.id === 'id' || col.id === 'wbs') {
                    return (
                      <td key={col.id} className="px-2.5 border-b border-r font-mono tabular-nums" style={{ ...baseStyle, color: tokens.muted }}>
                        0
                      </td>
                    );
                  }
                  if (col.id === 'name') {
                    return (
                      <td key={col.id} className="px-3 border-b border-r truncate" style={baseStyle}>
                        {project.title}
                      </td>
                    );
                  }
                  if (col.id === 'duration') {
                    return (
                      <td key={col.id} className="px-2 border-b border-r text-right font-mono tabular-nums whitespace-nowrap" style={baseStyle}>
                        {formatDuration(projectSummary.durationDays, fileSettings.durationUnit, wt)}
                      </td>
                    );
                  }
                  if (col.id === 'percent') {
                    return (
                      <td key={col.id} className="px-2 border-b border-r text-right font-mono tabular-nums" style={baseStyle}>
                        {projectSummary.percentComplete}%
                      </td>
                    );
                  }
                  if (col.id === 'start') {
                    return (
                      <td key={col.id} className="px-2 border-b border-r font-mono whitespace-nowrap" style={{ ...baseStyle, color: tokens.muted }}>
                        {fmtShortDate(project.startDate, projectSummary.startDay, project.holidays, wt.workingWeekdays)}
                      </td>
                    );
                  }
                  if (col.id === 'finish') {
                    return (
                      <td key={col.id} className="px-2 border-b border-r font-mono whitespace-nowrap" style={{ ...baseStyle, color: tokens.muted }}>
                        {fmtShortDate(project.startDate, projectSummary.finishDay, project.holidays, wt.workingWeekdays)}
                      </td>
                    );
                  }
                  if (isCustomColumnId(col.id)) {
                    const cf = customFieldByColId.get(col.id);
                    if (cf) {
                      const act = cf.summaryAction ?? 'none';
                      const txt =
                        act === 'none' || act === 'formula'
                          ? ''
                          : evaluateSummaryRollup(
                              cf,
                              project.tasks.filter((t) => !t.summary),
                              project,
                              fileSettings.durationUnit,
                              wt.hoursPerDay,
                              wt.daysPerWeek,
                              wt.workingWeekdays,
                            );
                      const isNum = cf.fieldType === 'number' || cf.fieldType === 'duration';
                      const isFlag = cf.fieldType === 'flag';
                      return (
                        <td
                          key={col.id}
                          className={`px-2 border-b border-r whitespace-nowrap ${
                            isNum ? 'text-right font-mono tabular-nums' : isFlag ? 'text-center' : ''
                          }`}
                          style={baseStyle}
                        >
                          {txt}
                        </td>
                      );
                    }
                  }
                  return (
                    <td key={col.id} className="px-2 border-b border-r" style={{ ...baseStyle, color: tokens.muted }}>
                      —
                    </td>
                  );
                })}
              </tr>
            )}
            {project.tasks.map((task, idx) => {
              const selected = task.id === selectedTaskId;
              const rowBgColor = selected
                ? tokens.hover
                : task.highlight
                ? 'rgba(250, 204, 21, 0.22)'
                : task.summary && tt.summaryRowBg
                ? tt.summaryRowBg
                : fileSettings.showAlternatingRows && idx % 2 === 1
                ? tableAltRowBg
                : tableRowBg;
              return (
                <tr
                  key={task.id}
                  onClick={() => onSelectTask(task.id)}
                  style={{
                    height: rowH,
                    background: rowBgColor,
                    color: tableTextColor,
                  }}
                  className="cursor-pointer"
                >
                  {visibleColumns.map((col) =>
                    renderCell(task, col.id, { borderColor: tokens.border })
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Right Custom-Rendered SVG Gantt Chart */}
      <div
        className="flex-1 overflow-auto relative"
        style={{ background: tokens.surface }}
      >
        <svg
          ref={svgRef}
          width={svgWidth}
          height={svgHeight}
          className="block select-none"
          onMouseMove={(e) => {
            if (dragPredId !== null) setDragPoint(toSvgCoords(e.clientX, e.clientY));
          }}
          onMouseUp={() => {
            setDragPredId(null);
            setDragPoint(null);
          }}
        >
          <defs>
            <marker id="gc-arrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
              <path d="M0,0 L6,3 L0,6 Z" fill={colArrow} />
            </marker>
            <marker id="gc-arrow-crit" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
              <path d="M0,0 L6,3 L0,6 Z" fill={colArrowCrit} />
            </marker>
            <filter id="gc-bar-shadow" x="-8%" y="-20%" width="116%" height="165%">
              <feDropShadow dx="0" dy="1.4" stdDeviation="1.3" floodColor="#000000" floodOpacity="0.24" />
            </filter>
            <linearGradient id="gc-bar-normal-3d" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.32" />
              <stop offset="32%" stopColor="#FFFFFF" stopOpacity="0.12" />
              <stop offset="55%" stopColor="#000000" stopOpacity="0.02" />
              <stop offset="100%" stopColor="#000000" stopOpacity="0.32" />
            </linearGradient>
            <linearGradient id="gc-bar-gloss" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.48" />
              <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0.0" />
            </linearGradient>
            <linearGradient id="gc-bar-progress-3d" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#000000" stopOpacity="0.28" />
              <stop offset="50%" stopColor="#000000" stopOpacity="0.46" />
              <stop offset="100%" stopColor="#000000" stopOpacity="0.62" />
            </linearGradient>
          </defs>

          {/* Header Band */}
          <rect x={0} y={0} width={svgWidth} height={HEADER_H} fill={tokens.surfaceAlt} />
          <line x1={0} y1={HEADER_H} x2={svgWidth} y2={HEADER_H} stroke={tokens.border} />

          {/* Vertical Day Grid & Timescale */}
          {Array.from({ length: totalDays }).map((_, dayIdx) => {
            const x = dayIdx * zoomPxPerDay + 12;
            const d = addWorkingDaysToDate(project.startDate, dayIdx, project.holidays, wt.workingWeekdays);
            const daysPerWeek = Math.max(1, wt.daysPerWeek || 5);
            const isWeekStart = dayIdx % daysPerWeek === 0;
            const topLabel =
              fileSettings.timescaleMode === 'week_index'
                ? `W${Math.floor(dayIdx / daysPerWeek) + 1}`
                : fileSettings.timescaleMode === 'month_week'
                ? d.toLocaleDateString('en-US', { month: 'long', year: 'numeric' })
                : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
            const bottomLabel =
              fileSettings.timescaleMode === 'month_week'
                ? d.toLocaleDateString('en-US', { month: 'numeric', day: 'numeric' })
                : `D${dayIdx + 1}`;
            const isShadedDay =
              fileSettings.showNonWorkingShading && (dayIdx + 1) % daysPerWeek === 0;

            return (
              <g key={dayIdx}>
                {isShadedDay && (
                  <rect
                    x={x}
                    y={HEADER_H}
                    width={zoomPxPerDay}
                    height={svgHeight}
                    fill={tokens.weekendBg}
                    fillOpacity={0.55}
                  />
                )}
                {fileSettings.showVerticalGrid && (
                  <line
                    x1={x}
                    y1={HEADER_H}
                    x2={x}
                    y2={svgHeight}
                    stroke={tokens.border}
                    strokeOpacity={isWeekStart ? 0.9 : 0.4}
                  />
                )}
                {isWeekStart && (
                  <text x={x + 4} y={16} fontSize={10.5} fontWeight={600} fill={tokens.text}>
                    {topLabel}
                  </text>
                )}
                {zoomPxPerDay >= 22 && (
                  <text
                    x={x + zoomPxPerDay / 2}
                    y={35}
                    textAnchor="middle"
                    fontSize={10}
                    fill={tokens.muted}
                  >
                    {bottomLabel}
                  </text>
                )}
              </g>
            );
          })}

          {/* Horizontal Row Stripes */}
          {showProjectSummary && (
            <g key="row-project-summary">
              <rect
                x={0}
                y={HEADER_H}
                width={svgWidth}
                height={rowH}
                fill={tableSummaryBg}
                fillOpacity={0.75}
              />
              {fileSettings.showHorizontalGrid && (
                <line x1={0} y1={HEADER_H + rowH} x2={svgWidth} y2={HEADER_H + rowH} stroke={tokens.border} strokeOpacity={0.7} />
              )}
              {(() => {
                const px1 = projectSummary.startDay * zoomPxPerDay + 12;
                const px2 = Math.max(px1 + 10, projectSummary.finishDay * zoomPxPerDay + 12);
                const pcy = HEADER_H + rowH / 2;
                const pw = px2 - px1;
                return (
                  <g>
                    <rect x={px1} y={pcy - 6} width={pw} height={6} fill={colSummary} rx={1} />
                    <polygon points={`${px1},${pcy} ${px1 + 5.5},${pcy} ${px1},${pcy + 6.5}`} fill={colSummary} />
                    <polygon points={`${px1 + pw},${pcy} ${px1 + pw - 5.5},${pcy} ${px1 + pw},${pcy + 6.5}`} fill={colSummary} />
                  </g>
                );
              })()}
            </g>
          )}
          {project.tasks.map((task, idx) => {
            const y = HEADER_H + (idx + summaryOffset) * rowH;
            const selected = task.id === selectedTaskId;
            return (
              <g key={`row-${task.id}`}>
                <rect
                  x={0}
                  y={y}
                  width={svgWidth}
                  height={rowH}
                  fill={
                    selected
                      ? tokens.hover
                      : task.summary && tt.summaryRowBg
                      ? tt.summaryRowBg
                      : fileSettings.showAlternatingRows && idx % 2 === 1
                      ? tableAltRowBg
                      : tt.rowBg
                      ? tt.rowBg
                      : 'transparent'
                  }
                  fillOpacity={selected ? 0.95 : tt.rowBg || tt.alternateRowBg ? 0.55 : 0.45}
                  onClick={() => onSelectTask(task.id)}
                />
                {fileSettings.showHorizontalGrid && (
                  <line x1={0} y1={y + rowH} x2={svgWidth} y2={y + rowH} stroke={tokens.border} strokeOpacity={0.5} />
                )}
              </g>
            );
          })}

          {/* Status Date Line */}
          {fileSettings.showStatusLine && (
            <line
              x1={project.statusDateDay * zoomPxPerDay + 12}
              y1={HEADER_H}
              x2={project.statusDateDay * zoomPxPerDay + 12}
              y2={svgHeight}
              stroke={colStatusLine}
              strokeWidth={1.6}
              strokeDasharray="4 3"
            />
          )}

          {/* Dependency Connectors */}
          {fileSettings.showArrows &&
            project.tasks.map((task) => {
              const dst = barGeometry.get(task.id);
              if (!dst) return null;
              return task.dependencies.map((dep) => {
                const src = barGeometry.get(dep.predecessorId);
                if (!src) return null;
                const crit = showCritical && task.critical;
                const sx = dep.linkType === 'SS' || dep.linkType === 'SF' ? src.x1 : src.x2;
                const tx = dep.linkType === 'FF' || dep.linkType === 'SF' ? dst.x2 : dst.x1;
                const midX = dep.linkType === 'FS' ? Math.max(sx + 10, tx - 10) : sx + 12;
                const dPath = `M${sx},${src.cy} L${midX},${src.cy} L${midX},${dst.cy} L${tx},${dst.cy}`;
                return (
                  <path
                    key={`${dep.predecessorId}-${task.id}`}
                    d={dPath}
                    fill="none"
                    stroke={crit ? colArrowCrit : colArrow}
                    strokeWidth={crit ? 1.45 : 1.1}
                    markerEnd={crit ? 'url(#gc-arrow-crit)' : 'url(#gc-arrow)'}
                  />
                );
              });
            })}

          {/* Task Bars, Summary Brackets, Baselines, and Milestones */}
          {project.tasks.map((task) => {
            const geo = barGeometry.get(task.id);
            if (!geo) return null;
            const color = showCritical && task.critical ? colCritBar : colTaskBar;
            const isActiveDrag = barDrag?.taskId === task.id;
            const isHot = hoveredTaskId === task.id || selectedTaskId === task.id || isActiveDrag;

            const dispStartDay = isActiveDrag ? barDrag!.curStartDay : task.earlyStartDay;
            const dispFinishDay = isActiveDrag ? barDrag!.curFinishDay : task.earlyFinishDay;
            const dispDurDays = isActiveDrag ? barDrag!.curDurationDays : task.durationDays;
            const dispPct = isActiveDrag ? barDrag!.curPercent : task.percentComplete;
            const dx1 = dispStartDay * zoomPxPerDay + 12;
            const dx2 = task.milestone
              ? dx1
              : Math.max(dx1 + 10, dispFinishDay * zoomPxPerDay + 12);

            const handleBarMouseUp = (e: React.MouseEvent) => {
              if (dragPredId !== null && dragPredId !== task.id) {
                e.stopPropagation();
                onAddLink(dragPredId, task.id, 'FS', 0);
                setDragPredId(null);
                setDragPoint(null);
              }
            };

            const startBarDrag = (
              e: React.MouseEvent,
              mode: 'resize_end' | 'resize_start' | 'move' | 'progress'
            ) => {
              e.stopPropagation();
              e.preventDefault();
              onSelectTask(task.id);
              setBarDrag({
                taskId: task.id,
                mode,
                startX: e.clientX,
                origStartDay: task.earlyStartDay,
                origFinishDay: task.earlyFinishDay,
                origDurationDays: task.durationDays,
                origPercent: task.percentComplete,
                milestone: task.milestone,
                curStartDay: task.earlyStartDay,
                curFinishDay: task.earlyFinishDay,
                curDurationDays: task.durationDays,
                curPercent: task.percentComplete,
                clientX: e.clientX,
                clientY: e.clientY,
              });
            };

            if (task.milestone) {
              const r = 7;
              return (
                <g
                  key={task.id}
                  onMouseEnter={() => setHoveredTaskId(task.id)}
                  onMouseLeave={() => setHoveredTaskId((cur) => (cur === task.id ? null : cur))}
                  onMouseDown={(e) => startBarDrag(e, 'move')}
                  onMouseUp={handleBarMouseUp}
                  style={{ cursor: barDrag?.mode === 'move' && isActiveDrag ? 'grabbing' : 'grab' }}
                >
                  <polygon
                    points={`${dx1},${geo.cy - r} ${dx1 + r},${geo.cy} ${dx1},${geo.cy + r} ${dx1 - r},${geo.cy}`}
                    fill={showCritical && task.critical ? colMilestoneCrit : colMilestone}
                    stroke={isActiveDrag ? tokens.accent : undefined}
                    strokeWidth={isActiveDrag ? 2 : 0}
                  />
                  {isHot && !barDrag && (
                    <circle
                      cx={dx1 + 14}
                      cy={geo.cy}
                      r={4.2}
                      fill={tokens.surface}
                      stroke={tokens.accent}
                      strokeWidth={1.6}
                      style={{ cursor: 'crosshair' }}
                      onMouseDown={(e) => {
                        e.stopPropagation();
                        onSelectTask(task.id);
                        setDragPredId(task.id);
                        setDragPoint(toSvgCoords(e.clientX, e.clientY));
                      }}
                    >
                      <title>Drag to link predecessor → successor</title>
                    </circle>
                  )}
                  {fileSettings.barLabelMode !== 'none' && (
                    <text x={dx1 + (isHot ? 23 : 12)} y={geo.cy + 4} fontSize={10.5} fill={tokens.muted}>
                      {fmtShortDate(project.startDate, dispStartDay, project.holidays, wt.workingWeekdays)}
                    </text>
                  )}
                </g>
              );
            }

            if (task.summary) {
              const w = Math.max(8, geo.x2 - geo.x1);
              return (
                <g key={task.id} onClick={() => onSelectTask(task.id)} className="cursor-pointer">
                  <rect x={geo.x1} y={geo.cy - 6} width={w} height={6} fill={colSummary} rx={1} />
                  <polygon points={`${geo.x1},${geo.cy} ${geo.x1 + 5},${geo.cy} ${geo.x1},${geo.cy + 6}`} fill={colSummary} />
                  <polygon points={`${geo.x1 + w},${geo.cy} ${geo.x1 + w - 5},${geo.cy} ${geo.x1 + w},${geo.cy + 6}`} fill={colSummary} />
                </g>
              );
            }

            const w = Math.max(14, dx2 - dx1);
            const barY = geo.cy - barH / 2;
            const innerR = Math.max(2, barR - 2);
            const assignedNames = project.assignments
              .filter((a) => a.taskId === task.id)
              .map((a) => project.resources.find((r) => r.id === a.resourceId)?.initials)
              .filter(Boolean)
              .join(', ');
            const progW =
              fileSettings.showProgressOverlay && dispPct > 0
                ? Math.max(6, ((w - 4) * Math.min(100, dispPct)) / 100)
                : 0;

            const rightLabel =
              fileSettings.barLabelMode === 'none'
                ? ''
                : fileSettings.barLabelMode === 'name'
                ? task.name
                : fileSettings.barLabelMode === 'duration'
                ? formatDuration(dispDurDays, fileSettings.durationUnit, wt)
                : fileSettings.barLabelMode === 'percent'
                ? `${dispPct}%`
                : assignedNames || task.name;

            const activeSlot = project.activeBaselineSlot ?? 0;
            const slotSnap = project.baselines?.[activeSlot]?.tasks?.[task.id];
            const bStart = slotSnap
              ? slotSnap.startDay
              : activeSlot === 0
              ? task.baselineStartDay
              : undefined;
            const bFinish = slotSnap
              ? slotSnap.finishDay
              : activeSlot === 0
              ? task.baselineFinishDay
              : undefined;
            const hasBaseline =
              fileSettings.showBaselineBars &&
              bStart !== undefined &&
              bFinish !== undefined;
            const bx1 = hasBaseline ? bStart! * zoomPxPerDay + 12 : 0;
            const bx2 = hasBaseline ? Math.max(bx1 + 6, bFinish! * zoomPxPerDay + 12) : 0;
            const progTipX = dx1 + 2 + progW;

            return (
              <g
                key={task.id}
                onMouseEnter={() => setHoveredTaskId(task.id)}
                onMouseLeave={() => setHoveredTaskId((cur) => (cur === task.id ? null : cur))}
                onMouseUp={handleBarMouseUp}
              >
                {hasBaseline && (
                  <rect
                    x={bx1}
                    y={barY + barH - 2}
                    width={bx2 - bx1}
                    height={3.5}
                    rx={1.5}
                    fill={colBaseline}
                    fillOpacity={0.7}
                    pointerEvents="none"
                  />
                )}

                {/* Original ghost outline while dragging/resizing */}
                {isActiveDrag && (barDrag!.mode === 'move' || barDrag!.mode === 'resize_start' || barDrag!.mode === 'resize_end') && (
                  <rect
                    x={geo.x1}
                    y={barY}
                    width={Math.max(14, geo.x2 - geo.x1)}
                    height={barH}
                    rx={barR}
                    ry={barR}
                    fill={color}
                    fillOpacity={0.18}
                    stroke={color}
                    strokeDasharray="3 2"
                    pointerEvents="none"
                  />
                )}

                {/* Bar Body (drag horizontally to reschedule / move) */}
                <g
                  filter={fileSettings.bar3D ? 'url(#gc-bar-shadow)' : undefined}
                  onMouseDown={(e) => startBarDrag(e, 'move')}
                  style={{ cursor: barDrag?.mode === 'move' && isActiveDrag ? 'grabbing' : 'grab' }}
                >
                  <rect
                    x={dx1}
                    y={barY}
                    width={w}
                    height={barH}
                    rx={barR}
                    ry={barR}
                    fill={color}
                  />
                  {fileSettings.bar3D && (
                    <rect
                      x={dx1}
                      y={barY}
                      width={w}
                      height={barH}
                      rx={barR}
                      ry={barR}
                      fill="url(#gc-bar-normal-3d)"
                      stroke={isActiveDrag ? tokens.accent : 'rgba(0,0,0,0.28)'}
                      strokeWidth={isActiveDrag ? 1.6 : 0.85}
                    />
                  )}
                </g>

                {fileSettings.bar3D && w > 16 && (
                  <rect
                    x={dx1 + 2}
                    y={barY + 1.4}
                    width={w - 4}
                    height={Math.max(4, barH * 0.33)}
                    rx={innerR}
                    ry={innerR}
                    fill="url(#gc-bar-gloss)"
                    pointerEvents="none"
                  />
                )}

                {fileSettings.bar3D && (
                  <rect
                    x={dx1 + 0.8}
                    y={barY + 0.8}
                    width={Math.max(1, w - 1.6)}
                    height={Math.max(1, barH - 1.6)}
                    rx={Math.max(1.5, barR - 0.8)}
                    ry={Math.max(1.5, barR - 0.8)}
                    fill="none"
                    stroke="rgba(255,255,255,0.24)"
                    strokeWidth={0.65}
                    pointerEvents="none"
                  />
                )}

                {progW > 0 && (
                  <rect
                    x={dx1 + 2}
                    y={barY + barH - Math.min(7.5, barH * 0.4)}
                    width={progW}
                    height={Math.min(4.8, barH * 0.28)}
                    rx={2.4}
                    ry={2.4}
                    fill={colProgress ?? 'url(#gc-bar-progress-3d)'}
                    fillOpacity={colProgress ? 0.88 : 1}
                    pointerEvents="none"
                  />
                )}

                {/* Left-edge Resize Handle */}
                <rect
                  x={dx1 - 3}
                  y={barY - 1}
                  width={9}
                  height={barH + 2}
                  fill="transparent"
                  style={{ cursor: 'ew-resize' }}
                  onMouseDown={(e) => startBarDrag(e, 'resize_start')}
                >
                  <title>Drag left edge to adjust start &amp; duration (Shift for quarter-day)</title>
                </rect>
                {isHot && w >= 22 && (
                  <line
                    x1={dx1 + 3.5}
                    y1={barY + 4.5}
                    x2={dx1 + 3.5}
                    y2={barY + barH - 4.5}
                    stroke="rgba(255,255,255,0.75)"
                    strokeWidth={1.6}
                    strokeLinecap="round"
                    pointerEvents="none"
                  />
                )}

                {/* Right-edge Resize Handle */}
                <rect
                  x={dx1 + w - 6}
                  y={barY - 1}
                  width={9}
                  height={barH + 2}
                  fill="transparent"
                  style={{ cursor: 'ew-resize' }}
                  onMouseDown={(e) => startBarDrag(e, 'resize_end')}
                >
                  <title>Drag right edge to resize duration (Shift for quarter-day)</title>
                </rect>
                {isHot && w >= 22 && (
                  <line
                    x1={dx1 + w - 3.5}
                    y1={barY + 4.5}
                    x2={dx1 + w - 3.5}
                    y2={barY + barH - 4.5}
                    stroke="rgba(255,255,255,0.75)"
                    strokeWidth={1.6}
                    strokeLinecap="round"
                    pointerEvents="none"
                  />
                )}

                {/* Progress % Complete Drag Thumb */}
                {isHot && fileSettings.showProgressOverlay && (
                  <polygon
                    points={`${progTipX},${barY + barH - 1} ${progTipX - 4.5},${barY + barH + 5} ${progTipX + 4.5},${barY + barH + 5}`}
                    fill={tokens.surface}
                    stroke={tokens.accent}
                    strokeWidth={1.2}
                    style={{ cursor: 'ew-resize' }}
                    onMouseDown={(e) => startBarDrag(e, 'progress')}
                  >
                    <title>Drag to update % Complete (Shift for 1% steps)</title>
                  </polygon>
                )}

                {/* Dedicated Link Connector Dot (preserves drag-to-link without conflicting with bar move/resize) */}
                {isHot && !barDrag && (
                  <circle
                    cx={dx1 + w + 10}
                    cy={geo.cy}
                    r={4.2}
                    fill={tokens.surface}
                    stroke={tokens.accent}
                    strokeWidth={1.6}
                    style={{ cursor: 'crosshair' }}
                    onMouseDown={(e) => {
                      e.stopPropagation();
                      onSelectTask(task.id);
                      setDragPredId(task.id);
                      setDragPoint(toSvgCoords(e.clientX, e.clientY));
                    }}
                  >
                    <title>Drag to link to a successor task</title>
                  </circle>
                )}

                {rightLabel && (
                  <text
                    x={dx1 + w + (isHot && !barDrag ? 19 : 7)}
                    y={geo.cy + 4}
                    fontSize={10.5}
                    fill={tokens.muted}
                    pointerEvents="none"
                  >
                    {rightLabel}
                  </text>
                )}
              </g>
            );
          })}

          {/* Drag-to-link preview line */}
          {dragPredId !== null && dragPoint && barGeometry.get(dragPredId) && (
            <line
              x1={barGeometry.get(dragPredId)!.x2}
              y1={barGeometry.get(dragPredId)!.cy}
              x2={dragPoint.x}
              y2={dragPoint.y}
              stroke={tokens.accent}
              strokeWidth={1.8}
              strokeDasharray="4 3"
              pointerEvents="none"
            />
          )}

          {/* Live Resize / Move / Progress Tooltip Pill */}
          {barDrag && (() => {
            const geo = barGeometry.get(barDrag.taskId);
            if (!geo) return null;
            const startLbl = fmtShortDate(project.startDate, barDrag.curStartDay, project.holidays, wt.workingWeekdays);
            const finishLbl = fmtShortDate(project.startDate, barDrag.curFinishDay, project.holidays, wt.workingWeekdays);
            const durLbl = formatDuration(barDrag.curDurationDays, fileSettings.durationUnit, wt);
            const tipText =
              barDrag.mode === 'progress'
                ? `Progress: ${barDrag.curPercent}%`
                : barDrag.mode === 'resize_end'
                ? `Duration: ${durLbl} · Finish: ${finishLbl}`
                : barDrag.mode === 'resize_start'
                ? `Start: ${startLbl} · Duration: ${durLbl}`
                : barDrag.milestone
                ? `Milestone: ${startLbl}`
                : `Start: ${startLbl} → Finish: ${finishLbl}`;
            const tx = Math.max(12, Math.min(svgWidth - 210, barDrag.curStartDay * zoomPxPerDay + 12));
            const ty = Math.max(HEADER_H + 6, geo.cy - barH / 2 - 26);
            const tw = Math.max(120, tipText.length * 6.4 + 16);
            return (
              <g pointerEvents="none">
                <rect x={tx} y={ty} width={tw} height={20} rx={4} fill={tokens.text} fillOpacity={0.92} />
                <text x={tx + 8} y={ty + 13.5} fontSize={10.5} fontWeight={600} fill={tokens.surface}>
                  {tipText}
                </text>
              </g>
            );
          })()}
        </svg>
      </div>

      {/* Collapsible Task Inspector Pane */}
      {showInspector && selectedTask && (() => {
        const taskDeps = selectedTask.dependencies;
        const minPredRows = Math.max(5, Math.min(MAX_TASK_PREDECESSORS, taskDeps.length));
        const visiblePredRows = Math.max(
          minPredRows,
          Math.min(MAX_TASK_PREDECESSORS, predecessorRowCounts[selectedTask.id] ?? 5)
        );
        const usedPredIds = new Set(taskDeps.map((d) => d.predecessorId));
        const canAddPredRow = visiblePredRows < MAX_TASK_PREDECESSORS;
        const atPredCap = taskDeps.length >= MAX_TASK_PREDECESSORS;
        const taskNameById = new Map(project.tasks.map((t) => [t.id, t.name]));
        const candidateTasks = project.tasks.filter((t) => t.id !== selectedTask.id);

        const taskAssignments = project.assignments.filter((a) => a.taskId === selectedTask.id);
        const minRows = Math.max(3, Math.min(MAX_TASK_RESOURCES, taskAssignments.length));
        const visibleRows = Math.max(
          minRows,
          Math.min(MAX_TASK_RESOURCES, resourceRowCounts[selectedTask.id] ?? 3)
        );
        const assignedResourceIds = new Set(taskAssignments.map((a) => a.resourceId));
        const canAddRow = visibleRows < MAX_TASK_RESOURCES;
        const atResourceCap = taskAssignments.length >= MAX_TASK_RESOURCES;

        return (
          <aside
            className="w-[410px] max-w-[46vw] shrink-0 border-l flex flex-col overflow-hidden"
            style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
          >
            {/* Pinned Task Header */}
            <div className="px-4 pt-3.5 pb-2.5 shrink-0 flex items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="text-[11px] font-mono" style={{ color: tokens.muted }}>
                  Task #{selectedTask.id} · WBS {selectedTask.wbs}
                </div>
                <div className="text-sm font-semibold mt-0.5 leading-snug break-words">{selectedTask.name}</div>
              </div>
              <button
                type="button"
                onClick={onCloseInspector}
                aria-label="Close Task Information"
                title="Close Task Information"
                className="p-1 rounded shrink-0 -mr-1.5 -mt-1 cursor-pointer transition-colors hover:bg-black/10"
                style={{ color: tokens.muted }}
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>

            {/* Tab Bar */}
            <div
              className="flex border-b px-2 shrink-0 text-xs font-medium"
              style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
              role="tablist"
              aria-label="Task Information Tabs"
            >
              {([
                { id: 'general' as const, label: 'General' },
                { id: 'predecessors' as const, label: `Predecessors (${taskDeps.length})` },
                { id: 'resources' as const, label: `Resources (${taskAssignments.length})` },
              ]).map((tab) => {
                const active = inspectorTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setInspectorTab(tab.id)}
                    className="px-3 py-2 cursor-pointer transition-colors border-b-2 -mb-px whitespace-nowrap"
                    style={{
                      borderColor: active ? tokens.accent : 'transparent',
                      color: active ? tokens.accent : tokens.muted,
                      fontWeight: active ? 600 : 500,
                      background: active ? tokens.surface : 'transparent',
                    }}
                  >
                    {tab.label}
                  </button>
                );
              })}
            </div>

            {inspectorTab === 'general' ? (
              <div className="flex-1 overflow-auto p-4 space-y-2.5 text-xs">
                <label className="block space-y-1">
                  <span style={{ color: tokens.muted }}>Name</span>
                  <input
                    value={selectedTask.name}
                    onChange={(e) => onEditTask(selectedTask.id, { name: e.target.value })}
                    className="w-full px-2.5 py-1.5 border rounded"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  />
                </label>

                <div className="grid grid-cols-2 gap-2">
                  <label className="block space-y-1">
                    <span style={{ color: tokens.muted }}>Duration ({durSuffix})</span>
                    <input
                      type="number"
                      min={0}
                      step={fileSettings.durationUnit === 'weeks' ? 0.2 : fileSettings.durationUnit === 'days' ? 0.5 : 1}
                      disabled={selectedTask.summary}
                      value={daysToUnit(selectedTask.durationDays, fileSettings.durationUnit, wt)}
                      onChange={(e) => {
                        const num = Math.max(0, Number(e.target.value) || 0);
                        const days = Math.round(unitToDays(num, fileSettings.durationUnit, wt) * 100) / 100;
                        onEditTask(selectedTask.id, {
                          durationDays: days,
                          milestone: days === 0,
                        });
                      }}
                      className="w-full px-2 py-1.5 border rounded font-mono tabular-nums"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                  </label>

                  <label className="block space-y-1">
                    <span style={{ color: tokens.muted }}>Priority</span>
                    <input
                      type="number"
                      min={0}
                      max={1000}
                      step={50}
                      value={selectedTask.priority}
                      onChange={(e) =>
                        onEditTask(selectedTask.id, {
                          priority: Math.max(0, Math.min(1000, Number(e.target.value) || 500)),
                        })
                      }
                      className="w-full px-2 py-1.5 border rounded font-mono tabular-nums"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    />
                  </label>
                </div>

                <label className="block space-y-1">
                  <span style={{ color: tokens.muted }}>Scheduling Mode</span>
                  <select
                    disabled={selectedTask.summary || selectedTask.milestone}
                    value={selectedTask.effortDriven ? 'effort' : 'schedule'}
                    onChange={(e) => {
                      const eff = e.target.value === 'effort';
                      onEditTask(selectedTask.id, {
                        effortDriven: eff,
                        scheduleMode: eff ? 'fixed_work' : 'fixed_duration',
                      });
                    }}
                    className="w-full px-2 py-1.5 border rounded cursor-pointer disabled:opacity-50"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  >
                    <option value="schedule">Schedule Driven (fixed duration)</option>
                    <option value="effort">Effort Driven (resources change duration)</option>
                  </select>
                </label>

                <label className="block space-y-1">
                  <span style={{ color: tokens.muted }}>Constraint</span>
                  <select
                    value={selectedTask.constraintType}
                    onChange={(e) => {
                      const nextType = e.target.value as ConstraintType;
                      if (!constraintRequiresDate(nextType)) {
                        onEditTask(selectedTask.id, {
                          constraintType: nextType,
                          constraintDate: undefined,
                        });
                      } else {
                        const useFinish = nextType === 'MFO' || nextType === 'FNET' || nextType === 'FNLT';
                        const defaultDate = addWorkingDaysToDate(
                          project.startDate,
                          useFinish ? selectedTask.earlyFinishDay : selectedTask.earlyStartDay,
                          project.holidays,
                          wt.workingWeekdays
                        )
                          .toISOString()
                          .slice(0, 10);
                        onEditTask(selectedTask.id, {
                          constraintType: nextType,
                          constraintDate: selectedTask.constraintDate || defaultDate,
                        });
                      }
                    }}
                    className="w-full px-2 py-1.5 border rounded"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  >
                    {(['ASAP', 'ALAP', 'MSO', 'MFO', 'SNET', 'SNLT', 'FNET', 'FNLT'] as ConstraintType[]).map((c) => (
                      <option key={c} value={c}>{CONSTRAINT_LABELS[c]}</option>
                    ))}
                  </select>
                </label>

                {(() => {
                  const needsDate = constraintRequiresDate(selectedTask.constraintType);
                  return (
                    <label className="block space-y-1">
                      <span style={{ color: tokens.muted, opacity: needsDate ? 1 : 0.6 }}>
                        Constraint Date
                      </span>
                      <input
                        type="date"
                        value={needsDate ? (selectedTask.constraintDate ?? '') : ''}
                        disabled={!needsDate}
                        onChange={(e) =>
                          onEditTask(selectedTask.id, {
                            constraintDate: e.target.value || undefined,
                          })
                        }
                        className={`w-full px-2 py-1.5 border rounded font-mono text-[11px] ${
                          needsDate ? '' : 'opacity-50 cursor-not-allowed'
                        }`}
                        style={{
                          borderColor: tokens.border,
                          background: needsDate ? tokens.surfaceAlt : tokens.ribbonBg,
                          color: needsDate ? tokens.text : tokens.muted,
                        }}
                      />
                    </label>
                  );
                })()}

                <div className="pt-1 border-t space-y-1" style={{ borderColor: tokens.border }}>
                  <div className="font-semibold">Schedule Dates</div>
                  <div className="flex justify-between font-mono text-[11px] tabular-nums">
                    <span style={{ color: tokens.muted }}>Start:</span>
                    <span>{fmtShortDate(project.startDate, selectedTask.earlyStartDay, project.holidays, wt.workingWeekdays)}</span>
                  </div>
                  <div className="flex justify-between font-mono text-[11px] tabular-nums">
                    <span style={{ color: tokens.muted }}>Finish:</span>
                    <span>{fmtShortDate(project.startDate, selectedTask.earlyFinishDay, project.holidays, wt.workingWeekdays)}</span>
                  </div>
                  <div className="flex justify-between font-mono text-[11px] tabular-nums">
                    <span style={{ color: tokens.muted }}>Total Slack:</span>
                    <span style={{ color: selectedTask.critical ? colCritBar : tokens.text }}>
                      {formatDuration(selectedTask.totalSlackDays, fileSettings.durationUnit, wt)}
                    </span>
                  </div>
                </div>

                <label className="block space-y-1 pt-2 border-t" style={{ borderColor: tokens.border }}>
                  <span style={{ color: tokens.muted }}>Notes</span>
                  <textarea
                    rows={3}
                    value={selectedTask.notes}
                    onChange={(e) => onEditTask(selectedTask.id, { notes: e.target.value })}
                    className="w-full px-2.5 py-1.5 border rounded resize-none"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  />
                </label>
              </div>
            ) : inspectorTab === 'predecessors' ? (
              <div className="flex-1 overflow-auto p-3 flex flex-col gap-2.5 text-xs">
                <div className="flex items-center justify-between px-0.5">
                  <span className="text-[11px]" style={{ color: tokens.muted }}>
                    Link predecessor tasks and set lag in days.
                  </span>
                  <span className="text-[11px] font-mono tabular-nums" style={{ color: tokens.muted }}>
                    {taskDeps.length} / {MAX_TASK_PREDECESSORS}
                  </span>
                </div>

                <div className="border rounded overflow-hidden" style={{ borderColor: tokens.border }}>
                  <table className="w-full table-fixed border-collapse text-[11px]">
                    <thead>
                      <tr
                        className="border-b text-left"
                        style={{ background: tokens.surfaceAlt, borderColor: tokens.border, color: tokens.muted }}
                      >
                        <th className="py-1.5 px-1.5 font-semibold w-[56px]">ID</th>
                        <th className="py-1.5 px-1.5 font-semibold">Task Name</th>
                        <th className="py-1.5 px-1.5 font-semibold w-[60px]">Type</th>
                        <th className="py-1.5 px-1.5 font-semibold w-[58px] text-right">Lag</th>
                        <th className="py-1.5 px-0.5 w-[24px]" aria-label="Remove" />
                      </tr>
                    </thead>
                    <tbody>
                      {Array.from({ length: visiblePredRows }, (_, idx) => {
                        const dep = taskDeps[idx];
                        const predName = dep ? (taskNameById.get(dep.predecessorId) ?? '') : '';
                        const canRemoveRow = Boolean(dep) || visiblePredRows > 5;
                        return (
                          <tr
                            key={dep ? `dep-${dep.predecessorId}` : `pred-empty-${idx}`}
                            className="border-b last:border-b-0"
                            style={{ borderColor: tokens.border }}
                          >
                            {/* Col 1: ID pulldown */}
                            <td className="p-1 align-middle">
                              <select
                                aria-label={`Predecessor ID row ${idx + 1}`}
                                value={dep ? String(dep.predecessorId) : ''}
                                onChange={(e) => {
                                  const val = e.target.value;
                                  const pid = Number(val);
                                  if (dep) {
                                    if (!val || pid <= 0) {
                                      onRemoveLink(selectedTask.id, dep.predecessorId);
                                    } else if (pid !== dep.predecessorId) {
                                      onUpdateLink(selectedTask.id, dep.predecessorId, { predecessorId: pid });
                                    }
                                  } else if (pid > 0) {
                                    onAddLink(pid, selectedTask.id, 'FS', 0);
                                  }
                                }}
                                className="w-full px-1 py-1 border rounded font-mono text-[11px]"
                                style={{
                                  borderColor: tokens.border,
                                  background: tokens.surfaceAlt,
                                  color: dep ? tokens.text : tokens.muted,
                                }}
                              >
                                <option value="">—</option>
                                {candidateTasks.map((ct) => {
                                  const takenElsewhere =
                                    usedPredIds.has(ct.id) && (!dep || dep.predecessorId !== ct.id);
                                  return (
                                    <option key={ct.id} value={ct.id} disabled={takenElsewhere}>
                                      {ct.id}
                                    </option>
                                  );
                                })}
                              </select>
                            </td>

                            {/* Col 2: Read-only Task Name autopopulated from ID */}
                            <td className="px-1.5 py-1 align-middle overflow-hidden">
                              <div
                                className="truncate text-[11px]"
                                style={{ color: dep ? tokens.text : tokens.muted }}
                                title={predName || undefined}
                              >
                                {predName || '—'}
                              </div>
                            </td>

                            {/* Col 3: Relationship dropdown (full label in menu, abbreviation only in cell) */}
                            <td className="p-1 align-middle">
                              <div
                                className={`relative border rounded flex items-center justify-between px-1.5 py-1 font-mono text-[11px] ${
                                  dep ? '' : 'opacity-45'
                                }`}
                                style={{
                                  borderColor: tokens.border,
                                  background: dep ? tokens.surfaceAlt : tokens.ribbonBg,
                                  color: dep ? tokens.text : tokens.muted,
                                }}
                              >
                                <span className="pointer-events-none select-none">
                                  {dep ? dep.linkType : 'FS'}
                                </span>
                                <ChevronDown className="w-3 h-3 shrink-0 pointer-events-none opacity-70" />
                                <select
                                  aria-label={`Relationship row ${idx + 1}`}
                                  disabled={!dep}
                                  value={dep ? dep.linkType : 'FS'}
                                  onChange={(e) => {
                                    if (!dep) return;
                                    onUpdateLink(selectedTask.id, dep.predecessorId, {
                                      linkType: e.target.value as LinkType,
                                    });
                                  }}
                                  className={`absolute inset-0 w-full h-full opacity-0 ${
                                    dep ? 'cursor-pointer' : 'cursor-not-allowed'
                                  }`}
                                  title={dep ? LINK_TYPE_LABELS[dep.linkType] : 'Select a task ID first'}
                                >
                                  {(['FS', 'SS', 'FF', 'SF'] as LinkType[]).map((lt) => (
                                    <option key={lt} value={lt}>
                                      {LINK_TYPE_LABELS[lt]}
                                    </option>
                                  ))}
                                </select>
                              </div>
                            </td>

                            {/* Col 4: Lag in days (autopopulates with 0d; negative, zero, or positive) */}
                            <td className="p-1 align-middle">
                              <LagInput
                                valueDays={dep ? dep.lagDays : 0}
                                disabled={!dep}
                                tokens={tokens}
                                ariaLabel={`Lag days row ${idx + 1}`}
                                onCommit={(days) => {
                                  if (!dep) return;
                                  onUpdateLink(selectedTask.id, dep.predecessorId, { lagDays: days });
                                }}
                              />
                            </td>

                            {/* Remove button */}
                            <td className="p-0.5 align-middle text-center">
                              <button
                                type="button"
                                aria-label={dep ? `Remove predecessor row ${idx + 1}` : `Remove empty predecessor row ${idx + 1}`}
                                disabled={!canRemoveRow}
                                onClick={() => {
                                  if (dep) {
                                    onRemoveLink(selectedTask.id, dep.predecessorId);
                                  } else if (visiblePredRows > 5) {
                                    setPredecessorRowCounts((prev) => ({
                                      ...prev,
                                      [selectedTask.id]: Math.max(minPredRows, visiblePredRows - 1),
                                    }));
                                  }
                                }}
                                className={`p-0.5 rounded inline-flex items-center justify-center ${
                                  canRemoveRow
                                    ? 'cursor-pointer hover:bg-red-500/10 text-red-600'
                                    : 'opacity-25 cursor-not-allowed'
                                }`}
                                style={canRemoveRow ? undefined : { color: tokens.muted }}
                                title={dep ? 'Remove predecessor' : visiblePredRows > 5 ? 'Remove row' : 'Empty row'}
                              >
                                <X className="w-3.5 h-3.5" />
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {candidateTasks.length === 0 && (
                  <div className="text-[11px] px-0.5" style={{ color: tokens.muted }}>
                    Add another task to create predecessor links.
                  </div>
                )}

                <div className="pt-2 border-t space-y-1.5" style={{ borderColor: tokens.border }}>
                  <button
                    type="button"
                    disabled={!canAddPredRow}
                    onClick={() => {
                      if (!canAddPredRow) return;
                      setPredecessorRowCounts((prev) => ({
                        ...prev,
                        [selectedTask.id]: Math.min(MAX_TASK_PREDECESSORS, visiblePredRows + 1),
                      }));
                    }}
                    className={`w-full flex items-center justify-center gap-1.5 px-3 py-1.5 border rounded text-xs font-medium ${
                      canAddPredRow ? 'cursor-pointer hover:opacity-90' : 'opacity-50 cursor-not-allowed'
                    }`}
                    style={{
                      borderColor: tokens.border,
                      background: canAddPredRow ? tokens.surfaceAlt : tokens.ribbonBg,
                      color: canAddPredRow ? tokens.text : tokens.muted,
                    }}
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Add Row
                  </button>
                  {(atPredCap || !canAddPredRow) && (
                    <div className="text-[11px] text-center" style={{ color: tokens.muted }}>
                      Maximum of {MAX_TASK_PREDECESSORS} predecessors per task reached.
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="flex-1 overflow-auto p-3.5 flex flex-col gap-3 text-xs">
                <div className="flex items-center justify-between px-0.5">
                  <div className="flex items-center gap-2 text-[11px] font-semibold" style={{ color: tokens.muted }}>
                    <span className="w-4 text-right font-mono">#</span>
                    <span>Resource</span>
                  </div>
                  <span className="text-[11px] font-mono tabular-nums" style={{ color: tokens.muted }}>
                    {taskAssignments.length} / {MAX_TASK_RESOURCES}
                  </span>
                </div>

                <div className="space-y-1.5">
                  {Array.from({ length: visibleRows }, (_, idx) => {
                    const asn = taskAssignments[idx];
                    const canRemoveRow = Boolean(asn) || visibleRows > 3;
                    return (
                      <div key={asn ? `asn-${asn.id}` : `empty-${idx}`} className="flex items-center gap-1.5">
                        <span
                          className="w-4 shrink-0 text-right text-[10px] font-mono tabular-nums"
                          style={{ color: tokens.muted }}
                        >
                          {idx + 1}
                        </span>
                        <select
                          aria-label={`Resource row ${idx + 1}`}
                          value={asn ? String(asn.resourceId) : ''}
                          onChange={(e) => {
                            const val = e.target.value;
                            const rid = Number(val);
                            if (asn) {
                              if (!val || rid <= 0) {
                                onRemoveAssignment(asn.id);
                              } else if (rid !== asn.resourceId) {
                                onUpdateAssignment(asn.id, { resourceId: rid });
                              }
                            } else if (rid > 0) {
                              onAssignResource(selectedTask.id, rid, 1.0);
                            }
                          }}
                          className="flex-1 min-w-0 px-1.5 py-1.5 border rounded text-[11px]"
                          style={{
                            borderColor: tokens.border,
                            background: tokens.surfaceAlt,
                            color: asn ? tokens.text : tokens.muted,
                          }}
                        >
                          <option value="">— Select resource —</option>
                          {project.resources.map((r) => {
                            const takenElsewhere =
                              assignedResourceIds.has(r.id) && (!asn || asn.resourceId !== r.id);
                            return (
                              <option key={r.id} value={r.id} disabled={takenElsewhere}>
                                {r.name} ({r.type})
                              </option>
                            );
                          })}
                        </select>
                        <input
                          type="number"
                          aria-label={`Units percent row ${idx + 1}`}
                          min={5}
                          max={1000}
                          step={25}
                          disabled={!asn}
                          value={asn ? Math.round(asn.units * 100) : 100}
                          onChange={(e) => {
                            if (!asn) return;
                            const pct = Number(e.target.value);
                            if (!Number.isFinite(pct)) return;
                            onUpdateAssignment(asn.id, {
                              units: Math.max(0.05, Math.min(10, pct / 100)),
                            });
                          }}
                          className={`w-14 shrink-0 px-1.5 py-1.5 border rounded font-mono text-[11px] tabular-nums text-right ${
                            asn ? '' : 'opacity-45 cursor-not-allowed'
                          }`}
                          style={{
                            borderColor: tokens.border,
                            background: asn ? tokens.surfaceAlt : tokens.ribbonBg,
                            color: asn ? tokens.text : tokens.muted,
                          }}
                          title="Allocation (%)"
                        />
                        <button
                          type="button"
                          aria-label={asn ? `Remove resource row ${idx + 1}` : `Remove empty row ${idx + 1}`}
                          disabled={!canRemoveRow}
                          onClick={() => {
                            if (asn) {
                              onRemoveAssignment(asn.id);
                            } else if (visibleRows > 3) {
                              setResourceRowCounts((prev) => ({
                                ...prev,
                                [selectedTask.id]: Math.max(minRows, visibleRows - 1),
                              }));
                            }
                          }}
                          className={`p-1 rounded shrink-0 ${
                            canRemoveRow
                              ? 'cursor-pointer hover:bg-red-500/10 text-red-600'
                              : 'opacity-25 cursor-not-allowed'
                          }`}
                          style={canRemoveRow ? undefined : { color: tokens.muted }}
                          title={asn ? 'Remove assignment' : visibleRows > 3 ? 'Remove row' : 'Empty row'}
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    );
                  })}
                </div>

                {project.resources.length === 0 && (
                  <div className="text-[11px] px-0.5" style={{ color: tokens.muted }}>
                    No resources defined yet. Add resources in Resource Sheet first.
                  </div>
                )}

                <div className="pt-2 border-t space-y-1.5" style={{ borderColor: tokens.border }}>
                  <button
                    type="button"
                    disabled={!canAddRow}
                    onClick={() => {
                      if (!canAddRow) return;
                      setResourceRowCounts((prev) => ({
                        ...prev,
                        [selectedTask.id]: Math.min(MAX_TASK_RESOURCES, visibleRows + 1),
                      }));
                    }}
                    className={`w-full flex items-center justify-center gap-1.5 px-3 py-1.5 border rounded text-xs font-medium ${
                      canAddRow ? 'cursor-pointer hover:opacity-90' : 'opacity-50 cursor-not-allowed'
                    }`}
                    style={{
                      borderColor: tokens.border,
                      background: canAddRow ? tokens.surfaceAlt : tokens.ribbonBg,
                      color: canAddRow ? tokens.text : tokens.muted,
                    }}
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Add Row
                  </button>
                  {(atResourceCap || !canAddRow) && (
                    <div className="text-[11px] text-center" style={{ color: tokens.muted }}>
                      Maximum of {MAX_TASK_RESOURCES} resources per task reached.
                    </div>
                  )}
                </div>
              </div>
            )}
          </aside>
        );
      })()}
    </div>
  );
}
