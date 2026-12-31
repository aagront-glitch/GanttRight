import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, ChevronRight, Download } from 'lucide-react';
import {
  buildTimePhasedGrid,
  DATE_FORMAT_OPTIONS,
  DEFAULT_USAGE_DETAIL_ROWS,
  exportUsageCsv,
  formatBucketHeader,
  formatHours,
  formatUtilizationPct,
  resolveDateFormat,
  suggestedColumnWidth,
  USAGE_DETAIL_FULL_LABELS,
  USAGE_DETAIL_LABELS,
  type UsageTimeScale,
} from '../../ganttcraft/timephased';
import type { ProjectData, ThemeTokens, UsageDetailField } from '../../ganttcraft/types';

interface UsageGridViewProps {
  mode: 'resource' | 'task';
  project: ProjectData;
  hoursPerDay: number;
  workingWeekdays: number[];
  tokens: ThemeTokens;
  timescale: UsageTimeScale;
  dateFormats: Record<UsageTimeScale, string>;
  leftColWidths: [number, number, number, number, number];
  leftColOrder?: Array<'details' | 'work' | 'info'>;
  detailRows: UsageDetailField[];
  hiddenLeftCols?: string[];
  expandSignal?: { kind: 'expand' | 'collapse'; seq: number } | null;
  onTimescaleChange: (scale: UsageTimeScale) => void;
  onDateFormatChange: (scale: UsageTimeScale, fmt: string) => void;
  onLeftColWidthsChange: (widths: [number, number, number, number, number]) => void;
  onLeftColOrderChange?: (order: Array<'details' | 'work' | 'info'>) => void;
  onDetailRowsChange: (rows: UsageDetailField[]) => void;
  onEditBucketWork?: (
    assignmentId: number,
    targetIsoDates: string[],
    field: 'work' | 'remaining_work',
    newHours: number
  ) => void;
  onOpenTaskDetails?: (taskId: number) => void;
  onNotify?: (msg: string) => void;
}

const ALL_DETAIL_FIELDS: UsageDetailField[] = ['work', 'actual_work', 'remaining_work'];
const DEFAULT_OPTIONAL_LEFT_ORDER: Array<'details' | 'work' | 'info'> = ['details', 'work', 'info'];

export function UsageGridView({
  mode,
  project,
  hoursPerDay,
  workingWeekdays,
  tokens,
  timescale,
  dateFormats,
  leftColWidths,
  leftColOrder,
  detailRows,
  hiddenLeftCols = [],
  expandSignal,
  onTimescaleChange,
  onDateFormatChange,
  onLeftColWidthsChange,
  onLeftColOrderChange,
  onDetailRowsChange,
  onEditBucketWork,
  onOpenTaskDetails,
  onNotify,
}: UsageGridViewProps) {
  const [displayMode, setDisplayMode] = useState<'hours' | 'units'>('hours');
  const [overallocatedOnly, setOverallocatedOnly] = useState(false);
  const [expandedIds, setExpandedIds] = useState<Set<number>>(new Set());
  const [didInitExpand, setDidInitExpand] = useState(false);
  const [dragCol, setDragCol] = useState<'details' | 'work' | 'info' | null>(null);
  const [dragOverCol, setDragOverCol] = useState<'details' | 'work' | 'info' | null>(null);
  const [editingCell, setEditingCell] = useState<{
    assignmentId: number;
    bucketIdx: number;
    field: 'work' | 'remaining_work';
    draft: string;
  } | null>(null);

  const dragRef = useRef<{ colIdx: 0 | 1 | 2 | 3 | 4; startX: number; startW: number } | null>(null);
  const activeFormat = resolveDateFormat(timescale, dateFormats[timescale]);
  const activeDetails: UsageDetailField[] =
    detailRows.length > 0 ? ALL_DETAIL_FIELDS.filter((f) => detailRows.includes(f)) : DEFAULT_USAGE_DETAIL_ROWS;

  const grid = useMemo(
    () =>
      buildTimePhasedGrid(
        project,
        mode,
        timescale,
        hoursPerDay,
        workingWeekdays,
        overallocatedOnly
      ),
    [project, mode, timescale, hoursPerDay, workingWeekdays, overallocatedOnly]
  );

  useEffect(() => {
    if (!didInitExpand && grid.rows.length > 0) {
      setExpandedIds(new Set(grid.rows.map((r) => r.entityId)));
      setDidInitExpand(true);
    }
  }, [didInitExpand, grid.rows]);

  useEffect(() => {
    if (!expandSignal) return;
    if (expandSignal.kind === 'expand') {
      setExpandedIds(new Set(grid.rows.map((r) => r.entityId)));
    } else {
      setExpandedIds(new Set());
    }
  }, [expandSignal, grid.rows]);

  useEffect(() => {
    const onPointerMove = (e: PointerEvent) => {
      const drag = dragRef.current;
      if (!drag) return;
      const delta = e.clientX - drag.startX;
      const nextW = Math.max(48, Math.min(560, Math.round(drag.startW + delta)));
      const next: [number, number, number, number, number] = [...leftColWidths];
      next[drag.colIdx] = nextW;
      onLeftColWidthsChange(next);
    };
    const onPointerUp = () => {
      dragRef.current = null;
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    return () => {
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
    };
  }, [leftColWidths, onLeftColWidthsChange]);

  const startResize = (colIdx: 0 | 1 | 2 | 3 | 4, e: React.PointerEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragRef.current = { colIdx, startX: e.clientX, startW: leftColWidths[colIdx] };
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
  };

  const toggleExpand = (id: number) => {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleDetailField = (field: UsageDetailField) => {
    const has = activeDetails.includes(field);
    if (has && activeDetails.length <= 1) return; // keep at least 1 detail metric visible
    const next = has
      ? activeDetails.filter((f) => f !== field)
      : ALL_DETAIL_FIELDS.filter((f) => f === field || activeDetails.includes(f));
    onDetailRowsChange(next);
  };

  const commitEdit = (targetIsoDates: string[]) => {
    if (!editingCell) return;
    const raw = editingCell.draft.trim().replace(/h$/i, '');
    const parsed = Number(raw);
    if (Number.isFinite(parsed) && parsed >= 0) {
      onEditBucketWork?.(editingCell.assignmentId, targetIsoDates, editingCell.field, parsed);
    }
    setEditingCell(null);
  };

  const handleExportCsv = () => {
    const csv = exportUsageCsv(grid, activeFormat, activeDetails);
    const suffix = mode === 'resource' ? 'resource_usage' : 'task_usage';
    const safeTitle = (project.title || 'project').replace(/[^a-zA-Z0-9_-]+/g, '_');
    const filename = `${safeTitle}_${suffix}_${timescale}.csv`;
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    onNotify?.(`Exported ${filename}`);
  };

  const colW = suggestedColumnWidth(timescale, activeFormat);
  const isDark = tokens.windowBg === '#1E1E1E';
  const showDetailsCol = !hiddenLeftCols.includes('details');
  const showWorkCol = !hiddenLeftCols.includes('work');
  const showInfoCol = !hiddenLeftCols.includes('info');

  const normalizedOptOrder: Array<'details' | 'work' | 'info'> = (() => {
    const raw = leftColOrder ?? DEFAULT_OPTIONAL_LEFT_ORDER;
    const seen = new Set<'details' | 'work' | 'info'>();
    const out: Array<'details' | 'work' | 'info'> = [];
    for (const k of raw) {
      if (DEFAULT_OPTIONAL_LEFT_ORDER.includes(k) && !seen.has(k)) {
        seen.add(k);
        out.push(k);
      }
    }
    for (const k of DEFAULT_OPTIONAL_LEFT_ORDER) {
      if (!seen.has(k)) out.push(k);
    }
    return out;
  })();

  const optionalColMeta: Record<
    'details' | 'work' | 'info',
    { idx: 2 | 3 | 4; label: string; align: string; visible: boolean }
  > = {
    details: { idx: 2, label: 'Details', align: 'text-left', visible: showDetailsCol },
    work: { idx: 3, label: 'Total', align: 'text-right', visible: showWorkCol },
    info: { idx: 4, label: 'Info', align: 'text-left', visible: showInfoCol },
  };

  const dropOptionalCol = (
    source: 'details' | 'work' | 'info',
    target: 'details' | 'work' | 'info'
  ) => {
    if (source === target || !onLeftColOrderChange) return;
    const next = [...normalizedOptOrder];
    const from = next.indexOf(source);
    const to = next.indexOf(target);
    if (from < 0 || to < 0) return;
    const [moved] = next.splice(from, 1);
    next.splice(to, 0, moved);
    onLeftColOrderChange(next);
  };

  const visibleCols: Array<{
    idx: 0 | 1 | 2 | 3 | 4;
    key: 'id' | 'name' | 'details' | 'work' | 'info';
    label: string;
    align: string;
    width: number;
  }> = [
    { idx: 0 as const, key: 'id' as const, label: 'ID', align: 'text-left', width: leftColWidths[0] },
    { idx: 1 as const, key: 'name' as const, label: mode === 'resource' ? 'Resource / Task' : 'Task / Resource', align: 'text-left', width: leftColWidths[1] },
    ...normalizedOptOrder
      .filter((k) => optionalColMeta[k].visible)
      .map((k) => ({
        idx: optionalColMeta[k].idx,
        key: k,
        label: optionalColMeta[k].label,
        align: optionalColMeta[k].align,
        width: leftColWidths[optionalColMeta[k].idx],
      })),
  ];

  let runningLeft = 0;
  const colPositions = visibleCols.map((c) => {
    const pos = runningLeft;
    runningLeft += c.width;
    return { ...c, left: pos };
  });
  const leftTotalWidth = runningLeft;
  const lastVisibleKey = colPositions[colPositions.length - 1]?.key;
  const leftDividerShadow = isDark
    ? '2px 0 0 rgba(255,255,255,0.08)'
    : '2px 0 0 rgba(0,0,0,0.06)';
  const overBg = isDark ? 'rgba(241, 112, 123, 0.22)' : 'rgba(197, 15, 31, 0.12)';
  const actualColor = isDark ? '#7AD3A1' : '#1D6F42';
  const remainingColor = isDark ? '#7CC4FA' : '#0F6CBD';
  const resCapMap = new Map(
    grid.rows.filter((r) => r.kind === 'resource').map((r) => [r.entityId, r.bucketCapacityMinutes])
  );
  const showUnits = mode === 'resource' && displayMode === 'units';
  const totalLabel = formatHours(grid.grandTotalMinutes, false);
  const rowSpanCount = activeDetails.length;

  return (
    <div className="flex-1 flex flex-col min-h-0 overflow-hidden" style={{ background: tokens.windowBg, color: tokens.text }}>
      {/* View Toolbar */}
      <div
        className="border-b text-xs shrink-0"
        style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
      >
        {/* Row 1: Title, metrics & controls */}
        <div className="px-3 py-2 flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <div className="flex items-center gap-2">
            <span className="font-semibold text-[13px]">
              {mode === 'resource' ? 'Resource Usage' : 'Task Usage'}
            </span>
            <span
              className="font-mono text-[11px] tabular-nums"
              style={{
                color: grid.overallocatedCellCount > 0 ? tokens.critical : tokens.muted,
                fontWeight: grid.overallocatedCellCount > 0 ? 600 : 400,
              }}
            >
              · {totalLabel} work ({formatHours(grid.grandActualMinutes, false)} act · {formatHours(grid.grandRemainingMinutes, false)} rem) ·{' '}
              {grid.overallocatedCellCount > 0
                ? `${grid.overallocatedCellCount} overalloc`
                : 'No overallocations'}
            </span>
          </div>

          <div className="flex-1" />

          {/* Stacked Detail Metric Selector */}
          <div className="inline-flex items-center gap-2 border rounded px-2 py-0.5" style={{ background: tokens.surface, borderColor: tokens.border }}>
            <span className="text-[11px] font-medium" style={{ color: tokens.muted }}>Details:</span>
            {ALL_DETAIL_FIELDS.map((field) => {
              const checked = activeDetails.includes(field);
              return (
                <label key={field} className="inline-flex items-center gap-1 text-[11px] cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={checked && activeDetails.length <= 1}
                    onChange={() => toggleDetailField(field)}
                    className="cursor-pointer disabled:cursor-not-allowed"
                  />
                  <span>{USAGE_DETAIL_FULL_LABELS[field]}</span>
                </label>
              );
            })}
          </div>

          <label className="inline-flex items-center gap-1.5" style={{ color: tokens.muted }}>
            <span>View by:</span>
            <select
              value={timescale}
              onChange={(e) => onTimescaleChange(e.target.value as UsageTimeScale)}
              className="rounded border px-2 py-1 text-xs cursor-pointer"
              style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
            >
              <option value="day">Days</option>
              <option value="week">Weeks</option>
              <option value="month">Months</option>
            </select>
          </label>

          <label className="inline-flex items-center gap-1.5" style={{ color: tokens.muted }}>
            <span>Date format:</span>
            <select
              value={activeFormat}
              onChange={(e) => onDateFormatChange(timescale, e.target.value)}
              className="rounded border px-2 py-1 text-xs cursor-pointer"
              style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
            >
              {DATE_FORMAT_OPTIONS[timescale].map((opt) => (
                <option key={opt.key} value={opt.key}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>

          {mode === 'resource' && (
            <select
              value={displayMode}
              onChange={(e) => setDisplayMode(e.target.value as 'hours' | 'units')}
              className="rounded border px-2 py-1 text-xs cursor-pointer"
              style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
              aria-label="Resource Usage value display mode"
            >
              <option value="hours">Hours</option>
              <option value="units">Units %</option>
            </select>
          )}

          <label className="inline-flex items-center gap-1.5 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={overallocatedOnly}
              onChange={(e) => setOverallocatedOnly(e.target.checked)}
              className="cursor-pointer"
            />
            <span>Overallocated Only</span>
          </label>

          <button
            type="button"
            onClick={() => setExpandedIds(new Set(grid.rows.map((r) => r.entityId)))}
            className="px-2 py-1 rounded border text-xs cursor-pointer hover:opacity-85"
            style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
          >
            Expand All
          </button>

          <button
            type="button"
            onClick={() => setExpandedIds(new Set())}
            className="px-2 py-1 rounded border text-xs cursor-pointer hover:opacity-85"
            style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
          >
            Collapse All
          </button>

          <button
            type="button"
            onClick={handleExportCsv}
            className="px-2.5 py-1 rounded border text-xs inline-flex items-center gap-1.5 cursor-pointer hover:opacity-85"
            style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
          >
            <Download className="w-3.5 h-3.5" aria-hidden="true" />
            Export CSV
          </button>
        </div>

        {/* Row 2: Color Legend with Sample Text */}
        <div
          className="px-3 py-1 border-t flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px]"
          style={{ borderColor: tokens.border, background: tokens.surface }}
          aria-label="Usage grid color legend"
        >
          <span className="font-medium" style={{ color: tokens.muted }}>Legend:</span>

          <span className="inline-flex items-center gap-1.5">
            <span className="font-mono font-semibold tabular-nums" style={{ color: tokens.text }}>
              8h
            </span>
            <span style={{ color: tokens.muted }}>Work (total scheduled)</span>
          </span>

          <span className="inline-flex items-center gap-1.5">
            <span className="font-mono italic tabular-nums" style={{ color: actualColor }}>
              Act · 8h
            </span>
            <span style={{ color: tokens.muted }}>Actual Work (completed, locked)</span>
          </span>

          <span className="inline-flex items-center gap-1.5">
            <span className="font-mono tabular-nums" style={{ color: remainingColor }}>
              Rem · 8h
            </span>
            <span style={{ color: tokens.muted }}>Remaining Work (future, editable)</span>
          </span>

          <span className="inline-flex items-center gap-1.5">
            <span
              className="font-mono font-semibold tabular-nums px-1.5 py-0 rounded"
              style={{ background: overBg, color: tokens.critical }}
            >
              12h
            </span>
            <span style={{ color: tokens.muted }}>Overallocated (exceeds capacity; row name red)</span>
          </span>
        </div>
      </div>

      {/* Main Synchronized Grid */}
      {grid.buckets.length === 0 || grid.rows.length === 0 ? (
        <div
          className="flex-1 flex items-center justify-center p-10 text-center text-sm"
          style={{ background: tokens.surface, color: tokens.muted }}
        >
          {overallocatedOnly && grid.buckets.length > 0
            ? 'No overallocated periods found at this timescale. Uncheck "Overallocated Only" to view all scheduled allocations.'
            : mode === 'resource'
              ? 'No resource usage data yet. Add tasks and resources to inspect time-phased workloads.'
              : 'No task usage data yet. Add tasks to inspect time-phased allocations.'}
        </div>
      ) : (
        <div className="flex-1 overflow-auto" style={{ background: tokens.surface }}>
          <table
            className="border-collapse text-xs"
            style={{
              tableLayout: 'fixed',
              width: leftTotalWidth + grid.buckets.length * colW,
              minWidth: '100%',
            }}
          >
            <colgroup>
              {colPositions.map((col) => (
                <col key={col.key} style={{ width: col.width }} />
              ))}
              {grid.buckets.map((b) => (
                <col key={b.key} style={{ width: colW }} />
              ))}
            </colgroup>

            <thead className="sticky top-0 z-20">
              <tr style={{ background: tokens.surfaceAlt, color: tokens.muted }}>
                {colPositions.map((col) => {
                  const isPinned = col.key === 'id' || col.key === 'name';
                  const optKey = isPinned ? null : (col.key as 'details' | 'work' | 'info');
                  const isDropTarget = optKey !== null && dragOverCol === optKey;
                  return (
                    <th
                      key={col.key}
                      draggable={!isPinned && Boolean(onLeftColOrderChange)}
                      title={
                        isPinned
                          ? 'Fixed column position'
                          : 'Drag to reorder column (ID and Name remain fixed)'
                      }
                      onDragStart={() => {
                        if (optKey) setDragCol(optKey);
                      }}
                      onDragOver={(e) => {
                        if (optKey && dragCol && dragCol !== optKey) {
                          e.preventDefault();
                          setDragOverCol(optKey);
                        }
                      }}
                      onDragLeave={() => {
                        if (optKey && dragOverCol === optKey) setDragOverCol(null);
                      }}
                      onDrop={(e) => {
                        e.preventDefault();
                        if (optKey && dragCol) dropOptionalCol(dragCol, optKey);
                        setDragCol(null);
                        setDragOverCol(null);
                      }}
                      onDragEnd={() => {
                        setDragCol(null);
                        setDragOverCol(null);
                      }}
                      className={`sticky z-30 h-[42px] px-2 font-semibold border-b border-r select-none ${col.align} ${
                        !isPinned && onLeftColOrderChange ? 'cursor-grab active:cursor-grabbing' : ''
                      }`}
                      style={{
                        left: col.left,
                        width: col.width,
                        minWidth: col.width,
                        maxWidth: col.width,
                        background: tokens.surfaceAlt,
                        borderColor: tokens.border,
                        borderLeft: isDropTarget ? `2px solid ${tokens.accent}` : undefined,
                        boxShadow: col.key === lastVisibleKey ? leftDividerShadow : undefined,
                      }}
                    >
                      <span className="block truncate">{col.label}</span>
                      <div
                        role="separator"
                        aria-orientation="vertical"
                        aria-label={`Resize ${col.label} column`}
                        title="Drag to resize column width"
                        onPointerDown={(e) => startResize(col.idx, e)}
                        className="absolute right-[-3px] top-0 h-full w-[7px] cursor-col-resize z-40 group flex items-center justify-center"
                      >
                        <span
                          className="w-[2px] h-full opacity-0 group-hover:opacity-100 transition-opacity"
                          style={{ background: tokens.accent }}
                        />
                      </div>
                    </th>
                  );
                })}

                {grid.buckets.map((b) => {
                  const lines = formatBucketHeader(b, timescale, activeFormat);
                  return (
                    <th
                      key={b.key}
                      className="h-[42px] px-1 text-center font-semibold border-b border-r whitespace-nowrap leading-tight"
                      style={{
                        width: colW,
                        background: b.isWeekend ? tokens.weekendBg : tokens.surfaceAlt,
                        borderColor: tokens.border,
                        color: tokens.muted,
                      }}
                    >
                      <div className="text-[11px] font-semibold">{lines[0]}</div>
                      {lines[1] && (
                        <div className="text-[10px] font-normal opacity-80">{lines[1]}</div>
                      )}
                    </th>
                  );
                })}
              </tr>
            </thead>

            <tbody>
              {grid.rows.map((parent) => {
                const isExpanded = expandedIds.has(parent.entityId);
                return (
                  <Fragment key={`grp-${parent.entityId}`}>
                    {activeDetails.map((metric, mIdx) => {
                      const isFirst = mIdx === 0;
                      const isLast = mIdx === rowSpanCount - 1;
                      const bBorder = isLast ? `1px solid ${tokens.border}` : `1px dashed ${isDark ? 'rgba(255,255,255,0.08)' : 'rgba(0,0,0,0.08)'}`;
                      const pTotal =
                        metric === 'actual_work'
                          ? parent.actualTotalMinutes
                          : metric === 'remaining_work'
                            ? parent.remainingTotalMinutes
                            : parent.totalMinutes;
                      const pBuckets =
                        metric === 'actual_work'
                          ? parent.actualBucketMinutes
                          : metric === 'remaining_work'
                            ? parent.remainingBucketMinutes
                            : parent.bucketMinutes;
                      const metricColor =
                        metric === 'actual_work'
                          ? actualColor
                          : metric === 'remaining_work'
                            ? remainingColor
                            : parent.hasOverallocation
                              ? tokens.critical
                              : tokens.text;

                      return (
                        <tr key={`p-${parent.entityId}-${metric}`} className="h-[25px]" style={{ background: tokens.surfaceAlt }}>
                          {colPositions.map((col) => {
                            const commonStyle = {
                              left: col.left,
                              width: col.width,
                              background: tokens.surfaceAlt,
                              borderColor: tokens.border,
                              borderBottom: isLast ? `1px solid ${tokens.border}` : 'none',
                              boxShadow: col.key === lastVisibleKey ? leftDividerShadow : undefined,
                            };

                            if (col.key === 'id') {
                              if (!isFirst) return null;
                              return (
                                <td
                                  key="id"
                                  rowSpan={rowSpanCount}
                                  className="sticky z-10 px-2 font-mono text-[11px] border-b border-r truncate align-middle"
                                  style={{ ...commonStyle, borderBottom: `1px solid ${tokens.border}`, color: tokens.muted }}
                                >
                                  {parent.displayId}
                                </td>
                              );
                            }

                            if (col.key === 'name') {
                              if (!isFirst) return null;
                              return (
                                <td
                                  key="name"
                                  rowSpan={rowSpanCount}
                                  className="sticky z-10 px-2 border-b border-r font-semibold truncate align-middle cursor-pointer"
                                  style={{
                                    ...commonStyle,
                                    borderBottom: `1px solid ${tokens.border}`,
                                    color: parent.hasOverallocation ? tokens.critical : tokens.text,
                                  }}
                                  title={parent.kind === 'task' ? 'Click to open Task Details' : 'Click to expand or collapse'}
                                  onClick={() => {
                                    if (parent.kind === 'task') {
                                      onOpenTaskDetails?.(parent.entityId);
                                    } else {
                                      toggleExpand(parent.entityId);
                                    }
                                  }}
                                >
                                  <span className="inline-flex items-center gap-1 min-w-0 max-w-full">
                                    <button
                                      type="button"
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        toggleExpand(parent.entityId);
                                      }}
                                      className="shrink-0 opacity-75 hover:opacity-100 cursor-pointer p-0.5 -ml-1 rounded"
                                      aria-label={isExpanded ? 'Collapse row' : 'Expand row'}
                                    >
                                      {isExpanded ? (
                                        <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                                      ) : (
                                        <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                                      )}
                                    </button>
                                    <span className="truncate">{parent.name}</span>
                                  </span>
                                </td>
                              );
                            }

                            if (col.key === 'details') {
                              return (
                                <td
                                  key="details"
                                  className={`sticky z-10 px-2 text-[10.5px] font-semibold border-r truncate ${metric === 'actual_work' ? 'italic' : ''}`}
                                  style={{ ...commonStyle, borderBottom: bBorder, color: metric === 'work' ? tokens.muted : metricColor }}
                                >
                                  {USAGE_DETAIL_LABELS[metric]}
                                </td>
                              );
                            }

                            if (col.key === 'work') {
                              return (
                                <td
                                  key="work"
                                  className="sticky z-10 px-2 text-right font-mono text-[11px] tabular-nums font-semibold border-r truncate"
                                  style={{
                                    ...commonStyle,
                                    borderBottom: bBorder,
                                    background: metric === 'work' && parent.hasOverallocation ? overBg : tokens.surfaceAlt,
                                    color: metricColor,
                                  }}
                                >
                                  {formatHours(pTotal, false)}
                                </td>
                              );
                            }

                            if (!isFirst) return null;
                            return (
                              <td
                                key="info"
                                rowSpan={rowSpanCount}
                                className="sticky z-10 px-2 text-left text-[11px] border-b border-r truncate align-middle"
                                style={{ ...commonStyle, borderBottom: `1px solid ${tokens.border}`, color: tokens.muted }}
                              >
                                {parent.subtitle}
                              </td>
                            );
                          })}

                          {grid.buckets.map((b, cIdx) => {
                            const mins = pBuckets[cIdx];
                            const cap = parent.bucketCapacityMinutes[cIdx];
                            const isOver = metric === 'work' && parent.overallocatedBuckets[cIdx];
                            const txt =
                              metric === 'work' && showUnits && parent.resourceType === 'work'
                                ? formatUtilizationPct(mins, cap)
                                : formatHours(mins, true);
                            const hdrTxt = formatBucketHeader(b, timescale, activeFormat).join(' ');
                            const tip =
                              mins > 0
                                ? `${parent.name} · ${USAGE_DETAIL_FULL_LABELS[metric]} · ${hdrTxt}: ${formatHours(mins, false)}${
                                    metric === 'work' && cap > 0
                                      ? ` / ${formatHours(cap, false)} (${formatUtilizationPct(mins, cap)})`
                                      : ''
                                  }${isOver ? ' — OVERALLOCATED' : ''}`
                                : undefined;

                            return (
                              <td
                                key={b.key}
                                title={tip}
                                className={`px-1 text-right font-mono text-[11px] tabular-nums font-semibold border-r ${metric === 'actual_work' ? 'italic' : ''}`}
                                style={{
                                  borderColor: tokens.border,
                                  borderBottom: bBorder,
                                  background: isOver
                                    ? overBg
                                    : b.isWeekend
                                      ? tokens.weekendBg
                                      : tokens.surfaceAlt,
                                  color: isOver ? tokens.critical : metric === 'work' ? tokens.text : metricColor,
                                }}
                              >
                                {txt}
                              </td>
                            );
                          })}
                        </tr>
                      );
                    })}

                    {/* Child Assignment Rows */}
                    {isExpanded &&
                      parent.children.map((child) => {
                        const childLabel = parent.kind === 'resource' ? child.taskName : child.resourceName;
                        const contourTag = child.contour !== 'flat' ? ` · ${child.contour.replace('_', ' ')}` : '';
                        const info = `${Math.round(child.units * 100)}%${contourTag}`;
                        const hasOver = child.overallocatedBuckets.some(Boolean);
                        const resCaps = resCapMap.get(child.resourceId) ?? [];

                        return (
                          <Fragment key={`c-${parent.entityId}-${child.assignmentId}`}>
                            {activeDetails.map((metric, mIdx) => {
                              const isFirst = mIdx === 0;
                              const isLast = mIdx === rowSpanCount - 1;
                              const bBorder = isLast
                                ? `1px solid ${tokens.border}`
                                : `1px dashed ${isDark ? 'rgba(255,255,255,0.08)' : 'rgba(0,0,0,0.08)'}`;
                              const cTotal =
                                metric === 'actual_work'
                                  ? child.actualTotalMinutes
                                  : metric === 'remaining_work'
                                    ? child.remainingTotalMinutes
                                    : child.totalMinutes;
                              const cBuckets =
                                metric === 'actual_work'
                                  ? child.actualBucketMinutes
                                  : metric === 'remaining_work'
                                    ? child.remainingBucketMinutes
                                    : child.bucketMinutes;
                              const metricColor =
                                metric === 'actual_work'
                                  ? actualColor
                                  : metric === 'remaining_work'
                                    ? remainingColor
                                    : tokens.text;

                              return (
                                <tr
                                  key={`c-${parent.entityId}-${child.assignmentId}-${metric}`}
                                  className="h-[25px]"
                                  style={{ background: tokens.surface }}
                                >
                                  {colPositions.map((col) => {
                                    const commonStyle = {
                                      left: col.left,
                                      width: col.width,
                                      background: tokens.surface,
                                      borderColor: tokens.border,
                                      boxShadow: col.key === lastVisibleKey ? leftDividerShadow : undefined,
                                    };

                                    if (col.key === 'id') {
                                      if (!isFirst) return null;
                                      return (
                                        <td
                                          key="id"
                                          rowSpan={rowSpanCount}
                                          className="sticky z-10 px-2 font-mono text-[11px] border-b border-r truncate align-middle"
                                          style={{ ...commonStyle, borderBottom: `1px solid ${tokens.border}`, color: tokens.muted }}
                                        >
                                          {child.displayId}
                                        </td>
                                      );
                                    }

                                    if (col.key === 'name') {
                                      if (!isFirst) return null;
                                      const isTaskChild = parent.kind === 'resource';
                                      return (
                                        <td
                                          key="name"
                                          rowSpan={rowSpanCount}
                                          className={`sticky z-10 pl-6 pr-2 border-b border-r truncate align-middle ${
                                            isTaskChild ? 'cursor-pointer hover:underline' : ''
                                          }`}
                                          style={{
                                            ...commonStyle,
                                            borderBottom: `1px solid ${tokens.border}`,
                                            color: hasOver ? tokens.critical : tokens.text,
                                          }}
                                          title={isTaskChild ? 'Click to open Task Details' : undefined}
                                          onClick={isTaskChild ? () => onOpenTaskDetails?.(child.taskId) : undefined}
                                        >
                                          {childLabel}
                                        </td>
                                      );
                                    }

                                    if (col.key === 'details') {
                                      return (
                                        <td
                                          key="details"
                                          className={`sticky z-10 px-2 text-[10.5px] border-r truncate ${metric === 'actual_work' ? 'italic' : ''}`}
                                          style={{ ...commonStyle, borderBottom: bBorder, color: metric === 'work' ? tokens.muted : metricColor }}
                                        >
                                          {USAGE_DETAIL_LABELS[metric]}
                                        </td>
                                      );
                                    }

                                    if (col.key === 'work') {
                                      return (
                                        <td
                                          key="work"
                                          className="sticky z-10 px-2 text-right font-mono text-[11px] tabular-nums border-r truncate"
                                          style={{ ...commonStyle, borderBottom: bBorder, color: metricColor }}
                                        >
                                          {formatHours(cTotal, false)}
                                        </td>
                                      );
                                    }

                                    if (!isFirst) return null;
                                    return (
                                      <td
                                        key="info"
                                        rowSpan={rowSpanCount}
                                        className="sticky z-10 px-2 text-[11px] border-b border-r truncate align-middle"
                                        style={{ ...commonStyle, borderBottom: `1px solid ${tokens.border}`, color: tokens.muted }}
                                      >
                                        {info}
                                      </td>
                                    );
                                  })}

                                  {grid.buckets.map((b, cIdx) => {
                                    const mins = cBuckets[cIdx];
                                    const isOver = metric === 'work' && child.overallocatedBuckets[cIdx];
                                    const isoDates = child.bucketIsoDates[cIdx] ?? [];
                                    const canEdit =
                                      metric === 'remaining_work'
                                        ? Boolean(child.bucketCanEditRemaining[cIdx]) && Boolean(onEditBucketWork)
                                        : metric === 'work'
                                          ? Boolean(child.bucketCanEditWork[cIdx]) && Boolean(onEditBucketWork)
                                          : false;
                                    const isCompletedLocked =
                                      metric === 'work' &&
                                      isoDates.length > 0 &&
                                      !child.bucketCanEditWork[cIdx];

                                    const isEditing =
                                      editingCell &&
                                      editingCell.assignmentId === child.assignmentId &&
                                      editingCell.bucketIdx === cIdx &&
                                      editingCell.field === metric;

                                    const txt =
                                      metric === 'work' && showUnits && resCaps[cIdx] > 0
                                        ? formatUtilizationPct(mins, resCaps[cIdx])
                                        : formatHours(mins, true);
                                    const hdrTxt = formatBucketHeader(b, timescale, activeFormat).join(' ');
                                    const tip = isCompletedLocked
                                      ? `${hdrTxt}: Completed actual work is locked — edit Remaining Work to add future effort`
                                      : canEdit
                                        ? `${child.taskName} — ${child.resourceName} · ${USAGE_DETAIL_FULL_LABELS[metric]} · ${hdrTxt}: ${formatHours(mins, false)} (click to edit hours)`
                                        : mins > 0
                                          ? `${child.taskName} — ${child.resourceName} · ${USAGE_DETAIL_FULL_LABELS[metric]} · ${hdrTxt}: ${formatHours(mins, false)}`
                                          : undefined;

                                    return (
                                      <td
                                        key={b.key}
                                        title={tip}
                                        onClick={() => {
                                          if (!canEdit || isEditing || showUnits) return;
                                          setEditingCell({
                                            assignmentId: child.assignmentId,
                                            bucketIdx: cIdx,
                                            field: metric === 'remaining_work' ? 'remaining_work' : 'work',
                                            draft: mins > 0 ? String(Number((mins / 60).toFixed(2))) : '0',
                                          });
                                        }}
                                        className={`px-1 text-right font-mono text-[11px] tabular-nums border-r ${
                                          metric === 'actual_work' ? 'italic' : ''
                                        } ${canEdit && !showUnits ? 'cursor-text hover:ring-1 hover:ring-inset hover:ring-[#0F6CBD]/50' : ''}`}
                                        style={{
                                          borderColor: tokens.border,
                                          borderBottom: bBorder,
                                          background: isOver
                                            ? overBg
                                            : b.isWeekend
                                              ? tokens.weekendBg
                                              : tokens.surface,
                                          color: isOver ? tokens.critical : metric === 'work' ? tokens.text : metricColor,
                                        }}
                                      >
                                        {isEditing ? (
                                          <input
                                            type="number"
                                            min={0}
                                            step={0.5}
                                            autoFocus
                                            value={editingCell.draft}
                                            onChange={(e) =>
                                              setEditingCell((prev) => (prev ? { ...prev, draft: e.target.value } : null))
                                            }
                                            onBlur={() => commitEdit(isoDates)}
                                            onKeyDown={(e) => {
                                              if (e.key === 'Enter') {
                                                e.preventDefault();
                                                commitEdit(isoDates);
                                              } else if (e.key === 'Escape') {
                                                e.preventDefault();
                                                setEditingCell(null);
                                              }
                                            }}
                                            className="w-full h-[21px] px-1 text-right font-mono text-[11px] rounded border outline-none"
                                            style={{
                                              background: tokens.surface,
                                              borderColor: tokens.accent,
                                              color: tokens.text,
                                            }}
                                          />
                                        ) : (
                                          txt
                                        )}
                                      </td>
                                    );
                                  })}
                                </tr>
                              );
                            })}
                          </Fragment>
                        );
                      })}
                  </Fragment>
                );
              })}

              {/* Grand Total Footer Rows */}
              {activeDetails.map((metric, mIdx) => {
                const isFirst = mIdx === 0;
                const isLast = mIdx === rowSpanCount - 1;
                const gTotal =
                  metric === 'actual_work'
                    ? grid.grandActualMinutes
                    : metric === 'remaining_work'
                      ? grid.grandRemainingMinutes
                      : grid.grandTotalMinutes;
                const gBuckets =
                  metric === 'actual_work'
                    ? grid.bucketActualTotalsMinutes
                    : metric === 'remaining_work'
                      ? grid.bucketRemainingTotalsMinutes
                      : grid.bucketTotalsMinutes;
                const metricColor =
                  metric === 'actual_work'
                    ? actualColor
                    : metric === 'remaining_work'
                      ? remainingColor
                      : tokens.text;
                const bBorder = isLast
                  ? `1px solid ${tokens.border}`
                  : `1px dashed ${isDark ? 'rgba(255,255,255,0.08)' : 'rgba(0,0,0,0.08)'}`;

                return (
                  <tr key={`tot-${metric}`} className="h-[25px]" style={{ background: tokens.surfaceAlt }}>
                    {colPositions.map((col) => {
                      const commonStyle = {
                        left: col.left,
                        width: col.width,
                        background: tokens.surfaceAlt,
                        borderColor: tokens.border,
                        boxShadow: col.key === lastVisibleKey ? leftDividerShadow : undefined,
                      };
                      if (col.key === 'id') {
                        if (!isFirst) return null;
                        return (
                          <td
                            key="id"
                            rowSpan={rowSpanCount}
                            className="sticky z-10 px-2 border-b border-r"
                            style={{ ...commonStyle, borderBottom: `1px solid ${tokens.border}` }}
                          />
                        );
                      }
                      if (col.key === 'name') {
                        if (!isFirst) return null;
                        return (
                          <td
                            key="name"
                            rowSpan={rowSpanCount}
                            className="sticky z-10 px-2 font-bold border-b border-r truncate align-middle"
                            style={{ ...commonStyle, borderBottom: `1px solid ${tokens.border}` }}
                          >
                            Total
                          </td>
                        );
                      }
                      if (col.key === 'details') {
                        return (
                          <td
                            key="details"
                            className={`sticky z-10 px-2 text-[10.5px] font-semibold border-r truncate ${metric === 'actual_work' ? 'italic' : ''}`}
                            style={{ ...commonStyle, borderBottom: bBorder, color: metric === 'work' ? tokens.muted : metricColor }}
                          >
                            {USAGE_DETAIL_LABELS[metric]}
                          </td>
                        );
                      }
                      if (col.key === 'work') {
                        return (
                          <td
                            key="work"
                            className="sticky z-10 px-2 text-right font-mono text-[11px] tabular-nums font-bold border-r truncate"
                            style={{ ...commonStyle, borderBottom: bBorder, color: metricColor }}
                          >
                            {formatHours(gTotal, false)}
                          </td>
                        );
                      }
                      if (!isFirst) return null;
                      return (
                        <td
                          key="info"
                          rowSpan={rowSpanCount}
                          className="sticky z-10 px-2 text-[11px] font-semibold border-b border-r truncate align-middle"
                          style={{ ...commonStyle, borderBottom: `1px solid ${tokens.border}`, color: tokens.muted }}
                        >
                          {grid.rows.length} rows
                        </td>
                      );
                    })}

                    {grid.buckets.map((b, cIdx) => (
                      <td
                        key={`tot-${metric}-${b.key}`}
                        className={`px-1 text-right font-mono text-[11px] tabular-nums font-bold border-r ${metric === 'actual_work' ? 'italic' : ''}`}
                        style={{
                          borderColor: tokens.border,
                          borderBottom: bBorder,
                          background: b.isWeekend ? tokens.weekendBg : tokens.surfaceAlt,
                          color: metricColor,
                        }}
                      >
                        {formatHours(gBuckets[cIdx], true)}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
