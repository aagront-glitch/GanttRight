import { Printer } from 'lucide-react';
import {
  fmtShortDate,
  type OverallocationSlot,
} from '../../ganttcraft/scheduler';
import type {
  ProjectData,
  ResourceItem,
  ThemeTokens,
  ViewId,
} from '../../ganttcraft/types';

interface OtherViewsProps {
  view: Exclude<ViewId, 'gantt'>;
  project: ProjectData;
  overallocations: OverallocationSlot[];
  tokens: ThemeTokens;
  onEditResource: (id: number, patch: Partial<ResourceItem>) => void;
  onAddResource: () => void;
  onDeleteResource: (id: number) => void;
  onSelectTaskForGantt: (id: number) => void;
}

export function OtherViews({
  view,
  project,
  overallocations,
  tokens,
  onEditResource,
  onAddResource,
  onDeleteResource,
  onSelectTaskForGantt,
}: OtherViewsProps) {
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
    return (
      <div className="flex-1 overflow-auto p-5 space-y-4" style={{ background: tokens.windowBg, color: tokens.text }}>
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold">Resource Sheet</h2>
            <p className="text-xs" style={{ color: tokens.muted }}>
              Work, material, and cost resources with availability and standard rates.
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
                <th className="text-left px-3 py-2 font-semibold">Name</th>
                <th className="text-left px-3 py-2 font-semibold w-24">Initials</th>
                <th className="text-left px-3 py-2 font-semibold w-28">Type</th>
                <th className="text-right px-3 py-2 font-semibold w-28">Max Units</th>
                <th className="text-right px-3 py-2 font-semibold w-28">Std Rate ($/h)</th>
                <th className="text-left px-3 py-2 font-semibold w-36">Group</th>
                <th className="text-right px-3 py-2 font-semibold w-20">Action</th>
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
                  <td className="px-3 py-2 font-mono">{res.initials}</td>
                  <td className="px-3 py-2">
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
                  <td className="px-3 py-2 text-right font-mono tabular-nums">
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
                  <td className="px-3 py-2 text-right font-mono tabular-nums">
                    <input
                      type="number"
                      step={5}
                      min={0}
                      value={res.standardRate}
                      onChange={(e) => onEditResource(res.id, { standardRate: Math.max(0, Number(e.target.value)) })}
                      className="w-16 text-right bg-transparent focus:outline-none"
                    />
                  </td>
                  <td className="px-3 py-2">{res.group}</td>
                  <td className="px-3 py-2 text-right">
                    <button
                      type="button"
                      onClick={() => onDeleteResource(res.id)}
                      className="text-red-600 hover:underline cursor-pointer"
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (view === 'task_usage' || view === 'resource_usage') {
    const daysCount = Math.max(12, Math.ceil(Math.max(...project.tasks.map((t) => t.earlyFinishDay))));
    const isTaskView = view === 'task_usage';

    return (
      <div className="flex-1 overflow-auto p-5 space-y-4" style={{ background: tokens.windowBg, color: tokens.text }}>
        <div>
          <h2 className="text-base font-semibold">{isTaskView ? 'Task Usage Matrix' : 'Resource Usage Matrix'}</h2>
          <p className="text-xs" style={{ color: tokens.muted }}>
            Timephased daily hours (highlighted cells indicate overallocations above max units).
          </p>
        </div>

        <div className="rounded-md border overflow-auto" style={{ background: tokens.surface, borderColor: tokens.border }}>
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr style={{ background: tokens.surfaceAlt, color: tokens.muted }}>
                <th className="text-left px-3 py-2 font-semibold sticky left-0 min-w-[200px]" style={{ background: tokens.surfaceAlt }}>
                  {isTaskView ? 'Task' : 'Resource'}
                </th>
                <th className="text-right px-3 py-2 font-semibold w-20">Work</th>
                {Array.from({ length: daysCount }).map((_, d) => (
                  <th key={d} className="text-center px-2 py-2 font-mono text-[10px] w-12">
                    D{d + 1}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {isTaskView
                ? project.tasks
                    .filter((t) => !t.summary && !t.milestone)
                    .map((t, idx) => (
                      <tr key={t.id} style={{ background: idx % 2 === 1 ? tokens.surfaceAlt : tokens.surface }}>
                        <td className="px-3 py-2 font-medium sticky left-0" style={{ background: idx % 2 === 1 ? tokens.surfaceAlt : tokens.surface }}>
                          {t.wbs} {t.name}
                        </td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums">{t.workHours}h</td>
                        {Array.from({ length: daysCount }).map((_, d) => {
                          const active = d >= Math.floor(t.earlyStartDay) && d < Math.ceil(t.earlyFinishDay);
                          const hrs = active && t.durationDays > 0 ? Math.round((t.workHours / t.durationDays) * 10) / 10 : 0;
                          return (
                            <td key={d} className="text-center px-2 py-2 font-mono text-[11px] tabular-nums" style={{ color: hrs ? tokens.text : tokens.muted }}>
                              {hrs > 0 ? `${hrs}` : '·'}
                            </td>
                          );
                        })}
                      </tr>
                    ))
                : project.resources
                    .filter((r) => r.type === 'work')
                    .map((r, idx) => {
                      const dayTotals = Array.from({ length: daysCount }).map((_, d) => {
                        return project.assignments
                          .filter((a) => a.resourceId === r.id)
                          .reduce((sum, a) => {
                            const task = project.tasks.find((t) => t.id === a.taskId);
                            if (!task || task.summary || task.milestone) return sum;
                            if (d >= Math.floor(task.earlyStartDay) && d < Math.ceil(task.earlyFinishDay)) {
                              return sum + a.units * 8;
                            }
                            return sum;
                          }, 0);
                      });
                      const totalHrs = dayTotals.reduce((s, h) => s + h, 0);
                      return (
                        <tr key={r.id} style={{ background: idx % 2 === 1 ? tokens.surfaceAlt : tokens.surface }}>
                          <td className="px-3 py-2 font-medium sticky left-0" style={{ background: idx % 2 === 1 ? tokens.surfaceAlt : tokens.surface }}>
                            {r.name}
                          </td>
                          <td className="px-3 py-2 text-right font-mono tabular-nums">{totalHrs}h</td>
                          {dayTotals.map((hrs, d) => {
                            const over = hrs > r.maxUnits * 8 + 0.01;
                            return (
                              <td
                                key={d}
                                className="text-center px-2 py-2 font-mono text-[11px] tabular-nums font-medium"
                                style={{
                                  color: over ? tokens.critical : hrs > 0 ? tokens.text : tokens.muted,
                                  background: over ? 'rgba(197, 15, 31, 0.12)' : 'transparent',
                                }}
                              >
                                {hrs > 0 ? `${hrs}` : '·'}
                              </td>
                            );
                          })}
                        </tr>
                      );
                    })}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (view === 'wbs') {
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
                <th className="text-left px-3 py-2 font-semibold w-24">WBS</th>
                <th className="text-left px-3 py-2 font-semibold">Task</th>
                <th className="text-right px-3 py-2 font-semibold w-28">Duration</th>
                <th className="text-right px-3 py-2 font-semibold w-28">Work</th>
                <th className="text-right px-3 py-2 font-semibold w-24">Progress</th>
                <th className="text-right px-3 py-2 font-semibold w-24">Slack</th>
                <th className="text-left px-3 py-2 font-semibold w-24">Critical</th>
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
                  <td className="px-3 py-2 font-mono tabular-nums">{t.wbs}</td>
                  <td className="px-3 py-2" style={{ paddingLeft: 12 + t.outlineLevel * 20 }}>
                    {t.name}
                  </td>
                  <td className="px-3 py-2 text-right font-mono tabular-nums">{t.durationDays}d</td>
                  <td className="px-3 py-2 text-right font-mono tabular-nums">{t.workHours}h</td>
                  <td className="px-3 py-2 text-right font-mono tabular-nums">{t.percentComplete}%</td>
                  <td className="px-3 py-2 text-right font-mono tabular-nums">{t.totalSlackDays}d</td>
                  <td className="px-3 py-2" style={{ color: t.critical ? tokens.critical : tokens.muted }}>
                    {t.critical ? 'Critical' : 'Float'}
                  </td>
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
