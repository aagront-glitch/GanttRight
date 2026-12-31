import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, ChevronRight, Download } from 'lucide-react';
import {
  buildTimePhasedGrid,
  DATE_FORMAT_OPTIONS,
  exportUsageCsv,
  formatBucketHeader,
  formatHours,
  formatUtilizationPct,
  resolveDateFormat,
  suggestedColumnWidth,
  type UsageTimeScale,
} from '../../ganttcraft/timephased';
import type { ProjectData, ThemeTokens } from '../../ganttcraft/types';

interface UsageGridViewProps {
  mode: 'resource' | 'task';
  project: ProjectData;
  hoursPerDay: number;
  workingWeekdays: number[];
  tokens: ThemeTokens;
  timescale: UsageTimeScale;
  dateFormats: Record<UsageTimeScale, string>;
  leftColWidths: [number, number, number];
  hiddenLeftCols?: string[];
  expandSignal?: { kind: 'expand' | 'collapse'; seq: number } | null;
  onTimescaleChange: (scale: UsageTimeScale) => void;
  onDateFormatChange: (scale: UsageTimeScale, fmt: string) => void;
  onLeftColWidthsChange: (widths: [number, number, number]) => void;
  onSelectTask?: (taskId: number) => void;
  onNotify?: (msg: string) => void;
}

export function UsageGridView({
  mode,
  project,
  hoursPerDay,
  workingWeekdays,
  tokens,
  timescale,
  dateFormats,
  leftColWidths,
  hiddenLeftCols = [],
  expandSignal,
  onTimescaleChange,
  onDateFormatChange,
  onLeftColWidthsChange,
  onSelectTask,
  onNotify,
}: UsageGridViewProps) {
  const [displayMode, setDisplayMode] = useState<'hours' | 'units'>('hours');
  const [overallocatedOnly, setOverallocatedOnly] = useState(false);
  const [expandedIds, setExpandedIds] = useState<Set<number>>(new Set());
  const [didInitExpand, setDidInitExpand] = useState(false);

  const dragRef = useRef<{ colIdx: 0 | 1 | 2; startX: number; startW: number } | null>(null);

  const activeFormat = resolveDateFormat(timescale, dateFormats[timescale]);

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
      const next: [number, number, number] = [...leftColWidths];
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

  const startResize = (colIdx: 0 | 1 | 2, e: React.PointerEvent) => {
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

  const handleExportCsv = () => {
    const csv = exportUsageCsv(grid, activeFormat);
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
  const showWorkCol = !hiddenLeftCols.includes('work');
  const showInfoCol = !hiddenLeftCols.includes('info');
  const lastVisibleLeftIdx: 0 | 1 | 2 = showInfoCol ? 2 : showWorkCol ? 1 : 0;
  const leftOffset0 = 0;
  const leftOffset1 = leftColWidths[0];
  const leftOffset2 = leftColWidths[0] + (showWorkCol ? leftColWidths[1] : 0);
  const leftTotalWidth =
    leftColWidths[0] +
    (showWorkCol ? leftColWidths[1] : 0) +
    (showInfoCol ? leftColWidths[2] : 0);
  const leftDividerShadow = isDark
    ? '2px 0 0 rgba(255,255,255,0.08)'
    : '2px 0 0 rgba(0,0,0,0.06)';
  const overBg = tokens.windowBg === '#1E1E1E' ? 'rgba(241, 112, 123, 0.22)' : 'rgba(197, 15, 31, 0.12)';
  const resCapMap = new Map(
    grid.rows.filter((r) => r.kind === 'resource').map((r) => [r.entityId, r.bucketCapacityMinutes])
  );
  const showUnits = mode === 'resource' && displayMode === 'units';
  const totalLabel = formatHours(grid.grandTotalMinutes, false);

  const visibleLeftHeaders = [
    { idx: 0 as const, label: mode === 'resource' ? 'Resource / Task' : 'Task / Resource', left: leftOffset0, align: 'text-left' },
    ...(showWorkCol ? [{ idx: 1 as const, label: 'Work', left: leftOffset1, align: 'text-right' }] : []),
    ...(showInfoCol ? [{ idx: 2 as const, label: 'Info', left: leftOffset2, align: 'text-left' }] : []),
  ];

  return (
    <div className="flex-1 flex flex-col min-h-0 overflow-hidden" style={{ background: tokens.windowBg, color: tokens.text }}>
      {/* View Toolbar */}
      <div
        className="px-3 py-2 border-b flex flex-wrap items-center gap-3 text-xs shrink-0"
        style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
      >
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
            · {totalLabel} total work ·{' '}
            {grid.overallocatedCellCount > 0
              ? `${grid.overallocatedCellCount} overallocated ${grid.overallocatedCellCount === 1 ? 'period' : 'periods'}`
              : 'No overallocations'}
          </span>
        </div>

        <div className="flex-1" />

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
              <col style={{ width: leftColWidths[0] }} />
              {showWorkCol && <col style={{ width: leftColWidths[1] }} />}
              {showInfoCol && <col style={{ width: leftColWidths[2] }} />}
              {grid.buckets.map((b) => (
                <col key={b.key} style={{ width: colW }} />
              ))}
            </colgroup>

            <thead className="sticky top-0 z-20">
              <tr style={{ background: tokens.surfaceAlt, color: tokens.muted }}>
                {visibleLeftHeaders.map(({ idx, label, left: leftPos, align: alignClass }) => (
                    <th
                      key={label}
                      className={`sticky z-30 h-[42px] px-2 font-semibold border-b border-r select-none ${alignClass}`}
                      style={{
                        left: leftPos,
                        width: leftColWidths[idx],
                        minWidth: leftColWidths[idx],
                        maxWidth: leftColWidths[idx],
                        background: tokens.surfaceAlt,
                        borderColor: tokens.border,
                        boxShadow: idx === lastVisibleLeftIdx ? leftDividerShadow : undefined,
                      }}
                    >
                      <span className="block truncate">{label}</span>
                      {/* Draggable Column Resize Handle */}
                      <div
                        role="separator"
                        aria-orientation="vertical"
                        aria-label={`Resize ${label} column`}
                        title="Drag to resize column width"
                        onPointerDown={(e) => startResize(idx, e)}
                        className="absolute right-[-3px] top-0 h-full w-[7px] cursor-col-resize z-40 group flex items-center justify-center"
                      >
                        <span
                          className="w-[2px] h-full opacity-0 group-hover:opacity-100 transition-opacity"
                          style={{ background: tokens.accent }}
                        />
                      </div>
                    </th>
                ))}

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
                    <tr
                      className="h-7"
                      style={{ background: tokens.surfaceAlt }}
                    >
                      <td
                        className="sticky left-0 z-10 px-2 border-b border-r font-semibold truncate cursor-pointer"
                        style={{
                          width: leftColWidths[0],
                          background: parent.hasOverallocation ? tokens.surfaceAlt : tokens.surfaceAlt,
                          borderColor: tokens.border,
                          color: parent.hasOverallocation ? tokens.critical : tokens.text,
                          boxShadow: lastVisibleLeftIdx === 0 ? leftDividerShadow : undefined,
                        }}
                        onClick={() => {
                          if (parent.kind === 'task') onSelectTask?.(parent.entityId);
                          toggleExpand(parent.entityId);
                        }}
                      >
                        <span className="inline-flex items-center gap-1 min-w-0 max-w-full">
                          <span className="shrink-0 opacity-75">
                            {isExpanded ? (
                              <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                            ) : (
                              <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                            )}
                          </span>
                          <span className="truncate">{parent.name}</span>
                        </span>
                      </td>
                      {showWorkCol && (
                        <td
                          className="sticky z-10 px-2 text-right font-mono tabular-nums font-semibold border-b border-r truncate"
                          style={{
                            left: leftOffset1,
                            width: leftColWidths[1],
                            background: parent.hasOverallocation ? overBg : tokens.surfaceAlt,
                            borderColor: tokens.border,
                            color: parent.hasOverallocation ? tokens.critical : tokens.text,
                            boxShadow: lastVisibleLeftIdx === 1 ? leftDividerShadow : undefined,
                          }}
                        >
                          {formatHours(parent.totalMinutes, false)}
                        </td>
                      )}
                      {showInfoCol && (
                        <td
                          className="sticky z-10 px-2 text-left text-[11px] border-b border-r truncate"
                          style={{
                            left: leftOffset2,
                            width: leftColWidths[2],
                            background: tokens.surfaceAlt,
                            borderColor: tokens.border,
                            color: tokens.muted,
                            boxShadow: leftDividerShadow,
                          }}
                        >
                          {parent.subtitle}
                        </td>
                      )}

                      {grid.buckets.map((b, cIdx) => {
                        const mins = parent.bucketMinutes[cIdx];
                        const cap = parent.bucketCapacityMinutes[cIdx];
                        const isOver = parent.overallocatedBuckets[cIdx];
                        const txt =
                          showUnits && parent.resourceType === 'work'
                            ? formatUtilizationPct(mins, cap)
                            : formatHours(mins, true);
                        const hdrTxt = formatBucketHeader(b, timescale, activeFormat).join(' ');
                        const tip =
                          mins > 0
                            ? `${parent.name} · ${hdrTxt}: ${formatHours(mins, false)}${
                                cap > 0
                                  ? ` / ${formatHours(cap, false)} (${formatUtilizationPct(mins, cap)})`
                                  : ''
                              }${isOver ? ' — OVERALLOCATED' : ''}`
                            : undefined;

                        return (
                          <td
                            key={b.key}
                            title={tip}
                            className="px-1 text-right font-mono text-[11px] tabular-nums font-semibold border-b border-r"
                            style={{
                              borderColor: tokens.border,
                              background: isOver
                                ? overBg
                                : b.isWeekend
                                  ? tokens.weekendBg
                                  : tokens.surfaceAlt,
                              color: isOver ? tokens.critical : tokens.text,
                            }}
                          >
                            {txt}
                          </td>
                        );
                      })}
                    </tr>

                    {isExpanded &&
                      parent.children.map((child) => {
                        const childLabel =
                          parent.kind === 'resource' ? child.taskName : child.resourceName;
                        const contourTag =
                          child.contour !== 'flat'
                            ? ` · ${child.contour.replace('_', ' ')}`
                            : '';
                        const info = `${Math.round(child.units * 100)}%${contourTag}`;
                        const hasOver = child.overallocatedBuckets.some(Boolean);
                        const resCaps = resCapMap.get(child.resourceId) ?? [];

                        return (
                          <tr
                            key={`c-${parent.entityId}-${child.assignmentId}`}
                            className="h-7"
                            style={{ background: tokens.surface }}
                          >
                            <td
                              className="sticky left-0 z-10 pl-6 pr-2 border-b border-r truncate cursor-pointer"
                              style={{
                                width: leftColWidths[0],
                                background: tokens.surface,
                                borderColor: tokens.border,
                                color: hasOver ? tokens.critical : tokens.text,
                                boxShadow: lastVisibleLeftIdx === 0 ? leftDividerShadow : undefined,
                              }}
                              onClick={() => onSelectTask?.(child.taskId)}
                            >
                              {childLabel}
                            </td>
                            {showWorkCol && (
                              <td
                                className="sticky z-10 px-2 text-right font-mono tabular-nums border-b border-r truncate"
                                style={{
                                  left: leftOffset1,
                                  width: leftColWidths[1],
                                  background: tokens.surface,
                                  borderColor: tokens.border,
                                  color: tokens.text,
                                  boxShadow: lastVisibleLeftIdx === 1 ? leftDividerShadow : undefined,
                                }}
                              >
                                {formatHours(child.totalMinutes, false)}
                              </td>
                            )}
                            {showInfoCol && (
                              <td
                                className="sticky z-10 px-2 text-[11px] border-b border-r truncate"
                                style={{
                                  left: leftOffset2,
                                  width: leftColWidths[2],
                                  background: tokens.surface,
                                  borderColor: tokens.border,
                                  color: tokens.muted,
                                  boxShadow: leftDividerShadow,
                                }}
                              >
                                {info}
                              </td>
                            )}

                            {grid.buckets.map((b, cIdx) => {
                              const mins = child.bucketMinutes[cIdx];
                              const isOver = child.overallocatedBuckets[cIdx];
                              const txt =
                                showUnits && resCaps[cIdx] > 0
                                  ? formatUtilizationPct(mins, resCaps[cIdx])
                                  : formatHours(mins, true);
                              const hdrTxt = formatBucketHeader(b, timescale, activeFormat).join(' ');
                              const tip =
                                mins > 0
                                  ? `${child.taskName} — ${child.resourceName} · ${hdrTxt}: ${formatHours(
                                      mins,
                                      false
                                    )}${isOver ? ' (resource overallocated)' : ''}`
                                  : undefined;

                              return (
                                <td
                                  key={b.key}
                                  title={tip}
                                  className="px-1 text-right font-mono text-[11px] tabular-nums border-b border-r"
                                  style={{
                                    borderColor: tokens.border,
                                    background: isOver
                                      ? overBg
                                      : b.isWeekend
                                        ? tokens.weekendBg
                                        : tokens.surface,
                                    color: isOver ? tokens.critical : tokens.text,
                                  }}
                                >
                                  {txt}
                                </td>
                              );
                            })}
                          </tr>
                        );
                      })}
                  </Fragment>
                );
              })}

              {/* Grand Total Footer Row */}
              <tr className="h-7" style={{ background: tokens.surfaceAlt }}>
                <td
                  className="sticky left-0 z-10 px-2 font-bold border-b border-r truncate"
                  style={{
                    width: leftColWidths[0],
                    background: tokens.surfaceAlt,
                    borderColor: tokens.border,
                    boxShadow: lastVisibleLeftIdx === 0 ? leftDividerShadow : undefined,
                  }}
                >
                  Total
                </td>
                {showWorkCol && (
                  <td
                    className="sticky z-10 px-2 text-right font-mono tabular-nums font-bold border-b border-r truncate"
                    style={{
                      left: leftOffset1,
                      width: leftColWidths[1],
                      background: tokens.surfaceAlt,
                      borderColor: tokens.border,
                      boxShadow: lastVisibleLeftIdx === 1 ? leftDividerShadow : undefined,
                    }}
                  >
                    {totalLabel}
                  </td>
                )}
                {showInfoCol && (
                  <td
                    className="sticky z-10 px-2 text-[11px] font-semibold border-b border-r truncate"
                    style={{
                      left: leftOffset2,
                      width: leftColWidths[2],
                      background: tokens.surfaceAlt,
                      borderColor: tokens.border,
                      color: tokens.muted,
                      boxShadow: leftDividerShadow,
                    }}
                  >
                    {grid.rows.length} rows
                  </td>
                )}

                {grid.buckets.map((b, cIdx) => (
                  <td
                    key={`tot-${b.key}`}
                    className="px-1 text-right font-mono text-[11px] tabular-nums font-bold border-b border-r"
                    style={{
                      borderColor: tokens.border,
                      background: b.isWeekend ? tokens.weekendBg : tokens.surfaceAlt,
                    }}
                  >
                    {formatHours(grid.bucketTotalsMinutes[cIdx], true)}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
