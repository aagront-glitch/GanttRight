import {
  evaluateAndFormatCustomField,
  evaluateCustomField,
  MAX_CUSTOM_FIELDS,
  type CustomFieldDef,
  type CustomFieldType,
  type SummaryRowAction,
} from './customFields';
import { formatConstraintLabel, type ProjectData, type TaskItem } from './types';

export interface OverallocationSlot {
  resourceId: number;
  day: number;
  units: number;
  maxUnits: number;
  taskIds: number[];
}

export interface ScheduleSummary {
  project: ProjectData;
  totalDays: number;
  criticalIds: number[];
  overallocations: OverallocationSlot[];
  cycleDetected: boolean;
}

export function createSampleProjectData(): ProjectData {
  const base: ProjectData = {
    title: 'Platform 2.0 Linux Launch',
    author: 'GanttPath Team',
    company: 'Open Desktop Lab',
    startDate: '2026-01-05',
    statusDateDay: 9,
    holidays: ['2026-01-19'],
    nextTaskId: 13,
    nextResourceId: 5,
    nextAssignmentId: 9,
    resources: [
      { id: 1, name: 'Elena Novak', initials: 'EN', type: 'work', maxUnits: 1.0, standardRate: 115, overtimeRate: 172.5, group: 'Architecture', email: 'elena@example.org' },
      { id: 2, name: 'Marcus Reid', initials: 'MR', type: 'work', maxUnits: 1.0, standardRate: 105, overtimeRate: 157.5, group: 'Engineering', email: 'marcus@example.org' },
      { id: 3, name: 'Priya Patel', initials: 'PP', type: 'work', maxUnits: 1.0, standardRate: 95, overtimeRate: 142.5, group: 'Quality', email: 'priya@example.org' },
      { id: 4, name: 'Build Runner Nodes', initials: 'BN', type: 'material', maxUnits: 2.0, standardRate: 40, overtimeRate: 40, group: 'Infra', email: '' },
    ],
    tasks: [
      { id: 1, name: 'Discovery & Planning', durationDays: 0, percentComplete: 0, outlineLevel: 0, milestone: false, summary: true, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 500, notes: 'Initial scope and architecture sign-off.', dependencies: [], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 0 },
      { id: 2, name: 'Requirements Workshop', durationDays: 2, percentComplete: 100, outlineLevel: 1, milestone: false, summary: false, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 800, notes: 'Stakeholder goals and parity checklist.', dependencies: [], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 16 },
      { id: 3, name: 'Architecture Spec', durationDays: 3, percentComplete: 80, outlineLevel: 1, milestone: false, summary: false, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 850, notes: 'CPM graph & calendar rules.', dependencies: [{ predecessorId: 2, linkType: 'FS', lagDays: 0 }], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 24 },
      { id: 4, name: 'Design Freeze', durationDays: 0, percentComplete: 0, outlineLevel: 1, milestone: true, summary: false, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 900, notes: 'Gate review milestone.', dependencies: [{ predecessorId: 3, linkType: 'FS', lagDays: 0 }], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 0 },
      { id: 5, name: 'Core Implementation', durationDays: 0, percentComplete: 0, outlineLevel: 0, milestone: false, summary: true, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 500, notes: '', dependencies: [], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 0 },
      { id: 6, name: 'Scheduling Engine', durationDays: 5, percentComplete: 45, outlineLevel: 1, milestone: false, summary: false, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 900, notes: 'Forward/backward pass & leveling.', dependencies: [{ predecessorId: 4, linkType: 'FS', lagDays: 0 }], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 40 },
      { id: 7, name: 'XML & MPX Parser', durationDays: 3, percentComplete: 30, outlineLevel: 1, milestone: false, summary: false, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 600, notes: 'MSPDI XML round-trip & legacy MPX.', dependencies: [{ predecessorId: 4, linkType: 'FS', lagDays: 1 }], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 12 },
      { id: 8, name: 'Fluent Ribbon UI', durationDays: 4, percentComplete: 20, outlineLevel: 1, milestone: false, summary: false, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 700, notes: 'Custom PyQt6 ribbon & Backstage.', dependencies: [{ predecessorId: 6, linkType: 'SS', lagDays: 2 }], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 24 },
      { id: 9, name: 'Verification & Release', durationDays: 0, percentComplete: 0, outlineLevel: 0, milestone: false, summary: true, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 500, notes: '', dependencies: [], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 0 },
      { id: 10, name: 'Regression & Load Tests', durationDays: 3, percentComplete: 0, outlineLevel: 1, milestone: false, summary: false, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 850, notes: 'Verify fixtures & calendars.', dependencies: [{ predecessorId: 6, linkType: 'FS', lagDays: 0 }, { predecessorId: 7, linkType: 'FS', lagDays: 0 }], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 24 },
      { id: 11, name: 'AppImage Packaging', durationDays: 2, percentComplete: 0, outlineLevel: 1, milestone: false, summary: false, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 750, notes: 'PyInstaller + AppStream metadata.', dependencies: [{ predecessorId: 8, linkType: 'FS', lagDays: 0 }, { predecessorId: 10, linkType: 'FF', lagDays: 0 }], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 8 },
      { id: 12, name: 'Public 2.0 Release', durationDays: 0, percentComplete: 0, outlineLevel: 1, milestone: true, summary: false, scheduleMode: 'fixed_duration', constraintType: 'ASAP', priority: 1000, notes: 'Ship self-contained AppImage.', dependencies: [{ predecessorId: 11, linkType: 'FS', lagDays: 0 }], levelingDelayDays: 0, wbs: '', earlyStartDay: 0, earlyFinishDay: 0, lateStartDay: 0, lateFinishDay: 0, totalSlackDays: 0, critical: false, missedDeadline: false, workHours: 0 },
    ],
    assignments: [
      { id: 1, taskId: 2, resourceId: 1, units: 1.0, contour: 'flat' },
      { id: 2, taskId: 3, resourceId: 1, units: 1.0, contour: 'flat' },
      { id: 3, taskId: 6, resourceId: 2, units: 1.0, contour: 'front_loaded' },
      { id: 4, taskId: 7, resourceId: 2, units: 0.5, contour: 'flat' },
      { id: 5, taskId: 8, resourceId: 1, units: 0.75, contour: 'bell' },
      { id: 6, taskId: 10, resourceId: 3, units: 1.0, contour: 'flat' },
      { id: 7, taskId: 11, resourceId: 3, units: 0.5, contour: 'flat' },
      { id: 8, taskId: 11, resourceId: 4, units: 1.0, contour: 'flat' },
    ],
  };
  return scheduleProject(base).project;
}

export function addWorkingDaysToDate(
  startIso: string,
  workingDays: number,
  holidays: string[],
  workingWeekdays: number[] = [1, 2, 3, 4, 5]
): Date {
  const holidaySet = new Set(holidays);
  const activeDays = new Set(workingWeekdays.length > 0 ? workingWeekdays : [1, 2, 3, 4, 5]);
  const d = new Date(`${startIso}T09:00:00`);
  let remaining = Math.max(0, Math.round(workingDays));
  let guard = 0;
  while (remaining > 0 && guard < 3650) {
    d.setDate(d.getDate() + 1);
    const iso = d.toISOString().slice(0, 10);
    if (activeDays.has(d.getDay()) && !holidaySet.has(iso)) {
      remaining -= 1;
    }
    guard += 1;
  }
  return d;
}

export function fmtShortDate(
  startIso: string,
  workingDayOffset: number,
  holidays: string[],
  workingWeekdays: number[] = [1, 2, 3, 4, 5]
): string {
  const d = addWorkingDaysToDate(startIso, workingDayOffset, holidays, workingWeekdays);
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

export function dateToWorkingDayOffset(
  startIso: string,
  targetIso: string,
  holidays: string[],
  workingWeekdays: number[] = [1, 2, 3, 4, 5]
): number {
  const holidaySet = new Set(holidays);
  const activeDays = new Set(workingWeekdays.length > 0 ? workingWeekdays : [1, 2, 3, 4, 5]);
  const start = new Date(`${startIso}T09:00:00`);
  const target = new Date(`${targetIso}T09:00:00`);
  if (Number.isNaN(start.getTime()) || Number.isNaN(target.getTime()) || target <= start) {
    return 0;
  }
  let offset = 0;
  const cursor = new Date(start);
  let guard = 0;
  while (cursor < target && guard < 3650) {
    cursor.setDate(cursor.getDate() + 1);
    const iso = cursor.toISOString().slice(0, 10);
    if (activeDays.has(cursor.getDay()) && !holidaySet.has(iso)) {
      offset += 1;
    }
    guard += 1;
  }
  return offset;
}

export function scheduleProject(input: ProjectData, hoursPerDay = 8): ScheduleSummary {
  const tasks: TaskItem[] = input.tasks.map((t) => ({
    ...t,
    dependencies: t.dependencies.map((d) => ({ ...d })),
    summary: false,
  }));

  // 1. WBS numbering & summary detection
  const counters: number[] = [];
  const stack: TaskItem[] = [];
  const childrenMap = new Map<number, number[]>();

  for (const task of tasks) {
    const level = Math.max(0, task.outlineLevel);
    while (counters.length > level + 1) counters.pop();
    while (counters.length < level + 1) counters.push(0);
    counters[level] += 1;
    task.wbs = counters.join('.');

    while (stack.length > 0 && stack[stack.length - 1].outlineLevel >= level) {
      stack.pop();
    }
    if (stack.length > 0) {
      const parent = stack[stack.length - 1];
      parent.summary = true;
      const list = childrenMap.get(parent.id) ?? [];
      list.push(task.id);
      childrenMap.set(parent.id, list);
    }
    stack.push(task);
  }

  const taskMap = new Map<number, TaskItem>(tasks.map((t) => [t.id, t]));
  const leaves = tasks.filter((t) => !t.summary);

  // Topological sort
  const indeg = new Map<number, number>(leaves.map((t) => [t.id, 0]));
  const adj = new Map<number, number[]>();
  const succs = new Map<number, Array<{ task: TaskItem; predId: number; linkType: string; lagDays: number }>>();

  for (const task of leaves) {
    for (const dep of task.dependencies) {
      const pred = taskMap.get(dep.predecessorId);
      if (pred && !pred.summary && pred.id !== task.id) {
        indeg.set(task.id, (indeg.get(task.id) ?? 0) + 1);
        const list = adj.get(pred.id) ?? [];
        list.push(task.id);
        adj.set(pred.id, list);
        const slist = succs.get(pred.id) ?? [];
        slist.push({ task, predId: pred.id, linkType: dep.linkType, lagDays: dep.lagDays });
        succs.set(pred.id, slist);
      }
    }
  }

  const queue: number[] = [];
  indeg.forEach((deg, id) => {
    if (deg === 0) queue.push(id);
  });
  const order: number[] = [];
  while (queue.length > 0) {
    const id = queue.shift()!;
    order.push(id);
    for (const nextId of adj.get(id) ?? []) {
      const d = (indeg.get(nextId) ?? 1) - 1;
      indeg.set(nextId, d);
      if (d === 0) queue.push(nextId);
    }
  }
  const cycleDetected = order.length < leaves.length;
  if (cycleDetected) {
    const seen = new Set(order);
    for (const t of leaves) {
      if (!seen.has(t.id)) order.push(t.id);
    }
  }

  // Forward pass
  for (const id of order) {
    const task = taskMap.get(id)!;
    const dur = task.milestone ? 0 : Math.max(0, task.durationDays);
    let es = 0;

    for (const dep of task.dependencies) {
      const pred = taskMap.get(dep.predecessorId);
      if (!pred || pred.summary) continue;
      let candidate = 0;
      if (dep.linkType === 'FS') candidate = pred.earlyFinishDay + dep.lagDays;
      else if (dep.linkType === 'SS') candidate = pred.earlyStartDay + dep.lagDays;
      else if (dep.linkType === 'FF') candidate = pred.earlyFinishDay + dep.lagDays - dur;
      else candidate = pred.earlyStartDay + dep.lagDays - dur; // SF
      es = Math.max(es, candidate);
    }

    if (task.constraintDate) {
      const cDay = dateToWorkingDayOffset(input.startDate, task.constraintDate, input.holidays);
      if (task.constraintType === 'MSO') es = cDay;
      else if (task.constraintType === 'SNET') es = Math.max(es, cDay);
      else if (task.constraintType === 'FNET') es = Math.max(es, cDay - dur);
      else if (task.constraintType === 'MFO') es = Math.max(0, cDay - dur);
    }

    es += Math.max(0, task.levelingDelayDays);
    task.earlyStartDay = es;
    task.earlyFinishDay = es + dur;

    const assignedUnits = input.assignments
      .filter((a) => a.taskId === task.id)
      .reduce((sum, a) => {
        const res = input.resources.find((r) => r.id === a.resourceId);
        return res?.type === 'work' ? sum + a.units : sum;
      }, 0);
    task.workHours = task.milestone ? 0 : Math.round(dur * hoursPerDay * (assignedUnits || 0));
  }

  const projectFinish = Math.max(0, ...leaves.map((t) => t.earlyFinishDay));

  // Backward pass
  for (let i = order.length - 1; i >= 0; i--) {
    const task = taskMap.get(order[i])!;
    const dur = task.milestone ? 0 : Math.max(0, task.durationDays);
    let lf = projectFinish;

    for (const s of succs.get(task.id) ?? []) {
      let candidate = lf;
      if (s.linkType === 'FS') candidate = s.task.lateStartDay - s.lagDays;
      else if (s.linkType === 'SS') candidate = s.task.lateStartDay - s.lagDays + dur;
      else if (s.linkType === 'FF') candidate = s.task.lateFinishDay - s.lagDays;
      else candidate = s.task.lateFinishDay - s.lagDays + dur;
      lf = Math.min(lf, candidate);
    }

    if (task.constraintDate) {
      const cDay = dateToWorkingDayOffset(input.startDate, task.constraintDate, input.holidays);
      if (task.constraintType === 'MFO') lf = cDay;
      else if (task.constraintType === 'FNLT') lf = Math.min(lf, cDay);
      else if (task.constraintType === 'SNLT') lf = Math.min(lf, cDay + dur);
      else if (task.constraintType === 'MSO') lf = cDay + dur;
    }

    task.lateFinishDay = lf;
    task.lateStartDay = lf - dur;
    task.totalSlackDays = Math.round((task.lateFinishDay - task.earlyFinishDay) * 10) / 10;
    task.critical = task.totalSlackDays <= 0;
    if (task.constraintType === 'ALAP' && task.totalSlackDays > 0) {
      task.earlyStartDay = task.lateStartDay;
      task.earlyFinishDay = task.lateFinishDay;
    }
  }

  // Summary rollups (bottom-up)
  const summaries = tasks.filter((t) => t.summary).sort((a, b) => b.outlineLevel - a.outlineLevel);
  for (const parent of summaries) {
    const kids = (childrenMap.get(parent.id) ?? []).map((cid) => taskMap.get(cid)!).filter(Boolean);
    if (kids.length === 0) continue;
    parent.earlyStartDay = Math.min(...kids.map((k) => k.earlyStartDay));
    parent.earlyFinishDay = Math.max(...kids.map((k) => k.earlyFinishDay));
    parent.lateStartDay = Math.min(...kids.map((k) => k.lateStartDay));
    parent.lateFinishDay = Math.max(...kids.map((k) => k.lateFinishDay));
    parent.durationDays = Math.max(0, parent.earlyFinishDay - parent.earlyStartDay);
    parent.workHours = kids.reduce((s, k) => s + k.workHours, 0);
    const weightSum = kids.reduce((s, k) => s + Math.max(1, k.durationDays), 0);
    parent.percentComplete = Math.round(
      kids.reduce((s, k) => s + k.percentComplete * Math.max(1, k.durationDays), 0) / weightSum
    );
    parent.totalSlackDays = Math.min(...kids.map((k) => k.totalSlackDays));
    parent.critical = kids.some((k) => k.critical);
  }

  // Overallocations
  const map = new Map<string, { resourceId: number; day: number; units: number; taskIds: number[] }>();
  for (const task of leaves) {
    if (task.milestone || task.durationDays <= 0) continue;
    for (const asn of input.assignments) {
      if (asn.taskId !== task.id) continue;
      const res = input.resources.find((r) => r.id === asn.resourceId);
      if (!res || res.type !== 'work') continue;
      for (let d = Math.floor(task.earlyStartDay); d < Math.ceil(task.earlyFinishDay); d++) {
        const key = `${res.id}:${d}`;
        const prev = map.get(key) ?? { resourceId: res.id, day: d, units: 0, taskIds: [] };
        prev.units += asn.units;
        if (!prev.taskIds.includes(task.id)) prev.taskIds.push(task.id);
        map.set(key, prev);
      }
    }
  }

  const overallocations: OverallocationSlot[] = [];
  map.forEach((slot) => {
    const res = input.resources.find((r) => r.id === slot.resourceId);
    if (res && slot.units > res.maxUnits + 1e-6) {
      overallocations.push({
        resourceId: slot.resourceId,
        day: slot.day,
        units: Math.round(slot.units * 100) / 100,
        maxUnits: res.maxUnits,
        taskIds: slot.taskIds,
      });
    }
  });
  overallocations.sort((a, b) => a.day - b.day || a.resourceId - b.resourceId);

  return {
    project: { ...input, tasks },
    totalDays: Math.max(12, Math.ceil(projectFinish) + 3),
    criticalIds: tasks.filter((t) => t.critical).map((t) => t.id),
    overallocations,
    cycleDetected,
  };
}

export interface LevelingStep {
  taskId: number;
  taskName: string;
  oldDelayDays: number;
  newDelayDays: number;
}

export function levelProjectResourcesWithSteps(project: ProjectData): {
  project: ProjectData;
  shifts: number;
  steps: LevelingStep[];
} {
  let working: ProjectData = {
    ...project,
    tasks: project.tasks.map((t) => ({ ...t, dependencies: t.dependencies.map((d) => ({ ...d })) })),
  };
  let shifts = 0;
  const steps: LevelingStep[] = [];

  for (let i = 0; i < 40; i++) {
    const res = scheduleProject(working);
    working = res.project;
    if (res.overallocations.length === 0) break;
    const slot = res.overallocations[0];
    const candidates = slot.taskIds
      .map((id) => working.tasks.find((t) => t.id === id))
      .filter((t): t is TaskItem => Boolean(t && !t.summary && !t.milestone));
    if (candidates.length < 2) break;
    candidates.sort((a, b) => a.priority - b.priority || b.totalSlackDays - a.totalSlackDays || b.id - a.id);
    const victim = candidates[0];
    const oldDelayDays = victim.levelingDelayDays;
    victim.levelingDelayDays += 1;
    steps.push({
      taskId: victim.id,
      taskName: victim.name,
      oldDelayDays,
      newDelayDays: victim.levelingDelayDays,
    });
    shifts += 1;
  }

  return { project: scheduleProject(working).project, shifts, steps };
}

export function levelProjectResources(project: ProjectData): { project: ProjectData; shifts: number } {
  const { project: leveled, shifts } = levelProjectResourcesWithSteps(project);
  return { project: leveled, shifts };
}

const MSP_NS = 'http://schemas.microsoft.com/project';
const MSP_SCHEMA_LOC = 'http://schemas.microsoft.com/project http://schemas.microsoft.com/project/2007/mspdi_pj12.xsd';

const LINK_TO_INT: Record<string, number> = { FF: 0, FS: 1, SF: 2, SS: 3 };
const INT_TO_LINK: Record<number, 'FF' | 'FS' | 'SF' | 'SS'> = { 0: 'FF', 1: 'FS', 2: 'SF', 3: 'SS' };

const CONSTRAINT_TO_INT: Record<string, number> = {
  ASAP: 0,
  ALAP: 1,
  MSO: 2,
  MFO: 3,
  SNET: 4,
  SNLT: 5,
  FNET: 6,
  FNLT: 7,
};
const INT_TO_CONSTRAINT: Record<number, TaskItem['constraintType']> = {
  0: 'ASAP',
  1: 'ALAP',
  2: 'MSO',
  3: 'MFO',
  4: 'SNET',
  5: 'SNLT',
  6: 'FNET',
  7: 'FNLT',
};

const MODE_TO_INT: Record<string, number> = {
  fixed_units: 0,
  fixed_duration: 1,
  fixed_work: 2,
};
const INT_TO_MODE: Record<number, TaskItem['scheduleMode']> = {
  0: 'fixed_units',
  1: 'fixed_duration',
  2: 'fixed_work',
};

const CONTOUR_TO_INT: Record<string, number> = {
  flat: 0,
  back_loaded: 1,
  front_loaded: 2,
  bell: 6,
};
const INT_TO_CONTOUR: Record<number, 'flat' | 'back_loaded' | 'front_loaded' | 'bell'> = {
  0: 'flat',
  1: 'back_loaded',
  2: 'front_loaded',
  6: 'bell',
};

const UNIT_TO_DURATION_FORMAT: Record<string, number> = {
  minutes: 3,
  hours: 5,
  days: 7,
  weeks: 9,
};

function fmtIsoDateTime(d: Date, hour = 9, minute = 0): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  const hh = String(hour).padStart(2, '0');
  const mm = String(minute).padStart(2, '0');
  return `${y}-${m}-${day}T${hh}:${mm}:00`;
}

function fmtIsoDurationFromMinutes(minutes: number): string {
  const total = Math.max(0, Math.round(minutes));
  const hrs = Math.floor(total / 60);
  const mins = total % 60;
  return `PT${hrs}H${mins}M0S`;
}

function parseIsoDurationMinutes(raw: string): number {
  const m = raw.trim().match(/^(-)?P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?$/);
  if (!m) return 0;
  const sign = m[1] ? -1 : 1;
  const days = Number(m[2] || 0);
  const hrs = Number(m[3] || 0);
  const mins = Number(m[4] || 0);
  const secs = Number(m[5] || 0);
  return sign * (days * 1440 + hrs * 60 + mins + (secs >= 30 ? 1 : 0));
}

function fmtHumanDuration(minutes: number, unit: string, hoursPerDay: number, daysPerWeek: number): string {
  const hpd = Math.max(1, hoursPerDay || 8);
  const dpw = Math.max(1, daysPerWeek || 5);
  let val = minutes / (60 * hpd);
  let suffix = 'd';
  if (unit === 'minutes') {
    val = minutes;
    suffix = 'm';
  } else if (unit === 'hours') {
    val = minutes / 60;
    suffix = 'h';
  } else if (unit === 'weeks') {
    val = minutes / (60 * hpd * dpw);
    suffix = 'w';
  }
  const rounded = Math.round(val * 100) / 100;
  const numStr = Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1).replace(/\.0$/, '');
  return `${numStr}${suffix}`;
}

export interface ExportOptions {
  durationUnit?: 'minutes' | 'hours' | 'days' | 'weeks';
  hoursPerDay?: number;
  daysPerWeek?: number;
  workingWeekdays?: number[]; // 0=Sun..6=Sat
  morningStart?: string;
  morningEnd?: string;
  afternoonStart?: string;
  afternoonEnd?: string;
}

const MSP_TEXT_FIELDS: Array<[number, string]> = [
  [188743731, 'Text1'], [188743734, 'Text2'], [188743737, 'Text3'], [188743740, 'Text4'], [188743743, 'Text5'],
  [188743746, 'Text6'], [188743747, 'Text7'], [188743748, 'Text8'], [188743749, 'Text9'], [188743750, 'Text10'],
  ...Array.from({ length: 20 }, (_, i): [number, string] => [188743997 + i, `Text${11 + i}`]),
];
const MSP_NUMBER_FIELDS: Array<[number, string]> = [
  ...Array.from({ length: 5 }, (_, i): [number, string] => [188743767 + i, `Number${1 + i}`]),
  ...Array.from({ length: 15 }, (_, i): [number, string] => [188743982 + i, `Number${6 + i}`]),
];
const MSP_DATE_FIELDS: Array<[number, string]> = Array.from({ length: 10 }, (_, i): [number, string] => [188743945 + i, `Date${1 + i}`]);
const MSP_DURATION_FIELDS: Array<[number, string]> = [
  ...Array.from({ length: 3 }, (_, i): [number, string] => [188743783 + i, `Duration${1 + i}`]),
  ...Array.from({ length: 7 }, (_, i): [number, string] => [188743955 + i, `Duration${4 + i}`]),
];
const MSP_FLAG_FIELDS: Array<[number, string]> = [
  ...Array.from({ length: 10 }, (_, i): [number, string] => [188743752 + i, `Flag${1 + i}`]),
  ...Array.from({ length: 10 }, (_, i): [number, string] => [188743972 + i, `Flag${11 + i}`]),
];
const MSP_FIELD_POOLS: Record<CustomFieldType, Array<[number, string]>> = {
  text: MSP_TEXT_FIELDS,
  number: MSP_NUMBER_FIELDS,
  date: MSP_DATE_FIELDS,
  duration: MSP_DURATION_FIELDS,
  flag: MSP_FLAG_FIELDS,
};
const SUMMARY_TO_MSP_ROLLUP: Record<SummaryRowAction, [number, number]> = {
  none: [0, 0],
  formula: [2, 0],
  sum: [1, 3],
  average: [1, 4],
  min: [1, 1],
  max: [1, 0],
  count: [1, 2],
  any_yes: [1, 0],
  all_yes: [1, 1],
};

function encodeCfPi(customFields: CustomFieldDef[]): string {
  const payload = customFields.slice(0, MAX_CUSTOM_FIELDS).map((cf) => ({
    id: cf.fieldId,
    name: cf.name,
    type: cf.fieldType,
    summary: cf.summaryAction ?? 'none',
    formula: cf.formula,
  }));
  const bytes = new TextEncoder().encode(JSON.stringify(payload));
  let bin = '';
  for (let i = 0; i < bytes.length; i += 1) bin += String.fromCharCode(bytes[i]);
  return btoa(bin);
}

function decodeCfPi(xmlText: string): CustomFieldDef[] {
  const m = xmlText.match(/<\?ganttpath-custom-fields\s+([A-Za-z0-9+/=\s]+)\?>/);
  if (!m) return [];
  try {
    const bin = atob(m[1].replace(/\s+/g, ''));
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i += 1) bytes[i] = bin.charCodeAt(i);
    const data = JSON.parse(new TextDecoder().decode(bytes));
    if (!Array.isArray(data)) return [];
    const validTypes: CustomFieldType[] = ['date', 'duration', 'text', 'flag', 'number'];
    const validActions: SummaryRowAction[] = ['none', 'formula', 'sum', 'average', 'min', 'max', 'count', 'any_yes', 'all_yes'];
    const out: CustomFieldDef[] = [];
    for (const item of data) {
      if (out.length >= MAX_CUSTOM_FIELDS || !item || typeof item !== 'object') break;
      const fid = String(item.id ?? '').trim();
      const fname = String(item.name ?? '').trim();
      if (!fid || !fname) continue;
      const ftRaw = String(item.type ?? 'text').trim().toLowerCase() as CustomFieldType;
      const saRaw = String(item.summary ?? 'none').trim().toLowerCase() as SummaryRowAction;
      out.push({
        fieldId: fid,
        name: fname,
        fieldType: validTypes.includes(ftRaw) ? ftRaw : 'text',
        summaryAction: validActions.includes(saRaw) ? saRaw : 'none',
        formula: String(item.formula ?? ''),
      });
    }
    return out;
  } catch {
    return [];
  }
}

export function exportProjectToMspXml(project: ProjectData, opts: ExportOptions = {}): string {
  const cleanXml = (s: string) => s.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, '');
  const esc = (s: string) =>
    cleanXml(s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');

  const hpd = Math.max(1, opts.hoursPerDay ?? 8);
  const minsPerDay = Math.round(hpd * 60);
  const workingWeekdays = opts.workingWeekdays?.length ? opts.workingWeekdays : [1, 2, 3, 4, 5];
  const dpw = Math.max(1, opts.daysPerWeek ?? workingWeekdays.length);
  const minsPerWeek = minsPerDay * dpw;
  const durFmt = UNIT_TO_DURATION_FORMAT[opts.durationUnit ?? 'days'] ?? 7;
  const mStart = (opts.morningStart ?? '09:00').length === 5 ? `${opts.morningStart ?? '09:00'}:00` : opts.morningStart ?? '09:00:00';
  const mEnd = (opts.morningEnd ?? '12:00').length === 5 ? `${opts.morningEnd ?? '12:00'}:00` : opts.morningEnd ?? '12:00:00';
  const aStart = (opts.afternoonStart ?? '13:00').length === 5 ? `${opts.afternoonStart ?? '13:00'}:00` : opts.afternoonStart ?? '13:00:00';
  const aEnd = (opts.afternoonEnd ?? '18:00').length === 5 ? `${opts.afternoonEnd ?? '18:00'}:00` : opts.afternoonEnd ?? '18:00:00';

  const scheduled = scheduleProject(project, hpd).project;
  const nowStr = fmtIsoDateTime(new Date(), new Date().getHours(), new Date().getMinutes());
  const maxFinishDay = Math.max(0, ...scheduled.tasks.map((t) => t.earlyFinishDay));
  const startDt = addWorkingDaysToDate(scheduled.startDate, 0, scheduled.holidays, workingWeekdays);
  const finishDt = addWorkingDaysToDate(scheduled.startDate, maxFinishDay, scheduled.holidays, workingWeekdays);
  const statusDt = addWorkingDaysToDate(scheduled.startDate, scheduled.statusDateDay || 0, scheduled.holidays, workingWeekdays);

  // Allocate valid MS Project Task Custom Field IDs (up to 30)
  const usedCfIds = new Set<number>();
  const allocatedCfs: Array<{ cf: CustomFieldDef; fieldId: number; fieldName: string; mspType: CustomFieldType }> = [];
  for (const cf of (scheduled.customFields ?? []).slice(0, MAX_CUSTOM_FIELDS)) {
    let pick: [number, string, CustomFieldType] | null = null;
    for (const [fid, fname] of MSP_FIELD_POOLS[cf.fieldType] ?? MSP_TEXT_FIELDS) {
      if (!usedCfIds.has(fid)) { pick = [fid, fname, cf.fieldType]; break; }
    }
    if (!pick) {
      for (const [fid, fname] of MSP_TEXT_FIELDS) {
        if (!usedCfIds.has(fid)) { pick = [fid, fname, 'text']; break; }
      }
    }
    if (pick) {
      usedCfIds.add(pick[0]);
      allocatedCfs.push({ cf, fieldId: pick[0], fieldName: pick[1], mspType: pick[2] });
    }
  }

  const lines = [
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
    ...(scheduled.customFields && scheduled.customFields.length > 0
      ? [`<?ganttpath-custom-fields ${encodeCfPi(scheduled.customFields)}?>`]
      : []),
    `<Project xmlns="${MSP_NS}" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="${MSP_SCHEMA_LOC}">`,
    '  <SaveVersion>12</SaveVersion>',
    `  <Name>${esc(scheduled.title)}.xml</Name>`,
    `  <Title>${esc(scheduled.title)}</Title>`,
    ...(scheduled.company ? [`  <Company>${esc(scheduled.company)}</Company>`] : []),
    ...(scheduled.author ? [`  <Author>${esc(scheduled.author)}</Author>`] : []),
    `  <CreationDate>${nowStr}</CreationDate>`,
    `  <LastSaved>${nowStr}</LastSaved>`,
    '  <ScheduleFromStart>1</ScheduleFromStart>',
    `  <StartDate>${fmtIsoDateTime(startDt, 9, 0)}</StartDate>`,
    `  <FinishDate>${fmtIsoDateTime(finishDt, 18, 0)}</FinishDate>`,
    '  <FYStartDate>1</FYStartDate>',
    '  <CriticalSlackLimit>0</CriticalSlackLimit>',
    '  <CurrencyDigits>2</CurrencyDigits>',
    '  <CurrencySymbol>$</CurrencySymbol>',
    '  <CalendarUID>1</CalendarUID>',
    `  <DefaultStartTime>${mStart}</DefaultStartTime>`,
    `  <DefaultFinishTime>${aEnd}</DefaultFinishTime>`,
    `  <MinutesPerDay>${minsPerDay}</MinutesPerDay>`,
    `  <MinutesPerWeek>${minsPerWeek}</MinutesPerWeek>`,
    '  <DaysPerMonth>20</DaysPerMonth>',
    '  <DefaultTaskType>1</DefaultTaskType>',
    `  <DurationFormat>${durFmt}</DurationFormat>`,
    '  <WorkFormat>2</WorkFormat>',
    '  <EditableActualCosts>0</EditableActualCosts>',
    '  <HonorConstraints>0</HonorConstraints>',
    ...(scheduled.statusDateDay ? [`  <StatusDate>${fmtIsoDateTime(statusDt, 9, 0)}</StatusDate>`] : []),
  ];

  if (allocatedCfs.length > 0) {
    lines.push('  <ExtendedAttributes>');
    for (const entry of allocatedCfs) {
      const [calcType, rollupType] = SUMMARY_TO_MSP_ROLLUP[entry.cf.summaryAction ?? 'none'] ?? [0, 0];
      lines.push(
        '    <ExtendedAttribute>',
        `      <FieldID>${entry.fieldId}</FieldID>`,
        `      <FieldName>${entry.fieldName}</FieldName>`,
        `      <Alias>${esc(entry.cf.name)}</Alias>`,
        `      <RollupType>${rollupType}</RollupType>`,
        `      <CalculationType>${calcType}</CalculationType>`,
        '    </ExtendedAttribute>'
      );
    }
    lines.push('  </ExtendedAttributes>');
  }

  lines.push(
    '  <Calendars>',
    '    <Calendar>',
    '      <UID>1</UID>',
    '      <Name>Standard</Name>',
    '      <IsBaseCalendar>1</IsBaseCalendar>',
    '      <BaseCalendarUID>-1</BaseCalendarUID>',
    '      <WeekDays>'
  );

  // MSPDI DayType: 1=Sun, 2=Mon .. 7=Sat
  const activeSet = new Set(workingWeekdays);
  for (let jsDay = 0; jsDay <= 6; jsDay += 1) {
    const isWorking = activeSet.has(jsDay);
    lines.push('        <WeekDay>');
    lines.push(`          <DayType>${jsDay + 1}</DayType>`);
    lines.push(`          <DayWorking>${isWorking ? 1 : 0}</DayWorking>`);
    if (isWorking) {
      lines.push('          <WorkingTimes>');
      lines.push(`            <WorkingTime><FromTime>${mStart}</FromTime><ToTime>${mEnd}</ToTime></WorkingTime>`);
      lines.push(`            <WorkingTime><FromTime>${aStart}</FromTime><ToTime>${aEnd}</ToTime></WorkingTime>`);
      lines.push('          </WorkingTimes>');
    }
    lines.push('        </WeekDay>');
  }
  lines.push('      </WeekDays>');
  if (scheduled.holidays.length > 0) {
    lines.push('      <Exceptions>');
    for (const hol of scheduled.holidays) {
      lines.push(
        '        <Exception>',
        '          <EnteredByOccurrences>0</EnteredByOccurrences>',
        `          <TimePeriod><FromDate>${hol}T00:00:00</FromDate><ToDate>${hol}T23:59:00</ToDate></TimePeriod>`,
        '          <Occurrences>1</Occurrences>',
        '          <Name>Holiday</Name>',
        '          <Type>1</Type>',
        '          <Period>1</Period>',
        '          <DaysOfWeek>0</DaysOfWeek>',
        '          <MonthItem>0</MonthItem>',
        '          <MonthPosition>0</MonthPosition>',
        '          <Month>0</Month>',
        '          <MonthDay>0</MonthDay>',
        '          <DayWorking>0</DayWorking>',
        '        </Exception>'
      );
    }
    lines.push('      </Exceptions>');
  }
  lines.push('    </Calendar>', '  </Calendars>', '  <Tasks>');

  // Synthetic UID 0 project summary task per MSPDI 2007
  const leafTasks = scheduled.tasks.filter((t) => !t.summary && !t.milestone);
  const totalLeafDur = leafTasks.reduce((acc, t) => acc + Math.max(0, t.durationDays), 0);
  const projPct =
    totalLeafDur > 0
      ? Math.round(leafTasks.reduce((acc, t) => acc + t.percentComplete * Math.max(0, t.durationDays), 0) / totalLeafDur)
      : 0;
  const totalWorkMins = leafTasks.reduce((acc, t) => acc + Math.max(0, t.workHours) * 60, 0);
  lines.push(
    '    <Task>',
    '      <UID>0</UID>',
    '      <ID>0</ID>',
    `      <Name>${esc(scheduled.title)}</Name>`,
    '      <Type>1</Type>',
    '      <IsNull>0</IsNull>',
    '      <WBS>0</WBS>',
    '      <OutlineNumber>0</OutlineNumber>',
    '      <OutlineLevel>0</OutlineLevel>',
    '      <Priority>500</Priority>',
    `      <Start>${fmtIsoDateTime(startDt, 9, 0)}</Start>`,
    `      <Finish>${fmtIsoDateTime(finishDt, 18, 0)}</Finish>`,
    `      <Duration>${fmtIsoDurationFromMinutes(maxFinishDay * minsPerDay)}</Duration>`,
    `      <DurationFormat>${durFmt}</DurationFormat>`,
    `      <Work>${fmtIsoDurationFromMinutes(totalWorkMins)}</Work>`,
    '      <EffortDriven>0</EffortDriven>',
    '      <Milestone>0</Milestone>',
    '      <Summary>1</Summary>',
    '      <Critical>1</Critical>',
    `      <PercentComplete>${projPct}</PercentComplete>`,
    '    </Task>'
  );

  // Strict MSPDI 2007 Task child ordering
  const validTaskUids = new Set(scheduled.tasks.filter((tk) => tk.id > 0).map((tk) => tk.id));
  let prevOutlineLevel = 0;
  scheduled.tasks.forEach((t, idx) => {
    const tStart = addWorkingDaysToDate(scheduled.startDate, t.earlyStartDay, scheduled.holidays, workingWeekdays);
    const tFinishRaw = addWorkingDaysToDate(scheduled.startDate, t.earlyFinishDay, scheduled.holidays, workingWeekdays);
    const tFinish = t.milestone ? tStart : tFinishRaw < tStart ? tStart : tFinishRaw;
    const tLateStart = addWorkingDaysToDate(scheduled.startDate, t.lateStartDay, scheduled.holidays, workingWeekdays);
    const tLateFinish = addWorkingDaysToDate(scheduled.startDate, t.lateFinishDay, scheduled.holidays, workingWeekdays);
    const durMins = t.milestone ? 0 : Math.round(t.durationDays * minsPerDay);
    const slackTenths = Math.round(t.totalSlackDays * minsPerDay * 10);
    const mspOutlineLevel = Math.max(1, Math.min(t.outlineLevel + 1, prevOutlineLevel + 1));
    prevOutlineLevel = mspOutlineLevel;
    const tStartIso = fmtIsoDateTime(tStart, 9, 0);
    const tFinishIso = fmtIsoDateTime(tFinish, t.milestone ? 9 : 18, 0);

    lines.push('    <Task>');
    lines.push(`      <UID>${t.id}</UID>`);
    lines.push(`      <ID>${idx + 1}</ID>`);
    lines.push(`      <Name>${esc(t.name)}</Name>`);
    lines.push(`      <Type>${MODE_TO_INT[t.scheduleMode] ?? 1}</Type>`);
    lines.push('      <IsNull>0</IsNull>');
    lines.push(`      <WBS>${esc(t.wbs)}</WBS>`);
    lines.push(`      <OutlineNumber>${esc(t.wbs || String(idx + 1))}</OutlineNumber>`);
    lines.push(`      <OutlineLevel>${mspOutlineLevel}</OutlineLevel>`);
    lines.push(`      <Priority>${Math.max(0, Math.min(1000, Math.round(t.priority)))}</Priority>`);
    lines.push(`      <Start>${tStartIso}</Start>`);
    lines.push(`      <Finish>${tFinishIso}</Finish>`);
    lines.push(`      <Duration>${fmtIsoDurationFromMinutes(durMins)}</Duration>`);
    lines.push(`      <DurationFormat>${durFmt}</DurationFormat>`);
    lines.push(`      <Work>${fmtIsoDurationFromMinutes((t.workHours || 0) * 60)}</Work>`);
    lines.push('      <EffortDriven>0</EffortDriven>');
    lines.push(`      <Milestone>${t.milestone ? 1 : 0}</Milestone>`);
    lines.push(`      <Summary>${t.summary ? 1 : 0}</Summary>`);
    lines.push(`      <Critical>${t.critical ? 1 : 0}</Critical>`);
    lines.push(`      <EarlyStart>${tStartIso}</EarlyStart>`);
    lines.push(`      <EarlyFinish>${tFinishIso}</EarlyFinish>`);
    lines.push(`      <LateStart>${fmtIsoDateTime(tLateStart, 9, 0)}</LateStart>`);
    lines.push(`      <LateFinish>${fmtIsoDateTime(tLateFinish, t.milestone ? 9 : 18, 0)}</LateFinish>`);
    lines.push(`      <FreeSlack>${slackTenths}</FreeSlack>`);
    lines.push(`      <TotalSlack>${slackTenths}</TotalSlack>`);
    lines.push(`      <PercentComplete>${Math.max(0, Math.min(100, Math.round(t.percentComplete)))}</PercentComplete>`);
    lines.push(`      <ConstraintType>${CONSTRAINT_TO_INT[t.constraintType] ?? 0}</ConstraintType>`);
    lines.push('      <CalendarUID>-1</CalendarUID>');
    if (t.constraintType !== 'ASAP' && t.constraintType !== 'ALAP') {
      lines.push(`      <ConstraintDate>${t.constraintDate ? `${t.constraintDate}T09:00:00` : tStartIso}</ConstraintDate>`);
    }
    if (t.deadline) {
      lines.push(`      <Deadline>${t.deadline}T18:00:00</Deadline>`);
    }
    if (t.levelingDelayDays) {
      lines.push(`      <LevelingDelay>${Math.round(t.levelingDelayDays * minsPerDay * 10)}</LevelingDelay>`);
      lines.push(`      <LevelingDelayFormat>${durFmt}</LevelingDelayFormat>`);
    }
    if (t.notes) {
      lines.push(`      <Notes>${esc(t.notes)}</Notes>`);
    }
    for (const d of t.dependencies) {
      if (!validTaskUids.has(d.predecessorId) || d.predecessorId === t.id) continue;
      lines.push('      <PredecessorLink>');
      lines.push(`        <PredecessorUID>${d.predecessorId}</PredecessorUID>`);
      lines.push(`        <Type>${LINK_TO_INT[d.linkType] ?? 1}</Type>`);
      lines.push('        <CrossProject>0</CrossProject>');
      lines.push(`        <LinkLag>${Math.round(d.lagDays * minsPerDay * 10)}</LinkLag>`);
      lines.push(`        <LagFormat>${durFmt}</LagFormat>`);
      lines.push('      </PredecessorLink>');
    }
    // Export computed custom field values as valid MSPDI <ExtendedAttribute> elements
    for (const entry of allocatedCfs) {
      try {
        const rawVal = evaluateCustomField(entry.cf, t, scheduled, undefined, {
          hoursPerDay: hpd,
          daysPerWeek: dpw,
          workingWeekdays,
        });
        if (rawVal === null || rawVal === undefined || rawVal === '') continue;
        const fmtDateOnly = (d: Date) =>
          `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
        const sVal = rawVal instanceof Date ? fmtDateOnly(rawVal) : String(rawVal);
        if (sVal.startsWith('#')) continue;
        let outVal: string | null = null;
        if (entry.mspType === 'flag') {
          outVal = rawVal === true || /^(1|true|yes|y)$/i.test(sVal.trim()) ? '1' : '0';
        } else if (entry.mspType === 'date') {
          const iso = rawVal instanceof Date ? fmtDateOnly(rawVal) : sVal.trim().slice(0, 10);
          outVal = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? `${iso}T09:00:00` : null;
        } else if (entry.mspType === 'duration') {
          outVal =
            typeof rawVal === 'number'
              ? fmtIsoDurationFromMinutes(Math.max(0, Math.round(rawVal)))
              : /^PT/i.test(sVal)
                ? sVal
                : fmtIsoDurationFromMinutes(parseIsoDurationMinutes(sVal));
        } else if (entry.mspType === 'number') {
          const n = Number(rawVal);
          outVal = Number.isFinite(n) ? (Number.isInteger(n) ? String(n) : String(Number(n.toFixed(6)))) : null;
        } else {
          outVal = sVal;
        }
        if (outVal === null) continue;
        lines.push('      <ExtendedAttribute>');
        lines.push(`        <FieldID>${entry.fieldId}</FieldID>`);
        lines.push(`        <Value>${esc(outVal)}</Value>`);
        if (entry.mspType === 'duration') {
          lines.push(`        <DurationFormat>${durFmt}</DurationFormat>`);
        }
        lines.push('      </ExtendedAttribute>');
      } catch {
        // Skip errored formula values cleanly
      }
    }
    // Export saved Baselines (slots 0..9)
    if (scheduled.baselines) {
      for (const slotKey of Object.keys(scheduled.baselines).sort((a, b) => Number(a) - Number(b))) {
        const slot = Number(slotKey);
        const snap = scheduled.baselines[slot]?.tasks?.[t.id];
        if (!snap) continue;
        const bStart = addWorkingDaysToDate(scheduled.startDate, snap.startDay, scheduled.holidays, workingWeekdays);
        const bFinish = addWorkingDaysToDate(scheduled.startDate, snap.finishDay, scheduled.holidays, workingWeekdays);
        lines.push('      <Baseline>');
        lines.push(`        <Number>${slot}</Number>`);
        lines.push(`        <Start>${fmtIsoDateTime(bStart, 9, 0)}</Start>`);
        lines.push(`        <Finish>${fmtIsoDateTime(bFinish, 18, 0)}</Finish>`);
        lines.push(`        <Duration>${fmtIsoDurationFromMinutes(snap.durationDays * minsPerDay)}</Duration>`);
        lines.push(`        <DurationFormat>${durFmt}</DurationFormat>`);
        lines.push('      </Baseline>');
      }
    }
    lines.push('    </Task>');
  });

  lines.push('  </Tasks>', '  <Resources>');
  const validResUids = new Set(scheduled.resources.filter((r) => r.id > 0).map((r) => r.id));
  scheduled.resources.forEach((r, idx) => {
    lines.push('    <Resource>');
    lines.push(`      <UID>${r.id}</UID>`);
    lines.push(`      <ID>${idx + 1}</ID>`);
    lines.push(`      <Name>${esc(r.name)}</Name>`);
    lines.push(`      <Type>${r.type === 'material' ? 0 : r.type === 'cost' ? 2 : 1}</Type>`);
    lines.push('      <IsNull>0</IsNull>');
    if (r.initials) lines.push(`      <Initials>${esc(r.initials)}</Initials>`);
    if (r.group) lines.push(`      <Group>${esc(r.group)}</Group>`);
    if (r.email) lines.push(`      <EmailAddress>${esc(r.email)}</EmailAddress>`);
    lines.push(`      <MaxUnits>${r.maxUnits.toFixed(2)}</MaxUnits>`);
    lines.push(`      <StandardRate>${r.standardRate.toFixed(2)}</StandardRate>`);
    lines.push('      <StandardRateFormat>2</StandardRateFormat>');
    lines.push(`      <OvertimeRate>${r.overtimeRate.toFixed(2)}</OvertimeRate>`);
    lines.push('      <OvertimeRateFormat>2</OvertimeRateFormat>');
    lines.push('      <CalendarUID>1</CalendarUID>');
    lines.push('    </Resource>');
  });

  lines.push('  </Resources>', '  <Assignments>');
  scheduled.assignments.forEach((a) => {
    if (!validTaskUids.has(a.taskId) || !validResUids.has(a.resourceId)) return;
    lines.push('    <Assignment>');
    lines.push(`      <UID>${a.id}</UID>`);
    lines.push(`      <TaskUID>${a.taskId}</TaskUID>`);
    lines.push(`      <ResourceUID>${a.resourceId}</ResourceUID>`);
    lines.push(`      <Units>${a.units.toFixed(2)}</Units>`);
    lines.push(`      <WorkContour>${CONTOUR_TO_INT[a.contour] ?? 0}</WorkContour>`);
    lines.push('    </Assignment>');
  });
  lines.push('  </Assignments>');
  lines.push('</Project>');
  return lines.join('\n');
}

export function exportProjectToCsv(project: ProjectData, opts: ExportOptions = {}): string {
  const hpd = Math.max(1, opts.hoursPerDay ?? 8);
  const dpw = Math.max(1, opts.daysPerWeek ?? 5);
  const unit = opts.durationUnit ?? 'days';
  const workingWeekdays = opts.workingWeekdays?.length ? opts.workingWeekdays : [1, 2, 3, 4, 5];
  const minsPerDay = hpd * 60;

  const escCsv = (v: string | number) => {
    const s = String(v);
    return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };

  const resNameById = new Map(project.resources.map((r) => [r.id, r.name]));
  const fmtDate = (dayOffset: number) =>
    fmtIsoDateTime(addWorkingDaysToDate(project.startDate, dayOffset, project.holidays, workingWeekdays), 9, 0).slice(0, 10);

  interface CsvCol {
    header: string;
    get: (t: TaskItem) => string;
    isBool?: boolean;
  }

  const columns: CsvCol[] = [
    { header: 'ID', get: (t) => String(t.id) },
    { header: 'WBS', get: (t) => t.wbs },
    { header: 'Task Name', get: (t) => t.name },
    { header: 'Outline Level', get: (t) => String(t.outlineLevel) },
    { header: 'Duration', get: (t) => fmtHumanDuration((t.milestone ? 0 : t.durationDays) * minsPerDay, unit, hpd, dpw) },
    { header: 'Duration Days', get: (t) => String(t.milestone ? 0 : t.durationDays) },
    { header: '% Complete', get: (t) => String(t.percentComplete) },
    {
      header: 'Predecessors',
      get: (t) =>
        t.dependencies
          .map((d) => `${d.predecessorId}${d.linkType}${d.lagDays ? `${d.lagDays > 0 ? '+' : ''}${d.lagDays}d` : ''}`)
          .join('; '),
    },
    { header: 'Start', get: (t) => fmtDate(t.earlyStartDay) },
    { header: 'Finish', get: (t) => fmtDate(t.earlyFinishDay) },
    { header: 'Late Start', get: (t) => fmtDate(t.lateStartDay) },
    { header: 'Late Finish', get: (t) => fmtDate(t.lateFinishDay) },
    { header: 'Total Slack', get: (t) => fmtHumanDuration(t.totalSlackDays * minsPerDay, unit, hpd, dpw) },
    { header: 'Priority', get: (t) => String(t.priority) },
    {
      header: 'Resources',
      get: (t) =>
        project.assignments
          .filter((a) => a.taskId === t.id)
          .map((a) => {
            const name = resNameById.get(a.resourceId);
            if (!name) return '';
            const pct = Math.round(a.units * 100);
            return pct !== 100 ? `${name} (${pct}%)` : name;
          })
          .filter(Boolean)
          .join(', '),
    },
    { header: 'Work Hours', get: (t) => (t.workHours ? String(Math.round(t.workHours * 100) / 100) : '') },
    { header: 'Constraint', get: (t) => formatConstraintLabel(t.constraintType) },
    { header: 'Constraint Date', get: (t) => t.constraintDate ?? '' },
    { header: 'Deadline', get: (t) => t.deadline ?? '' },
    { header: 'Schedule Mode', get: (t) => t.scheduleMode.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()) },
    { header: 'Milestone', get: (t) => (t.milestone ? 'Yes' : ''), isBool: true },
    { header: 'Summary', get: (t) => (t.summary ? 'Yes' : ''), isBool: true },
    { header: 'Critical', get: (t) => (t.critical ? 'Yes' : ''), isBool: true },
    {
      header: 'Leveling Delay',
      get: (t) => (t.levelingDelayDays ? fmtHumanDuration(t.levelingDelayDays * minsPerDay, unit, hpd, dpw) : ''),
    },
    {
      header: 'Baseline Start',
      get: (t) => (t.baselineStartDay !== undefined ? fmtDate(t.baselineStartDay) : ''),
    },
    {
      header: 'Baseline Finish',
      get: (t) => (t.baselineFinishDay !== undefined ? fmtDate(t.baselineFinishDay) : ''),
    },
    { header: 'Notes', get: (t) => t.notes.trim() },
  ];

  for (const cf of project.customFields ?? []) {
    columns.push({
      header: cf.name,
      get: (t) =>
        evaluateAndFormatCustomField(cf, t, project, unit, hpd, dpw, workingWeekdays),
    });
  }

  // Keep every exposable column that has at least one populated value
  const activeCols = columns.filter((col) => project.tasks.some((t) => col.get(t).trim() !== ''));

  const headerRow = activeCols.map((c) => escCsv(c.header)).join(',');
  const dataRows = project.tasks.map((t) =>
    activeCols
      .map((c) => {
        const val = c.get(t);
        return escCsv(c.isBool && val === '' ? 'No' : val);
      })
      .join(',')
  );

  return [headerRow, ...dataRows].join('\n');
}

export function importMspXmlToProject(xmlText: string): ProjectData | null {
  const doc = new DOMParser().parseFromString(xmlText, 'text/xml');
  if (doc.querySelector('parsererror')) return null;

  // Namespace-agnostic child lookup (handles both default MSPDI namespace and unnamespaced XML)
  const getDirectChild = (parent: Element, localName: string): Element | null => {
    for (const child of Array.from(parent.children)) {
      const name = child.localName || child.tagName.split(':').pop() || '';
      if (name === localName) return child;
    }
    return null;
  };
  const getDirectChildren = (parent: Element, localName: string): Element[] =>
    Array.from(parent.children).filter((c) => (c.localName || c.tagName.split(':').pop() || '') === localName);
  const getText = (parent: Element, localName: string) =>
    getDirectChild(parent, localName)?.textContent?.trim() ?? '';

  const root = doc.documentElement;
  const minsPerDay = Math.max(60, Number(getText(root, 'MinutesPerDay') || '480'));
  const hoursPerDay = minsPerDay / 60;
  const title = getText(root, 'Title') || getText(root, 'Name').replace(/\.xml$/i, '') || 'Imported Project';
  const startRaw = getText(root, 'StartDate').slice(0, 10) || '2026-01-05';
  const holidays: string[] = [];

  // Parse Calendars (both MSPDI 2007 <Exceptions><Exception> and legacy <WeekDay><DayType>0</DayType>)
  const calsEl = getDirectChild(root, 'Calendars');
  if (calsEl) {
    for (const cEl of getDirectChildren(calsEl, 'Calendar')) {
      const wdaysEl = getDirectChild(cEl, 'WeekDays');
      if (wdaysEl) {
        for (const wd of getDirectChildren(wdaysEl, 'WeekDay')) {
          if (getText(wd, 'DayType') === '0' && getText(wd, 'DayWorking') === '0') {
            const tp = getDirectChild(wd, 'TimePeriod');
            const dStr = tp ? getText(tp, 'FromDate').slice(0, 10) : '';
            if (dStr && !holidays.includes(dStr)) holidays.push(dStr);
          }
        }
      }
      const excsEl = getDirectChild(cEl, 'Exceptions');
      if (excsEl) {
        for (const ex of getDirectChildren(excsEl, 'Exception')) {
          if (getText(ex, 'DayWorking') === '1') continue;
          const tp = getDirectChild(ex, 'TimePeriod');
          const dStr = tp ? getText(tp, 'FromDate').slice(0, 10) : '';
          if (dStr && !holidays.includes(dStr)) holidays.push(dStr);
        }
      }
    }
  }

  const tasks: TaskItem[] = [];
  const tasksEl = getDirectChild(root, 'Tasks');
  if (tasksEl) {
    for (const el of getDirectChildren(tasksEl, 'Task')) {
      const uid = Number(getText(el, 'UID'));
      if (!uid) continue; // skip synthetic UID 0 summary task
      const durMins = parseIsoDurationMinutes(getText(el, 'Duration') || 'PT8H0M0S');
      const durationDays = Math.round((durMins / minsPerDay) * 100) / 100;
      const deps = getDirectChildren(el, 'PredecessorLink')
        .map((pl) => ({
          predecessorId: Number(getText(pl, 'PredecessorUID')),
          linkType: INT_TO_LINK[Number(getText(pl, 'Type') || '1')] ?? 'FS',
          lagDays: Math.round((Number(getText(pl, 'LinkLag') || '0') / (minsPerDay * 10)) * 100) / 100,
        }))
        .filter((d) => d.predecessorId > 0);
      const lvlDelayTenths = Number(getText(el, 'LevelingDelay') || '0');
      const workMins = parseIsoDurationMinutes(getText(el, 'Work') || '');
      tasks.push({
        id: uid,
        name: getText(el, 'Name') || `Task ${uid}`,
        durationDays,
        percentComplete: Number(getText(el, 'PercentComplete') || '0'),
        outlineLevel: Math.max(0, Number(getText(el, 'OutlineLevel') || '1') - 1),
        milestone: getText(el, 'Milestone') === '1',
        summary: getText(el, 'Summary') === '1',
        scheduleMode: INT_TO_MODE[Number(getText(el, 'Type') || '1')] ?? 'fixed_duration',
        constraintType: INT_TO_CONSTRAINT[Number(getText(el, 'ConstraintType') || '0')] ?? 'ASAP',
        constraintDate: getText(el, 'ConstraintDate').slice(0, 10) || undefined,
        deadline: getText(el, 'Deadline').slice(0, 10) || undefined,
        priority: Number(getText(el, 'Priority') || '500'),
        notes: getText(el, 'Notes'),
        dependencies: deps,
        levelingDelayDays: lvlDelayTenths ? Math.round((lvlDelayTenths / (minsPerDay * 10)) * 100) / 100 : 0,
        wbs: getText(el, 'WBS'),
        earlyStartDay: 0,
        earlyFinishDay: 0,
        lateStartDay: 0,
        lateFinishDay: 0,
        totalSlackDays: 0,
        critical: false,
        missedDeadline: false,
        workHours: workMins ? Math.round((workMins / 60) * 100) / 100 : 0,
      });
    }
  }

  const resEl = getDirectChild(root, 'Resources');
  const resources = resEl
    ? getDirectChildren(resEl, 'Resource')
        .map((el) => {
          const uid = Number(getText(el, 'UID'));
          if (!uid) return null;
          const tInt = Number(getText(el, 'Type') || '1');
          return {
            id: uid,
            name: getText(el, 'Name') || `Resource ${uid}`,
            initials: getText(el, 'Initials'),
            type: (tInt === 0 ? 'material' : tInt === 2 ? 'cost' : 'work') as 'work' | 'material' | 'cost',
            maxUnits: Number(getText(el, 'MaxUnits') || '1'),
            standardRate: Number(getText(el, 'StandardRate') || '0'),
            overtimeRate: Number(getText(el, 'OvertimeRate') || '0'),
            group: getText(el, 'Group'),
            email: getText(el, 'EmailAddress'),
          };
        })
        .filter((r): r is NonNullable<typeof r> => r !== null)
    : [];

  const asnEl = getDirectChild(root, 'Assignments');
  const assignments = asnEl
    ? getDirectChildren(asnEl, 'Assignment')
        .map((el, i) => ({
          id: Number(getText(el, 'UID')) || i + 1,
          taskId: Number(getText(el, 'TaskUID')),
          resourceId: Number(getText(el, 'ResourceUID')),
          units: Number(getText(el, 'Units') || '1'),
          contour: INT_TO_CONTOUR[Number(getText(el, 'WorkContour') || '0')] ?? 'flat',
        }))
        .filter((a) => a.taskId > 0 && a.resourceId > 0)
    : [];

  const piCustomFields = decodeCfPi(xmlText);
  const cfsEl = getDirectChild(root, 'GanttPathCustomFields');
  let customFields: CustomFieldDef[] = piCustomFields;
  if (customFields.length === 0 && cfsEl) {
    for (const el of getDirectChildren(cfsEl, 'CustomField')) {
      if (customFields.length >= MAX_CUSTOM_FIELDS) break;
      const fid = (el.getAttribute('id') ?? '').trim();
      const fname = (el.getAttribute('name') ?? '').trim();
      const ftypeRaw = (el.getAttribute('type') ?? 'text').trim().toLowerCase();
      if (!fid || !fname) continue;
      const validTypes: CustomFieldType[] = ['date', 'duration', 'text', 'flag', 'number'];
      const fieldType: CustomFieldType = validTypes.includes(ftypeRaw as CustomFieldType)
        ? (ftypeRaw as CustomFieldType)
        : 'text';
      const sactRaw = (el.getAttribute('summary') ?? 'none').trim().toLowerCase();
      const validActions: SummaryRowAction[] = [
        'none', 'formula', 'sum', 'average', 'min', 'max', 'count', 'any_yes', 'all_yes',
      ];
      const summaryAction: SummaryRowAction = validActions.includes(sactRaw as SummaryRowAction)
        ? (sactRaw as SummaryRowAction)
        : 'none';
      const formula = getDirectChild(el, 'Formula')?.textContent ?? '';
      customFields.push({ fieldId: fid, name: fname, fieldType, formula, summaryAction });
    }
  }

  return scheduleProject(
    {
      title,
      author: getText(root, 'Author'),
      company: getText(root, 'Company'),
      startDate: startRaw,
      statusDateDay: 0,
      holidays,
      tasks,
      resources,
      assignments,
      ...(customFields.length ? { customFields } : {}),
      nextTaskId: Math.max(0, ...tasks.map((t) => t.id)) + 1,
      nextResourceId: Math.max(0, ...resources.map((r) => r.id)) + 1,
      nextAssignmentId: Math.max(0, ...assignments.map((a) => a.id)) + 1,
    },
    hoursPerDay
  ).project;
}
