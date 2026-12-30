import type { ProjectData, TaskItem } from './types';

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
    author: 'GanttRight Team',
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

export function levelProjectResources(project: ProjectData): { project: ProjectData; shifts: number } {
  let working: ProjectData = {
    ...project,
    tasks: project.tasks.map((t) => ({ ...t, dependencies: t.dependencies.map((d) => ({ ...d })) })),
  };
  let shifts = 0;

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
    candidates[0].levelingDelayDays += 1;
    shifts += 1;
  }

  return { project: scheduleProject(working).project, shifts };
}

export function exportProjectToMspXml(project: ProjectData): string {
  const esc = (s: string) =>
    s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const linkMap: Record<string, number> = { FF: 0, FS: 1, SF: 2, SS: 3 };
  const lines = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<Project xmlns="http://schemas.microsoft.com/project">',
    `  <Title>${esc(project.title)}</Title>`,
    `  <Author>${esc(project.author)}</Author>`,
    `  <StartDate>${project.startDate}T09:00:00</StartDate>`,
    '  <MinutesPerDay>480</MinutesPerDay>',
    '  <Tasks>',
  ];
  project.tasks.forEach((t, idx) => {
    lines.push('    <Task>');
    lines.push(`      <UID>${t.id}</UID>`);
    lines.push(`      <ID>${idx + 1}</ID>`);
    lines.push(`      <Name>${esc(t.name)}</Name>`);
    lines.push(`      <OutlineLevel>${t.outlineLevel + 1}</OutlineLevel>`);
    lines.push(`      <WBS>${t.wbs}</WBS>`);
    lines.push(`      <Duration>PT${Math.round(t.durationDays * 8)}H0M0S</Duration>`);
    lines.push(`      <Milestone>${t.milestone ? 1 : 0}</Milestone>`);
    lines.push(`      <Summary>${t.summary ? 1 : 0}</Summary>`);
    lines.push(`      <PercentComplete>${t.percentComplete}</PercentComplete>`);
    lines.push(`      <Critical>${t.critical ? 1 : 0}</Critical>`);
    for (const d of t.dependencies) {
      lines.push('      <PredecessorLink>');
      lines.push(`        <PredecessorUID>${d.predecessorId}</PredecessorUID>`);
      lines.push(`        <Type>${linkMap[d.linkType] ?? 1}</Type>`);
      lines.push(`        <LinkLag>${Math.round(d.lagDays * 4800)}</LinkLag>`);
      lines.push('      </PredecessorLink>');
    }
    lines.push('    </Task>');
  });
  lines.push('  </Tasks>', '  <Resources>');
  project.resources.forEach((r) => {
    lines.push('    <Resource>');
    lines.push(`      <UID>${r.id}</UID>`);
    lines.push(`      <Name>${esc(r.name)}</Name>`);
    lines.push(`      <Initials>${esc(r.initials)}</Initials>`);
    lines.push(`      <Type>${r.type === 'material' ? 0 : r.type === 'cost' ? 2 : 1}</Type>`);
    lines.push(`      <MaxUnits>${r.maxUnits.toFixed(2)}</MaxUnits>`);
    lines.push(`      <StandardRate>${r.standardRate.toFixed(2)}</StandardRate>`);
    lines.push('    </Resource>');
  });
  lines.push('  </Resources>', '  <Assignments>');
  project.assignments.forEach((a) => {
    lines.push('    <Assignment>');
    lines.push(`      <UID>${a.id}</UID>`);
    lines.push(`      <TaskUID>${a.taskId}</TaskUID>`);
    lines.push(`      <ResourceUID>${a.resourceId}</ResourceUID>`);
    lines.push(`      <Units>${a.units.toFixed(2)}</Units>`);
    lines.push('    </Assignment>');
  });
  lines.push('  </Assignments>', '</Project>');
  return lines.join('\n');
}

export function exportProjectToCsv(project: ProjectData): string {
  const quote = (v: string | number) => `"${String(v).replace(/"/g, '""')}"`;
  const rows = [
    ['ID', 'WBS', 'Name', 'DurationDays', 'WorkHours', 'PercentComplete', 'Critical', 'SlackDays', 'Predecessors'].join(','),
    ...project.tasks.map((t) => {
      const preds = t.dependencies
        .map((d) => `${d.predecessorId}${d.linkType}${d.lagDays ? `${d.lagDays > 0 ? '+' : ''}${d.lagDays}d` : ''}`)
        .join('; ');
      return [
        t.id,
        quote(t.wbs),
        quote(t.name),
        t.durationDays,
        t.workHours,
        t.percentComplete,
        t.critical ? 'Yes' : 'No',
        t.totalSlackDays,
        quote(preds),
      ].join(',');
    }),
  ];
  return rows.join('\n');
}

export function importMspXmlToProject(xmlText: string): ProjectData | null {
  const doc = new DOMParser().parseFromString(xmlText, 'text/xml');
  if (doc.querySelector('parsererror')) return null;

  const getText = (parent: Element, tag: string) => {
    const el = parent.getElementsByTagName(tag)[0];
    return el?.textContent?.trim() ?? '';
  };

  const linkMap: Record<number, 'FS' | 'SS' | 'FF' | 'SF'> = { 0: 'FF', 1: 'FS', 2: 'SF', 3: 'SS' };
  const title = getText(doc.documentElement, 'Title') || 'Imported Project';
  const startRaw = getText(doc.documentElement, 'StartDate').slice(0, 10) || '2026-01-05';

  const tasks: TaskItem[] = [];
  for (const el of Array.from(doc.getElementsByTagName('Task'))) {
    const uid = Number(getText(el, 'UID'));
    if (!uid) continue;
    const durMatch = getText(el, 'Duration').match(/PT(\d+)H/);
    const durationDays = durMatch ? Number(durMatch[1]) / 8 : 1;
    const deps = Array.from(el.getElementsByTagName('PredecessorLink'))
      .map((pl) => ({
        predecessorId: Number(getText(pl, 'PredecessorUID')),
        linkType: linkMap[Number(getText(pl, 'Type') || '1')] ?? 'FS',
        lagDays: Number(getText(pl, 'LinkLag') || '0') / 4800,
      }))
      .filter((d) => d.predecessorId > 0);
    tasks.push({
      id: uid,
      name: getText(el, 'Name') || `Task ${uid}`,
      durationDays,
      percentComplete: Number(getText(el, 'PercentComplete') || '0'),
      outlineLevel: Math.max(0, Number(getText(el, 'OutlineLevel') || '1') - 1),
      milestone: getText(el, 'Milestone') === '1',
      summary: getText(el, 'Summary') === '1',
      scheduleMode: 'fixed_duration',
      constraintType: 'ASAP',
      priority: Number(getText(el, 'Priority') || '500'),
      notes: getText(el, 'Notes'),
      dependencies: deps,
      levelingDelayDays: 0,
      wbs: '',
      earlyStartDay: 0,
      earlyFinishDay: 0,
      lateStartDay: 0,
      lateFinishDay: 0,
      totalSlackDays: 0,
      critical: false,
      missedDeadline: false,
      workHours: 0,
    });
  }

  const resources = Array.from(doc.getElementsByTagName('Resource'))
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
    .filter((r): r is NonNullable<typeof r> => r !== null);

  const assignments = Array.from(doc.getElementsByTagName('Assignment'))
    .map((el, i) => ({
      id: Number(getText(el, 'UID')) || i + 1,
      taskId: Number(getText(el, 'TaskUID')),
      resourceId: Number(getText(el, 'ResourceUID')),
      units: Number(getText(el, 'Units') || '1'),
      contour: 'flat' as const,
    }))
    .filter((a) => a.taskId > 0 && a.resourceId > 0);

  return scheduleProject({
    title,
    author: getText(doc.documentElement, 'Author'),
    company: getText(doc.documentElement, 'Company'),
    startDate: startRaw,
    statusDateDay: 0,
    holidays: [],
    tasks,
    resources,
    assignments,
    nextTaskId: Math.max(0, ...tasks.map((t) => t.id)) + 1,
    nextResourceId: Math.max(0, ...resources.map((r) => r.id)) + 1,
    nextAssignmentId: Math.max(0, ...assignments.map((a) => a.id)) + 1,
  }).project;
}
