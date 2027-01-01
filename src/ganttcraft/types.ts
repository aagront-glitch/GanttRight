export type LinkType = 'FS' | 'SS' | 'FF' | 'SF';
export type ConstraintType = 'ASAP' | 'ALAP' | 'MSO' | 'MFO' | 'SNET' | 'SNLT' | 'FNET' | 'FNLT';

export const CONSTRAINT_LABELS: Record<ConstraintType, string> = {
  ASAP: 'As Soon As Possible (ASAP)',
  ALAP: 'As Late As Possible (ALAP)',
  MSO: 'Must Start On (MSO)',
  MFO: 'Must Finish On (MFO)',
  SNET: 'Start No Earlier Than (SNET)',
  SNLT: 'Start No Later Than (SNLT)',
  FNET: 'Finish No Earlier Than (FNET)',
  FNLT: 'Finish No Later Than (FNLT)',
};

export function formatConstraintLabel(constraint: ConstraintType): string {
  return CONSTRAINT_LABELS[constraint] ?? constraint;
}

export function constraintRequiresDate(constraint: ConstraintType): boolean {
  return constraint !== 'ASAP' && constraint !== 'ALAP';
}

export const MAX_TASK_RESOURCES = 30;
export const MAX_TASK_PREDECESSORS = 30;

export const LINK_TYPE_LABELS: Record<LinkType, string> = {
  FS: 'Finish-to-Start (FS)',
  SS: 'Start-to-Start (SS)',
  FF: 'Finish-to-Finish (FF)',
  SF: 'Start-to-Finish (SF)',
};

export type ScheduleMode = 'fixed_duration' | 'fixed_units' | 'fixed_work';
export type ResourceType = 'work' | 'material' | 'cost';
export type ContourType = 'flat' | 'front_loaded' | 'back_loaded' | 'bell';
export type AppTheme = 'light' | 'dark' | 'colorful';
export type DurationUnit = 'minutes' | 'hours' | 'days' | 'weeks';
export type GanttBarLabelMode = 'resources' | 'name' | 'duration' | 'percent' | 'none';
export type GanttTimescaleMode = 'week_day' | 'month_week' | 'week_index';
export type CustomColumnId = `cf:${string}`;
export type TaskColumnId =
  | 'id'
  | 'wbs'
  | 'name'
  | 'duration'
  | 'percent'
  | 'predecessors'
  | 'start'
  | 'finish'
  | 'slack'
  | 'priority'
  | 'resources'
  | 'constraint'
  | CustomColumnId;

export function isCustomColumnId(id: string): id is CustomColumnId {
  return id.startsWith('cf:') && id.length > 3;
}

export interface BarColorSettings {
  taskBar: string;
  criticalBar: string;
  summaryBar: string;
  milestone: string;
  progressFill: string;
  dependencyArrow: string;
  criticalArrow: string;
  statusLine: string;
  baselineBar: string;
}

export interface WorkingTimeSettings {
  hoursPerDay: number;
  daysPerWeek: number;
  workingWeekdays: number[]; // 0=Sun..6=Sat
  morningStart: string;
  morningEnd: string;
  afternoonStart: string;
  afternoonEnd: string;
}

export interface TaskTableSettings {
  fontFamily: string; // 'system' | CSS font stack key
  fontSize: number; // 10..18 px
  fontColor: string; // '' = theme default
  headerBg: string; // '' = theme default
  headerTextColor: string; // '' = theme default
  rowBg: string; // '' = theme default
  alternateRowBg: string; // '' = theme default
  summaryRowBg: string; // '' = theme default
  showProjectSummaryTask: boolean;
}

export const TABLE_FONT_OPTIONS: { id: string; label: string; css: string }[] = [
  { id: 'system', label: 'System Default (Sans)', css: 'inherit' },
  { id: 'inter', label: 'Inter / Clean Sans', css: '"Inter", "Segoe UI", system-ui, sans-serif' },
  { id: 'carlito', label: 'Carlito / Humanist Sans', css: '"Carlito", "Calibri", "Liberation Sans", sans-serif' },
  { id: 'serif', label: 'Liberation Serif / Serif', css: '"Liberation Serif", Georgia, serif' },
  { id: 'mono', label: 'Monospace (Tabular)', css: 'ui-monospace, "JetBrains Mono", "Liberation Mono", monospace' },
];

export function resolveTableFontCss(id?: string): string {
  return TABLE_FONT_OPTIONS.find((f) => f.id === id)?.css ?? 'inherit';
}

export interface FileSettings {
  durationUnit: DurationUnit;
  visibleColumns: TaskColumnId[];
  barColors: Partial<BarColorSettings>; // empty/missing falls back to theme token
  barRadius: number; // 0..10
  barHeight: number; // 12..24
  bar3D: boolean;
  barLabelMode: GanttBarLabelMode;
  rowHeight: number; // 26..44
  timescaleMode: GanttTimescaleMode;
  showVerticalGrid: boolean;
  showHorizontalGrid: boolean;
  showAlternatingRows: boolean;
  showNonWorkingShading: boolean;
  showArrows: boolean;
  showStatusLine: boolean;
  showBaselineBars: boolean;
  showProgressOverlay: boolean;
  workingTime: WorkingTimeSettings;
  taskTable: TaskTableSettings;
}

export interface ColumnDefinition {
  id: TaskColumnId;
  label: string;
  defaultVisible: boolean;
  width: number;
  align: 'left' | 'right';
}

export const ALL_COLUMNS: ColumnDefinition[] = [
  { id: 'id', label: 'ID', defaultVisible: true, width: 42, align: 'left' },
  { id: 'wbs', label: 'WBS', defaultVisible: true, width: 58, align: 'left' },
  { id: 'name', label: 'Task Name', defaultVisible: true, width: 190, align: 'left' },
  { id: 'duration', label: 'Duration', defaultVisible: true, width: 78, align: 'right' },
  { id: 'percent', label: '% Complete', defaultVisible: true, width: 62, align: 'right' },
  { id: 'predecessors', label: 'Predecessors', defaultVisible: true, width: 92, align: 'left' },
  { id: 'start', label: 'Start', defaultVisible: false, width: 76, align: 'left' },
  { id: 'finish', label: 'Finish', defaultVisible: false, width: 76, align: 'left' },
  { id: 'slack', label: 'Slack', defaultVisible: false, width: 66, align: 'right' },
  { id: 'priority', label: 'Priority', defaultVisible: false, width: 64, align: 'right' },
  { id: 'resources', label: 'Resources', defaultVisible: false, width: 96, align: 'left' },
  { id: 'constraint', label: 'Constraint', defaultVisible: false, width: 78, align: 'left' },
];

export const PINNED_COLUMN_IDS: TaskColumnId[] = ['id', 'wbs', 'name'];
export const ALWAYS_VISIBLE_COLUMN_IDS: TaskColumnId[] = ['id', 'name'];

/** Keeps ID, optional WBS, and Task Name fixed at the front while preserving custom order for all other columns (including cf:*). */
export function normalizeVisibleColumns(cols: TaskColumnId[]): TaskColumnId[] {
  const valid = new Set<string>(ALL_COLUMNS.map((c) => c.id));
  const seen = new Set<TaskColumnId>();
  const unique: TaskColumnId[] = [];
  for (const id of cols) {
    if ((valid.has(id) || isCustomColumnId(id)) && !seen.has(id)) {
      seen.add(id);
      unique.push(id);
    }
  }
  const hasWbs = unique.includes('wbs');
  const rest = unique.filter((id) => !PINNED_COLUMN_IDS.includes(id));
  return ['id', ...(hasWbs ? (['wbs'] as TaskColumnId[]) : []), 'name', ...rest];
}

export function createDefaultFileSettings(): FileSettings {
  return {
    durationUnit: 'days',
    visibleColumns: normalizeVisibleColumns(ALL_COLUMNS.filter((c) => c.defaultVisible).map((c) => c.id)),
    barColors: {},
    barRadius: 7,
    barHeight: 19,
    bar3D: true,
    barLabelMode: 'resources',
    rowHeight: 32,
    timescaleMode: 'week_day',
    showVerticalGrid: true,
    showHorizontalGrid: true,
    showAlternatingRows: true,
    showNonWorkingShading: true,
    showArrows: true,
    showStatusLine: true,
    showBaselineBars: true,
    showProgressOverlay: true,
    workingTime: {
      hoursPerDay: 8,
      daysPerWeek: 5,
      workingWeekdays: [1, 2, 3, 4, 5],
      morningStart: '09:00',
      morningEnd: '12:00',
      afternoonStart: '13:00',
      afternoonEnd: '18:00',
    },
    taskTable: {
      fontFamily: 'system',
      fontSize: 12,
      fontColor: '',
      headerBg: '',
      headerTextColor: '',
      rowBg: '',
      alternateRowBg: '',
      summaryRowBg: '',
      showProjectSummaryTask: false,
    },
  };
}

export function durationUnitSuffix(unit: DurationUnit): string {
  switch (unit) {
    case 'minutes':
      return 'm';
    case 'hours':
      return 'h';
    case 'weeks':
      return 'w';
    default:
      return 'd';
  }
}

export function daysToUnit(days: number, unit: DurationUnit, wt: WorkingTimeSettings): number {
  const hpd = Math.max(1, wt.hoursPerDay || 8);
  const dpw = Math.max(1, wt.daysPerWeek || 5);
  let raw = days;
  if (unit === 'hours') raw = days * hpd;
  else if (unit === 'minutes') raw = days * hpd * 60;
  else if (unit === 'weeks') raw = days / dpw;
  return Math.round(raw * 100) / 100;
}

export function unitToDays(val: number, unit: DurationUnit, wt: WorkingTimeSettings): number {
  const hpd = Math.max(1, wt.hoursPerDay || 8);
  const dpw = Math.max(1, wt.daysPerWeek || 5);
  if (unit === 'hours') return val / hpd;
  if (unit === 'minutes') return val / (hpd * 60);
  if (unit === 'weeks') return val * dpw;
  return val;
}

export function formatDuration(days: number, unit: DurationUnit, wt: WorkingTimeSettings): string {
  const num = daysToUnit(days, unit, wt);
  const formatted = Number.isInteger(num) ? String(num) : num.toFixed(1).replace(/\.0$/, '');
  return `${formatted}${durationUnitSuffix(unit)}`;
}

export type ViewId =
  | 'gantt'
  | 'network'
  | 'resources'
  | 'task_usage'
  | 'resource_usage'
  | 'wbs'
  | 'report';

export interface Dependency {
  predecessorId: number;
  linkType: LinkType;
  lagDays: number; // negative = lead
}

export interface TaskItem {
  id: number;
  name: string;
  durationDays: number;
  percentComplete: number;
  outlineLevel: number;
  milestone: boolean;
  summary: boolean;
  effortDriven?: boolean;
  scheduleMode: ScheduleMode;
  constraintType: ConstraintType;
  constraintDate?: string; // YYYY-MM-DD
  deadline?: string; // YYYY-MM-DD
  priority: number; // 0..1000
  notes: string;
  dependencies: Dependency[];
  levelingDelayDays: number;
  bold?: boolean;
  italic?: boolean;
  highlight?: boolean;
  wbs: string;
  // Computed by CPM scheduler
  earlyStartDay: number;
  earlyFinishDay: number;
  lateStartDay: number;
  lateFinishDay: number;
  totalSlackDays: number;
  critical: boolean;
  missedDeadline: boolean;
  workHours: number;
  baselineStartDay?: number;
  baselineFinishDay?: number;
}

export interface ResourceItem {
  id: number;
  name: string;
  initials: string;
  type: ResourceType;
  maxUnits: number; // 1.0 == 100%
  standardRate: number;
  overtimeRate: number;
  group: string;
  email: string;
}

export interface AssignmentItem {
  id: number;
  taskId: number;
  resourceId: number;
  units: number; // 1.0 == 100%
  contour: ContourType;
  actualWorkByDay?: Record<string, number>; // ISO date -> integer minutes
  remainingWorkByDay?: Record<string, number>; // ISO date -> integer minutes
}

export type UsageDetailField = 'work' | 'actual_work' | 'remaining_work';

export function formatResourceId(id: number): string {
  return `RES-${String(Math.max(0, Math.floor(id))).padStart(3, '0')}`;
}

export function formatTaskId(id: number): string {
  return String(Math.max(0, Math.floor(id)));
}

export interface BaselineTaskSnapshot {
  startDay: number;
  finishDay: number;
  durationDays: number;
}

export interface BaselineRecord {
  slot: number; // 0 = Main Baseline, 1..9 = Baseline 1..9
  savedAt: string; // ISO timestamp
  tasks: Record<number, BaselineTaskSnapshot>;
}

export const BASELINE_SLOT_COUNT = 10; // 0 (Main) + 1..9

export function getBaselineLabel(slot: number): string {
  return slot === 0 ? 'Main Baseline' : `Baseline ${slot}`;
}

export function formatBaselineTimestamp(iso?: string): string {
  if (!iso) return 'Not saved yet';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return 'Not saved yet';
  return d.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

export interface ProjectData {
  title: string;
  author: string;
  company: string;
  startDate: string; // YYYY-MM-DD (Monday)
  statusDateDay: number; // working day offset from startDate
  holidays: string[]; // YYYY-MM-DD
  tasks: TaskItem[];
  resources: ResourceItem[];
  assignments: AssignmentItem[];
  baselines?: Record<number, BaselineRecord>;
  activeBaselineSlot?: number; // 0..9 displayed on Gantt chart
  customFields?: import('./customFields').CustomFieldDef[];
  nextTaskId: number;
  nextResourceId: number;
  nextAssignmentId: number;
}

export interface RibbonItemConfig {
  commandId: string;
  size: 'large' | 'small';
}

export interface RibbonGroupConfig {
  groupId: string;
  label: string;
  items: RibbonItemConfig[];
  dialogLauncher?: string;
}

export interface RibbonTabConfig {
  tabId: string;
  label: string;
  keytip: string;
  visible: boolean;
  custom?: boolean;
  groups: RibbonGroupConfig[];
}

export interface RibbonConfig {
  collapsed: boolean;
  qatCommands: string[];
  tabs: RibbonTabConfig[];
}

export interface AppSettings {
  theme: AppTheme;
  zoomPxPerDay: number;
  showCritical: boolean;
  showInspector: boolean;
  recentFiles: string[];
  ribbon: RibbonConfig;
  fileSettings: FileSettings;
  usageTimescale?: 'day' | 'week' | 'month';
  usageDateFormats?: Record<'day' | 'week' | 'month', string>;
  usageLeftColWidths?: [number, number, number];
  usageDetailRows?: UsageDetailField[];
  usageLeftColWidths5?: [number, number, number, number, number];
  usageLeftColOrder?: Array<'details' | 'work' | 'info'>;
  resourceColOrder?: string[];
  tableHiddenColumns?: Partial<Record<'resources' | 'wbs' | 'resource_usage' | 'task_usage', string[]>>;
  autoSaveEnabled?: boolean;
  autoSaveIntervalMinutes?: number;
  autoSaveKeepBackups?: number;
  language?: string;
}

export const SUPPORTED_LANGUAGE_OPTIONS: { code: string; label: string }[] = [
  { code: 'auto', label: 'Auto-detect (System Language)' },
  { code: 'en', label: 'English' },
  { code: 'de', label: 'Deutsch (German)' },
  { code: 'es', label: 'Español (Spanish)' },
  { code: 'zh_CN', label: '简体中文 (Simplified Chinese)' },
  { code: 'ja', label: '日本語 (Japanese)' },
  { code: 'pt_BR', label: 'Português (Brasil) (Brazilian Portuguese)' },
  { code: 'fr', label: 'Français (French)' },
  { code: 'ko', label: '한국어 (Korean)' },
];

export interface ThemeTokens {
  windowBg: string;
  surface: string;
  surfaceAlt: string;
  ribbonBg: string;
  tabStripBg: string;
  tabStripFg: string;
  tabActiveBorder: string;
  backstageRailBg: string;
  border: string;
  text: string;
  muted: string;
  hover: string;
  accent: string;
  accentHover: string;
  critical: string;
  taskBar: string;
  summaryBar: string;
  weekendBg: string;
  statusLine: string;
}

export const THEME_TOKENS: Record<AppTheme, ThemeTokens> = {
  light: {
    windowBg: '#F3F2F1',
    surface: '#FFFFFF',
    surfaceAlt: '#FAF9F8',
    ribbonBg: '#FFFFFF',
    tabStripBg: '#F3F2F1',
    tabStripFg: '#242424',
    tabActiveBorder: '#0F6CBD',
    backstageRailBg: '#185ABD',
    border: '#E1DFDD',
    text: '#201F1E',
    muted: '#605E5C',
    hover: '#EDEBE9',
    accent: '#0F6CBD',
    accentHover: '#115EA3',
    critical: '#C50F1F',
    taskBar: '#0F6CBD',
    summaryBar: '#323130',
    weekendBg: '#F5F4F2',
    statusLine: '#0B6A0B',
  },
  dark: {
    windowBg: '#1E1E1E',
    surface: '#252526',
    surfaceAlt: '#2C2C30',
    ribbonBg: '#252526',
    tabStripBg: '#18181B',
    tabStripFg: '#F3F4F6',
    tabActiveBorder: '#38BDF8',
    backstageRailBg: '#0F3758',
    border: '#3C3C42',
    text: '#F3F4F6',
    muted: '#A1A1AA',
    hover: '#333338',
    accent: '#2899F5',
    accentHover: '#4AA8F7',
    critical: '#F1707B',
    taskBar: '#2899F5',
    summaryBar: '#D4D4D8',
    weekendBg: '#2B2B2F',
    statusLine: '#6CCB5F',
  },
  colorful: {
    windowBg: '#F4F7F5',
    surface: '#FFFFFF',
    surfaceAlt: '#EFF5F1',
    ribbonBg: '#FFFFFF',
    tabStripBg: '#1D6F42',
    tabStripFg: '#FFFFFF',
    tabActiveBorder: '#FFFFFF',
    backstageRailBg: '#1D6F42',
    border: '#D5E0D9',
    text: '#1C2420',
    muted: '#526059',
    hover: '#E6F0EA',
    accent: '#1D6F42',
    accentHover: '#165734',
    critical: '#C50F1F',
    taskBar: '#1D6F42',
    summaryBar: '#1F2933',
    weekendBg: '#EEF4F0',
    statusLine: '#0F6CBD',
  },
};

export const COMMAND_LABELS: Record<string, string> = {
  save: 'Save',
  undo: 'Undo',
  redo: 'Redo',
  view_gantt: 'Gantt Chart',
  view_network: 'Network',
  view_wbs: 'WBS View',
  view_task_usage: 'Task Usage',
  view_resources: 'Resource Sheet',
  view_resource_usage: 'Resource Usage',
  view_report: 'Reports',
  paste: 'Paste',
  cut: 'Cut',
  copy: 'Copy',
  toggle_bold: 'Bold',
  toggle_italic: 'Italic',
  highlight_bar: 'Highlight',
  mark_on_track: 'On Track',
  indent: 'Indent',
  outdent: 'Outdent',
  link_tasks: 'Link Tasks',
  unlink_tasks: 'Unlink',
  insert_task: 'Task',
  insert_summary: 'Summary',
  insert_milestone: 'Milestone',
  delete_task: 'Delete',
  inspect_task: 'Information',
  add_resource: 'Add Resource',
  resource_info: 'Details',
  resource_calendar: 'Work Time',
  level_all: 'Level All',
  clear_leveling: 'Clear Level',
  assign_resource: 'Assign',
  set_baseline: 'Save Baseline',
  project_info: 'Project Info',
  custom_fields: 'Custom Fields',
  file_settings: 'File Settings',
  edit_calendars: 'Change Time',
  recalculate: 'Schedule',
  toggle_critical: 'Critical Path',
  set_status_date: 'Status Date',
  update_project: 'Update',
  filter_critical: 'Critical Only',
  expand_all: 'Expand All',
  collapse_all: 'Collapse All',
  table_columns: 'Table Columns',
  zoom_in: 'Zoom In',
  zoom_out: 'Zoom Out',
  zoom_fit: 'Entire Project',
  toggle_inspector: 'Details Pane',
  toggle_ribbon: 'Collapse',
  open_options: 'Options',
  export_pdf: 'Export PDF',
  export_xml: 'Export XML',
  export_csv: 'Export CSV',
  open_help: 'Help Center',
  open_customizations_help: 'Customizations',
  open_history: 'Undo History',
  open_about: 'About',
  open_shortcuts: 'Shortcuts',
};

export function createDefaultRibbon(): RibbonConfig {
  return {
    collapsed: false,
    qatCommands: ['save', 'undo', 'redo'],
    tabs: [
      {
        tabId: 'task',
        label: 'Task',
        keytip: 'H',
        visible: true,
        groups: [
          {
            groupId: 'task_view',
            label: 'View',
            items: [
              { commandId: 'view_gantt', size: 'large' },
              { commandId: 'view_network', size: 'small' },
              { commandId: 'view_wbs', size: 'small' },
            ],
          },
          {
            groupId: 'task_clipboard',
            label: 'Clipboard',
            items: [
              { commandId: 'paste', size: 'large' },
              { commandId: 'cut', size: 'small' },
              { commandId: 'copy', size: 'small' },
            ],
          },
          {
            groupId: 'task_font',
            label: 'Font',
            dialogLauncher: 'open_options',
            items: [
              { commandId: 'toggle_bold', size: 'small' },
              { commandId: 'toggle_italic', size: 'small' },
              { commandId: 'highlight_bar', size: 'small' },
            ],
          },
          {
            groupId: 'task_schedule',
            label: 'Schedule',
            items: [
              { commandId: 'mark_on_track', size: 'small' },
              { commandId: 'indent', size: 'small' },
              { commandId: 'outdent', size: 'small' },
              { commandId: 'link_tasks', size: 'large' },
              { commandId: 'unlink_tasks', size: 'small' },
            ],
          },
          {
            groupId: 'task_tasks',
            label: 'Tasks',
            items: [
              { commandId: 'insert_task', size: 'large' },
              { commandId: 'insert_milestone', size: 'large' },
              { commandId: 'delete_task', size: 'small' },
              { commandId: 'inspect_task', size: 'large' },
            ],
          },
        ],
      },
      {
        tabId: 'resource',
        label: 'Resource',
        keytip: 'R',
        visible: true,
        groups: [
          {
            groupId: 'res_insert',
            label: 'Insert',
            items: [
              { commandId: 'add_resource', size: 'large' },
              { commandId: 'view_resources', size: 'large' },
            ],
          },
          {
            groupId: 'res_props',
            label: 'Properties',
            items: [
              { commandId: 'assign_resource', size: 'large' },
              { commandId: 'resource_calendar', size: 'small' },
            ],
          },
          {
            groupId: 'res_level',
            label: 'Level',
            items: [
              { commandId: 'level_all', size: 'large' },
              { commandId: 'clear_leveling', size: 'small' },
            ],
          },
          {
            groupId: 'res_assign',
            label: 'Assignments',
            items: [
              { commandId: 'view_resource_usage', size: 'large' },
              { commandId: 'view_task_usage', size: 'small' },
            ],
          },
        ],
      },
      {
        tabId: 'project',
        label: 'Project',
        keytip: 'P',
        visible: true,
        groups: [
          {
            groupId: 'proj_insert',
            label: 'Insert',
            items: [
              { commandId: 'insert_summary', size: 'large' },
              { commandId: 'set_baseline', size: 'large' },
            ],
          },
          {
            groupId: 'proj_props',
            label: 'Properties',
            dialogLauncher: 'file_settings',
            items: [
              { commandId: 'project_info', size: 'large' },
              { commandId: 'custom_fields', size: 'large' },
              { commandId: 'file_settings', size: 'large' },
              { commandId: 'edit_calendars', size: 'large' },
            ],
          },
          {
            groupId: 'proj_schedule',
            label: 'Schedule',
            items: [
              { commandId: 'recalculate', size: 'large' },
              { commandId: 'toggle_critical', size: 'small' },
            ],
          },
          {
            groupId: 'proj_status',
            label: 'Status',
            items: [
              { commandId: 'set_status_date', size: 'large' },
              { commandId: 'update_project', size: 'small' },
            ],
          },
        ],
      },
      {
        tabId: 'view',
        label: 'View',
        keytip: 'W',
        visible: true,
        groups: [
          {
            groupId: 'view_tasks',
            label: 'Task Views',
            items: [
              { commandId: 'view_gantt', size: 'large' },
              { commandId: 'view_network', size: 'large' },
              { commandId: 'view_wbs', size: 'small' },
              { commandId: 'view_task_usage', size: 'small' },
            ],
          },
          {
            groupId: 'view_res',
            label: 'Resource Views',
            items: [
              { commandId: 'view_resources', size: 'large' },
              { commandId: 'view_resource_usage', size: 'small' },
            ],
          },
          {
            groupId: 'view_data',
            label: 'Data',
            items: [
              { commandId: 'filter_critical', size: 'small' },
              { commandId: 'expand_all', size: 'small' },
              { commandId: 'collapse_all', size: 'small' },
              { commandId: 'table_columns', size: 'large' },
            ],
          },
          {
            groupId: 'view_zoom',
            label: 'Zoom',
            items: [
              { commandId: 'zoom_in', size: 'small' },
              { commandId: 'zoom_out', size: 'small' },
              { commandId: 'zoom_fit', size: 'large' },
            ],
          },
          {
            groupId: 'view_split',
            label: 'Split View',
            items: [{ commandId: 'toggle_inspector', size: 'large' }],
          },
          {
            groupId: 'view_window',
            label: 'Window',
            items: [
              { commandId: 'toggle_ribbon', size: 'small' },
              { commandId: 'open_options', size: 'small' },
            ],
          },
        ],
      },
      {
        tabId: 'report',
        label: 'Report',
        keytip: 'E',
        visible: true,
        groups: [
          {
            groupId: 'rep_dash',
            label: 'Dashboards',
            items: [
              { commandId: 'view_report', size: 'large' },
              { commandId: 'export_pdf', size: 'large' },
            ],
          },
          {
            groupId: 'rep_export',
            label: 'Export',
            items: [
              { commandId: 'export_xml', size: 'small' },
              { commandId: 'export_csv', size: 'small' },
            ],
          },
        ],
      },
      {
        tabId: 'help',
        label: 'Help',
        keytip: 'Y',
        visible: true,
        groups: [
          {
            groupId: 'help_docs',
            label: 'Interactive Help',
            items: [
              { commandId: 'open_help', size: 'large' },
              { commandId: 'open_history', size: 'large' },
              { commandId: 'open_about', size: 'large' },
            ],
          },
        ],
      },
    ],
  };
}
