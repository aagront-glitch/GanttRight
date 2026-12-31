/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import { useEffect, useMemo, useRef, useState } from 'react';
import { BarChart3, CalendarRange, FileSpreadsheet, FolderTree, GitBranch, Users } from 'lucide-react';
import { BackstageView } from './components/ganttcraft/BackstageView';
import { CustomFieldsModal } from './components/ganttcraft/CustomFieldsModal';
import { FileSettingsModal } from './components/ganttcraft/FileSettingsModal';
import { FluentRibbon } from './components/ganttcraft/FluentRibbon';
import { GanttSplitView } from './components/ganttcraft/GanttSplitView';
import { HelpPanel, type HelpSectionId } from './components/ganttcraft/HelpPanel';
import { OptionsModal } from './components/ganttcraft/OptionsModal';
import { OtherViews } from './components/ganttcraft/OtherViews';
import { CrashRecoveryModal, RecoverySnapshotsModal } from './components/ganttcraft/RecoveryModal';
import { SaveBaselineModal } from './components/ganttcraft/SaveBaselineModal';
import { TableColumnsModal, type SelectableColumnDef } from './components/ganttcraft/TableColumnsModal';
import { TaskDetailsModal } from './components/ganttcraft/TaskDetailsModal';
import {
  clearRecoverySession,
  deleteRecoverySnapshot,
  detectUnrecoveredSession,
  formatRecoveryTime,
  formatShortClock,
  listRecoverySnapshots,
  saveRecoverySnapshot,
  type RecoverySnapshot,
} from './ganttcraft/recovery';
import {
  BASELINED_LINUX_RELEASE,
  PRE_RELEASE_LINUX_BUILD,
  downloadLinuxPreReleaseZip,
  downloadLinuxProjectZip,
} from './ganttcraft/linuxBundle';
import { importMppToProject } from './ganttcraft/mppImport';
import {
  createSampleProjectData,
  exportProjectToCsv,
  exportProjectToMspXml,
  fmtShortDate,
  importMspXmlToProject,
  levelProjectResourcesWithSteps,
  scheduleProject,
} from './ganttcraft/scheduler';
import {
  applyAssignmentBucketWorkEdit,
  DEFAULT_DATE_FORMATS,
  DEFAULT_USAGE_DETAIL_ROWS,
  resolveDateFormat,
  type UsageTimeScale,
} from './ganttcraft/timephased';
import {
  createDefaultFileSettings,
  createDefaultRibbon,
  getBaselineLabel,
  MAX_TASK_PREDECESSORS,
  MAX_TASK_RESOURCES,
  normalizeVisibleColumns,
  THEME_TOKENS,
  type AppSettings,
  type BaselineRecord,
  type LinkType,
  type ProjectData,
  type ResourceItem,
  type TaskItem,
  type UsageDetailField,
  type ViewId,
} from './ganttcraft/types';

const SETTINGS_KEY = 'ganttcraft.settings.v1';
const PROJECT_SAVE_KEY = 'ganttcraft.savedProject.v1';

interface SavedProjectBundle {
  savedAt: string;
  project: ProjectData;
}

function loadSavedProjectBundle(): SavedProjectBundle | null {
  try {
    const raw = localStorage.getItem(PROJECT_SAVE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as SavedProjectBundle;
    if (!parsed?.project?.tasks) return null;
    return parsed;
  } catch {
    return null;
  }
}

interface ReversibleCommand {
  label: string;
  apply: (p: ProjectData) => ProjectData;
  revert: (p: ProjectData) => ProjectData;
  children?: ReversibleCommand[];
}

function createCompoundCommand(label: string, children: ReversibleCommand[]): ReversibleCommand {
  return {
    label,
    children,
    apply: (p) => children.reduce((acc, cmd) => cmd.apply(acc), p),
    revert: (p) => [...children].reverse().reduce((acc, cmd) => cmd.revert(acc), p),
  };
}

function ensureFileSettingsInRibbon(ribbon: AppSettings['ribbon']): AppSettings['ribbon'] {
  return {
    ...ribbon,
    tabs: ribbon.tabs.map((tab) => {
      if (tab.tabId !== 'project') return tab;
      const alreadyHas = tab.groups.some((g) => g.items.some((it) => it.commandId === 'file_settings'));
      if (alreadyHas) return tab;
      return {
        ...tab,
        groups: tab.groups.map((grp) =>
          grp.groupId === 'proj_props'
            ? {
                ...grp,
                dialogLauncher: 'file_settings',
                items: [
                  ...grp.items.slice(0, 1),
                  { commandId: 'file_settings', size: 'large' as const },
                  ...grp.items.slice(1),
                ],
              }
            : grp
        ),
      };
    }),
  };
}

function ensureCustomFieldsInRibbon(ribbon: AppSettings['ribbon']): AppSettings['ribbon'] {
  return {
    ...ribbon,
    tabs: ribbon.tabs.map((tab) => {
      if (tab.tabId !== 'project') return tab;
      const alreadyHas = tab.groups.some((g) => g.items.some((it) => it.commandId === 'custom_fields'));
      if (alreadyHas) return tab;
      return {
        ...tab,
        groups: tab.groups.map((grp) => {
          if (grp.groupId !== 'proj_props') return grp;
          const idx = grp.items.findIndex((it) => it.commandId === 'file_settings');
          const items = [...grp.items];
          items.splice(idx >= 0 ? idx : items.length, 0, { commandId: 'custom_fields', size: 'large' as const });
          return { ...grp, items };
        }),
      };
    }),
  };
}

function ensureHelpInRibbon(ribbon: AppSettings['ribbon']): AppSettings['ribbon'] {
  return {
    ...ribbon,
    tabs: ribbon.tabs.map((tab) => {
      if (tab.tabId !== 'help') return tab;
      const filteredGroups = tab.groups.map((g) => ({
        ...g,
        items: g.items
          .filter(
            (it) => it.commandId !== 'open_customizations_help' && it.commandId !== 'open_shortcuts'
          )
          .map((it) =>
            it.commandId === 'open_help' ||
            it.commandId === 'open_history' ||
            it.commandId === 'open_about'
              ? { ...it, size: 'large' as const }
              : it
          ),
      }));
      const hasHelp = filteredGroups.some((g) => g.items.some((it) => it.commandId === 'open_help'));
      if (hasHelp) {
        return {
          ...tab,
          groups: filteredGroups,
        };
      }
      return {
        ...tab,
        groups: [
          {
            groupId: 'help_docs',
            label: 'Interactive Help',
            items: [
              { commandId: 'open_help', size: 'large' as const },
              { commandId: 'open_history', size: 'large' as const },
              { commandId: 'open_about', size: 'large' as const },
            ],
          },
        ],
      };
    }),
  };
}

type OtherTableViewId = 'resources' | 'wbs' | 'resource_usage' | 'task_usage';

const OTHER_TABLE_COLUMNS_META: Record<
  OtherTableViewId,
  { title: string; subtitle: string; columns: SelectableColumnDef[] }
> = {
  resources: {
    title: 'Resource Sheet Columns',
    subtitle: 'Choose which columns appear in the Resource Sheet table.',
    columns: [
      { id: 'name', label: 'Name', locked: true },
      { id: 'initials', label: 'Initials' },
      { id: 'type', label: 'Type' },
      { id: 'maxUnits', label: 'Max Units' },
      { id: 'standardRate', label: 'Std Rate ($/h)' },
      { id: 'group', label: 'Group' },
      { id: 'action', label: 'Action' },
    ],
  },
  wbs: {
    title: 'WBS View Columns',
    subtitle: 'Choose which columns appear in the Work Breakdown Structure table.',
    columns: [
      { id: 'wbs', label: 'WBS' },
      { id: 'task', label: 'Task', locked: true },
      { id: 'duration', label: 'Duration' },
      { id: 'work', label: 'Work' },
      { id: 'progress', label: 'Progress' },
      { id: 'slack', label: 'Slack' },
      { id: 'critical', label: 'Critical' },
    ],
  },
  resource_usage: {
    title: 'Resource Usage Columns',
    subtitle: 'Choose which columns appear on the left Table Area.',
    columns: [
      { id: 'id', label: 'ID', locked: true },
      { id: 'name', label: 'Resource / Task', locked: true },
      { id: 'details', label: 'Details' },
      { id: 'work', label: 'Total' },
      { id: 'info', label: 'Info' },
    ],
  },
  task_usage: {
    title: 'Task Usage Columns',
    subtitle: 'Choose which columns appear on the left Table Area.',
    columns: [
      { id: 'id', label: 'ID', locked: true },
      { id: 'name', label: 'Task / Resource', locked: true },
      { id: 'details', label: 'Details' },
      { id: 'work', label: 'Total' },
      { id: 'info', label: 'Info' },
    ],
  },
};

function isTableView(view: ViewId): boolean {
  return view !== 'network' && view !== 'report';
}

function ensureTableColumnsInRibbon(ribbon: AppSettings['ribbon']): AppSettings['ribbon'] {
  return {
    ...ribbon,
    tabs: ribbon.tabs.map((tab) => {
      if (tab.tabId !== 'view') return tab;
      return {
        ...tab,
        groups: tab.groups.map((grp) => {
          if (grp.groupId !== 'view_data') return grp;
          if (grp.items.some((it) => it.commandId === 'table_columns')) return grp;
          return {
            ...grp,
            items: [...grp.items, { commandId: 'table_columns', size: 'large' as const }],
          };
        }),
      };
    }),
  };
}

function loadSettings(): AppSettings {
  const defaultFile = createDefaultFileSettings();
  const fallback: AppSettings = {
    theme: 'colorful',
    zoomPxPerDay: 34,
    showCritical: true,
    showInspector: true,
    recentFiles: [],
    ribbon: createDefaultRibbon(),
    fileSettings: defaultFile,
    usageTimescale: 'day',
    usageDateFormats: { ...DEFAULT_DATE_FORMATS },
    usageLeftColWidths: [220, 72, 128],
    usageLeftColWidths5: [74, 210, 82, 72, 128],
    usageDetailRows: [...DEFAULT_USAGE_DETAIL_ROWS],
    autoSaveEnabled: true,
    autoSaveIntervalMinutes: 1,
    autoSaveKeepBackups: 5,
  };
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw) as Partial<AppSettings>;
    const validDetailFields: UsageDetailField[] = ['work', 'actual_work', 'remaining_work'];
    const parsedDetails = Array.isArray(parsed.usageDetailRows)
      ? parsed.usageDetailRows.filter((f): f is UsageDetailField =>
          validDetailFields.includes(f as UsageDetailField)
        )
      : [];
    const dedupedDetails = validDetailFields.filter((f) => parsedDetails.includes(f));
    return {
      ...fallback,
      ...parsed,
      ribbon: ensureTableColumnsInRibbon(
        ensureHelpInRibbon(
          ensureCustomFieldsInRibbon(
            ensureFileSettingsInRibbon(
              parsed.ribbon?.tabs?.length ? parsed.ribbon : fallback.ribbon
            )
          )
        )
      ),
      fileSettings: {
        ...defaultFile,
        ...(parsed.fileSettings ?? {}),
        visibleColumns: normalizeVisibleColumns(
          Array.isArray(parsed.fileSettings?.visibleColumns)
            ? parsed.fileSettings.visibleColumns
            : defaultFile.visibleColumns
        ),
        barColors: {
          ...defaultFile.barColors,
          ...(parsed.fileSettings?.barColors ?? {}),
        },
        workingTime: {
          ...defaultFile.workingTime,
          ...(parsed.fileSettings?.workingTime ?? {}),
        },
        taskTable: {
          ...defaultFile.taskTable,
          ...(parsed.fileSettings?.taskTable ?? {}),
        },
      },
      usageTimescale:
        parsed.usageTimescale === 'week' || parsed.usageTimescale === 'month'
          ? parsed.usageTimescale
          : 'day',
      usageDateFormats: {
        ...DEFAULT_DATE_FORMATS,
        ...(parsed.usageDateFormats ?? {}),
      },
      usageLeftColWidths:
        Array.isArray(parsed.usageLeftColWidths) && parsed.usageLeftColWidths.length === 3
          ? (parsed.usageLeftColWidths.map((w) => Math.max(48, Math.min(560, Number(w) || 120))) as [number, number, number])
          : [220, 72, 128],
      usageLeftColWidths5:
        Array.isArray(parsed.usageLeftColWidths5) && parsed.usageLeftColWidths5.length === 5
          ? (parsed.usageLeftColWidths5.map((w) => Math.max(48, Math.min(560, Number(w) || 96))) as [number, number, number, number, number])
          : [74, 210, 82, 72, 128],
      usageDetailRows: dedupedDetails.length > 0 ? dedupedDetails : [...DEFAULT_USAGE_DETAIL_ROWS],
      tableHiddenColumns: parsed.tableHiddenColumns
        ? {
            ...parsed.tableHiddenColumns,
            ...(Array.isArray(parsed.tableHiddenColumns.resource_usage)
              ? {
                  resource_usage: parsed.tableHiddenColumns.resource_usage.filter(
                    (c) => c !== 'id' && c !== 'name'
                  ),
                }
              : {}),
            ...(Array.isArray(parsed.tableHiddenColumns.task_usage)
              ? {
                  task_usage: parsed.tableHiddenColumns.task_usage.filter(
                    (c) => c !== 'id' && c !== 'name'
                  ),
                }
              : {}),
          }
        : undefined,
    };
  } catch {
    return fallback;
  }
}

function triggerDownload(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function App() {
  const [settings, setSettings] = useState<AppSettings>(loadSettings);
  const [project, setProject] = useState<ProjectData>(
    () => loadSavedProjectBundle()?.project ?? createSampleProjectData()
  );
  const [lastSavedAt, setLastSavedAt] = useState<string | null>(
    () => loadSavedProjectBundle()?.savedAt ?? null
  );
  const [activeView, setActiveView] = useState<ViewId>('gantt');
  const [selectedTaskId, setSelectedTaskId] = useState<number | null>(6);
  const [taskDetailsModalId, setTaskDetailsModalId] = useState<number | null>(null);
  const [backstageSection, setBackstageSection] = useState<string | null>(null);
  const [optionsOpen, setOptionsOpen] = useState(false);
  const [fileSettingsTab, setFileSettingsTab] = useState<'bars' | 'columns' | 'task_table' | 'working_time' | 'gantt' | null>(null);
  const [customFieldsModalOpen, setCustomFieldsModalOpen] = useState(false);
  const [tableColumnsView, setTableColumnsView] = useState<OtherTableViewId | null>(null);
  const [baselineModalOpen, setBaselineModalOpen] = useState(false);
  const [helpSection, setHelpSection] = useState<HelpSectionId | null>(null);
  const [keytipsVisible, setKeytipsVisible] = useState(false);
  const [clipboardTask, setClipboardTask] = useState<TaskItem | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [usageExpandSignal, setUsageExpandSignal] = useState<{ kind: 'expand' | 'collapse'; seq: number } | null>(null);
  const [isDirty, setIsDirty] = useState(false);
  const [lastAutoSavedAt, setLastAutoSavedAt] = useState<string | null>(null);
  const [pendingRecovery, setPendingRecovery] = useState<RecoverySnapshot | null>(null);
  const [recoveryBrowserOpen, setRecoveryBrowserOpen] = useState(false);
  const [recoverySnapshots, setRecoverySnapshots] = useState<RecoverySnapshot[]>(() => listRecoverySnapshots());

  const undoStack = useRef<ReversibleCommand[]>([]);
  const redoStack = useRef<ReversibleCommand[]>([]);
  const [, bumpHistory] = useState(0);
  const didMountProjectRef = useRef(false);
  const skipNextDirtyMarkRef = useRef(false);
  const latestProjectRef = useRef(project);
  const isDirtyRef = useRef(isDirty);
  const settingsRef = useRef(settings);

  const tokens = THEME_TOKENS[settings.theme];
  const scheduled = useMemo(
    () => scheduleProject(project, settings.fileSettings.workingTime.hoursPerDay),
    [project, settings.fileSettings.workingTime.hoursPerDay]
  );

  useEffect(() => {
    try {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
    } catch {
      // ignore storage quota errors
    }
  }, [settings]);

  useEffect(() => {
    latestProjectRef.current = scheduled.project;
  }, [scheduled.project]);

  useEffect(() => {
    isDirtyRef.current = isDirty;
  }, [isDirty]);

  useEffect(() => {
    settingsRef.current = settings;
  }, [settings]);

  // Detect any unrecovered dirty session from a previous crash/reload on startup
  useEffect(() => {
    const candidate = detectUnrecoveredSession();
    if (candidate) {
      setRecoverySnapshots(listRecoverySnapshots());
      setPendingRecovery(candidate);
    }
  }, []);

  // Mark project dirty after user edits (skip initial mount and explicit Save/Open/New/Recover)
  useEffect(() => {
    if (!didMountProjectRef.current) {
      didMountProjectRef.current = true;
      return;
    }
    if (skipNextDirtyMarkRef.current) {
      skipNextDirtyMarkRef.current = false;
      return;
    }
    setIsDirty(true);
  }, [project]);

  // Background periodic Auto Save timer
  const autoSaveEnabled = settings.autoSaveEnabled ?? true;
  const autoSaveIntervalMin = Math.max(1, settings.autoSaveIntervalMinutes ?? 2);
  const autoSaveKeepBackups = Math.max(1, settings.autoSaveKeepBackups ?? 5);

  useEffect(() => {
    if (!autoSaveEnabled) return;
    const id = window.setInterval(() => {
      if (!isDirtyRef.current) return;
      const snap = saveRecoverySnapshot(latestProjectRef.current, autoSaveKeepBackups, 'autosave', true);
      if (snap) {
        setLastAutoSavedAt(snap.savedAt);
        setRecoverySnapshots(listRecoverySnapshots());
      }
    }, autoSaveIntervalMin * 60 * 1000);
    return () => window.clearInterval(id);
  }, [autoSaveEnabled, autoSaveIntervalMin, autoSaveKeepBackups]);

  // Flush an immediate recovery snapshot when tab is hidden or closing with unsaved changes
  useEffect(() => {
    const flushOnExit = () => {
      const cfg = settingsRef.current;
      if (!(cfg.autoSaveEnabled ?? true) || !isDirtyRef.current) return;
      saveRecoverySnapshot(
        latestProjectRef.current,
        cfg.autoSaveKeepBackups ?? 5,
        'tab_hide',
        true
      );
    };
    const onVisChange = () => {
      if (document.visibilityState === 'hidden') flushOnExit();
    };
    window.addEventListener('pagehide', flushOnExit);
    document.addEventListener('visibilitychange', onVisChange);
    return () => {
      window.removeEventListener('pagehide', flushOnExit);
      document.removeEventListener('visibilitychange', onVisChange);
    };
  }, []);

  const notify = (message: string) => {
    setNotice(message);
    window.setTimeout(() => {
      setNotice((prev) => (prev === message ? null : prev));
    }, 2400);
  };

  const execCommand = (cmd: ReversibleCommand) => {
    setProject((prev) => scheduleProject(cmd.apply(prev)).project);
    undoStack.current.push(cmd);
    if (undoStack.current.length > 80) undoStack.current.shift();
    redoStack.current = [];
    bumpHistory((n) => n + 1);
  };

  const undo = () => {
    const cmd = undoStack.current.pop();
    if (!cmd) return;
    setProject((prev) => scheduleProject(cmd.revert(prev)).project);
    redoStack.current.push(cmd);
    bumpHistory((n) => n + 1);
    notify(`Undid: ${cmd.label}`);
  };

  const redo = () => {
    const cmd = redoStack.current.pop();
    if (!cmd) return;
    setProject((prev) => scheduleProject(cmd.apply(prev)).project);
    undoStack.current.push(cmd);
    bumpHistory((n) => n + 1);
    notify(`Redid: ${cmd.label}`);
  };

  const undoSteps = (count: number) => {
    const stepsToUndo = Math.min(count, undoStack.current.length);
    if (stepsToUndo <= 0) return;
    const popped: ReversibleCommand[] = [];
    for (let i = 0; i < stepsToUndo; i++) {
      const cmd = undoStack.current.pop();
      if (!cmd) break;
      popped.push(cmd);
    }
    setProject((prev) =>
      popped.reduce((acc, cmd) => scheduleProject(cmd.revert(acc)).project, prev)
    );
    popped.forEach((cmd) => redoStack.current.push(cmd));
    bumpHistory((n) => n + 1);
    notify(
      popped.length === 1 ? `Undid: ${popped[0].label}` : `Undid ${popped.length} history steps`
    );
  };

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'F1') {
        e.preventDefault();
        setHelpSection('start');
      } else if (e.key === 'Alt' && !e.ctrlKey && !e.metaKey) {
        setKeytipsVisible((v) => !v);
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        undo();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') {
        e.preventDefault();
        redo();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        handleExportXml();
        notify('Exported MS Project XML (MSPDI 2007)');
      } else if (e.key === 'Escape') {
        setKeytipsVisible(false);
        setHelpSection(null);
        setBackstageSection(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  });

  const handleEditTask = (id: number, patch: Partial<TaskItem>) => {
    const current = project.tasks.find((t) => t.id === id);
    if (!current) return;
    const prevPatch: Partial<TaskItem> = {};
    (Object.keys(patch) as (keyof TaskItem)[]).forEach((key) => {
      (prevPatch as Record<string, unknown>)[key] = current[key];
    });
    execCommand({
      label: `Edit ${current.name}`,
      apply: (p) => ({
        ...p,
        tasks: p.tasks.map((t) => (t.id === id ? { ...t, ...patch } : t)),
      }),
      revert: (p) => ({
        ...p,
        tasks: p.tasks.map((t) => (t.id === id ? { ...t, ...prevPatch } : t)),
      }),
    });
  };

  const handleAddLink = (predId: number, succId: number, linkType: LinkType, lagDays = 0) => {
    if (predId === succId) return;
    const succ = project.tasks.find((t) => t.id === succId);
    if (!succ || succ.dependencies.some((d) => d.predecessorId === predId)) return;
    if (succ.dependencies.length >= MAX_TASK_PREDECESSORS) {
      notify(`Maximum of ${MAX_TASK_PREDECESSORS} predecessors per task reached`);
      return;
    }
    execCommand({
      label: `Link #${predId} → #${succId}`,
      apply: (p) => ({
        ...p,
        tasks: p.tasks.map((t) =>
          t.id === succId
            ? { ...t, dependencies: [...t.dependencies, { predecessorId: predId, linkType, lagDays }] }
            : t
        ),
      }),
      revert: (p) => ({
        ...p,
        tasks: p.tasks.map((t) =>
          t.id === succId
            ? { ...t, dependencies: t.dependencies.filter((d) => d.predecessorId !== predId) }
            : t
        ),
      }),
    });
    notify(`Linked task #${predId} → #${succId} (${linkType})`);
  };

  const handleUpdateLink = (
    succId: number,
    oldPredId: number,
    patch: { predecessorId?: number; linkType?: LinkType; lagDays?: number }
  ) => {
    const succ = project.tasks.find((t) => t.id === succId);
    if (!succ) return;
    const idx = succ.dependencies.findIndex((d) => d.predecessorId === oldPredId);
    if (idx < 0) return;
    const prev = succ.dependencies[idx];
    const nextPredId = patch.predecessorId ?? prev.predecessorId;
    if (nextPredId === succId) return;
    if (
      nextPredId !== oldPredId &&
      succ.dependencies.some((d) => d.predecessorId === nextPredId)
    ) {
      notify(`Task #${nextPredId} is already a predecessor`);
      return;
    }
    const nextDep = {
      predecessorId: nextPredId,
      linkType: patch.linkType ?? prev.linkType,
      lagDays: patch.lagDays !== undefined && Number.isFinite(patch.lagDays)
        ? Math.round(patch.lagDays * 100) / 100
        : prev.lagDays,
    };
    if (
      nextDep.predecessorId === prev.predecessorId &&
      nextDep.linkType === prev.linkType &&
      nextDep.lagDays === prev.lagDays
    ) {
      return;
    }
    execCommand({
      label: `Edit predecessor #${prev.predecessorId} on #${succId}`,
      apply: (p) => ({
        ...p,
        tasks: p.tasks.map((t) => {
          if (t.id !== succId) return t;
          const nextDeps = t.dependencies.map((d) =>
            d.predecessorId === oldPredId ? nextDep : d
          );
          return { ...t, dependencies: nextDeps };
        }),
      }),
      revert: (p) => ({
        ...p,
        tasks: p.tasks.map((t) => {
          if (t.id !== succId) return t;
          const nextDeps = t.dependencies.map((d) =>
            d.predecessorId === nextDep.predecessorId ? prev : d
          );
          return { ...t, dependencies: nextDeps };
        }),
      }),
    });
  };

  const handleRemoveLink = (succId: number, predId: number) => {
    const succ = project.tasks.find((t) => t.id === succId);
    const oldDep = succ?.dependencies.find((d) => d.predecessorId === predId);
    if (!oldDep) return;
    execCommand({
      label: `Unlink #${predId} → #${succId}`,
      apply: (p) => ({
        ...p,
        tasks: p.tasks.map((t) =>
          t.id === succId
            ? { ...t, dependencies: t.dependencies.filter((d) => d.predecessorId !== predId) }
            : t
        ),
      }),
      revert: (p) => ({
        ...p,
        tasks: p.tasks.map((t) =>
          t.id === succId ? { ...t, dependencies: [...t.dependencies, oldDep] } : t
        ),
      }),
    });
  };

  const handleAddTask = (milestone = false, outlineLevel?: number, customName?: string) => {
    const id = project.nextTaskId;
    const ref = project.tasks.find((t) => t.id === selectedTaskId);
    const newTask: TaskItem = {
      id,
      name: customName ?? (milestone ? 'New Milestone' : 'New Task'),
      durationDays: milestone ? 0 : 2,
      percentComplete: 0,
      outlineLevel: outlineLevel ?? ref?.outlineLevel ?? 1,
      milestone,
      summary: false,
      scheduleMode: 'fixed_duration',
      constraintType: 'ASAP',
      priority: 500,
      notes: '',
      dependencies: [],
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
    };
    execCommand({
      label: `Add ${newTask.name}`,
      apply: (p) => ({ ...p, tasks: [...p.tasks, newTask], nextTaskId: Math.max(p.nextTaskId, id + 1) }),
      revert: (p) => ({ ...p, tasks: p.tasks.filter((t) => t.id !== id) }),
    });
    setSelectedTaskId(id);
    notify(`Added ${newTask.name}`);
  };

  const handleDeleteSelected = () => {
    if (selectedTaskId === null) return;
    const idx = project.tasks.findIndex((t) => t.id === selectedTaskId);
    const target = project.tasks[idx];
    if (!target) return;
    execCommand({
      label: `Delete ${target.name}`,
      apply: (p) => ({
        ...p,
        tasks: p.tasks
          .filter((t) => t.id !== target.id)
          .map((t) => ({
            ...t,
            dependencies: t.dependencies.filter((d) => d.predecessorId !== target.id),
          })),
      }),
      revert: (p) => {
        const next = [...p.tasks];
        next.splice(Math.max(0, idx), 0, target);
        return { ...p, tasks: next };
      },
    });
    setSelectedTaskId(null);
    notify(`Deleted ${target.name}`);
  };

  const computeEffortDrivenDuration = (
    p: ProjectData,
    taskId: number,
    prevAssignments: ProjectData['assignments'],
    nextAssignments: ProjectData['assignments']
  ): number | null => {
    const task = p.tasks.find((t) => t.id === taskId);
    if (!task || task.summary || task.milestone || !task.effortDriven) return null;
    const isWork = (resId: number) => p.resources.find((r) => r.id === resId)?.type === 'work';
    const prevUnits = prevAssignments
      .filter((a) => a.taskId === taskId && isWork(a.resourceId))
      .reduce((acc, a) => acc + Math.max(0, a.units), 0);
    const nextUnits = nextAssignments
      .filter((a) => a.taskId === taskId && isWork(a.resourceId))
      .reduce((acc, a) => acc + Math.max(0, a.units), 0);
    if (prevUnits <= 0 || nextUnits <= 0) return null;
    const prevWork = task.durationDays * prevUnits;
    return Math.max(0.25, Math.round((prevWork / nextUnits) * 100) / 100);
  };

  const handleAssignResource = (taskId: number, resourceId: number, units: number) => {
    const existing = project.assignments.find(
      (a) => a.taskId === taskId && a.resourceId === resourceId
    );
    if (existing) {
      handleUpdateAssignment(existing.id, { units });
      return;
    }
    const taskCount = project.assignments.filter((a) => a.taskId === taskId).length;
    if (taskCount >= MAX_TASK_RESOURCES) {
      notify(`Maximum of ${MAX_TASK_RESOURCES} resources per task reached`);
      return;
    }
    const id = project.nextAssignmentId;
    const clampedUnits = Math.max(0.05, Math.min(10, units));
    const prevTask = project.tasks.find((t) => t.id === taskId);
    const prevDuration = prevTask?.durationDays;
    execCommand({
      label: 'Assign resource',
      apply: (p) => {
        const nextAssignments = [
          ...p.assignments,
          { id, taskId, resourceId, units: clampedUnits, contour: 'flat' as const },
        ];
        const nextDur = computeEffortDrivenDuration(p, taskId, p.assignments, nextAssignments);
        return {
          ...p,
          assignments: nextAssignments,
          tasks:
            nextDur !== null
              ? p.tasks.map((t) => (t.id === taskId ? { ...t, durationDays: nextDur } : t))
              : p.tasks,
          nextAssignmentId: p.nextAssignmentId + 1,
        };
      },
      revert: (p) => ({
        ...p,
        assignments: p.assignments.filter((a) => a.id !== id),
        tasks:
          prevDuration !== undefined
            ? p.tasks.map((t) => (t.id === taskId ? { ...t, durationDays: prevDuration } : t))
            : p.tasks,
      }),
    });
    notify('Resource assigned');
  };

  const handleUpdateAssignment = (
    assignmentId: number,
    patch: { resourceId?: number; units?: number }
  ) => {
    const prev = project.assignments.find((a) => a.id === assignmentId);
    if (!prev) return;
    if (
      patch.resourceId !== undefined &&
      patch.resourceId !== prev.resourceId &&
      project.assignments.some(
        (a) => a.taskId === prev.taskId && a.resourceId === patch.resourceId && a.id !== assignmentId
      )
    ) {
      notify('Resource is already assigned to this task');
      return;
    }
    const nextPatch = {
      resourceId: patch.resourceId ?? prev.resourceId,
      units: patch.units !== undefined ? Math.max(0.05, Math.min(10, patch.units)) : prev.units,
    };
    if (nextPatch.resourceId === prev.resourceId && Math.abs(nextPatch.units - prev.units) < 0.0001) {
      return;
    }
    const prevTask = project.tasks.find((t) => t.id === prev.taskId);
    const prevDuration = prevTask?.durationDays;
    execCommand({
      label: 'Edit resource assignment',
      apply: (p) => {
        const nextAssignments = p.assignments.map((a) =>
          a.id === assignmentId ? { ...a, ...nextPatch } : a
        );
        const nextDur = computeEffortDrivenDuration(p, prev.taskId, p.assignments, nextAssignments);
        return {
          ...p,
          assignments: nextAssignments,
          tasks:
            nextDur !== null
              ? p.tasks.map((t) => (t.id === prev.taskId ? { ...t, durationDays: nextDur } : t))
              : p.tasks,
        };
      },
      revert: (p) => ({
        ...p,
        assignments: p.assignments.map((a) =>
          a.id === assignmentId ? { ...a, resourceId: prev.resourceId, units: prev.units } : a
        ),
        tasks:
          prevDuration !== undefined
            ? p.tasks.map((t) => (t.id === prev.taskId ? { ...t, durationDays: prevDuration } : t))
            : p.tasks,
      }),
    });
  };

  const handleRemoveAssignment = (assignmentId: number) => {
    const idx = project.assignments.findIndex((a) => a.id === assignmentId);
    if (idx < 0) return;
    const removed = project.assignments[idx];
    const prevTask = project.tasks.find((t) => t.id === removed.taskId);
    const prevDuration = prevTask?.durationDays;
    execCommand({
      label: 'Remove resource assignment',
      apply: (p) => {
        const nextAssignments = p.assignments.filter((a) => a.id !== assignmentId);
        const nextDur = computeEffortDrivenDuration(p, removed.taskId, p.assignments, nextAssignments);
        return {
          ...p,
          assignments: nextAssignments,
          tasks:
            nextDur !== null
              ? p.tasks.map((t) => (t.id === removed.taskId ? { ...t, durationDays: nextDur } : t))
              : p.tasks,
        };
      },
      revert: (p) => {
        const next = [...p.assignments];
        next.splice(Math.max(0, Math.min(idx, next.length)), 0, removed);
        return {
          ...p,
          assignments: next,
          tasks:
            prevDuration !== undefined
              ? p.tasks.map((t) => (t.id === removed.taskId ? { ...t, durationDays: prevDuration } : t))
              : p.tasks,
        };
      },
    });
    notify('Resource removed');
  };

  const handleEditUsageBucketWork = (
    assignmentId: number,
    targetIsoDates: string[],
    field: 'work' | 'remaining_work',
    newHours: number
  ) => {
    const prevAsn = project.assignments.find((a) => a.id === assignmentId);
    if (!prevAsn) return;
    const prevTask = project.tasks.find((t) => t.id === prevAsn.taskId);
    if (!prevTask) return;
    const hpd = settings.fileSettings.workingTime.hoursPerDay;
    const wwd = settings.fileSettings.workingTime.workingWeekdays;
    const updatedPreview = applyAssignmentBucketWorkEdit(
      scheduled.project,
      assignmentId,
      targetIsoDates,
      field,
      newHours,
      hpd,
      wwd
    );
    if (!updatedPreview) return;
    const nextAsn = updatedPreview.assignments.find((a) => a.id === assignmentId);
    if (!nextAsn) return;
    const nextPercent = updatedPreview.taskPercentComplete;
    const fieldLabel = field === 'work' ? 'Work' : 'Remaining Work';
    execCommand({
      label: `Edit ${fieldLabel} on ${prevTask.name}`,
      apply: (p) => ({
        ...p,
        assignments: p.assignments.map((a) => (a.id === assignmentId ? nextAsn : a)),
        tasks: p.tasks.map((t) =>
          t.id === prevTask.id ? { ...t, percentComplete: nextPercent } : t
        ),
      }),
      revert: (p) => ({
        ...p,
        assignments: p.assignments.map((a) => (a.id === assignmentId ? prevAsn : a)),
        tasks: p.tasks.map((t) =>
          t.id === prevTask.id ? { ...t, percentComplete: prevTask.percentComplete } : t
        ),
      }),
    });
    notify(`Updated ${fieldLabel} to ${Math.round(newHours * 100) / 100}h`);
  };

  const markClean = () => {
    setIsDirty(false);
    clearRecoverySession();
  };

  const handleRestoreRecoverySnapshot = (snap: RecoverySnapshot) => {
    undoStack.current = [];
    redoStack.current = [];
    skipNextDirtyMarkRef.current = true;
    setProject(scheduleProject(snap.project, settings.fileSettings.workingTime.hoursPerDay).project);
    setSelectedTaskId(snap.project.tasks[0]?.id ?? null);
    setIsDirty(true);
    setPendingRecovery(null);
    setRecoveryBrowserOpen(false);
    notify(`Recovered '${snap.title}' from ${formatRecoveryTime(snap.savedAt)}`);
  };

  const handleSaveLocal = (customTitle?: string) => {
    const title = customTitle?.trim() || project.title;
    const nextProject: ProjectData = { ...scheduled.project, title };
    const savedAt = new Date().toISOString();
    try {
      const payload: SavedProjectBundle = { savedAt, project: nextProject };
      localStorage.setItem(PROJECT_SAVE_KEY, JSON.stringify(payload));
      skipNextDirtyMarkRef.current = true;
      setProject(nextProject);
      setLastSavedAt(savedAt);
      markClean();
      notify(`Saved '${title}' locally`);
    } catch {
      notify('Could not save to browser storage');
    }
  };

  const handleRestoreLocal = () => {
    const bundle = loadSavedProjectBundle();
    if (!bundle) {
      notify('No saved browser project found');
      return;
    }
    undoStack.current = [];
    redoStack.current = [];
    skipNextDirtyMarkRef.current = true;
    setProject(scheduleProject(bundle.project, settings.fileSettings.workingTime.hoursPerDay).project);
    setLastSavedAt(bundle.savedAt);
    markClean();
    notify(`Restored '${bundle.project.title}'`);
  };

  const handleSaveJson = (customTitle?: string) => {
    const title = customTitle?.trim() || project.title;
    const nextProject: ProjectData = { ...scheduled.project, title };
    const savedAt = new Date().toISOString();
    skipNextDirtyMarkRef.current = true;
    setProject(nextProject);
    setLastSavedAt(savedAt);
    markClean();
    triggerDownload(
      `${title.replace(/\s+/g, '_')}.gantt.json`,
      JSON.stringify({ savedAt, project: nextProject }, null, 2),
      'application/json'
    );
    notify(`Saved ${title}.gantt.json`);
  };

  const handleImportJson = (jsonText: string) => {
    try {
      const raw = JSON.parse(jsonText) as SavedProjectBundle | ProjectData;
      const loaded = 'project' in raw && raw.project?.tasks ? raw.project : (raw as ProjectData);
      if (!loaded?.tasks) throw new Error('Invalid project file');
      undoStack.current = [];
      redoStack.current = [];
      skipNextDirtyMarkRef.current = true;
      setProject(scheduleProject(loaded, settings.fileSettings.workingTime.hoursPerDay).project);
      if ('savedAt' in raw && typeof raw.savedAt === 'string') {
        setLastSavedAt(raw.savedAt);
      }
      markClean();
      notify(`Opened '${loaded.title}'`);
    } catch {
      notify('Could not parse .gantt.json file');
    }
  };

  const getExportOpts = () => ({
    durationUnit: settings.fileSettings.durationUnit,
    hoursPerDay: settings.fileSettings.workingTime.hoursPerDay,
    daysPerWeek: settings.fileSettings.workingTime.daysPerWeek,
    workingWeekdays: settings.fileSettings.workingTime.workingWeekdays,
    morningStart: settings.fileSettings.workingTime.morningStart,
    morningEnd: settings.fileSettings.workingTime.morningEnd,
    afternoonStart: settings.fileSettings.workingTime.afternoonStart,
    afternoonEnd: settings.fileSettings.workingTime.afternoonEnd,
  });

  const handleExportXml = (customTitle?: string) => {
    const title = customTitle?.trim() || project.title;
    triggerDownload(
      `${title.replace(/\s+/g, '_')}.xml`,
      exportProjectToMspXml({ ...scheduled.project, title }, getExportOpts()),
      'application/xml'
    );
    notify('Exported MS Project XML (MSPDI 2007)');
  };

  const handleExportCsv = (customTitle?: string) => {
    const title = customTitle?.trim() || project.title;
    triggerDownload(
      `${title.replace(/\s+/g, '_')}.csv`,
      exportProjectToCsv({ ...scheduled.project, title }, getExportOpts()),
      'text/csv'
    );
    notify('Exported Task Schedule CSV');
  };

  const handleExportLinuxZip = async () => {
    await downloadLinuxProjectZip();
    notify(`Downloaded baselined ${BASELINED_LINUX_RELEASE.label} (${BASELINED_LINUX_RELEASE.zipFilename})`);
  };

  const handleExportLinuxPreReleaseZip = async () => {
    await downloadLinuxPreReleaseZip();
    notify(`Downloaded ${PRE_RELEASE_LINUX_BUILD.label} (${PRE_RELEASE_LINUX_BUILD.zipFilename})`);
  };

  const handleCommand = (cmd: string) => {
    const sel = project.tasks.find((t) => t.id === selectedTaskId);
    switch (cmd) {
      case 'save':
        handleSaveLocal();
        break;
      case 'export_xml':
        handleExportXml();
        break;
      case 'export_csv':
        handleExportCsv();
        break;
      case 'export_pdf':
        window.print();
        break;
      case 'undo':
        undo();
        break;
      case 'redo':
        redo();
        break;
      case 'view_gantt':
        setActiveView('gantt');
        break;
      case 'view_network':
        setActiveView('network');
        break;
      case 'view_wbs':
        setActiveView('wbs');
        break;
      case 'view_resources':
        setActiveView('resources');
        break;
      case 'view_task_usage':
        setActiveView('task_usage');
        break;
      case 'view_resource_usage':
        setActiveView('resource_usage');
        break;
      case 'view_report':
        setActiveView('report');
        break;
      case 'insert_task':
        handleAddTask(false);
        break;
      case 'insert_milestone':
        handleAddTask(true);
        break;
      case 'insert_summary':
        handleAddTask(false, 0, 'New Phase');
        break;
      case 'delete_task':
        handleDeleteSelected();
        break;
      case 'cut':
        if (sel) {
          setClipboardTask(sel);
          handleDeleteSelected();
        }
        break;
      case 'copy':
        if (sel) {
          setClipboardTask(sel);
          notify(`Copied '${sel.name}'`);
        }
        break;
      case 'paste':
        if (clipboardTask) {
          handleAddTask(clipboardTask.milestone, clipboardTask.outlineLevel, `${clipboardTask.name} (copy)`);
        }
        break;
      case 'toggle_bold':
        if (sel) handleEditTask(sel.id, { bold: !sel.bold });
        break;
      case 'toggle_italic':
        if (sel) handleEditTask(sel.id, { italic: !sel.italic });
        break;
      case 'highlight_bar':
        if (sel) handleEditTask(sel.id, { highlight: !sel.highlight });
        break;
      case 'mark_on_track':
        if (sel) handleEditTask(sel.id, { percentComplete: 100 });
        break;
      case 'indent':
        if (sel) handleEditTask(sel.id, { outlineLevel: Math.min(4, sel.outlineLevel + 1) });
        break;
      case 'outdent':
        if (sel && sel.outlineLevel > 0) handleEditTask(sel.id, { outlineLevel: sel.outlineLevel - 1 });
        break;
      case 'link_tasks':
        if (selectedTaskId !== null) {
          const idx = project.tasks.findIndex((t) => t.id === selectedTaskId);
          if (idx > 0) handleAddLink(project.tasks[idx - 1].id, selectedTaskId, 'FS', 0);
        }
        break;
      case 'unlink_tasks':
        if (sel && sel.dependencies.length > 0) {
          handleRemoveLink(sel.id, sel.dependencies[sel.dependencies.length - 1].predecessorId);
        }
        break;
      case 'inspect_task':
      case 'toggle_inspector':
        setSettings((s) => ({ ...s, showInspector: !s.showInspector }));
        break;
      case 'toggle_critical':
      case 'filter_critical':
        setSettings((s) => ({ ...s, showCritical: !s.showCritical }));
        break;
      case 'level_all': {
        const res = levelProjectResourcesWithSteps(scheduled.project);
        if (res.steps.length === 0) {
          notify('No resource overallocations needed leveling');
          break;
        }
        const uniqueTasks = new Set(res.steps.map((s) => s.taskId)).size;
        const stepCommands: ReversibleCommand[] = res.steps.map((step) => ({
          label: `Delay '${step.taskName}' (${step.oldDelayDays}d → ${step.newDelayDays}d)`,
          apply: (p) => ({
            ...p,
            tasks: p.tasks.map((t) =>
              t.id === step.taskId ? { ...t, levelingDelayDays: step.newDelayDays } : t
            ),
          }),
          revert: (p) => ({
            ...p,
            tasks: p.tasks.map((t) =>
              t.id === step.taskId ? { ...t, levelingDelayDays: step.oldDelayDays } : t
            ),
          }),
        }));
        const shiftWord = res.shifts === 1 ? 'shift' : 'shifts';
        const taskWord = uniqueTasks === 1 ? 'task' : 'tasks';
        execCommand(
          createCompoundCommand(
            `Level Resources (${res.shifts} ${shiftWord} across ${uniqueTasks} ${taskWord})`,
            stepCommands
          )
        );
        notify(`Leveling complete (${res.shifts} ${shiftWord} — Ctrl+Z undoes entire run)`);
        break;
      }
      case 'clear_leveling': {
        const affected = project.tasks.filter((t) => t.levelingDelayDays !== 0);
        if (affected.length === 0) {
          notify('No leveling delays to clear');
          break;
        }
        const clearCommands: ReversibleCommand[] = affected.map((task) => {
          const prevDelay = task.levelingDelayDays;
          return {
            label: `Clear delay on '${task.name}'`,
            apply: (p) => ({
              ...p,
              tasks: p.tasks.map((t) => (t.id === task.id ? { ...t, levelingDelayDays: 0 } : t)),
            }),
            revert: (p) => ({
              ...p,
              tasks: p.tasks.map((t) =>
                t.id === task.id ? { ...t, levelingDelayDays: prevDelay } : t
              ),
            }),
          };
        });
        execCommand(
          createCompoundCommand(
            `Clear Leveling Delays (${affected.length} ${affected.length === 1 ? 'task' : 'tasks'})`,
            clearCommands
          )
        );
        notify(`Cleared leveling delays (${affected.length} task${affected.length === 1 ? '' : 's'})`);
        break;
      }
      case 'add_resource': {
        const id = project.nextResourceId;
        setProject((prev) => ({
          ...prev,
          resources: [
            ...prev.resources,
            {
              id,
              name: `Team Member ${id}`,
              initials: `T${id}`,
              type: 'work',
              maxUnits: 1.0,
              standardRate: 90,
              overtimeRate: 135,
              group: 'General',
              email: '',
            },
          ],
          nextResourceId: id + 1,
        }));
        setActiveView('resources');
        notify('Added new resource');
        break;
      }
      case 'assign_resource':
        setSettings((s) => ({ ...s, showInspector: true }));
        setActiveView('gantt');
        break;
      case 'set_baseline':
        setBaselineModalOpen(true);
        break;
      case 'recalculate':
        setProject((prev) => scheduleProject(prev).project);
        notify('Schedule recalculated');
        break;
      case 'expand_all':
        if (activeView === 'resource_usage' || activeView === 'task_usage') {
          setUsageExpandSignal((prev) => ({ kind: 'expand', seq: (prev?.seq ?? 0) + 1 }));
        }
        break;
      case 'collapse_all':
        if (activeView === 'resource_usage' || activeView === 'task_usage') {
          setUsageExpandSignal((prev) => ({ kind: 'collapse', seq: (prev?.seq ?? 0) + 1 }));
        }
        break;
      case 'zoom_in':
        if (activeView === 'resource_usage' || activeView === 'task_usage') {
          const order: UsageTimeScale[] = ['month', 'week', 'day'];
          const cur = settings.usageTimescale ?? 'day';
          const nxt = order[Math.min(order.length - 1, order.indexOf(cur) + 1)];
          setSettings((s) => ({ ...s, usageTimescale: nxt }));
        } else {
          setSettings((s) => ({ ...s, zoomPxPerDay: Math.min(72, s.zoomPxPerDay + 6) }));
        }
        break;
      case 'zoom_out':
        if (activeView === 'resource_usage' || activeView === 'task_usage') {
          const order: UsageTimeScale[] = ['month', 'week', 'day'];
          const cur = settings.usageTimescale ?? 'day';
          const nxt = order[Math.max(0, order.indexOf(cur) - 1)];
          setSettings((s) => ({ ...s, usageTimescale: nxt }));
        } else {
          setSettings((s) => ({ ...s, zoomPxPerDay: Math.max(16, s.zoomPxPerDay - 6) }));
        }
        break;
      case 'zoom_fit':
        setSettings((s) => ({ ...s, zoomPxPerDay: 28 }));
        break;
      case 'toggle_ribbon':
        setSettings((s) => ({ ...s, ribbon: { ...s.ribbon, collapsed: !s.ribbon.collapsed } }));
        break;
      case 'open_options':
        setOptionsOpen(true);
        break;
      case 'file_settings':
      case 'file_settings_bars':
        setFileSettingsTab('bars');
        break;
      case 'file_settings_task_table':
        setFileSettingsTab('task_table');
        break;
      case 'file_settings_columns':
        setFileSettingsTab('columns');
        break;
      case 'table_columns':
        if (activeView === 'gantt') {
          setFileSettingsTab('columns');
        } else if (
          activeView === 'resources' ||
          activeView === 'wbs' ||
          activeView === 'resource_usage' ||
          activeView === 'task_usage'
        ) {
          setTableColumnsView(activeView);
        }
        break;
      case 'file_settings_gantt':
        setFileSettingsTab('gantt');
        break;
      case 'edit_calendars':
        setFileSettingsTab('working_time');
        break;
      case 'custom_fields':
        setCustomFieldsModalOpen(true);
        break;
      case 'project_info':
        setBackstageSection('info');
        break;
      case 'open_help':
        setHelpSection('start');
        break;
      case 'open_customizations_help':
        setHelpSection('customizations');
        break;
      case 'open_history':
        setHelpSection('history');
        break;
      case 'open_backstage_open':
        setBackstageSection('open');
        break;
      case 'open_about':
        setBackstageSection('about');
        break;
      case 'open_shortcuts':
        setHelpSection('shortcuts');
        break;
      default:
        notify(`Action ready in exported Linux app (${cmd})`);
        break;
    }
  };

  const handleEditResource = (id: number, patch: Partial<ResourceItem>) => {
    setProject((prev) => ({
      ...prev,
      resources: prev.resources.map((r) => (r.id === id ? { ...r, ...patch } : r)),
    }));
  };

  const handleDeleteResource = (id: number) => {
    setProject((prev) => ({
      ...prev,
      resources: prev.resources.filter((r) => r.id !== id),
      assignments: prev.assignments.filter((a) => a.resourceId !== id),
    }));
    notify('Resource removed');
  };

  const finishDay = Math.max(0, ...scheduled.project.tasks.map((t) => t.earlyFinishDay));

  return (
    <div
      className="h-screen flex flex-col overflow-hidden"
      style={{ background: tokens.windowBg, color: tokens.text }}
    >
      <FluentRibbon
        projectTitle={scheduled.project.title}
        ribbon={settings.ribbon}
        tokens={tokens}
        canUndo={undoStack.current.length > 0}
        canRedo={redoStack.current.length > 0}
        showCritical={settings.showCritical}
        showInspector={settings.showInspector}
        keytipsVisible={keytipsVisible}
        usageZoomActive={activeView === 'resource_usage' || activeView === 'task_usage'}
        tableColumnsEnabled={isTableView(activeView)}
        usageTimescale={settings.usageTimescale ?? 'day'}
        usageDateFormat={resolveDateFormat(
          settings.usageTimescale ?? 'day',
          settings.usageDateFormats?.[settings.usageTimescale ?? 'day']
        )}
        onUsageTimescaleChange={(scale) =>
          setSettings((s) => ({ ...s, usageTimescale: scale }))
        }
        onUsageDateFormatChange={(fmt) =>
          setSettings((s) => {
            const ts = s.usageTimescale ?? 'day';
            return {
              ...s,
              usageDateFormats: {
                ...(s.usageDateFormats ?? DEFAULT_DATE_FORMATS),
                [ts]: fmt,
              },
            };
          })
        }
        onCommand={handleCommand}
        onOpenBackstage={(sec) => setBackstageSection(sec ?? 'info')}
        onToggleCollapse={() =>
          setSettings((s) => ({ ...s, ribbon: { ...s.ribbon, collapsed: !s.ribbon.collapsed } }))
        }
        onExportLinuxZip={handleExportLinuxZip}
      />

      {activeView === 'gantt' ? (
        <GanttSplitView
          project={scheduled.project}
          overallocations={scheduled.overallocations}
          selectedTaskId={selectedTaskId}
          zoomPxPerDay={settings.zoomPxPerDay}
          showCritical={settings.showCritical}
          showInspector={settings.showInspector}
          fileSettings={settings.fileSettings}
          tokens={tokens}
          onSelectTask={setSelectedTaskId}
          onEditTask={handleEditTask}
          onAddLink={handleAddLink}
          onUpdateLink={handleUpdateLink}
          onRemoveLink={handleRemoveLink}
          onAssignResource={handleAssignResource}
          onUpdateAssignment={handleUpdateAssignment}
          onRemoveAssignment={handleRemoveAssignment}
          onReorderColumns={(nextCols) => {
            setSettings((s) => ({
              ...s,
              fileSettings: {
                ...s.fileSettings,
                visibleColumns: normalizeVisibleColumns(nextCols),
              },
            }));
          }}
          onCloseInspector={() => setSettings((s) => ({ ...s, showInspector: false }))}
        />
      ) : (
        <OtherViews
          view={activeView}
          project={scheduled.project}
          overallocations={scheduled.overallocations}
          tokens={tokens}
          hoursPerDay={settings.fileSettings.workingTime.hoursPerDay}
          workingWeekdays={settings.fileSettings.workingTime.workingWeekdays}
          usageTimescale={settings.usageTimescale ?? 'day'}
          usageDateFormats={settings.usageDateFormats ?? DEFAULT_DATE_FORMATS}
          usageLeftColWidths={settings.usageLeftColWidths5 ?? [74, 210, 82, 72, 128]}
          usageLeftColOrder={settings.usageLeftColOrder ?? ['details', 'work', 'info']}
          resourceColOrder={settings.resourceColOrder ?? ['initials', 'type', 'maxUnits', 'standardRate', 'group', 'action']}
          usageDetailRows={settings.usageDetailRows ?? DEFAULT_USAGE_DETAIL_ROWS}
          tableHiddenColumns={settings.tableHiddenColumns}
          usageExpandSignal={usageExpandSignal}
          onUsageTimescaleChange={(scale) =>
            setSettings((s) => ({ ...s, usageTimescale: scale }))
          }
          onUsageDateFormatChange={(scale, fmt) =>
            setSettings((s) => ({
              ...s,
              usageDateFormats: {
                ...(s.usageDateFormats ?? DEFAULT_DATE_FORMATS),
                [scale]: fmt,
              },
            }))
          }
          onUsageLeftColWidthsChange={(widths) =>
            setSettings((s) => ({ ...s, usageLeftColWidths5: widths }))
          }
          onUsageLeftColOrderChange={(order) =>
            setSettings((s) => ({ ...s, usageLeftColOrder: order }))
          }
          onResourceColOrderChange={(order) =>
            setSettings((s) => ({ ...s, resourceColOrder: order }))
          }
          onUsageDetailRowsChange={(rows) =>
            setSettings((s) => ({ ...s, usageDetailRows: rows }))
          }
          onEditUsageBucketWork={handleEditUsageBucketWork}
          onEditResource={handleEditResource}
          onAddResource={() => handleCommand('add_resource')}
          onDeleteResource={handleDeleteResource}
          onOpenTaskDetails={(id) => {
            setSelectedTaskId(id);
            setTaskDetailsModalId(id);
          }}
          onSelectTaskForGantt={(id) => {
            setSelectedTaskId(id);
            setActiveView('gantt');
          }}
          onNotify={notify}
        />
      )}

      {/* Status Bar */}
      <footer
        className="h-7 px-3 border-t flex items-center justify-between gap-4 text-[11px] shrink-0 select-none"
        style={{ background: tokens.surfaceAlt, borderColor: tokens.border, color: tokens.muted }}
      >
        <div className="flex items-center gap-3 min-w-0">
          <span className="truncate font-mono tabular-nums">
            {scheduled.project.tasks.length} tasks · {scheduled.criticalIds.length} critical · Finish{' '}
            {fmtShortDate(scheduled.project.startDate, finishDay, scheduled.project.holidays)}
            {scheduled.overallocations.length > 0
              ? ` · ${scheduled.overallocations.length} overalloc day(s)`
              : ''}
          </span>
          {notice && (
            <span className="font-semibold truncate" style={{ color: tokens.accent }}>
              {notice}
            </span>
          )}
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <button
            type="button"
            onClick={() => {
              setRecoverySnapshots(listRecoverySnapshots());
              setRecoveryBrowserOpen(true);
            }}
            title="Click to browse Auto-Save & Recovery Snapshots"
            className="hidden md:inline text-[11px] px-1.5 py-0.5 rounded hover:bg-black/10 cursor-pointer whitespace-nowrap"
            style={{ color: isDirty ? tokens.text : tokens.muted }}
          >
            {!autoSaveEnabled
              ? isDirty
                ? 'Unsaved changes'
                : 'Auto-Save off'
              : isDirty
                ? lastAutoSavedAt
                  ? `Auto-saved ${formatShortClock(lastAutoSavedAt)} (unsaved)`
                  : 'Unsaved changes'
                : lastSavedAt
                  ? `Saved ${formatShortClock(lastSavedAt)}`
                  : lastAutoSavedAt
                    ? `Auto-saved ${formatShortClock(lastAutoSavedAt)}`
                    : `Auto-Save on (${autoSaveIntervalMin}m)`}
          </button>
          <div className="flex items-center gap-0.5">
            {(
              [
                { id: 'gantt', icon: BarChart3, title: 'Gantt Chart' },
                { id: 'network', icon: GitBranch, title: 'Network Diagram' },
                { id: 'resources', icon: Users, title: 'Resource Sheet' },
                { id: 'resource_usage', icon: FileSpreadsheet, title: 'Resource Usage' },
                { id: 'task_usage', icon: CalendarRange, title: 'Task Usage' },
                { id: 'wbs', icon: FolderTree, title: 'WBS View' },
              ] as const
            ).map(({ id, icon: Icon, title }) => (
              <button
                key={id}
                type="button"
                title={title}
                onClick={() => setActiveView(id)}
                className="p-1 rounded cursor-pointer transition-colors"
                style={{
                  background: activeView === id ? tokens.hover : 'transparent',
                  color: activeView === id ? tokens.accent : tokens.muted,
                }}
              >
                <Icon className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
            ))}
          </div>

          <div className="hidden sm:flex items-center gap-2">
            <span className="font-mono tabular-nums">{settings.zoomPxPerDay}px/d</span>
            <input
              type="range"
              min={16}
              max={72}
              value={settings.zoomPxPerDay}
              onChange={(e) => setSettings((s) => ({ ...s, zoomPxPerDay: Number(e.target.value) }))}
              className="w-24 accent-[#0F6CBD] cursor-pointer"
              aria-label="Gantt zoom slider"
            />
          </div>
        </div>
      </footer>

      {backstageSection && (
        <BackstageView
          initialSection={backstageSection}
          project={scheduled.project}
          overallocations={scheduled.overallocations}
          tokens={tokens}
          lastSavedAt={lastSavedAt}
          hasSavedSnapshot={Boolean(lastSavedAt)}
          onClose={() => setBackstageSection(null)}
          onNewProject={() => {
            undoStack.current = [];
            redoStack.current = [];
            skipNextDirtyMarkRef.current = true;
            setProject(createSampleProjectData());
            markClean();
            notify('Loaded clean starter project');
          }}
          onSaveLocal={handleSaveLocal}
          onRestoreLocal={handleRestoreLocal}
          onSaveJson={handleSaveJson}
          onImportXml={(xmlText) => {
            const imported = importMspXmlToProject(xmlText);
            if (imported) {
              undoStack.current = [];
              redoStack.current = [];
              skipNextDirtyMarkRef.current = true;
              setProject(imported);
              markClean();
              notify(`Imported '${imported.title}'`);
            } else {
              notify('Could not parse XML file');
            }
          }}
          onImportMpp={(bytes, filename) => {
            try {
              const res = importMppToProject(bytes, filename);
              undoStack.current = [];
              redoStack.current = [];
              skipNextDirtyMarkRef.current = true;
              setProject(res.project);
              setSelectedTaskId(res.project.tasks[0]?.id ?? null);
              markClean();
              notify(
                `Imported '${res.project.title}' (${res.format.toUpperCase()}${
                  res.warningCount ? ` · ${res.warningCount} warning${res.warningCount === 1 ? '' : 's'}` : ''
                })`
              );
            } catch (err) {
              notify(err instanceof Error ? err.message : 'Could not import .mpp file');
            }
          }}
          onImportJson={handleImportJson}
          onExportXml={handleExportXml}
          onExportCsv={handleExportCsv}
          onExportLinuxZip={handleExportLinuxZip}
          onExportLinuxPreReleaseZip={handleExportLinuxPreReleaseZip}
          onOpenOptions={() => setOptionsOpen(true)}
          onNotify={notify}
        />
      )}

      {optionsOpen && (
        <OptionsModal
          settings={settings}
          tokens={tokens}
          onSave={(next) => {
            setSettings(next);
            setOptionsOpen(false);
            notify('Saved preferences & ribbon layout');
          }}
          onOpenRecovery={() => {
            setRecoverySnapshots(listRecoverySnapshots());
            setRecoveryBrowserOpen(true);
          }}
          onClose={() => setOptionsOpen(false)}
        />
      )}

      {pendingRecovery && (
        <CrashRecoveryModal
          snapshot={pendingRecovery}
          backupCount={recoverySnapshots.length}
          tokens={tokens}
          onRecover={handleRestoreRecoverySnapshot}
          onDiscard={() => {
            clearRecoverySession();
            setPendingRecovery(null);
            notify('Discarded unrecovered session');
          }}
          onBrowseAll={() => {
            setRecoverySnapshots(listRecoverySnapshots());
            setPendingRecovery(null);
            setRecoveryBrowserOpen(true);
          }}
        />
      )}

      {recoveryBrowserOpen && (
        <RecoverySnapshotsModal
          snapshots={recoverySnapshots}
          tokens={tokens}
          onRestore={handleRestoreRecoverySnapshot}
          onDelete={(sid) => {
            const next = deleteRecoverySnapshot(sid);
            setRecoverySnapshots(next);
          }}
          onClose={() => setRecoveryBrowserOpen(false)}
        />
      )}

      {fileSettingsTab && (
        <FileSettingsModal
          initialTab={fileSettingsTab}
          fileSettings={settings.fileSettings}
          project={scheduled.project}
          zoomPxPerDay={settings.zoomPxPerDay}
          showCritical={settings.showCritical}
          tokens={tokens}
          onApply={({ fileSettings, projectPatch, zoomPxPerDay, showCritical }) => {
            setSettings((prev) => ({
              ...prev,
              fileSettings,
              zoomPxPerDay,
              showCritical,
            }));
            setProject((prev) =>
              scheduleProject({ ...prev, ...projectPatch }, fileSettings.workingTime.hoursPerDay).project
            );
            setFileSettingsTab(null);
            notify('Applied File Settings');
          }}
          onClose={() => setFileSettingsTab(null)}
        />
      )}

      {tableColumnsView && (
        <TableColumnsModal
          title={OTHER_TABLE_COLUMNS_META[tableColumnsView].title}
          subtitle={OTHER_TABLE_COLUMNS_META[tableColumnsView].subtitle}
          columns={OTHER_TABLE_COLUMNS_META[tableColumnsView].columns}
          hiddenColumnIds={settings.tableHiddenColumns?.[tableColumnsView] ?? []}
          tokens={tokens}
          onApply={(hiddenIds) => {
            const sanitized =
              tableColumnsView === 'resource_usage' || tableColumnsView === 'task_usage'
                ? hiddenIds.filter((c) => c !== 'id' && c !== 'name')
                : hiddenIds;
            setSettings((prev) => ({
              ...prev,
              tableHiddenColumns: {
                ...(prev.tableHiddenColumns ?? {}),
                [tableColumnsView]: sanitized,
              },
            }));
            setTableColumnsView(null);
            notify('Updated table columns');
          }}
          onResetDefaults={() => {
            setSettings((prev) => ({
              ...prev,
              tableHiddenColumns: {
                ...(prev.tableHiddenColumns ?? {}),
                [tableColumnsView]: [],
              },
              ...(tableColumnsView === 'resources'
                ? { resourceColOrder: ['initials', 'type', 'maxUnits', 'standardRate', 'group', 'action'] }
                : {}),
              ...(tableColumnsView === 'resource_usage' || tableColumnsView === 'task_usage'
                ? {
                    usageLeftColOrder: ['details', 'work', 'info'] as Array<'details' | 'work' | 'info'>,
                    usageLeftColWidths5: [74, 210, 82, 72, 128] as [number, number, number, number, number],
                  }
                : {}),
            }));
            setTableColumnsView(null);
            notify('Reset columns to defaults');
          }}
          onClose={() => setTableColumnsView(null)}
        />
      )}

      {customFieldsModalOpen && (
        <CustomFieldsModal
          project={scheduled.project}
          previewTask={scheduled.project.tasks.find((t) => t.id === selectedTaskId) ?? scheduled.project.tasks[0] ?? null}
          durationUnit={settings.fileSettings.durationUnit}
          workingTime={settings.fileSettings.workingTime}
          tokens={tokens}
          onSave={(nextFields, addedIds, removedIds) => {
            setProject((prev) => ({ ...prev, customFields: nextFields }));
            if (addedIds.length > 0 || removedIds.length > 0) {
              const removedSet = new Set(removedIds.map((id) => `cf:${id}`));
              setSettings((prev) => {
                const kept = prev.fileSettings.visibleColumns.filter((c) => !removedSet.has(c));
                const withAdded = [...kept];
                for (const id of addedIds) {
                  const colId = `cf:${id}` as const;
                  if (!withAdded.includes(colId)) withAdded.push(colId);
                }
                return {
                  ...prev,
                  fileSettings: {
                    ...prev.fileSettings,
                    visibleColumns: normalizeVisibleColumns(withAdded),
                  },
                };
              });
            }
            setCustomFieldsModalOpen(false);
            notify(`Saved ${nextFields.length} custom field${nextFields.length === 1 ? '' : 's'}`);
          }}
          onClose={() => setCustomFieldsModalOpen(false)}
        />
      )}

      {baselineModalOpen && (
        <SaveBaselineModal
          baselines={scheduled.project.baselines ?? {}}
          activeBaselineSlot={scheduled.project.activeBaselineSlot ?? 0}
          selectedTaskName={scheduled.project.tasks.find((t) => t.id === selectedTaskId)?.name}
          taskCount={scheduled.project.tasks.length}
          tokens={tokens}
          onSaveBaseline={(slot, scope, showOnGantt) => {
            const nowIso = new Date().toISOString();
            setProject((prev) => {
              const currentMap = prev.baselines ?? {};
              const existing = currentMap[slot]?.tasks ?? {};
              const nextTaskSnaps = scope === 'selected' && selectedTaskId !== null ? { ...existing } : {};

              const targets =
                scope === 'selected' && selectedTaskId !== null
                  ? scheduled.project.tasks.filter((t) => t.id === selectedTaskId)
                  : scheduled.project.tasks;

              for (const t of targets) {
                nextTaskSnaps[t.id] = {
                  startDay: t.earlyStartDay,
                  finishDay: t.earlyFinishDay,
                  durationDays: t.durationDays,
                };
              }

              const nextRecord: BaselineRecord = {
                slot,
                savedAt: nowIso,
                tasks: nextTaskSnaps,
              };

              return {
                ...prev,
                baselines: { ...currentMap, [slot]: nextRecord },
                activeBaselineSlot: showOnGantt ? slot : (prev.activeBaselineSlot ?? 0),
                tasks:
                  slot === 0
                    ? prev.tasks.map((t) => {
                        const snap = nextTaskSnaps[t.id];
                        return snap
                          ? { ...t, baselineStartDay: snap.startDay, baselineFinishDay: snap.finishDay }
                          : t;
                      })
                    : prev.tasks,
              };
            });
            notify(`Saved ${getBaselineLabel(slot)}`);
          }}
          onClearBaseline={(slot) => {
            setProject((prev) => {
              const nextBaselines = { ...(prev.baselines ?? {}) };
              delete nextBaselines[slot];
              return {
                ...prev,
                baselines: nextBaselines,
                tasks:
                  slot === 0
                    ? prev.tasks.map((t) => ({
                        ...t,
                        baselineStartDay: undefined,
                        baselineFinishDay: undefined,
                      }))
                    : prev.tasks,
              };
            });
            notify(`Cleared ${getBaselineLabel(slot)}`);
          }}
          onSelectActiveBaseline={(slot) => {
            setProject((prev) => ({ ...prev, activeBaselineSlot: slot }));
            notify(`Showing ${getBaselineLabel(slot)} on Gantt chart`);
          }}
          onClose={() => setBaselineModalOpen(false)}
        />
      )}

      {helpSection && (
        <HelpPanel
          initialSection={helpSection}
          tokens={tokens}
          undoHistory={[...undoStack.current].reverse().map((c) => c.label)}
          redoHistory={[...redoStack.current].reverse().map((c) => c.label)}
          onClose={() => setHelpSection(null)}
          onAction={handleCommand}
          onUndoSteps={undoSteps}
        />
      )}

      {taskDetailsModalId !== null &&
        (() => {
          const modalTask = scheduled.project.tasks.find((t) => t.id === taskDetailsModalId);
          if (!modalTask) return null;
          return (
            <TaskDetailsModal
              task={modalTask}
              project={scheduled.project}
              fileSettings={settings.fileSettings}
              tokens={tokens}
              onEditTask={handleEditTask}
              onAddLink={handleAddLink}
              onUpdateLink={handleUpdateLink}
              onRemoveLink={handleRemoveLink}
              onAssignResource={handleAssignResource}
              onUpdateAssignment={handleUpdateAssignment}
              onRemoveAssignment={handleRemoveAssignment}
              onClose={() => setTaskDetailsModalId(null)}
            />
          );
        })()}
    </div>
  );
}
