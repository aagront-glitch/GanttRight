import { useMemo, useRef, useState } from 'react';
import {
  addWorkingDaysToDate,
  fmtShortDate,
  type OverallocationSlot,
} from '../../ganttcraft/scheduler';
import type {
  ConstraintType,
  LinkType,
  ProjectData,
  TaskItem,
  ThemeTokens,
} from '../../ganttcraft/types';

interface GanttSplitViewProps {
  project: ProjectData;
  overallocations: OverallocationSlot[];
  selectedTaskId: number | null;
  zoomPxPerDay: number;
  showCritical: boolean;
  showInspector: boolean;
  tokens: ThemeTokens;
  onSelectTask: (id: number) => void;
  onEditTask: (id: number, patch: Partial<TaskItem>) => void;
  onAddLink: (predId: number, succId: number, linkType: LinkType, lagDays?: number) => void;
  onRemoveLink: (succId: number, predId: number) => void;
  onAssignResource: (taskId: number, resourceId: number, units: number) => void;
}

const ROW_H = 32;
const HEADER_H = 44;

export function GanttSplitView({
  project,
  selectedTaskId,
  zoomPxPerDay,
  showCritical,
  showInspector,
  tokens,
  onSelectTask,
  onEditTask,
  onAddLink,
  onRemoveLink,
  onAssignResource,
}: GanttSplitViewProps) {
  const [dragPredId, setDragPredId] = useState<number | null>(null);
  const [dragPoint, setDragPoint] = useState<{ x: number; y: number } | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);

  const totalDays = useMemo(() => {
    const maxFinish = Math.max(14, ...project.tasks.map((t) => t.earlyFinishDay));
    return Math.ceil(maxFinish) + 6;
  }, [project.tasks]);

  const svgWidth = Math.max(680, totalDays * zoomPxPerDay + 80);
  const svgHeight = Math.max(360, HEADER_H + project.tasks.length * ROW_H + 36);

  const selectedTask = project.tasks.find((t) => t.id === selectedTaskId) ?? null;

  const barGeometry = useMemo(() => {
    const map = new Map<number, { x1: number; x2: number; y: number; cy: number }>();
    project.tasks.forEach((task, row) => {
      const y = HEADER_H + row * ROW_H;
      const x1 = task.earlyStartDay * zoomPxPerDay + 12;
      const x2 = task.milestone
        ? x1
        : Math.max(x1 + 10, task.earlyFinishDay * zoomPxPerDay + 12);
      map.set(task.id, { x1, x2, y, cy: y + ROW_H / 2 });
    });
    return map;
  }, [project.tasks, zoomPxPerDay]);

  const toSvgCoords = (clientX: number, clientY: number) => {
    const rect = svgRef.current?.getBoundingClientRect();
    if (!rect) return { x: 0, y: 0 };
    return { x: clientX - rect.left, y: clientY - rect.top };
  };

  return (
    <div className="flex flex-1 min-h-0 overflow-hidden" style={{ background: tokens.windowBg }}>
      {/* Left Editable Task Table */}
      <div
        className="w-[46%] min-w-[360px] max-w-[600px] border-r overflow-auto shrink-0"
        style={{ background: tokens.surface, borderColor: tokens.border }}
      >
        <table className="w-full border-collapse text-xs">
          <thead className="sticky top-0 z-10">
            <tr style={{ background: tokens.surfaceAlt, color: tokens.muted, height: HEADER_H }}>
              <th className="text-left font-semibold px-2.5 border-b border-r w-10" style={{ borderColor: tokens.border }}>ID</th>
              <th className="text-left font-semibold px-2.5 border-b border-r w-14" style={{ borderColor: tokens.border }}>WBS</th>
              <th className="text-left font-semibold px-2.5 border-b border-r" style={{ borderColor: tokens.border }}>Task Name</th>
              <th className="text-right font-semibold px-2 border-b border-r w-16" style={{ borderColor: tokens.border }}>Dur (d)</th>
              <th className="text-right font-semibold px-2 border-b border-r w-14" style={{ borderColor: tokens.border }}>%</th>
              <th className="text-left font-semibold px-2 border-b w-24" style={{ borderColor: tokens.border }}>Pred</th>
            </tr>
          </thead>
          <tbody>
            {project.tasks.map((task, idx) => {
              const selected = task.id === selectedTaskId;
              const predsText = task.dependencies
                .map((d) => `${d.predecessorId}${d.linkType}${d.lagDays ? `${d.lagDays > 0 ? '+' : ''}${d.lagDays}d` : ''}`)
                .join(', ');
              return (
                <tr
                  key={task.id}
                  onClick={() => onSelectTask(task.id)}
                  style={{
                    height: ROW_H,
                    background: selected
                      ? tokens.hover
                      : task.highlight
                      ? 'rgba(250, 204, 21, 0.22)'
                      : idx % 2 === 1
                      ? tokens.surfaceAlt
                      : tokens.surface,
                    color: tokens.text,
                  }}
                  className="cursor-pointer"
                >
                  <td className="px-2.5 border-b border-r font-mono text-[11px] tabular-nums" style={{ borderColor: tokens.border, color: tokens.muted }}>
                    {task.id}
                  </td>
                  <td className="px-2.5 border-b border-r font-mono text-[11px] tabular-nums" style={{ borderColor: tokens.border, color: tokens.muted }}>
                    {task.wbs}
                  </td>
                  <td className="px-2 border-b border-r" style={{ borderColor: tokens.border }}>
                    <input
                      value={task.name}
                      onChange={(e) => onEditTask(task.id, { name: e.target.value })}
                      onClick={(e) => e.stopPropagation()}
                      style={{
                        paddingLeft: task.outlineLevel * 14,
                        fontWeight: task.summary || task.bold ? 700 : 400,
                        fontStyle: task.italic ? 'italic' : 'normal',
                        color: showCritical && task.critical && !task.summary ? tokens.critical : tokens.text,
                      }}
                      className="w-full bg-transparent text-xs focus:outline-none focus:ring-1 rounded px-1"
                    />
                  </td>
                  <td className="px-1.5 border-b border-r text-right" style={{ borderColor: tokens.border }}>
                    {task.summary ? (
                      <span className="font-mono text-[11px] tabular-nums" style={{ color: tokens.muted }}>
                        {task.durationDays}
                      </span>
                    ) : (
                      <input
                        type="number"
                        min={0}
                        max={365}
                        value={task.milestone ? 0 : task.durationDays}
                        onChange={(e) => {
                          const val = Math.max(0, Number(e.target.value) || 0);
                          onEditTask(task.id, { durationDays: val, milestone: val === 0 });
                        }}
                        onClick={(e) => e.stopPropagation()}
                        className="w-full text-right bg-transparent font-mono text-[11px] tabular-nums focus:outline-none"
                      />
                    )}
                  </td>
                  <td className="px-1.5 border-b border-r text-right" style={{ borderColor: tokens.border }}>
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
                  <td
                    className="px-2 border-b font-mono text-[10.5px] truncate max-w-[100px]"
                    style={{ borderColor: tokens.border, color: tokens.muted }}
                    title={predsText}
                  >
                    {predsText || '—'}
                  </td>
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
              <path d="M0,0 L6,3 L0,6 Z" fill={tokens.muted} />
            </marker>
            <marker id="gc-arrow-crit" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
              <path d="M0,0 L6,3 L0,6 Z" fill={tokens.critical} />
            </marker>
          </defs>

          {/* Header Band */}
          <rect x={0} y={0} width={svgWidth} height={HEADER_H} fill={tokens.surfaceAlt} />
          <line x1={0} y1={HEADER_H} x2={svgWidth} y2={HEADER_H} stroke={tokens.border} />

          {/* Vertical Day Grid & Timescale */}
          {Array.from({ length: totalDays }).map((_, dayIdx) => {
            const x = dayIdx * zoomPxPerDay + 12;
            const d = addWorkingDaysToDate(project.startDate, dayIdx, project.holidays);
            const label = d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
            const isWeekStart = dayIdx % 5 === 0;
            return (
              <g key={dayIdx}>
                <line
                  x1={x}
                  y1={HEADER_H}
                  x2={x}
                  y2={svgHeight}
                  stroke={tokens.border}
                  strokeOpacity={isWeekStart ? 0.9 : 0.4}
                />
                {isWeekStart && (
                  <text x={x + 4} y={16} fontSize={10.5} fontWeight={600} fill={tokens.text}>
                    {label}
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
                    D{dayIdx + 1}
                  </text>
                )}
              </g>
            );
          })}

          {/* Horizontal Row Stripes */}
          {project.tasks.map((task, idx) => {
            const y = HEADER_H + idx * ROW_H;
            const selected = task.id === selectedTaskId;
            return (
              <g key={`row-${task.id}`}>
                <rect
                  x={0}
                  y={y}
                  width={svgWidth}
                  height={ROW_H}
                  fill={selected ? tokens.hover : idx % 2 === 1 ? tokens.surfaceAlt : 'transparent'}
                  fillOpacity={selected ? 0.95 : 0.45}
                  onClick={() => onSelectTask(task.id)}
                />
                <line x1={0} y1={y + ROW_H} x2={svgWidth} y2={y + ROW_H} stroke={tokens.border} strokeOpacity={0.5} />
              </g>
            );
          })}

          {/* Status Date Line */}
          <line
            x1={project.statusDateDay * zoomPxPerDay + 12}
            y1={HEADER_H}
            x2={project.statusDateDay * zoomPxPerDay + 12}
            y2={svgHeight}
            stroke={tokens.statusLine}
            strokeWidth={1.5}
            strokeDasharray="4 3"
          />

          {/* Dependency Connectors */}
          {project.tasks.map((task) => {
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
                  stroke={crit ? tokens.critical : tokens.muted}
                  strokeWidth={crit ? 1.4 : 1.1}
                  markerEnd={crit ? 'url(#gc-arrow-crit)' : 'url(#gc-arrow)'}
                />
              );
            });
          })}

          {/* Task Bars, Summary Brackets, and Milestones */}
          {project.tasks.map((task) => {
            const geo = barGeometry.get(task.id);
            if (!geo) return null;
            const color = showCritical && task.critical ? tokens.critical : tokens.taskBar;

            const handleBarMouseUp = (e: React.MouseEvent) => {
              if (dragPredId !== null && dragPredId !== task.id) {
                e.stopPropagation();
                onAddLink(dragPredId, task.id, 'FS', 0);
                setDragPredId(null);
                setDragPoint(null);
              }
            };

            if (task.milestone) {
              const r = 7;
              return (
                <g
                  key={task.id}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    onSelectTask(task.id);
                    setDragPredId(task.id);
                    setDragPoint(toSvgCoords(e.clientX, e.clientY));
                  }}
                  onMouseUp={handleBarMouseUp}
                  className="cursor-pointer"
                >
                  <polygon
                    points={`${geo.x1},${geo.cy - r} ${geo.x1 + r},${geo.cy} ${geo.x1},${geo.cy + r} ${geo.x1 - r},${geo.cy}`}
                    fill={color}
                  />
                  <text x={geo.x1 + 12} y={geo.cy + 4} fontSize={10.5} fill={tokens.muted}>
                    {fmtShortDate(project.startDate, task.earlyStartDay, project.holidays)}
                  </text>
                </g>
              );
            }

            if (task.summary) {
              const w = Math.max(8, geo.x2 - geo.x1);
              return (
                <g key={task.id} onClick={() => onSelectTask(task.id)} className="cursor-pointer">
                  <rect x={geo.x1} y={geo.y + 10} width={w} height={6} fill={tokens.summaryBar} rx={1} />
                  <polygon points={`${geo.x1},${geo.y + 16} ${geo.x1 + 5},${geo.y + 16} ${geo.x1},${geo.y + 22}`} fill={tokens.summaryBar} />
                  <polygon points={`${geo.x1 + w},${geo.y + 16} ${geo.x1 + w - 5},${geo.y + 16} ${geo.x1 + w},${geo.y + 22}`} fill={tokens.summaryBar} />
                </g>
              );
            }

            const w = Math.max(12, geo.x2 - geo.x1);
            const assignedNames = project.assignments
              .filter((a) => a.taskId === task.id)
              .map((a) => project.resources.find((r) => r.id === a.resourceId)?.initials)
              .filter(Boolean)
              .join(', ');

            return (
              <g
                key={task.id}
                onMouseDown={(e) => {
                  e.stopPropagation();
                  onSelectTask(task.id);
                  setDragPredId(task.id);
                  setDragPoint(toSvgCoords(e.clientX, e.clientY));
                }}
                onMouseUp={handleBarMouseUp}
                className="cursor-pointer"
              >
                <rect x={geo.x1} y={geo.y + 7} width={w} height={18} rx={3} fill={color} />
                {task.percentComplete > 0 && (
                  <rect
                    x={geo.x1}
                    y={geo.y + 14}
                    width={(w * Math.min(100, task.percentComplete)) / 100}
                    height={4}
                    rx={2}
                    fill="rgba(0,0,0,0.38)"
                  />
                )}
                <text x={geo.x1 + w + 6} y={geo.cy + 4} fontSize={10.5} fill={tokens.muted}>
                  {assignedNames || task.name}
                </text>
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
        </svg>
      </div>

      {/* Collapsible Task Inspector Pane */}
      {showInspector && selectedTask && (
        <aside
          className="w-72 shrink-0 border-l p-4 overflow-auto space-y-4"
          style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
        >
          <div>
            <div className="text-[11px] font-mono" style={{ color: tokens.muted }}>
              Task #{selectedTask.id} · WBS {selectedTask.wbs}
            </div>
            <div className="text-sm font-semibold mt-0.5">{selectedTask.name}</div>
          </div>

          <div className="space-y-2.5 text-xs">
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
                <span style={{ color: tokens.muted }}>Duration (d)</span>
                <input
                  type="number"
                  min={0}
                  disabled={selectedTask.summary}
                  value={selectedTask.durationDays}
                  onChange={(e) =>
                    onEditTask(selectedTask.id, {
                      durationDays: Math.max(0, Number(e.target.value) || 0),
                      milestone: Number(e.target.value) === 0,
                    })
                  }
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
              <span style={{ color: tokens.muted }}>Constraint</span>
              <select
                value={selectedTask.constraintType}
                onChange={(e) =>
                  onEditTask(selectedTask.id, { constraintType: e.target.value as ConstraintType })
                }
                className="w-full px-2 py-1.5 border rounded"
                style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
              >
                {['ASAP', 'ALAP', 'MSO', 'MFO', 'SNET', 'SNLT', 'FNET', 'FNLT'].map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </label>

            <div className="pt-1 border-t space-y-1" style={{ borderColor: tokens.border }}>
              <div className="font-semibold">Schedule Dates</div>
              <div className="flex justify-between font-mono text-[11px] tabular-nums">
                <span style={{ color: tokens.muted }}>Start:</span>
                <span>{fmtShortDate(project.startDate, selectedTask.earlyStartDay, project.holidays)}</span>
              </div>
              <div className="flex justify-between font-mono text-[11px] tabular-nums">
                <span style={{ color: tokens.muted }}>Finish:</span>
                <span>{fmtShortDate(project.startDate, selectedTask.earlyFinishDay, project.holidays)}</span>
              </div>
              <div className="flex justify-between font-mono text-[11px] tabular-nums">
                <span style={{ color: tokens.muted }}>Total Slack:</span>
                <span style={{ color: selectedTask.critical ? tokens.critical : tokens.text }}>
                  {selectedTask.totalSlackDays}d
                </span>
              </div>
            </div>

            <div className="pt-2 border-t space-y-1.5" style={{ borderColor: tokens.border }}>
              <div className="font-semibold">Predecessors</div>
              {selectedTask.dependencies.length === 0 ? (
                <div className="text-[11px]" style={{ color: tokens.muted }}>
                  Drag from another Gantt bar onto this bar to link.
                </div>
              ) : (
                selectedTask.dependencies.map((d) => (
                  <div key={d.predecessorId} className="flex items-center justify-between text-[11px]">
                    <span className="font-mono">
                      #{d.predecessorId} · {d.linkType}
                      {d.lagDays ? ` (${d.lagDays > 0 ? '+' : ''}${d.lagDays}d)` : ''}
                    </span>
                    <button
                      type="button"
                      onClick={() => onRemoveLink(selectedTask.id, d.predecessorId)}
                      className="text-red-600 hover:underline cursor-pointer"
                    >
                      Remove
                    </button>
                  </div>
                ))
              )}
            </div>

            <div className="pt-2 border-t space-y-1.5" style={{ borderColor: tokens.border }}>
              <div className="font-semibold">Assign Resource</div>
              <select
                defaultValue=""
                onChange={(e) => {
                  const rid = Number(e.target.value);
                  if (rid > 0) {
                    onAssignResource(selectedTask.id, rid, 1.0);
                    e.target.value = '';
                  }
                }}
                className="w-full px-2 py-1.5 border rounded"
                style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
              >
                <option value="">+ Assign resource (100%)...</option>
                {project.resources.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} ({r.type})
                  </option>
                ))}
              </select>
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
        </aside>
      )}
    </div>
  );
}
