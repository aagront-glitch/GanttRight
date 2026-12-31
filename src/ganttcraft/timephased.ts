import type { ContourType, ProjectData, ResourceType } from './types';

export type UsageTimeScale = 'day' | 'week' | 'month';

export interface DateFormatOption {
  key: string;
  label: string;
}

export const DEFAULT_DATE_FORMATS: Record<UsageTimeScale, string> = {
  day: 'day_short',
  week: 'week_iso',
  month: 'mon_yyyy',
};

export const DATE_FORMAT_OPTIONS: Record<UsageTimeScale, DateFormatOption[]> = {
  day: [
    { key: 'day_short', label: 'Mon 5 / Jan 05' },
    { key: 'dow_mmdd', label: 'Mon 01/05' },
    { key: 'month_day', label: 'Jan 5' },
    { key: 'mm_dd', label: '01/05' },
    { key: 'dd_mm', label: '05/01' },
    { key: 'iso', label: '2026-01-05' },
    { key: 'dow_num', label: 'M 5' },
  ],
  week: [
    { key: 'week_iso', label: 'W02 / Jan 5–11' },
    { key: 'week_of', label: 'Week of Jan 5' },
    { key: 'range_short', label: 'Jan 5–11' },
    { key: 'range_slash', label: '01/05–01/11' },
    { key: 'week_num_yr', label: 'W02 2026' },
    { key: 'iso_start', label: '2026-01-05' },
  ],
  month: [
    { key: 'mon_yyyy', label: 'Jan 2026' },
    { key: 'month_full', label: 'January 2026' },
    { key: 'mon_yy', label: "Jan '26" },
    { key: 'yyyy_mm', label: '2026-01' },
    { key: 'mm_yyyy', label: '01/2026' },
    { key: 'mon_only', label: 'Jan' },
  ],
};

export function resolveDateFormat(timescale: UsageTimeScale, fmtKey?: string): string {
  const opts = DATE_FORMAT_OPTIONS[timescale];
  if (fmtKey && opts.some((o) => o.key === fmtKey)) return fmtKey;
  return DEFAULT_DATE_FORMATS[timescale];
}

export interface TimeBucket {
  key: string;
  startDate: Date;
  endDate: Date; // inclusive
  isWeekend: boolean;
}

export interface UsageDetailRow {
  assignmentId: number;
  taskId: number;
  taskName: string;
  resourceId: number;
  resourceName: string;
  units: number;
  contour: ContourType;
  totalMinutes: number;
  bucketMinutes: number[];
  overallocatedBuckets: boolean[];
}

export interface UsageParentRow {
  kind: 'resource' | 'task';
  entityId: number;
  code: string;
  name: string;
  subtitle: string;
  maxUnits: number;
  resourceType?: ResourceType;
  totalMinutes: number;
  bucketMinutes: number[];
  bucketCapacityMinutes: number[];
  overallocatedBuckets: boolean[];
  hasOverallocation: boolean;
  children: UsageDetailRow[];
}

export interface TimePhasedGrid {
  mode: 'resource' | 'task';
  timescale: UsageTimeScale;
  buckets: TimeBucket[];
  rows: UsageParentRow[];
  grandTotalMinutes: number;
  bucketTotalsMinutes: number[];
  overallocatedCellCount: number;
}

const MONTH_SHORT = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const MONTH_FULL = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];
const DOW_SHORT = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

function pad2(n: number): string {
  return String(n).padStart(2, '0');
}

function toIsoDate(d: Date): string {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

function parseLocalDate(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y || 2026, (m || 1) - 1, d || 1);
}

function addCalDays(d: Date, days: number): Date {
  const out = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  out.setDate(out.getDate() + days);
  return out;
}

function getIsoWeekInfo(d: Date): { year: number; week: number } {
  const tmp = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
  const dayNum = tmp.getUTCDay() || 7;
  tmp.setUTCDate(tmp.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(tmp.getUTCFullYear(), 0, 1));
  const week = Math.ceil((((tmp.getTime() - yearStart.getTime()) / 86400000) + 1) / 7);
  return { year: tmp.getUTCFullYear(), week };
}

function isoWeekStart(d: Date): Date {
  const day = d.getDay(); // 0=Sun..6=Sat
  const diff = day === 0 ? -6 : 1 - day;
  return addCalDays(d, diff);
}

export function formatBucketHeader(
  bucket: TimeBucket,
  timescale: UsageTimeScale,
  dateFormat?: string
): string[] {
  const fmt = resolveDateFormat(timescale, dateFormat);
  const s = bucket.startDate;
  const e = bucket.endDate;

  if (timescale === 'day') {
    const dow = DOW_SHORT[s.getDay()];
    const mon = MONTH_SHORT[s.getMonth()];
    const day = s.getDate();
    if (fmt === 'dow_mmdd') return [dow, `${pad2(s.getMonth() + 1)}/${pad2(day)}`];
    if (fmt === 'month_day') return [`${mon} ${day}`];
    if (fmt === 'mm_dd') return [`${pad2(s.getMonth() + 1)}/${pad2(day)}`];
    if (fmt === 'dd_mm') return [`${pad2(day)}/${pad2(s.getMonth() + 1)}`];
    if (fmt === 'iso') return [toIsoDate(s)];
    if (fmt === 'dow_num') return [`${dow[0]} ${day}`];
    return [`${dow} ${day}`, `${mon} ${pad2(day)}`];
  }

  if (timescale === 'week') {
    const { year, week } = getIsoWeekInfo(s);
    const sMon = MONTH_SHORT[s.getMonth()];
    const eMon = MONTH_SHORT[e.getMonth()];
    const range = s.getMonth() === e.getMonth()
      ? `${sMon} ${s.getDate()}–${e.getDate()}`
      : `${sMon} ${s.getDate()}–${eMon} ${e.getDate()}`;
    if (fmt === 'week_of') return ['Week of', `${sMon} ${s.getDate()}`];
    if (fmt === 'range_short') return [range];
    if (fmt === 'range_slash') {
      return [`${pad2(s.getMonth() + 1)}/${pad2(s.getDate())}–`, `${pad2(e.getMonth() + 1)}/${pad2(e.getDate())}`];
    }
    if (fmt === 'week_num_yr') return [`W${pad2(week)}`, String(year)];
    if (fmt === 'iso_start') return [toIsoDate(s)];
    return [`W${pad2(week)}`, range];
  }

  const mShort = MONTH_SHORT[s.getMonth()];
  const mFull = MONTH_FULL[s.getMonth()];
  if (fmt === 'month_full') return [`${mFull} ${s.getFullYear()}`];
  if (fmt === 'mon_yy') return [`${mShort} '${String(s.getFullYear()).slice(-2)}`];
  if (fmt === 'yyyy_mm') return [`${s.getFullYear()}-${pad2(s.getMonth() + 1)}`];
  if (fmt === 'mm_yyyy') return [`${pad2(s.getMonth() + 1)}/${s.getFullYear()}`];
  if (fmt === 'mon_only') return [mShort];
  return [`${mShort} ${s.getFullYear()}`];
}

export function suggestedColumnWidth(timescale: UsageTimeScale, dateFormat?: string): number {
  const fmt = resolveDateFormat(timescale, dateFormat);
  if (timescale === 'day') {
    if (fmt === 'iso') return 92;
    if (fmt === 'dow_num') return 48;
    if (fmt === 'mm_dd' || fmt === 'dd_mm') return 58;
    return 66;
  }
  if (timescale === 'week') {
    if (fmt === 'range_short' || fmt === 'week_of' || fmt === 'iso_start') return 98;
    if (fmt === 'range_slash') return 82;
    return 86;
  }
  if (fmt === 'month_full') return 112;
  if (fmt === 'mon_only') return 56;
  return 86;
}

function generateBuckets(startDay: Date, endDay: Date, timescale: UsageTimeScale): TimeBucket[] {
  if (endDay < startDay) return [];
  const buckets: TimeBucket[] = [];

  if (timescale === 'day') {
    let cur = new Date(startDay.getFullYear(), startDay.getMonth(), startDay.getDate());
    while (cur <= endDay) {
      const dow = cur.getDay();
      buckets.push({
        key: toIsoDate(cur),
        startDate: cur,
        endDate: cur,
        isWeekend: dow === 0 || dow === 6,
      });
      cur = addCalDays(cur, 1);
    }
    return buckets;
  }

  if (timescale === 'week') {
    let cur = isoWeekStart(startDay);
    while (cur <= endDay) {
      const wkEnd = addCalDays(cur, 6);
      const { year, week } = getIsoWeekInfo(cur);
      buckets.push({
        key: `${year}-W${pad2(week)}`,
        startDate: cur,
        endDate: wkEnd,
        isWeekend: false,
      });
      cur = addCalDays(cur, 7);
    }
    return buckets;
  }

  let cur = new Date(startDay.getFullYear(), startDay.getMonth(), 1);
  while (cur <= endDay) {
    const mEnd = new Date(cur.getFullYear(), cur.getMonth() + 1, 0);
    buckets.push({
      key: `${cur.getFullYear()}-${pad2(cur.getMonth() + 1)}`,
      startDate: cur,
      endDate: mEnd,
      isWeekend: false,
    });
    cur = new Date(cur.getFullYear(), cur.getMonth() + 1, 1);
  }
  return buckets;
}

function bucketKeyForDate(d: Date, timescale: UsageTimeScale): string {
  if (timescale === 'day') return toIsoDate(d);
  if (timescale === 'week') {
    const { year, week } = getIsoWeekInfo(isoWeekStart(d));
    return `${year}-W${pad2(week)}`;
  }
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}`;
}

function contourWeights(contour: ContourType, n: number): number[] {
  if (n <= 0) return [];
  if (n === 1 || contour === 'flat') return Array.from({ length: n }, () => 1 / n);
  let raw: number[];
  if (contour === 'front_loaded') {
    raw = Array.from({ length: n }, (_, i) => n - i);
  } else if (contour === 'back_loaded') {
    raw = Array.from({ length: n }, (_, i) => i + 1);
  } else {
    const mid = (n - 1) / 2;
    raw = Array.from({ length: n }, (_, i) => Math.max(0.25, 1 - Math.abs(i - mid) / Math.max(mid + 0.5, 1)));
  }
  const sum = raw.reduce((a, b) => a + b, 0);
  return raw.map((w) => w / sum);
}

function allocateIntegerMinutes(totalMinutes: number, weights: number[]): number[] {
  const n = weights.length;
  if (n === 0 || totalMinutes <= 0) return Array.from({ length: n }, () => 0);
  const wSum = weights.reduce((a, b) => a + b, 0) || n;
  const exact = weights.map((w) => (totalMinutes * w) / wSum);
  const floored = exact.map((x) => Math.floor(x));
  let rem = totalMinutes - floored.reduce((a, b) => a + b, 0);
  const order = Array.from({ length: n }, (_, i) => i).sort(
    (a, b) => exact[b] - floored[b] - (exact[a] - floored[a]) || weights[b] - weights[a]
  );
  for (let i = 0; i < rem; i++) floored[order[i]] += 1;
  return floored;
}

function workingDayToDate(startIso: string, offset: number, holidays: Set<string>, workWeekdays: Set<number>): Date {
  let d = parseLocalDate(startIso);
  let left = Math.max(0, Math.floor(offset));
  while (true) {
    const isWork = workWeekdays.has(d.getDay()) && !holidays.has(toIsoDate(d));
    if (isWork) {
      if (left === 0) return d;
      left -= 1;
    }
    d = addCalDays(d, 1);
  }
}

export function formatHours(minutes: number, blankZero = true): string {
  if (minutes <= 0) return blankZero ? '' : '0h';
  const h = minutes / 60;
  if (Math.abs(h - Math.round(h)) < 0.005) return `${Math.round(h)}h`;
  if (Math.abs(h * 10 - Math.round(h * 10)) < 0.05) return `${h.toFixed(1)}h`;
  return `${h.toFixed(2)}h`;
}

export function formatUtilizationPct(assigned: number, capacity: number): string {
  if (assigned <= 0) return '';
  if (capacity <= 0) return '—';
  return `${Math.round((assigned / capacity) * 100)}%`;
}

export function buildTimePhasedGrid(
  project: ProjectData,
  mode: 'resource' | 'task',
  timescale: UsageTimeScale,
  hoursPerDay = 8,
  workingWeekdays: number[] = [1, 2, 3, 4, 5],
  overallocatedOnly = false
): TimePhasedGrid {
  const leafTasks = project.tasks.filter((t) => !t.summary);
  if (leafTasks.length === 0) {
    return {
      mode,
      timescale,
      buckets: [],
      rows: [],
      grandTotalMinutes: 0,
      bucketTotalsMinutes: [],
      overallocatedCellCount: 0,
    };
  }

  const holidaySet = new Set(project.holidays);
  const weekdaySet = new Set(workingWeekdays.length ? workingWeekdays : [1, 2, 3, 4, 5]);
  const minsPerDay = Math.max(60, Math.round((hoursPerDay || 8) * 60));

  const minDay = Math.min(...leafTasks.map((t) => Math.max(0, Math.floor(t.earlyStartDay))));
  const maxDay = Math.max(...leafTasks.map((t) => Math.max(minDay + 1, Math.ceil(t.earlyFinishDay))));

  const startDate = workingDayToDate(project.startDate, minDay, holidaySet, weekdaySet);
  const endDate = workingDayToDate(project.startDate, Math.max(minDay, maxDay - 1), holidaySet, weekdaySet);
  const buckets = generateBuckets(startDate, endDate, timescale);
  const bucketIdx = new Map(buckets.map((b, i) => [b.key, i]));
  const numBuckets = buckets.length;

  const taskMap = new Map(project.tasks.map((t) => [t.id, t]));
  const resMap = new Map(project.resources.map((r) => [r.id, r]));

  const resBucketCap = new Map<number, number[]>();
  const resBucketTotals = new Map<number, number[]>();
  const resBucketOver = new Map<number, boolean[]>();

  for (const res of project.resources) {
    resBucketTotals.set(res.id, Array.from({ length: numBuckets }, () => 0));
    const caps = Array.from({ length: numBuckets }, () => 0);
    if (res.type === 'work') {
      const maxU = Math.max(0, res.maxUnits);
      for (let i = 0; i < numBuckets; i++) {
        let cur = buckets[i].startDate;
        let workMin = 0;
        while (cur <= buckets[i].endDate) {
          if (weekdaySet.has(cur.getDay()) && !holidaySet.has(toIsoDate(cur))) {
            workMin += minsPerDay;
          }
          cur = addCalDays(cur, 1);
        }
        caps[i] = Math.round(workMin * maxU);
      }
    }
    resBucketCap.set(res.id, caps);
  }

  const asnBuckets = new Map<number, number[]>();
  const asnTotals = new Map<number, number>();

  for (const asn of project.assignments) {
    const task = taskMap.get(asn.taskId);
    const res = resMap.get(asn.resourceId);
    if (!task || !res || task.summary || task.milestone) continue;
    const units = Math.max(0, asn.units);
    if (units <= 0) continue;

    const dStart = Math.max(0, Math.floor(task.earlyStartDay));
    const dEnd = Math.max(dStart, Math.ceil(task.earlyFinishDay));
    const activeDates: Date[] = [];
    for (let d = dStart; d < dEnd; d++) {
      activeDates.push(workingDayToDate(project.startDate, d, holidaySet, weekdaySet));
    }
    if (activeDates.length === 0) continue;

    const totalWork = Math.round(activeDates.length * minsPerDay * units);
    const weights = contourWeights(asn.contour, activeDates.length);
    const allocated = allocateIntegerMinutes(totalWork, weights);
    const bMins = Array.from({ length: numBuckets }, () => 0);
    const rTotals = resBucketTotals.get(res.id)!;

    for (let i = 0; i < activeDates.length; i++) {
      const idx = bucketIdx.get(bucketKeyForDate(activeDates[i], timescale));
      if (idx !== undefined) {
        bMins[idx] += allocated[i];
        rTotals[idx] += allocated[i];
      }
    }
    asnBuckets.set(asn.id, bMins);
    asnTotals.set(asn.id, totalWork);
  }

  for (const res of project.resources) {
    const totals = resBucketTotals.get(res.id)!;
    const caps = resBucketCap.get(res.id)!;
    resBucketOver.set(
      res.id,
      res.type === 'work'
        ? totals.map((m, i) => m > caps[i] + 1)
        : Array.from({ length: numBuckets }, () => false)
    );
  }

  const rows: UsageParentRow[] = [];
  const bucketTotals = Array.from({ length: numBuckets }, () => 0);
  let grandTotal = 0;
  let overCellCount = 0;

  if (mode === 'resource') {
    for (const res of project.resources) {
      const totals = [...resBucketTotals.get(res.id)!];
      const caps = [...resBucketCap.get(res.id)!];
      const overs = [...resBucketOver.get(res.id)!];
      const hasOver = overs.some(Boolean);
      if (overallocatedOnly && !hasOver) continue;

      const children: UsageDetailRow[] = [];
      for (const asn of project.assignments.filter((a) => a.resourceId === res.id)) {
        const task = taskMap.get(asn.taskId);
        const bMins = asnBuckets.get(asn.id);
        if (!task || !bMins) continue;
        children.push({
          assignmentId: asn.id,
          taskId: task.id,
          taskName: task.name,
          resourceId: res.id,
          resourceName: res.name,
          units: asn.units,
          contour: asn.contour,
          totalMinutes: asnTotals.get(asn.id) ?? 0,
          bucketMinutes: [...bMins],
          overallocatedBuckets: overs.map((ov, i) => ov && bMins[i] > 0),
        });
      }

      const rTotal = totals.reduce((a, b) => a + b, 0);
      grandTotal += rTotal;
      for (let i = 0; i < numBuckets; i++) {
        bucketTotals[i] += totals[i];
        if (overs[i]) overCellCount += 1;
      }

      rows.push({
        kind: 'resource',
        entityId: res.id,
        code: res.initials || `R${res.id}`,
        name: res.name,
        subtitle: `${Math.round(res.maxUnits * 100)}% max · ${res.type.charAt(0).toUpperCase()}${res.type.slice(1)}`,
        maxUnits: res.maxUnits,
        resourceType: res.type,
        totalMinutes: rTotal,
        bucketMinutes: totals,
        bucketCapacityMinutes: caps,
        overallocatedBuckets: overs,
        hasOverallocation: hasOver,
        children,
      });
    }
  } else {
    for (const task of project.tasks) {
      if (task.summary) continue;
      const children: UsageDetailRow[] = [];
      const tMins = Array.from({ length: numBuckets }, () => 0);
      const tOvers = Array.from({ length: numBuckets }, () => false);
      let tTotal = 0;

      for (const asn of project.assignments.filter((a) => a.taskId === task.id)) {
        const res = resMap.get(asn.resourceId);
        const bMins = asnBuckets.get(asn.id);
        if (!res || !bMins) continue;
        const rOvers = resBucketOver.get(res.id) ?? [];
        const cOvers = bMins.map((m, i) => Boolean(rOvers[i]) && m > 0);
        for (let i = 0; i < numBuckets; i++) {
          tMins[i] += bMins[i];
          if (cOvers[i]) tOvers[i] = true;
        }
        tTotal += asnTotals.get(asn.id) ?? 0;
        children.push({
          assignmentId: asn.id,
          taskId: task.id,
          taskName: task.name,
          resourceId: res.id,
          resourceName: res.name,
          units: asn.units,
          contour: asn.contour,
          totalMinutes: asnTotals.get(asn.id) ?? 0,
          bucketMinutes: [...bMins],
          overallocatedBuckets: cOvers,
        });
      }

      const hasOver = tOvers.some(Boolean);
      if (overallocatedOnly && !hasOver) continue;

      grandTotal += tTotal;
      for (let i = 0; i < numBuckets; i++) {
        bucketTotals[i] += tMins[i];
        if (tOvers[i]) overCellCount += 1;
      }

      const sub = task.milestone
        ? 'Milestone'
        : `${task.durationDays}d · ${task.percentComplete}%`;

      rows.push({
        kind: 'task',
        entityId: task.id,
        code: task.wbs || String(task.id),
        name: task.name,
        subtitle: sub,
        maxUnits: 1,
        totalMinutes: tTotal,
        bucketMinutes: tMins,
        bucketCapacityMinutes: Array.from({ length: numBuckets }, () => 0),
        overallocatedBuckets: tOvers,
        hasOverallocation: hasOver,
        children,
      });
    }
  }

  return {
    mode,
    timescale,
    buckets,
    rows,
    grandTotalMinutes: grandTotal,
    bucketTotalsMinutes: bucketTotals,
    overallocatedCellCount: overCellCount,
  };
}

function escapeCsvCell(value: string): string {
  if (/[",\n\r]/.test(value)) return `"${value.replace(/"/g, '""')}"`;
  return value;
}

export function exportUsageCsv(grid: TimePhasedGrid, dateFormat?: string): string {
  const lines: string[] = [];
  const header = [
    'Row Type',
    'Code',
    'Name',
    'Detail',
    'Total (h)',
    ...grid.buckets.map((b) => formatBucketHeader(b, grid.timescale, dateFormat).join(' ')),
  ];
  lines.push(header.map(escapeCsvCell).join(','));

  for (const parent of grid.rows) {
    const pType = parent.kind === 'resource' ? 'Resource' : 'Task';
    lines.push(
      [
        pType,
        parent.code,
        parent.name,
        parent.subtitle,
        (parent.totalMinutes / 60).toFixed(2),
        ...parent.bucketMinutes.map((m) => (m > 0 ? (m / 60).toFixed(2) : '')),
      ]
        .map(escapeCsvCell)
        .join(',')
    );
    for (const child of parent.children) {
      const name = parent.kind === 'resource' ? child.taskName : child.resourceName;
      lines.push(
        [
          'Assignment',
          String(parent.kind === 'resource' ? child.taskId : child.resourceId),
          `  ${name}`,
          `${Math.round(child.units * 100)}% (${child.contour})`,
          (child.totalMinutes / 60).toFixed(2),
          ...child.bucketMinutes.map((m) => (m > 0 ? (m / 60).toFixed(2) : '')),
        ]
          .map(escapeCsvCell)
          .join(',')
      );
    }
  }

  lines.push(
    [
      'Total',
      '',
      'Grand Total',
      '',
      (grid.grandTotalMinutes / 60).toFixed(2),
      ...grid.bucketTotalsMinutes.map((m) => (m > 0 ? (m / 60).toFixed(2) : '')),
    ]
      .map(escapeCsvCell)
      .join(',')
  );

  return lines.join('\n');
}
