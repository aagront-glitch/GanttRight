import { useState } from 'react';
import { Printer } from 'lucide-react';
import {
  fmtShortDate,
  type OverallocationSlot,
} from '../../ganttcraft/scheduler';
import type { UsageTimeScale } from '../../ganttcraft/timephased';
import type {
  ProjectData,
  ResourceItem,
  ThemeTokens,
  UsageDetailField,
  ViewId,
} from '../../ganttcraft/types';
import { UsageGridView } from './UsageGridView';

interface OtherViewsProps {
  view: Exclude<ViewId, 'gantt'>;
  project: ProjectData;
  overallocations: OverallocationSlot[];
  tokens: ThemeTokens;
  hoursPerDay: number;
  workingWeekdays: number[];
  usageTimescale: UsageTimeScale;
  usageDateFormats: Record<UsageTimeScale, string>;
  usageLeftColWidths: [number, number, number, number, number];
  usageLeftColOrder?: Array<'details' | 'work' | 'info'>;
  resourceColOrder?: string[];
  usageDetailRows: UsageDetailField[];
  tableHiddenColumns?: Partial<Record<'resources' | 'wbs' | 'resource_usage' | 'task_usage', string[]>>;
  usageExpandSignal?: { kind: 'expand' | 'collapse'; seq: number } | null;
  onUsageTimescaleChange: (scale: UsageTimeScale) => void;
  onUsageDateFormatChange: (scale: UsageTimeScale, fmt: string) => void;
  onUsageLeftColWidthsChange: (widths: [number, number, number, number, number]) => void;
  onUsageLeftColOrderChange?: (order: Array<'details' | 'work' | 'info'>) => void;
  onResourceColOrderChange?: (order: string[]) => void;
  onUsageDetailRowsChange: (rows: UsageDetailField[]) => void;
  onEditUsageBucketWork: (
    assignmentId: number,
    targetIsoDates: string[],
    field: 'work' | 'remaining_work',
    newHours: number
  ) => void;
  onEditResource: (id: number, patch: Partial<ResourceItem>) => void;
  onAddResource: () => void;
  onDeleteResource: (id: number) => void;
  onSelectTaskForGantt: (id: number) => void;
  onOpenTaskDetails: (id: number) => void;
  onNotify?: (msg: string) => void;
}

export function OtherViews({
  view,
  project,
  overallocations,
  tokens,
  hoursPerDay,
  workingWeekdays,
  usageTimescale,
  usageDateFormats,
  usageLeftColWidths,
  usageLeftColOrder,
  resourceColOrder,
  usageDetailRows,
  tableHiddenColumns,
  usageExpandSignal,
  onUsageTimescaleChange,
  onUsageDateFormatChange,
  onUsageLeftColWidthsChange,
  onUsageLeftColOrderChange,
  onResourceColOrderChange,
  onUsageDetailRowsChange,
  onEditUsageBucketWork,
  onEditResource,
  onAddResource,
  onDeleteResource,
  onSelectTaskForGantt,
  onOpenTaskDetails,
  onNotify,
}: OtherViewsProps) {
  const defaultResCols = ['initials', 'type', 'maxUnits', 'standardRate', 'group', 'action'];
  const [localResColOrder, setLocalResColOrder] = useState<string[]>(defaultResCols);
  const resColOrder = resourceColOrder && resourceColOrder.length > 0 ? resourceColOrder : localResColOrder;
  const setResColOrder = (updater: (prev: string[]) => string[]) => {
    const next = updater(resColOrder);
    if (onResourceColOrderChange) onResourceColOrderChange(next);
    else setLocalResColOrder(next);
  };
  const [dragResCol, setDragResCol] = useState<string | null>(null);
  const [dragOverResCol, setDragOverResCol] = useState<string | null>(null);

  if (view === 'network') {
    const leaves = project.tasks.filter((t) => !t.summary);
    const depth = new Map<number, number>();
    for (const t of leaves) {
      if (t.dependencies.length === 0) depth.set(t.id, 0);
      else depth.set(t.id, Math.max(0, ...t.dependencies.map((d) => (depth.get(d.predecessorId) ?? 0) + 1)));
    }
    const cols = new Map<number, typeof leaves>();
    leaves.forEach((t) => {
      const c = depth.get(t.id) ?? 0;
      cols.set(c, [...(cols.get(c) ?? []), t]);
    });
    const nodeW = 200;
    const nodeH = 88;
    const gapX = 64;
    const gapY = 30;
    const rects = new Map<number, { x: number; y: number }>();
    Array.from(cols.entries()).forEach(([colIdx, list]) => {
      list.forEach((t, rowIdx) => {
        rects.set(t.id, { x: 28 + colIdx * (nodeW + gapX), y: 28 + rowIdx * (nodeH + gapY) });
      });
    });
    const maxCol = Math.max(1, ...Array.from(cols.keys())) + 1;
    const maxRow = Math.max(1, ...Array.from(cols.values()).map((l) => l.length));
    const width = Math.max(900, maxCol * (nodeW + gapX) + 80);
    const height = Math.max(460, maxRow * (nodeH + gapY) + 80);

    return (
      <div className="flex-1 overflow-auto p-2" style={{ background: tokens.windowBg }}>
        <svg width={width} height={height} className="block">
          <defs>
            <marker id="net-arr" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
              <path d="M0,0 L6,3 L0,6 Z" fill={tokens.muted} />
            </marker>
            <marker id="net-arr-c" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
              <path d="M0,0 L6,3 L0,6 Z" fill={tokens.critical} />
            </marker>
          </defs>
          {leaves.map((t) => {
            const dst = rects.get(t.id);
            if (!dst) return null;
            return t.dependencies.map((d) => {
              const src = rects.get(d.predecessorId);
              if (!src) return null;
              const crit = t.critical && project.tasks.find((x) => x.id === d.predecessorId)?.critical;
              const sx = src.x + nodeW;
              const sy = src.y + nodeH / 2;
              const tx = dst.x;
              const ty = dst.y + nodeH / 2;
              const mx = (sx + tx) / 2;
              return (
                <path
                  key={`${d.predecessorId}-${t.id}`}
                  d={`M${sx},${sy} L${mx},${sy} L${mx},${ty} L${tx},${ty}`}
                  fill="none"
                  stroke={crit ? tokens.critical : tokens.muted}
                  strokeWidth={crit ? 1.8 : 1.2}
                  markerEnd={crit ? 'url(#net-arr-c)' : 'url(#net-arr)'}
                />
              );
            });
          })}
          {leaves.map((t) => {
            const pos = rects.get(t.id)!;
            return (
              <g
                key={t.id}
                onClick={() => onSelectTaskForGantt(t.id)}
                className="cursor-pointer"
              >
                <rect
                  x={pos.x}
                  y={pos.y}
                  width={nodeW}
                  height={nodeH}
                  rx={6}
                  fill={tokens.surface}
                  stroke={t.critical ? tokens.critical : tokens.border}
                  strokeWidth={t.critical ? 2 : 1.2}
                />
                <line x1={pos.x} y1={pos.y + 30} x2={pos.x + nodeW} y2={pos.y + 30} stroke={tokens.border} />
                <text x={pos.x + 10} y={pos.y + 19} fontSize={11.5} fontWeight={600} fill={tokens.text}>
                  {t.wbs} {t.name.length > 22 ? `${t.name.slice(0, 21)}…` : t.name}
                </text>
                <text x={pos.x + 10} y={pos.y + 50} fontSize={10.5} fill={tokens.muted}>
                  ES {fmtShortDate(project.startDate, t.earlyStartDay, project.holidays)} · EF{' '}
                  {fmtShortDate(project.startDate, t.earlyFinishDay, project.holidays)}
                </text>
                <text x={pos.x + 10} y={pos.y + 72} fontSize={10.5} fill={t.critical ? tokens.critical : tokens.muted}>
                  Dur {t.durationDays}d · Slack {t.totalSlackDays}d
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    );
  }

  if (view === 'resources') {
    const hidden = new Set(tableHiddenColumns?.resources ?? []);
    const showInitials = !hidden.has('initials');
    const showType = !hidden.has('type');
    const showMaxUnits = !hidden.has('maxUnits');
    const showStdRate = !hidden.has('standardRate');
    const showGroup = !hidden.has('group');
    const showAction = !hidden.has('action');
    const visibleMap: Record<string, boolean> = {
      initials: showInitials,
      type: showType,
      maxUnits: showMaxUnits,
      standardRate: showStdRate,
      group: showGroup,
      action: showAction,
    };
    const orderedResCols = resColOrder.filter((cid) => visibleMap[cid]);
    const headerMeta: Record<string, { label: string; className: string }> = {
      initials: { label: 'Initials', className: 'text-left w-24' },
      type: { label: 'Type', className: 'text-left w-28' },
      maxUnits: { label: 'Max Units', className: 'text-right w-28' },
      standardRate: { label: 'Std Rate ($/h)', className: 'text-right w-28' },
      group: { label: 'Group', className: 'text-left w-36' },
      action: { label: 'Action', className: 'text-right w-20' },
    };
    const dropResCol = (source: string, target: string) => {
      if (source === target) return;
      setResColOrder((prev) => {
        const next = [...prev];
        const from = next.indexOf(source);
        const to = next.indexOf(target);
        if (from < 0 || to < 0) return prev;
        const [moved] = next.splice(from, 1);
        next.splice(to, 0, moved);
        return next;
      });
    };
    return (
      <div className="flex-1 overflow-auto p-5 space-y-4" style={{ background: tokens.windowBg, color: tokens.text }}>
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold">Resource Sheet</h2>
            <p className="text-xs" style={{ color: tokens.muted }}>
              Work, material, and cost resources with availability and standard rates. Resource Name stays fixed; drag other headers to reorder.
            </p>
          </div>
          <button
            type="button"
            onClick={onAddResource}
            className="px-3.5 py-1.5 text-xs font-semibold rounded text-white cursor-pointer"
            style={{ background: tokens.accent }}
          >
            Add Resource
          </button>
        </div>

        <div className="rounded-md border overflow-hidden" style={{ background: tokens.surface, borderColor: tokens.border }}>
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr style={{ background: tokens.surfaceAlt, color: tokens.muted }}>
                <th className="text-left px-3 py-2 font-semibold" title="Fixed column position">
                  Name
                </th>
                {orderedResCols.map((cid) => (
                  <th
                    key={cid}
                    draggable
                    title="Drag to reorder column"
                    onDragStart={() => setDragResCol(cid)}
                    onDragOver={(e) => {
                      if (dragResCol && dragResCol !== cid) {
                        e.preventDefault();
                        setDragOverResCol(cid);
                      }
                    }}
                    onDragLeave={() => {
                      if (dragOverResCol === cid) setDragOverResCol(null);
                    }}
                    onDrop={(e) => {
                      e.preventDefault();
                      if (dragResCol) dropResCol(dragResCol, cid);
                      setDragResCol(null);
                      setDragOverResCol(null);
                    }}
                    onDragEnd={() => {
                      setDragResCol(null);
                      setDragOverResCol(null);
                    }}
                    className={`px-3 py-2 font-semibold select-none cursor-grab active:cursor-grabbing ${headerMeta[cid].className}`}
                    style={{
                      borderLeft: dragOverResCol === cid ? `2px solid ${tokens.accent}` : undefined,
                    }}
                  >
                    {headerMeta[cid].label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {project.resources.map((res, idx) => (
                <tr key={res.id} style={{ background: idx % 2 === 1 ? tokens.surfaceAlt : tokens.surface }}>
                  <td className="px-3 py-2">
                    <input
                      value={res.name}
                      onChange={(e) => onEditResource(res.id, { name: e.target.value })}
                      className="w-full bg-transparent focus:outline-none"
                    />
                  </td>
                  {orderedResCols.map((cid) => {
                    if (cid === 'initials') {
                      return <td key={cid} className="px-3 py-2 font-mono">{res.initials}</td>;
                    }
                    if (cid === 'type') {
                      return (
                        <td key={cid} className="px-3 py-2">
                          <select
                            value={res.type}
                            onChange={(e) => onEditResource(res.id, { type: e.target.value as ResourceItem['type'] })}
                            className="bg-transparent border rounded px-1.5 py-0.5 text-xs"
                            style={{ borderColor: tokens.border }}
                          >
                            <option value="work">Work</option>
                            <option value="material">Material</option>
                            <option value="cost">Cost</option>
                          </select>
                        </td>
                      );
                    }
                    if (cid === 'maxUnits') {
                      return (
                        <td key={cid} className="px-3 py-2 text-right font-mono tabular-nums">
                          <input
                            type="number"
                            step={10}
                            min={10}
                            value={Math.round(res.maxUnits * 100)}
                            onChange={(e) => onEditResource(res.id, { maxUnits: Math.max(0.1, Number(e.target.value) / 100) })}
                            className="w-16 text-right bg-transparent focus:outline-none"
                          />
                          %
                        </td>
                      );
                    }
                    if (cid === 'standardRate') {
                      return (
                        <td key={cid} className="px-3 py-2 text-right font-mono tabular-nums">
                          <input
                            type="number"
                            step={5}
                            min={0}
                            value={res.standardRate}
                            onChange={(e) => onEditResource(res.id, { standardRate: Math.max(0, Number(e.target.value)) })}
                            className="w-16 text-right bg-transparent focus:outline-none"
                          />
                        </td>
                      );
                    }
                    if (cid === 'group') {
                      return <td key={cid} className="px-3 py-2">{res.group}</td>;
                    }
                    return (
                      <td key={cid} className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => onDeleteResource(res.id)}
                          className="text-red-600 hover:underline cursor-pointer"
                        >
                          Delete
                        </button>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (view === 'task_usage' || view === 'resource_usage') {
    return (
      <UsageGridView
        mode={view === 'resource_usage' ? 'resource' : 'task'}
        project={project}
        hoursPerDay={hoursPerDay}
        workingWeekdays={workingWeekdays}
        tokens={tokens}
        timescale={usageTimescale}
        dateFormats={usageDateFormats}
        leftColWidths={usageLeftColWidths}
        leftColOrder={usageLeftColOrder}
        detailRows={usageDetailRows}
        hiddenLeftCols={tableHiddenColumns?.[view] ?? []}
        expandSignal={usageExpandSignal}
        onTimescaleChange={onUsageTimescaleChange}
        onDateFormatChange={onUsageDateFormatChange}
        onLeftColWidthsChange={onUsageLeftColWidthsChange}
        onLeftColOrderChange={onUsageLeftColOrderChange}
        onDetailRowsChange={onUsageDetailRowsChange}
        onEditBucketWork={onEditUsageBucketWork}
        onOpenTaskDetails={onOpenTaskDetails}
        onNotify={onNotify}
      />
    );
  }

  if (view === 'wbs') {
    const hidden = new Set(tableHiddenColumns?.wbs ?? []);
    const showWbs = !hidden.has('wbs');
    const showDuration = !hidden.has('duration');
    const showWork = !hidden.has('work');
    const showProgress = !hidden.has('progress');
    const showSlack = !hidden.has('slack');
    const showCritical = !hidden.has('critical');
    return (
      <div className="flex-1 overflow-auto p-5 space-y-4" style={{ background: tokens.windowBg, color: tokens.text }}>
        <div>
          <h2 className="text-base font-semibold">Work Breakdown Structure (WBS)</h2>
          <p className="text-xs" style={{ color: tokens.muted }}>
            Hierarchical outline with bottom-up summary duration and work rollups.
          </p>
        </div>

        <div className="rounded-md border overflow-hidden" style={{ background: tokens.surface, borderColor: tokens.border }}>
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr style={{ background: tokens.surfaceAlt, color: tokens.muted }}>
                {showWbs && <th className="text-left px-3 py-2 font-semibold w-24">WBS</th>}
                <th className="text-left px-3 py-2 font-semibold">Task</th>
                {showDuration && <th className="text-right px-3 py-2 font-semibold w-28">Duration</th>}
                {showWork && <th className="text-right px-3 py-2 font-semibold w-28">Work</th>}
                {showProgress && <th className="text-right px-3 py-2 font-semibold w-24">Progress</th>}
                {showSlack && <th className="text-right px-3 py-2 font-semibold w-24">Slack</th>}
                {showCritical && <th className="text-left px-3 py-2 font-semibold w-24">Critical</th>}
              </tr>
            </thead>
            <tbody>
              {project.tasks.map((t, idx) => (
                <tr
                  key={t.id}
                  onClick={() => onSelectTaskForGantt(t.id)}
                  className="cursor-pointer"
                  style={{
                    background: idx % 2 === 1 ? tokens.surfaceAlt : tokens.surface,
                    fontWeight: t.summary ? 700 : 400,
                  }}
                >
                  {showWbs && <td className="px-3 py-2 font-mono tabular-nums">{t.wbs}</td>}
                  <td className="px-3 py-2" style={{ paddingLeft: 12 + t.outlineLevel * 20 }}>
                    {t.name}
                  </td>
                  {showDuration && <td className="px-3 py-2 text-right font-mono tabular-nums">{t.durationDays}d</td>}
                  {showWork && <td className="px-3 py-2 text-right font-mono tabular-nums">{t.workHours}h</td>}
                  {showProgress && <td className="px-3 py-2 text-right font-mono tabular-nums">{t.percentComplete}%</td>}
                  {showSlack && <td className="px-3 py-2 text-right font-mono tabular-nums">{t.totalSlackDays}d</td>}
                  {showCritical && (
                    <td className="px-3 py-2" style={{ color: t.critical ? tokens.critical : tokens.muted }}>
                      {t.critical ? 'Critical' : 'Float'}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  // Report View
  const totalFinish = Math.max(0, ...project.tasks.map((t) => t.earlyFinishDay));
  const criticalTasks = project.tasks.filter((t) => !t.summary && t.critical);
  const totalWork = project.tasks.filter((t) => !t.summary).reduce((s, t) => s + t.workHours, 0);

  return (
    <div className="flex-1 overflow-auto p-6 space-y-6" style={{ background: tokens.windowBg, color: tokens.text }}>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold">{project.title} — Executive Report</h2>
          <p className="text-xs mt-0.5" style={{ color: tokens.muted }}>
            Projected Finish {fmtShortDate(project.startDate, totalFinish, project.holidays)} · {totalFinish} working days
          </p>
        </div>
        <button
          type="button"
          onClick={() => window.print()}
          className="px-3.5 py-1.5 text-xs font-semibold rounded text-white inline-flex items-center gap-1.5 cursor-pointer"
          style={{ background: tokens.accent }}
        >
          <Printer className="w-3.5 h-3.5" aria-hidden="true" />
          Print / Save PDF
        </button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Total Tasks', value: String(project.tasks.length) },
          { label: 'Critical Tasks', value: String(criticalTasks.length), accent: tokens.critical },
          { label: 'Planned Work', value: `${totalWork}h` },
          { label: 'Overallocation Days', value: String(overallocations.length), accent: overallocations.length > 0 ? tokens.critical : undefined },
        ].map((kpi) => (
          <div
            key={kpi.label}
            className="rounded-md border p-4"
            style={{ background: tokens.surface, borderColor: tokens.border }}
          >
            <div className="text-xs" style={{ color: tokens.muted }}>{kpi.label}</div>
            <div className="text-2xl font-bold font-mono tabular-nums mt-1" style={{ color: kpi.accent ?? tokens.text }}>
              {kpi.value}
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-md border p-5 space-y-3" style={{ background: tokens.surface, borderColor: tokens.border }}>
          <h3 className="text-sm font-semibold">Critical Path Tasks</h3>
          <div className="divide-y text-xs" style={{ borderColor: tokens.border }}>
            {criticalTasks.map((t) => (
              <div key={t.id} className="py-2 flex items-center justify-between gap-2">
                <span className="truncate font-medium">
                  {t.wbs} {t.name}
                </span>
                <span className="font-mono text-[11px] tabular-nums whitespace-nowrap" style={{ color: tokens.muted }}>
                  {fmtShortDate(project.startDate, t.earlyStartDay, project.holidays)} →{' '}
                  {fmtShortDate(project.startDate, t.earlyFinishDay, project.holidays)}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-md border p-5 space-y-3" style={{ background: tokens.surface, borderColor: tokens.border }}>
          <h3 className="text-sm font-semibold">Work Resource Allocation</h3>
          <div className="space-y-3">
            {project.resources
              .filter((r) => r.type === 'work')
              .map((r) => {
                const hrs = project.assignments
                  .filter((a) => a.resourceId === r.id)
                  .reduce((sum, a) => {
                    const task = project.tasks.find((t) => t.id === a.taskId);
                    return task && !task.summary ? sum + task.durationDays * 8 * a.units : sum;
                  }, 0);
                const pct = Math.min(100, Math.round((hrs / Math.max(1, totalWork)) * 100 * 2));
                return (
                  <div key={r.id} className="space-y-1 text-xs">
                    <div className="flex justify-between">
                      <span className="font-medium">{r.name}</span>
                      <span className="font-mono tabular-nums" style={{ color: tokens.muted }}>{Math.round(hrs)}h</span>
                    </div>
                    <div className="h-2 rounded overflow-hidden" style={{ background: tokens.surfaceAlt }}>
                      <div className="h-full rounded" style={{ width: `${pct}%`, background: tokens.accent }} />
                    </div>
                  </div>
                );
              })}
          </div>
        </div>
      </div>
    </div>
  );
}
