import {
  detect,
  read,
  type ConstraintKind,
  type RelationKind,
  type Task as MppTask,
} from 'mpp-reader-js';
import { scheduleProject } from './scheduler';
import type {
  AssignmentItem,
  ConstraintType,
  Dependency,
  LinkType,
  ProjectData,
  ResourceItem,
  ResourceType,
  ScheduleMode,
  TaskItem,
} from './types';

export interface MppImportResult {
  project: ProjectData;
  format: string;
  producer?: string;
  warningCount: number;
  warnings: string[];
}

const RELATION_MAP: Record<Exclude<RelationKind, { unknown: number }>, LinkType> = {
  finish_to_start: 'FS',
  start_to_start: 'SS',
  finish_to_finish: 'FF',
  start_to_finish: 'SF',
};

function mapConstraint(kind?: ConstraintKind): ConstraintType {
  if (!kind || typeof kind === 'object') return 'ASAP';
  switch (kind) {
    case 'as_late_as_possible':
      return 'ALAP';
    case 'must_start_on':
    case 'start_on':
      return 'MSO';
    case 'must_finish_on':
    case 'finish_on':
      return 'MFO';
    case 'start_no_earlier_than':
      return 'SNET';
    case 'start_no_later_than':
      return 'SNLT';
    case 'finish_no_earlier_than':
      return 'FNET';
    case 'finish_no_later_than':
      return 'FNLT';
    default:
      return 'ASAP';
  }
}

function mapScheduleMode(taskType?: MppTask['task_type']): ScheduleMode {
  if (!taskType || typeof taskType === 'object') return 'fixed_duration';
  if (taskType === 'fixed_units') return 'fixed_units';
  if (taskType === 'fixed_work') return 'fixed_work';
  return 'fixed_duration';
}

function isoDateOnly(dt?: string): string | undefined {
  if (!dt) return undefined;
  const m = /^(\d{4}-\d{2}-\d{2})/.exec(dt);
  return m ? m[1] : undefined;
}

function roundQuarter(n: number): number {
  return Math.round(n * 4) / 4;
}

/**
 * Parses a Microsoft Project binary .mpp file directly in the browser using mpp-reader-js.
 * Supports MPP14+ (Microsoft Project 2010, 2013, 2016, 2019, 2021, and 365).
 */
export function importMppToProject(
  bytes: ArrayBuffer | Uint8Array,
  filename?: string
): MppImportResult {
  const data = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const detected = detect(data);
  if (detected !== 'mpp14') {
    throw new Error(
      'This file is not a supported MPP14+ (Project 2010–365) file. ' +
        'For older Project 98–2007 .mpp files, export to MS Project XML (.xml) or open it in the GanttRight Linux desktop app with MPXJ installed.'
    );
  }

  let decoded;
  try {
    decoded = read(data, {
      preserveUnknownFields: false,
      includeCustomFlags: false,
      documentMetadata: true,
    });
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    throw new Error(`Could not decode .mpp file: ${msg}`);
  }

  if (decoded.source.protection === 'read_protected') {
    throw new Error(
      'This .mpp file is password-protected for reading. Remove the password or export it as MS Project XML (.xml) before importing.'
    );
  }

  const mpp = decoded.project;
  const minutesPerDay = Math.max(60, mpp.properties.minutes_per_day ?? 480);
  const baseTitle = filename ? filename.replace(/\.mpp$/i, '') : 'Imported MPP Project';
  const title = mpp.properties.title?.trim() || baseTitle;
  const startDate = isoDateOnly(mpp.properties.start) ?? '2026-01-05';

  // Skip synthetic UID 0 root summary row if present
  const rawTasks = mpp.tasks.filter((t) => !(t.id === 0 && t.outline_level === 0 && t.summary));
  const idMap = new Map<number, number>();
  rawTasks.forEach((t, idx) => {
    const nextId = t.id > 0 ? t.id : idx + 1;
    idMap.set(t.id, nextId);
  });

  // Group relations by successor task id
  const depsByTask = new Map<number, Dependency[]>();
  for (const rel of mpp.relations) {
    if (typeof rel.type === 'object') continue;
    const linkType = RELATION_MAP[rel.type];
    if (!linkType) continue;
    const predId = idMap.get(rel.from);
    const succId = idMap.get(rel.to);
    if (!predId || !succId || predId === succId) continue;
    const lagDays = rel.lag ? roundQuarter(rel.lag.minutes / minutesPerDay) : 0;
    const list = depsByTask.get(succId) ?? [];
    if (!list.some((d) => d.predecessorId === predId)) {
      list.push({ predecessorId: predId, linkType, lagDays });
      depsByTask.set(succId, list);
    }
  }

  // Normalize outline levels so top task starts at 0
  const minOutline = rawTasks.length
    ? Math.min(...rawTasks.map((t) => Math.max(0, t.outline_level ?? 0)))
    : 0;

  const tasks: TaskItem[] = rawTasks.map((t, idx) => {
    const mappedId = idMap.get(t.id) ?? idx + 1;
    const rawMins = t.duration?.minutes ?? minutesPerDay;
    const isMilestone = Boolean(t.milestone) || (rawMins === 0 && !t.summary);
    const durationDays = isMilestone
      ? 0
      : Math.max(0.25, roundQuarter(rawMins / minutesPerDay));
    const outlineLevel = Math.max(0, (t.outline_level ?? 0) - minOutline);
    const levelingDelayDays = t.leveling_delay
      ? Math.max(0, roundQuarter(t.leveling_delay.minutes / minutesPerDay))
      : 0;
    return {
      id: mappedId,
      name: t.name?.trim() || `Task ${mappedId}`,
      durationDays,
      percentComplete: Math.max(0, Math.min(100, Math.round(t.percent_complete?.raw ?? 0))),
      outlineLevel,
      milestone: isMilestone,
      summary: Boolean(t.summary),
      scheduleMode: mapScheduleMode(t.task_type),
      constraintType: mapConstraint(t.constraint?.kind),
      constraintDate: isoDateOnly(t.constraint?.date),
      deadline: isoDateOnly(t.deadline),
      priority: Math.max(0, Math.min(1000, Math.round(t.priority?.raw ?? 500))),
      notes: t.notes?.text?.trim() ?? '',
      dependencies: depsByTask.get(mappedId) ?? [],
      levelingDelayDays,
      wbs: t.wbs?.trim() || String(mappedId),
      earlyStartDay: 0,
      earlyFinishDay: 0,
      lateStartDay: 0,
      lateFinishDay: 0,
      totalSlackDays: 0,
      critical: false,
      missedDeadline: false,
      workHours: t.work ? Math.round(t.work.hours * 100) / 100 : durationDays * (minutesPerDay / 60),
    };
  });

  // Fallback: compute summary flags from outline levels if the file omitted them
  for (let i = 0; i < tasks.length - 1; i++) {
    if (tasks[i + 1].outlineLevel > tasks[i].outlineLevel) {
      tasks[i].summary = true;
    }
  }

  const resIdMap = new Map<number, number>();
  const resources: ResourceItem[] = mpp.resources
    .filter((r) => r.id > 0 && (r.name?.trim() || '').length > 0)
    .map((r, idx) => {
      const mappedId = r.id > 0 ? r.id : idx + 1;
      resIdMap.set(r.id, mappedId);
      const name = r.name?.trim() || `Resource ${mappedId}`;
      const rType: ResourceType = r.kind === 'material' || r.kind === 'cost' ? r.kind : 'work';
      const initials =
        r.initials?.trim() ||
        name
          .split(/\s+/)
          .map((w) => w[0] ?? '')
          .join('')
          .slice(0, 2)
          .toUpperCase();
      return {
        id: mappedId,
        name,
        initials,
        type: rType,
        maxUnits: r.max_units ? Math.max(0.05, Math.round(r.max_units.percent) / 100) : 1.0,
        standardRate: r.standard_rate?.raw ?? 0,
        overtimeRate: r.overtime_rate?.raw ?? 0,
        group: r.group?.trim() ?? '',
        email: r.email?.trim() ?? '',
      };
    });

  const assignments: AssignmentItem[] = [];
  let nextAsnId = 1;
  for (const a of mpp.assignments) {
    const taskId = idMap.get(a.task);
    const resourceId = resIdMap.get(a.resource);
    if (!taskId || !resourceId) continue;
    assignments.push({
      id: nextAsnId++,
      taskId,
      resourceId,
      units: a.units ? Math.max(0.05, Math.round(a.units.percent) / 100) : 1.0,
      contour: 'flat',
    });
  }

  const rawWarnings = decoded.diagnostics
    .filter((d) => d.severity === 'warning' || d.severity === 'error')
    .map((d) => d.message);

  const project: ProjectData = {
    title,
    author: mpp.properties.author?.trim() ?? '',
    company: mpp.properties.company?.trim() ?? '',
    startDate,
    statusDateDay: 0,
    holidays: [],
    tasks,
    resources,
    assignments,
    nextTaskId: Math.max(0, ...tasks.map((t) => t.id)) + 1,
    nextResourceId: Math.max(0, ...resources.map((r) => r.id)) + 1,
    nextAssignmentId: nextAsnId,
  };

  return {
    project: scheduleProject(project, minutesPerDay / 60).project,
    format: detected,
    producer: decoded.source.producer?.application,
    warningCount: rawWarnings.length,
    warnings: rawWarnings.slice(0, 5),
  };
}
