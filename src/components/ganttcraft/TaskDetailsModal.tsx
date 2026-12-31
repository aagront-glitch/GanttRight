import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react';
import { GripHorizontal, Plus, X } from 'lucide-react';
import { addWorkingDaysToDate, fmtShortDate } from '../../ganttcraft/scheduler';
import {
  CONSTRAINT_LABELS,
  constraintRequiresDate,
  daysToUnit,
  durationUnitSuffix,
  formatDuration,
  LINK_TYPE_LABELS,
  MAX_TASK_PREDECESSORS,
  MAX_TASK_RESOURCES,
  unitToDays,
  type ConstraintType,
  type FileSettings,
  type LinkType,
  type ProjectData,
  type TaskItem,
  type ThemeTokens,
} from '../../ganttcraft/types';

interface TaskDetailsModalProps {
  task: TaskItem;
  project: ProjectData;
  fileSettings: FileSettings;
  tokens: ThemeTokens;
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
  onClose: () => void;
}

export function TaskDetailsModal({
  task,
  project,
  fileSettings,
  tokens,
  onEditTask,
  onAddLink,
  onUpdateLink,
  onRemoveLink,
  onAssignResource,
  onUpdateAssignment,
  onRemoveAssignment,
  onClose,
}: TaskDetailsModalProps) {
  const [tab, setTab] = useState<'general' | 'predecessors' | 'resources'>('general');
  const [extraPredRows, setExtraPredRows] = useState(5);
  const [extraResRows, setExtraResRows] = useState(3);
  const panelRef = useRef<HTMLDivElement | null>(null);
  const dragRef = useRef<{ startX: number; startY: number; origX: number; origY: number } | null>(null);
  const [pos, setPos] = useState<{ x: number; y: number }>(() => {
    const w = typeof window !== 'undefined' ? window.innerWidth : 1280;
    const h = typeof window !== 'undefined' ? window.innerHeight : 800;
    return {
      x: Math.max(24, w - 500),
      y: Math.max(72, Math.min(130, h - 620)),
    };
  });
  const [dragging, setDragging] = useState(false);

  const clampPos = (x: number, y: number) => {
    const el = panelRef.current;
    const pw = el?.offsetWidth ?? 460;
    const ph = el?.offsetHeight ?? 520;
    const maxX = Math.max(8, window.innerWidth - Math.min(pw, window.innerWidth - 16));
    const maxY = Math.max(8, window.innerHeight - Math.min(ph, 80));
    return {
      x: Math.max(8, Math.min(maxX, x)),
      y: Math.max(8, Math.min(maxY, y)),
    };
  };

  useEffect(() => {
    const onResize = () => setPos((cur) => clampPos(cur.x, cur.y));
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  const handleHeaderPointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    if ((e.target as HTMLElement).closest('button')) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = { startX: e.clientX, startY: e.clientY, origX: pos.x, origY: pos.y };
    setDragging(true);
  };

  const handleHeaderPointerMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (!dragRef.current) return;
    const dx = e.clientX - dragRef.current.startX;
    const dy = e.clientY - dragRef.current.startY;
    setPos(clampPos(dragRef.current.origX + dx, dragRef.current.origY + dy));
  };

  const handleHeaderPointerUp = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (!dragRef.current) return;
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
    dragRef.current = null;
    setDragging(false);
  };

  const wt = fileSettings.workingTime;
  const durSuffix = durationUnitSuffix(fileSettings.durationUnit);
  const colCrit = fileSettings.barColors.criticalBar ?? tokens.critical;

  const taskDeps = task.dependencies;
  const minPredRows = Math.max(5, Math.min(MAX_TASK_PREDECESSORS, taskDeps.length));
  const visiblePredRows = Math.max(minPredRows, Math.min(MAX_TASK_PREDECESSORS, extraPredRows));
  const usedPredIds = new Set(taskDeps.map((d) => d.predecessorId));
  const taskNameById = new Map(project.tasks.map((t) => [t.id, t.name]));
  const candidateTasks = project.tasks.filter((t) => t.id !== task.id);

  const taskAssignments = project.assignments.filter((a) => a.taskId === task.id);
  const minResRows = Math.max(3, Math.min(MAX_TASK_RESOURCES, taskAssignments.length));
  const visibleResRows = Math.max(minResRows, Math.min(MAX_TASK_RESOURCES, extraResRows));
  const assignedResourceIds = new Set(taskAssignments.map((a) => a.resourceId));

  const isEffortDriven = Boolean(task.effortDriven);

  return (
    <div
      ref={panelRef}
      className="fixed z-50 w-[460px] max-w-[calc(100vw-24px)] max-h-[82vh] rounded-lg border shadow-2xl flex flex-col overflow-hidden"
      style={{
        left: `${pos.x}px`,
        top: `${pos.y}px`,
        background: tokens.surface,
        borderColor: tokens.border,
        color: tokens.text,
      }}
      role="dialog"
      aria-modal="false"
      aria-label={`Task Details — ${task.name}`}
    >
      {/* Draggable header with corner X close button */}
      <div
        onPointerDown={handleHeaderPointerDown}
        onPointerMove={handleHeaderPointerMove}
        onPointerUp={handleHeaderPointerUp}
        onPointerCancel={handleHeaderPointerUp}
        className={`px-4 py-3 border-b flex items-start justify-between gap-3 shrink-0 select-none ${
          dragging ? 'cursor-grabbing' : 'cursor-grab'
        }`}
        style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
        title="Drag to move Task Details window"
      >
        <div className="flex items-start gap-2 min-w-0">
          <GripHorizontal
            className="w-4 h-4 mt-1 shrink-0 opacity-60"
            style={{ color: tokens.muted }}
            aria-hidden="true"
          />
          <div className="min-w-0">
            <div className="text-[11px] font-mono" style={{ color: tokens.muted }}>
              Task #{task.id} · WBS {task.wbs || task.id}
            </div>
            <h2 className="text-sm font-semibold mt-0.5 leading-snug break-words">{task.name}</h2>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close Task Details"
          title="Close Task Details"
          className="p-1 rounded shrink-0 cursor-pointer hover:bg-black/10"
          style={{ color: tokens.muted }}
        >
          <X className="w-4 h-4" aria-hidden="true" />
        </button>
      </div>

        {/* Tabs */}
        <div
          className="flex border-b px-3 shrink-0 text-xs font-medium"
          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
          role="tablist"
        >
          {(
            [
              { id: 'general' as const, label: 'General' },
              { id: 'predecessors' as const, label: `Predecessors (${taskDeps.length})` },
              { id: 'resources' as const, label: `Resources (${taskAssignments.length})` },
            ]
          ).map((item) => {
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setTab(item.id)}
                className="px-3 py-2 cursor-pointer border-b-2 -mb-px whitespace-nowrap"
                style={{
                  borderColor: active ? tokens.accent : 'transparent',
                  color: active ? tokens.accent : tokens.muted,
                  fontWeight: active ? 600 : 500,
                  background: active ? tokens.surface : 'transparent',
                }}
              >
                {item.label}
              </button>
            );
          })}
        </div>

        {/* Body */}
        <div className="flex-1 overflow-auto p-4 text-xs">
          {tab === 'general' && (
            <div className="space-y-3">
              <label className="block space-y-1">
                <span style={{ color: tokens.muted }}>Name</span>
                <input
                  value={task.name}
                  onChange={(e) => onEditTask(task.id, { name: e.target.value })}
                  className="w-full px-2.5 py-1.5 border rounded"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                />
              </label>

              <div className="grid grid-cols-3 gap-2.5">
                <label className="block space-y-1">
                  <span style={{ color: tokens.muted }}>Duration ({durSuffix})</span>
                  <input
                    type="number"
                    min={0}
                    step={fileSettings.durationUnit === 'weeks' ? 0.2 : fileSettings.durationUnit === 'days' ? 0.5 : 1}
                    disabled={task.summary}
                    value={daysToUnit(task.durationDays, fileSettings.durationUnit, wt)}
                    onChange={(e) => {
                      const num = Math.max(0, Number(e.target.value) || 0);
                      const days = Math.round(unitToDays(num, fileSettings.durationUnit, wt) * 100) / 100;
                      onEditTask(task.id, { durationDays: days, milestone: days === 0 });
                    }}
                    className="w-full px-2 py-1.5 border rounded font-mono tabular-nums"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  />
                </label>

                <label className="block space-y-1">
                  <span style={{ color: tokens.muted }}>% Complete</span>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    step={5}
                    disabled={task.summary}
                    value={task.percentComplete}
                    onChange={(e) =>
                      onEditTask(task.id, {
                        percentComplete: Math.max(0, Math.min(100, Math.round(Number(e.target.value) || 0))),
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
                    value={task.priority}
                    onChange={(e) =>
                      onEditTask(task.id, {
                        priority: Math.max(0, Math.min(1000, Number(e.target.value) || 500)),
                      })
                    }
                    className="w-full px-2 py-1.5 border rounded font-mono tabular-nums"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  />
                </label>
              </div>

              {/* Schedule Driven vs Effort Driven */}
              <div className="space-y-1 pt-1">
                <label className="block space-y-1">
                  <span style={{ color: tokens.muted }}>Scheduling Mode</span>
                  <select
                    disabled={task.summary || task.milestone}
                    value={isEffortDriven ? 'effort' : 'schedule'}
                    onChange={(e) => {
                      const eff = e.target.value === 'effort';
                      onEditTask(task.id, {
                        effortDriven: eff,
                        scheduleMode: eff ? 'fixed_work' : 'fixed_duration',
                      });
                    }}
                    className="w-full px-2 py-1.5 border rounded cursor-pointer disabled:opacity-50"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  >
                    <option value="schedule">Schedule Driven (fixed duration — resources change work)</option>
                    <option value="effort">Effort Driven (fixed work — resources change duration)</option>
                  </select>
                </label>
                <p className="text-[11px]" style={{ color: tokens.muted }}>
                  {isEffortDriven
                    ? 'Adding or adjusting resources keeps total work fixed and recalculates duration.'
                    : 'Adding or adjusting resources keeps task duration fixed and recalculates total work.'}
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <label className="block space-y-1">
                  <span style={{ color: tokens.muted }}>Constraint</span>
                  <select
                    value={task.constraintType}
                    onChange={(e) => {
                      const nextType = e.target.value as ConstraintType;
                      if (!constraintRequiresDate(nextType)) {
                        onEditTask(task.id, { constraintType: nextType, constraintDate: undefined });
                      } else {
                        const useFinish = nextType === 'MFO' || nextType === 'FNET' || nextType === 'FNLT';
                        const defaultDate = addWorkingDaysToDate(
                          project.startDate,
                          useFinish ? task.earlyFinishDay : task.earlyStartDay,
                          project.holidays,
                          wt.workingWeekdays
                        )
                          .toISOString()
                          .slice(0, 10);
                        onEditTask(task.id, {
                          constraintType: nextType,
                          constraintDate: task.constraintDate || defaultDate,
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

                <label className="block space-y-1">
                  <span style={{ color: tokens.muted, opacity: constraintRequiresDate(task.constraintType) ? 1 : 0.6 }}>
                    Constraint Date
                  </span>
                  <input
                    type="date"
                    disabled={!constraintRequiresDate(task.constraintType)}
                    value={constraintRequiresDate(task.constraintType) ? (task.constraintDate ?? '') : ''}
                    onChange={(e) =>
                      onEditTask(task.id, { constraintDate: e.target.value || undefined })
                    }
                    className="w-full px-2 py-1.5 border rounded font-mono text-[11px] disabled:opacity-50"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  />
                </label>
              </div>

              <div className="pt-2 border-t grid grid-cols-3 gap-2 font-mono text-[11px]" style={{ borderColor: tokens.border }}>
                <div>
                  <div style={{ color: tokens.muted }}>Start</div>
                  <div className="font-semibold">
                    {fmtShortDate(project.startDate, task.earlyStartDay, project.holidays, wt.workingWeekdays)}
                  </div>
                </div>
                <div>
                  <div style={{ color: tokens.muted }}>Finish</div>
                  <div className="font-semibold">
                    {fmtShortDate(project.startDate, task.earlyFinishDay, project.holidays, wt.workingWeekdays)}
                  </div>
                </div>
                <div>
                  <div style={{ color: tokens.muted }}>Total Slack</div>
                  <div className="font-semibold" style={{ color: task.critical ? colCrit : tokens.text }}>
                    {formatDuration(task.totalSlackDays, fileSettings.durationUnit, wt)}
                  </div>
                </div>
              </div>

              <label className="block space-y-1 pt-2 border-t" style={{ borderColor: tokens.border }}>
                <span style={{ color: tokens.muted }}>Notes</span>
                <textarea
                  rows={3}
                  value={task.notes}
                  onChange={(e) => onEditTask(task.id, { notes: e.target.value })}
                  className="w-full px-2.5 py-1.5 border rounded resize-none"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                />
              </label>
            </div>
          )}

          {tab === 'predecessors' && (
            <div className="space-y-2.5">
              <div className="flex items-center justify-between text-[11px]" style={{ color: tokens.muted }}>
                <span>Link predecessor tasks and set lag in days.</span>
                <span className="font-mono">{taskDeps.length} / {MAX_TASK_PREDECESSORS}</span>
              </div>
              <div className="border rounded overflow-hidden" style={{ borderColor: tokens.border }}>
                <table className="w-full border-collapse text-[11px]">
                  <thead>
                    <tr style={{ background: tokens.surfaceAlt, color: tokens.muted }}>
                      <th className="text-left px-2 py-1.5 border-b border-r w-16" style={{ borderColor: tokens.border }}>ID</th>
                      <th className="text-left px-2 py-1.5 border-b border-r" style={{ borderColor: tokens.border }}>Task Name</th>
                      <th className="text-left px-2 py-1.5 border-b border-r w-24" style={{ borderColor: tokens.border }}>Type</th>
                      <th className="text-right px-2 py-1.5 border-b border-r w-16" style={{ borderColor: tokens.border }}>Lag (d)</th>
                      <th className="px-1 py-1.5 border-b w-8" style={{ borderColor: tokens.border }} />
                    </tr>
                  </thead>
                  <tbody>
                    {Array.from({ length: visiblePredRows }).map((_, idx) => {
                      const dep = taskDeps[idx];
                      return (
                        <tr key={idx} style={{ borderColor: tokens.border }}>
                          <td className="p-1 border-b border-r" style={{ borderColor: tokens.border }}>
                            <select
                              value={dep?.predecessorId ?? ''}
                              onChange={(e) => {
                                const pid = Number(e.target.value);
                                if (!pid) {
                                  if (dep) onRemoveLink(task.id, dep.predecessorId);
                                } else if (dep) {
                                  onUpdateLink(task.id, dep.predecessorId, { predecessorId: pid });
                                } else {
                                  onAddLink(pid, task.id, 'FS', 0);
                                }
                              }}
                              className="w-full bg-transparent text-[11px] font-mono"
                            >
                              <option value="">—</option>
                              {candidateTasks.map((ct) => (
                                <option
                                  key={ct.id}
                                  value={ct.id}
                                  disabled={usedPredIds.has(ct.id) && dep?.predecessorId !== ct.id}
                                >
                                  {ct.id}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="px-2 py-1 border-b border-r truncate" style={{ borderColor: tokens.border }}>
                            {dep ? (taskNameById.get(dep.predecessorId) ?? `Task #${dep.predecessorId}`) : '—'}
                          </td>
                          <td className="p-1 border-b border-r" style={{ borderColor: tokens.border }}>
                            <select
                              disabled={!dep}
                              value={dep?.linkType ?? 'FS'}
                              onChange={(e) => {
                                if (dep) onUpdateLink(task.id, dep.predecessorId, { linkType: e.target.value as LinkType });
                              }}
                              className="w-full bg-transparent text-[11px] disabled:opacity-40"
                            >
                              {(['FS', 'SS', 'FF', 'SF'] as LinkType[]).map((lt) => (
                                <option key={lt} value={lt}>{LINK_TYPE_LABELS[lt]}</option>
                              ))}
                            </select>
                          </td>
                          <td className="p-1 border-b border-r" style={{ borderColor: tokens.border }}>
                            <input
                              type="number"
                              step={0.5}
                              disabled={!dep}
                              value={dep?.lagDays ?? 0}
                              onChange={(e) => {
                                if (dep) onUpdateLink(task.id, dep.predecessorId, { lagDays: Number(e.target.value) || 0 });
                              }}
                              className="w-full bg-transparent text-right font-mono text-[11px] disabled:opacity-40"
                            />
                          </td>
                          <td className="p-1 border-b text-center" style={{ borderColor: tokens.border }}>
                            {dep && (
                              <button
                                type="button"
                                onClick={() => onRemoveLink(task.id, dep.predecessorId)}
                                className="p-0.5 rounded hover:bg-black/10 cursor-pointer"
                                title="Remove predecessor"
                              >
                                <X className="w-3 h-3" aria-hidden="true" />
                              </button>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              {visiblePredRows < MAX_TASK_PREDECESSORS && (
                <button
                  type="button"
                  onClick={() => setExtraPredRows((n) => Math.min(MAX_TASK_PREDECESSORS, n + 1))}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded border text-[11px] cursor-pointer"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                >
                  <Plus className="w-3 h-3" aria-hidden="true" /> Add Row
                </button>
              )}
            </div>
          )}

          {tab === 'resources' && (
            <div className="space-y-2.5">
              <div className="flex items-center justify-between text-[11px]" style={{ color: tokens.muted }}>
                <span>
                  {isEffortDriven
                    ? 'Effort Driven: changing units recalculates duration.'
                    : 'Schedule Driven: changing units keeps duration fixed.'}
                </span>
                <span className="font-mono">{taskAssignments.length} / {MAX_TASK_RESOURCES}</span>
              </div>
              <div className="border rounded overflow-hidden" style={{ borderColor: tokens.border }}>
                <table className="w-full border-collapse text-[11px]">
                  <thead>
                    <tr style={{ background: tokens.surfaceAlt, color: tokens.muted }}>
                      <th className="text-left px-2 py-1.5 border-b border-r" style={{ borderColor: tokens.border }}>Resource</th>
                      <th className="text-right px-2 py-1.5 border-b border-r w-24" style={{ borderColor: tokens.border }}>Units %</th>
                      <th className="px-1 py-1.5 border-b w-8" style={{ borderColor: tokens.border }} />
                    </tr>
                  </thead>
                  <tbody>
                    {Array.from({ length: visibleResRows }).map((_, idx) => {
                      const asn = taskAssignments[idx];
                      return (
                        <tr key={idx}>
                          <td className="p-1 border-b border-r" style={{ borderColor: tokens.border }}>
                            <select
                              value={asn?.resourceId ?? ''}
                              onChange={(e) => {
                                const rid = Number(e.target.value);
                                if (!rid) {
                                  if (asn) onRemoveAssignment(asn.id);
                                } else if (asn) {
                                  onUpdateAssignment(asn.id, { resourceId: rid });
                                } else {
                                  onAssignResource(task.id, rid, 1.0);
                                }
                              }}
                              className="w-full bg-transparent text-[11px]"
                            >
                              <option value="">— Select resource —</option>
                              {project.resources.map((r) => (
                                <option
                                  key={r.id}
                                  value={r.id}
                                  disabled={assignedResourceIds.has(r.id) && asn?.resourceId !== r.id}
                                >
                                  RES-{String(r.id).padStart(3, '0')} · {r.name}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="p-1 border-b border-r" style={{ borderColor: tokens.border }}>
                            <input
                              type="number"
                              min={5}
                              max={500}
                              step={10}
                              disabled={!asn}
                              value={asn ? Math.round(asn.units * 100) : 100}
                              onChange={(e) => {
                                if (asn) {
                                  onUpdateAssignment(asn.id, {
                                    units: Math.max(0.05, Math.min(10, (Number(e.target.value) || 100) / 100)),
                                  });
                                }
                              }}
                              className="w-full bg-transparent text-right font-mono text-[11px] disabled:opacity-40"
                            />
                          </td>
                          <td className="p-1 border-b text-center" style={{ borderColor: tokens.border }}>
                            {asn && (
                              <button
                                type="button"
                                onClick={() => onRemoveAssignment(asn.id)}
                                className="p-0.5 rounded hover:bg-black/10 cursor-pointer"
                                title="Remove resource"
                              >
                                <X className="w-3 h-3" aria-hidden="true" />
                              </button>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              {visibleResRows < MAX_TASK_RESOURCES && (
                <button
                  type="button"
                  onClick={() => setExtraResRows((n) => Math.min(MAX_TASK_RESOURCES, n + 1))}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded border text-[11px] cursor-pointer"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                >
                  <Plus className="w-3 h-3" aria-hidden="true" /> Add Row
                </button>
              )}
            </div>
          )}
        </div>

        <div
          className="px-4 py-2.5 border-t flex justify-end shrink-0"
          style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
        >
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 rounded text-xs font-semibold text-white cursor-pointer hover:opacity-90"
            style={{ background: tokens.accent }}
          >
            Done
          </button>
        </div>
    </div>
  );
}
