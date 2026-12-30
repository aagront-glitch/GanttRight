export type LinkType = 'FS' | 'SS' | 'FF' | 'SF';
export type ConstraintType = 'ASAP' | 'ALAP' | 'MSO' | 'MFO' | 'SNET' | 'SNLT' | 'FNET' | 'FNLT';
export type ScheduleMode = 'fixed_duration' | 'fixed_units' | 'fixed_work';
export type ResourceType = 'work' | 'material' | 'cost';
export type ContourType = 'flat' | 'front_loaded' | 'back_loaded' | 'bell';
export type AppTheme = 'light' | 'dark' | 'colorful';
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
}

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
  set_baseline: 'Set Baseline',
  project_info: 'Project Info',
  edit_calendars: 'Change Time',
  recalculate: 'Schedule',
  toggle_critical: 'Critical Path',
  set_status_date: 'Status Date',
  update_project: 'Update',
  filter_critical: 'Critical Only',
  expand_all: 'Expand All',
  collapse_all: 'Collapse All',
  zoom_in: 'Zoom In',
  zoom_out: 'Zoom Out',
  zoom_fit: 'Entire Project',
  toggle_inspector: 'Details Pane',
  toggle_ribbon: 'Collapse',
  open_options: 'Options',
  export_pdf: 'Export PDF',
  export_xml: 'Export XML',
  export_csv: 'Export CSV',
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
            items: [
              { commandId: 'project_info', size: 'large' },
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
            label: 'Documentation',
            items: [
              { commandId: 'open_about', size: 'large' },
              { commandId: 'open_shortcuts', size: 'small' },
            ],
          },
        ],
      },
    ],
  };
}
