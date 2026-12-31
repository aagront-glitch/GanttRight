import {
  formatResourceId,
  formatTaskId,
  type AssignmentItem,
  type ContourType,
  type ProjectData,
  type ResourceType,
  type TaskItem,
  type UsageDetailField,
} from './types';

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

export const DEFAULT_USAGE_DETAIL_ROWS: UsageDetailField[] = [
  'work',
  'actual_work',
  'remaining_work',
];

export const USAGE_DETAIL_LABELS: Record<UsageDetailField, string> = {
  work: 'Work',
  actual_work: 'Act. Work',
  remaining_work: 'Rem. Work',
};

export const USAGE_DETAIL_FULL_LABELS: Record<UsageDetailField, string> = {
  work: 'Work',
  actual_work: 'Actual Work',
  remaining_work: 'Remaining Work',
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
  displayId: string; // task ID or RES-### depending on view mode
  units: number;
  contour: ContourType;
  totalMinutes: number;
  actualTotalMinutes: number;
  remainingTotalMinutes: number;
  bucketMinutes: number[];
  actualBucketMinutes: number[];
  remainingBucketMinutes: number[];
  bucketIsoDates: string[][];
  bucketCanEditWork: boolean[];
  bucketCanEditRemaining: boolean[];
  overallocatedBuckets: boolean[];
}

export interface UsageParentRow {
  kind: 'resource' | 'task';
  entityId: number;
  displayId: string; // RES-### for resources, plain task ID for tasks
  code: string;
  name: string;
  subtitle: string;
  maxUnits: number;
  resourceType?: ResourceType;
  totalMinutes: number;
  actualTotalMinutes: number;
  remainingTotalMinutes: number;
  bucketMinutes: number[];
  actualBucketMinutes: number[];
  remainingBucketMinutes: number[];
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
  grandActualMinutes: number;
  grandRemainingMinutes: number;
  bucketTotalsMinutes: number[];
  bucketActualTotalsMinutes: number[];
  bucketRemainingTotalsMinutes: number[];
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

export function toIsoDate(d: Date): string {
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
    if (fmt === 'dow_num') return 52;
    if (fmt === 'mm_dd' || fmt === 'dd_mm') return 60;
    return 68;
  }
  if (timescale === 'week') {
    if (fmt === 'range_short' || fmt === 'week_of' || fmt === 'iso_start') return 98;
    if (fmt === 'range_slash') return 84;
    return 88;
  }
  if (fmt === 'month_full') return 112;
  if (fmt === 'mon_only') return 60;
  return 88;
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
  const rem = totalMinutes - floored.reduce((a, b) => a + b, 0);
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

interface DailyAssignmentPlan {
  isoDates: string[];
  actualByDay: Record<string, number>;
  remainingByDay: Record<string, number>;
  workByDay: Record<string, number>;
}

function computeDailyAssignmentPlan(
  asn: AssignmentItem,
  task: TaskItem,
  projectStartDate: string,
  holidaySet: Set<string>,
  weekdaySet: Set<number>,
  minsPerDay: number
): DailyAssignmentPlan {
  const units = Math.max(0, asn.units);
  const dStart = Math.max(0, Math.floor(task.earlyStartDay));
  const dEnd = Math.max(dStart, Math.ceil(task.earlyFinishDay));
  const activeDates: Date[] = [];
  for (let d = dStart; d < dEnd; d++) {
    activeDates.push(workingDayToDate(projectStartDate, d, holidaySet, weekdaySet));
  }
  const isoDates = activeDates.map(toIsoDate);
  const baselineTotal = Math.round(activeDates.length * minsPerDay * units);
  const weights = contourWeights(asn.contour, activeDates.length);
  const allocated = allocateIntegerMinutes(baselineTotal, weights);

  const pct = Math.max(0, Math.min(100, task.percentComplete || 0));
  let actualToAssign = Math.round((baselineTotal * pct) / 100);

  const actualByDay: Record<string, number> = {};
  const remainingByDay: Record<string, number> = {};
  const workByDay: Record<string, number> = {};

  for (let i = 0; i < isoDates.length; i++) {
    const iso = isoDates[i];
    const baseMin = allocated[i];
    const defaultAct = Math.min(baseMin, Math.max(0, actualToAssign));
    actualToAssign -= defaultAct;
    const defaultRem = Math.max(0, baseMin - defaultAct);

    const hasActOverride = asn.actualWorkByDay && Object.prototype.hasOwnProperty.call(asn.actualWorkByDay, iso);
    const hasRemOverride = asn.remainingWorkByDay && Object.prototype.hasOwnProperty.call(asn.remainingWorkByDay, iso);

    const actMin = Math.max(0, Math.round(hasActOverride ? asn.actualWorkByDay![iso] : defaultAct));
    const remMin = Math.max(0, Math.round(hasRemOverride ? asn.remainingWorkByDay![iso] : defaultRem));

    actualByDay[iso] = actMin;
    remainingByDay[iso] = remMin;
    workByDay[iso] = actMin + remMin;
  }

  return { isoDates, actualByDay, remainingByDay, workByDay };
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
      grandActualMinutes: 0,
      grandRemainingMinutes: 0,
      bucketTotalsMinutes: [],
      bucketActualTotalsMinutes: [],
      bucketRemainingTotalsMinutes: [],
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
  const resBucketActual = new Map<number, number[]>();
  const resBucketRemaining = new Map<number, number[]>();
  const resBucketOver = new Map<number, boolean[]>();

  for (const res of project.resources) {
    resBucketTotals.set(res.id, Array.from({ length: numBuckets }, () => 0));
    resBucketActual.set(res.id, Array.from({ length: numBuckets }, () => 0));
    resBucketRemaining.set(res.id, Array.from({ length: numBuckets }, () => 0));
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

  const asnWorkBuckets = new Map<number, number[]>();
  const asnActualBuckets = new Map<number, number[]>();
  const asnRemBuckets = new Map<number, number[]>();
  const asnIsoDatesByBucket = new Map<number, string[][]>();
  const asnTotals = new Map<number, number>();
  const asnActualTotals = new Map<number, number>();
  const asnRemTotals = new Map<number, number>();

  for (const asn of project.assignments) {
    const task = taskMap.get(asn.taskId);
    const res = resMap.get(asn.resourceId);
    if (!task || !res || task.summary || task.milestone) continue;
    if (Math.max(0, asn.units) <= 0) continue;

    const plan = computeDailyAssignmentPlan(
      asn,
      task,
      project.startDate,
      holidaySet,
      weekdaySet,
      minsPerDay
    );
    if (plan.isoDates.length === 0) continue;

    const bWork = Array.from({ length: numBuckets }, () => 0);
    const bAct = Array.from({ length: numBuckets }, () => 0);
    const bRem = Array.from({ length: numBuckets }, () => 0);
    const bDates: string[][] = Array.from({ length: numBuckets }, () => []);
    const rTotals = resBucketTotals.get(res.id)!;
    const rAct = resBucketActual.get(res.id)!;
    const rRem = resBucketRemaining.get(res.id)!;

    let aWorkSum = 0;
    let aActSum = 0;
    let aRemSum = 0;

    for (const iso of plan.isoDates) {
      const idx = bucketIdx.get(bucketKeyForDate(parseLocalDate(iso), timescale));
      const w = plan.workByDay[iso];
      const a = plan.actualByDay[iso];
      const r = plan.remainingByDay[iso];
      aWorkSum += w;
      aActSum += a;
      aRemSum += r;
      if (idx !== undefined) {
        bWork[idx] += w;
        bAct[idx] += a;
        bRem[idx] += r;
        bDates[idx].push(iso);
        rTotals[idx] += w;
        rAct[idx] += a;
        rRem[idx] += r;
      }
    }

    asnWorkBuckets.set(asn.id, bWork);
    asnActualBuckets.set(asn.id, bAct);
    asnRemBuckets.set(asn.id, bRem);
    asnIsoDatesByBucket.set(asn.id, bDates);
    asnTotals.set(asn.id, aWorkSum);
    asnActualTotals.set(asn.id, aActSum);
    asnRemTotals.set(asn.id, aRemSum);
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
  const bucketActTotals = Array.from({ length: numBuckets }, () => 0);
  const bucketRemTotals = Array.from({ length: numBuckets }, () => 0);
  let grandTotal = 0;
  let grandAct = 0;
  let grandRem = 0;
  let overCellCount = 0;

  if (mode === 'resource') {
    for (const res of project.resources) {
      const totals = [...resBucketTotals.get(res.id)!];
      const acts = [...resBucketActual.get(res.id)!];
      const rems = [...resBucketRemaining.get(res.id)!];
      const caps = [...resBucketCap.get(res.id)!];
      const overs = [...resBucketOver.get(res.id)!];
      const hasOver = overs.some(Boolean);
      if (overallocatedOnly && !hasOver) continue;

      const children: UsageDetailRow[] = [];
      for (const asn of project.assignments.filter((a) => a.resourceId === res.id)) {
        const task = taskMap.get(asn.taskId);
        const bWork = asnWorkBuckets.get(asn.id);
        if (!task || !bWork) continue;
        const bAct = asnActualBuckets.get(asn.id)!;
        const bRem = asnRemBuckets.get(asn.id)!;
        const bDates = asnIsoDatesByBucket.get(asn.id)!;
        const canEditRem = bDates.map((list) => list.length > 0);
        // Work is editable if the bucket has active days and is not strictly completed (actual > 0 && remaining === 0)
        const canEditWork = bDates.map((list, i) => list.length > 0 && !(bAct[i] > 0 && bRem[i] === 0));

        children.push({
          assignmentId: asn.id,
          taskId: task.id,
          taskName: task.name,
          resourceId: res.id,
          resourceName: res.name,
          displayId: formatTaskId(task.id),
          units: asn.units,
          contour: asn.contour,
          totalMinutes: asnTotals.get(asn.id) ?? 0,
          actualTotalMinutes: asnActualTotals.get(asn.id) ?? 0,
          remainingTotalMinutes: asnRemTotals.get(asn.id) ?? 0,
          bucketMinutes: [...bWork],
          actualBucketMinutes: [...bAct],
          remainingBucketMinutes: [...bRem],
          bucketIsoDates: bDates,
          bucketCanEditWork: canEditWork,
          bucketCanEditRemaining: canEditRem,
          overallocatedBuckets: overs.map((ov, i) => ov && bWork[i] > 0),
        });
      }

      const rTotal = totals.reduce((a, b) => a + b, 0);
      const rAct = acts.reduce((a, b) => a + b, 0);
      const rRem = rems.reduce((a, b) => a + b, 0);
      grandTotal += rTotal;
      grandAct += rAct;
      grandRem += rRem;
      for (let i = 0; i < numBuckets; i++) {
        bucketTotals[i] += totals[i];
        bucketActTotals[i] += acts[i];
        bucketRemTotals[i] += rems[i];
        if (overs[i]) overCellCount += 1;
      }

      rows.push({
        kind: 'resource',
        entityId: res.id,
        displayId: formatResourceId(res.id),
        code: res.initials || `R${res.id}`,
        name: res.name,
        subtitle: `${Math.round(res.maxUnits * 100)}% max · ${res.type.charAt(0).toUpperCase()}${res.type.slice(1)}`,
        maxUnits: res.maxUnits,
        resourceType: res.type,
        totalMinutes: rTotal,
        actualTotalMinutes: rAct,
        remainingTotalMinutes: rRem,
        bucketMinutes: totals,
        actualBucketMinutes: acts,
        remainingBucketMinutes: rems,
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
      const tAct = Array.from({ length: numBuckets }, () => 0);
      const tRem = Array.from({ length: numBuckets }, () => 0);
      const tOvers = Array.from({ length: numBuckets }, () => false);
      let tTotal = 0;
      let tActTotal = 0;
      let tRemTotal = 0;

      for (const asn of project.assignments.filter((a) => a.taskId === task.id)) {
        const res = resMap.get(asn.resourceId);
        const bWork = asnWorkBuckets.get(asn.id);
        if (!res || !bWork) continue;
        const bAct = asnActualBuckets.get(asn.id)!;
        const bRem = asnRemBuckets.get(asn.id)!;
        const bDates = asnIsoDatesByBucket.get(asn.id)!;
        const rOvers = resBucketOver.get(res.id) ?? [];
        const cOvers = bWork.map((m, i) => Boolean(rOvers[i]) && m > 0);
        const canEditRem = bDates.map((list) => list.length > 0);
        const canEditWork = bDates.map((list, i) => list.length > 0 && !(bAct[i] > 0 && bRem[i] === 0));

        for (let i = 0; i < numBuckets; i++) {
          tMins[i] += bWork[i];
          tAct[i] += bAct[i];
          tRem[i] += bRem[i];
          if (cOvers[i]) tOvers[i] = true;
        }
        tTotal += asnTotals.get(asn.id) ?? 0;
        tActTotal += asnActualTotals.get(asn.id) ?? 0;
        tRemTotal += asnRemTotals.get(asn.id) ?? 0;
        children.push({
          assignmentId: asn.id,
          taskId: task.id,
          taskName: task.name,
          resourceId: res.id,
          resourceName: res.name,
          displayId: formatResourceId(res.id),
          units: asn.units,
          contour: asn.contour,
          totalMinutes: asnTotals.get(asn.id) ?? 0,
          actualTotalMinutes: asnActualTotals.get(asn.id) ?? 0,
          remainingTotalMinutes: asnRemTotals.get(asn.id) ?? 0,
          bucketMinutes: [...bWork],
          actualBucketMinutes: [...bAct],
          remainingBucketMinutes: [...bRem],
          bucketIsoDates: bDates,
          bucketCanEditWork: canEditWork,
          bucketCanEditRemaining: canEditRem,
          overallocatedBuckets: cOvers,
        });
      }

      const hasOver = tOvers.some(Boolean);
      if (overallocatedOnly && !hasOver) continue;

      grandTotal += tTotal;
      grandAct += tActTotal;
      grandRem += tRemTotal;
      for (let i = 0; i < numBuckets; i++) {
        bucketTotals[i] += tMins[i];
        bucketActTotals[i] += tAct[i];
        bucketRemTotals[i] += tRem[i];
        if (tOvers[i]) overCellCount += 1;
      }

      const sub = task.milestone
        ? 'Milestone'
        : `${task.durationDays}d · ${task.percentComplete}%${task.effortDriven ? ' · Effort' : ''}`;

      rows.push({
        kind: 'task',
        entityId: task.id,
        displayId: formatTaskId(task.id),
        code: task.wbs || String(task.id),
        name: task.name,
        subtitle: sub,
        maxUnits: 1,
        totalMinutes: tTotal,
        actualTotalMinutes: tActTotal,
        remainingTotalMinutes: tRemTotal,
        bucketMinutes: tMins,
        actualBucketMinutes: tAct,
        remainingBucketMinutes: tRem,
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
    grandActualMinutes: grandAct,
    grandRemainingMinutes: grandRem,
    bucketTotalsMinutes: bucketTotals,
    bucketActualTotalsMinutes: bucketActTotals,
    bucketRemainingTotalsMinutes: bucketRemTotals,
    overallocatedCellCount: overCellCount,
  };
}

/**
 * Apply an inline edit to a child assignment's time-phased `remaining_work` or `work` bucket.
 * Preserves actual work, distributes week/month edits proportionally across active days,
 * and recalculates task `% Complete` from updated total work vs actual work.
 */
export function applyAssignmentBucketWorkEdit(
  project: ProjectData,
  assignmentId: number,
  targetIsoDates: string[],
  field: 'work' | 'remaining_work',
  newHours: number,
  hoursPerDay = 8,
  workingWeekdays: number[] = [1, 2, 3, 4, 5]
): {
  assignments: AssignmentItem[];
  taskPercentComplete: number;
  taskId: number;
} | null {
  const asn = project.assignments.find((a) => a.id === assignmentId);
  if (!asn || targetIsoDates.length === 0) return null;
  const task = project.tasks.find((t) => t.id === asn.taskId);
  if (!task || task.summary || task.milestone) return null;

  const holidaySet = new Set(project.holidays);
  const weekdaySet = new Set(workingWeekdays.length ? workingWeekdays : [1, 2, 3, 4, 5]);
  const minsPerDay = Math.max(60, Math.round((hoursPerDay || 8) * 60));
  const plan = computeDailyAssignmentPlan(asn, task, project.startDate, holidaySet, weekdaySet, minsPerDay);

  const validDates = targetIsoDates.filter((iso) => Object.prototype.hasOwnProperty.call(plan.actualByDay, iso));
  if (validDates.length === 0) return null;

  const bucketActual = validDates.reduce((s, iso) => s + (plan.actualByDay[iso] ?? 0), 0);
  const targetMinutes = Math.max(0, Math.round(newHours * 60));

  let desiredRemainingTotal: number;
  if (field === 'remaining_work') {
    desiredRemainingTotal = targetMinutes;
  } else {
    // Work cannot drop below already performed actual work
    if (bucketActual > 0 && validDates.every((iso) => (plan.remainingByDay[iso] ?? 0) === 0)) {
      return null;
    }
    const clampedWork = Math.max(bucketActual, targetMinutes);
    desiredRemainingTotal = clampedWork - bucketActual;
  }

  const nextRemainingByDay: Record<string, number> = { ...(asn.remainingWorkByDay ?? {}) };
  if (validDates.length === 1) {
    nextRemainingByDay[validDates[0]] = desiredRemainingTotal;
  } else {
    const existingWeights = validDates.map((iso) => plan.remainingByDay[iso] ?? 0);
    const weightSum = existingWeights.reduce((a, b) => a + b, 0);
    const fallbackWeights =
      weightSum > 0
        ? existingWeights
        : validDates.map((iso) => Math.max(1, plan.workByDay[iso] ?? 0));
    const distributed = allocateIntegerMinutes(desiredRemainingTotal, fallbackWeights);
    for (let i = 0; i < validDates.length; i++) {
      nextRemainingByDay[validDates[i]] = distributed[i];
    }
  }

  const nextAssignments = project.assignments.map((a) =>
    a.id === assignmentId ? { ...a, remainingWorkByDay: nextRemainingByDay } : a
  );

  // Recompute task percent complete across all assignments on this task
  let taskAct = 0;
  let taskWork = 0;
  for (const a of nextAssignments) {
    if (a.taskId !== task.id) continue;
    const p2 = computeDailyAssignmentPlan(a, task, project.startDate, holidaySet, weekdaySet, minsPerDay);
    for (const iso of p2.isoDates) {
      taskAct += p2.actualByDay[iso] ?? 0;
      taskWork += p2.workByDay[iso] ?? 0;
    }
  }
  const nextPct = taskWork > 0 ? Math.max(0, Math.min(100, Math.round((taskAct / taskWork) * 100))) : task.percentComplete;

  return {
    assignments: nextAssignments,
    taskPercentComplete: nextPct,
    taskId: task.id,
  };
}

function escapeCsvCell(value: string): string {
  if (/[",\n\r]/.test(value)) return `"${value.replace(/"/g, '""')}"`;
  return value;
}

export function exportUsageCsv(
  grid: TimePhasedGrid,
  dateFormat?: string,
  detailRows: UsageDetailField[] = DEFAULT_USAGE_DETAIL_ROWS
): string {
  const activeDetails: UsageDetailField[] = detailRows.length > 0 ? detailRows : ['work'];
  const lines: string[] = [];
  const header = [
    'ID',
    'Row Type',
    'Name',
    'Metric',
    'Info',
    'Total (h)',
    ...grid.buckets.map((b) => formatBucketHeader(b, grid.timescale, dateFormat).join(' ')),
  ];
  lines.push(header.map(escapeCsvCell).join(','));

  const pickParent = (p: UsageParentRow, d: UsageDetailField) => {
    if (d === 'actual_work') return { tot: p.actualTotalMinutes, arr: p.actualBucketMinutes };
    if (d === 'remaining_work') return { tot: p.remainingTotalMinutes, arr: p.remainingBucketMinutes };
    return { tot: p.totalMinutes, arr: p.bucketMinutes };
  };
  const pickChild = (c: UsageDetailRow, d: UsageDetailField) => {
    if (d === 'actual_work') return { tot: c.actualTotalMinutes, arr: c.actualBucketMinutes };
    if (d === 'remaining_work') return { tot: c.remainingTotalMinutes, arr: c.remainingBucketMinutes };
    return { tot: c.totalMinutes, arr: c.bucketMinutes };
  };

  for (const parent of grid.rows) {
    const pType = parent.kind === 'resource' ? 'Resource' : 'Task';
    for (const metric of activeDetails) {
      const { tot, arr } = pickParent(parent, metric);
      lines.push(
        [
          parent.displayId,
          pType,
          parent.name,
          USAGE_DETAIL_FULL_LABELS[metric],
          parent.subtitle,
          (tot / 60).toFixed(2),
          ...arr.map((m) => (m > 0 ? (m / 60).toFixed(2) : '')),
        ]
          .map(escapeCsvCell)
          .join(',')
      );
    }
    for (const child of parent.children) {
      const name = parent.kind === 'resource' ? child.taskName : child.resourceName;
      for (const metric of activeDetails) {
        const { tot, arr } = pickChild(child, metric);
        lines.push(
          [
            child.displayId,
            'Assignment',
            `  ${name}`,
            USAGE_DETAIL_FULL_LABELS[metric],
            `${Math.round(child.units * 100)}% (${child.contour})`,
            (tot / 60).toFixed(2),
            ...arr.map((m) => (m > 0 ? (m / 60).toFixed(2) : '')),
          ]
            .map(escapeCsvCell)
            .join(',')
        );
      }
    }
  }

  for (const metric of activeDetails) {
    const tot =
      metric === 'actual_work'
        ? grid.grandActualMinutes
        : metric === 'remaining_work'
          ? grid.grandRemainingMinutes
          : grid.grandTotalMinutes;
    const arr =
      metric === 'actual_work'
        ? grid.bucketActualTotalsMinutes
        : metric === 'remaining_work'
          ? grid.bucketRemainingTotalsMinutes
          : grid.bucketTotalsMinutes;
    lines.push(
      [
        '',
        'Total',
        'Grand Total',
        USAGE_DETAIL_FULL_LABELS[metric],
        '',
        (tot / 60).toFixed(2),
        ...arr.map((m) => (m > 0 ? (m / 60).toFixed(2) : '')),
      ]
        .map(escapeCsvCell)
        .join(',')
    );
  }

  return lines.join('\n');
}
