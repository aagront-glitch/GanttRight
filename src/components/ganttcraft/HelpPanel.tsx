import { useMemo, useState } from 'react';
import {
  BookOpen,
  CheckCircle2,
  Compass,
  FileSpreadsheet,
  History,
  Keyboard,
  Layers,
  Search,
  Sparkles,
  X,
} from 'lucide-react';
import type { ThemeTokens } from '../../ganttcraft/types';

export type HelpSectionId = 'start' | 'shortcuts' | 'scheduling' | 'formats' | 'history' | 'roadmap';

interface HelpPanelProps {
  initialSection?: HelpSectionId;
  tokens: ThemeTokens;
  undoHistory: string[];
  redoHistory: string[];
  onClose: () => void;
  onAction: (action: string) => void;
  onUndoSteps: (count: number) => void;
}

interface HelpTopic {
  id: string;
  section: HelpSectionId;
  title: string;
  body: string;
  keywords: string;
  actionLabel?: string;
  actionId?: string;
}

const GETTING_STARTED_STEPS: HelpTopic[] = [
  {
    id: 'step_add',
    section: 'start',
    title: 'Add a task or milestone',
    body: 'Insert tasks, WBS summary groups, or zero-duration milestones directly from the Task tab. Use Indent/Outdent to organize hierarchy.',
    keywords: 'task milestone summary wbs indent outdent insert add',
    actionLabel: 'Add Task',
    actionId: 'insert_task',
  },
  {
    id: 'step_import',
    section: 'start',
    title: 'Import .mpp, MS Project XML, or JSON',
    body: 'Open Microsoft Project 2010–365 binary .mpp files directly in the browser (powered by mpp-reader-js), MS Project 2007 XML (.xml), or GanttRight JSON snapshots.',
    keywords: 'import mpp xml json open project file microsoft',
    actionLabel: 'Open File',
    actionId: 'open_backstage_open',
  },
  {
    id: 'step_customize',
    section: 'start',
    title: 'Customize colors, fonts, columns & working time',
    body: 'Adjust Gantt bar colors, 3D shading, Task Table fonts, alternating rows, WBS 0 summary task, duration units, and shift calendars.',
    keywords: 'file settings colors fonts columns duration unit working time calendar',
    actionLabel: 'File Settings',
    actionId: 'file_settings',
  },
  {
    id: 'step_baseline',
    section: 'start',
    title: 'Capture Main Baseline + Baselines 1–9',
    body: 'Save up to 10 dated baselines across the whole project or selected tasks to track schedule slip directly on the Gantt chart.',
    keywords: 'baseline save compare variance snapshot',
    actionLabel: 'Save Baseline',
    actionId: 'set_baseline',
  },
  {
    id: 'step_level',
    section: 'start',
    title: 'Level overallocated resources (grouped undo)',
    body: 'Automatically delay lower-priority conflicting tasks. Every iteration is recorded inside one grouped undo entry so a single Ctrl+Z reverses the whole leveling run.',
    keywords: 'level resources overallocation undo group ctrl+z priority',
    actionLabel: 'Level Resources',
    actionId: 'level_all',
  },
  {
    id: 'step_critical',
    section: 'start',
    title: 'Highlight the Critical Path',
    body: 'Toggle critical path highlighting to inspect zero-slack tasks driving your finish date.',
    keywords: 'critical path slack float highlight toggle',
    actionLabel: 'Toggle Critical Path',
    actionId: 'toggle_critical',
  },
];

const SHORTCUTS: { keys: string; desc: string; keywords: string }[] = [
  { keys: 'F1', desc: 'Open / focus the interactive Help Center', keywords: 'help f1 docs' },
  { keys: 'Ctrl + Z', desc: 'Undo last edit or entire grouped leveling run', keywords: 'undo revert history' },
  { keys: 'Ctrl + Y', desc: 'Redo last undone edit or leveling run', keywords: 'redo reapply history' },
  { keys: 'Ctrl + S', desc: 'Export MS Project XML (MSPDI 2007)', keywords: 'save export xml' },
  { keys: 'Alt', desc: 'Toggle ribbon KeyTips badges', keywords: 'alt keytips ribbon keyboard' },
  { keys: 'Esc', desc: 'Close active Help panel, Backstage, or KeyTips', keywords: 'escape close cancel' },
];

const SCHEDULING_TOPICS: HelpTopic[] = [
  {
    id: 'sched_links',
    section: 'scheduling',
    title: 'Dependency types & lag / lead (Predecessors tab)',
    body: 'Use the Predecessors tab (5 initial rows, up to 30) to link tasks by ID with Finish-to-Start (FS), Start-to-Start (SS), Finish-to-Finish (FF), or Start-to-Finish (SF). Lag defaults to 0d and accepts negative, zero, or positive days.',
    keywords: 'dependency predecessor fs ss ff sf lag lead link tab table',
  },
  {
    id: 'sched_constraints',
    section: 'scheduling',
    title: 'Task constraints & Constraint Date (all 8 types)',
    body: 'Supports As Soon As Possible (ASAP), As Late As Possible (ALAP), Must Start On (MSO), Must Finish On (MFO), Start No Earlier Than (SNET), Start No Later Than (SNLT), Finish No Earlier Than (FNET), and Finish No Later Than (FNLT). Constraint Date is disabled for ASAP/ALAP and editable for all other constraints.',
    keywords: 'constraint date as soon as possible as late as possible must start finish earlier later asap alap mso mfo snet snlt fnet fnlt',
  },
  {
    id: 'sched_undo',
    section: 'scheduling',
    title: 'Grouped multi-level undo for leveling',
    body: 'When resource leveling shifts multiple tasks across several iterations, all shifts are wrapped in one CompoundCommand. Pressing Ctrl+Z once restores every shifted task simultaneously, and the History tab lets you jump back multiple steps.',
    keywords: 'leveling undo group compound command history revert',
  },
  {
    id: 'sched_slack',
    section: 'scheduling',
    title: 'Critical Path & Total Slack',
    body: 'Tasks with zero total slack (late finish − early finish = 0) are marked critical and drive the overall project finish date.',
    keywords: 'critical path total slack float early late finish',
  },
];

const FORMAT_ROWS: { fmt: string; io: string; notes: string; keywords: string }[] = [
  {
    fmt: 'Microsoft Project (.mpp)',
    io: 'Import',
    notes: 'Web workbench imports MPP14+ (Project 2010–365) client-side via mpp-reader-js. Linux desktop includes a built-in zero-Java MPP14+ reader plus optional MPXJ + Java for Project 98–2007.',
    keywords: 'mpp microsoft project binary import mpxj zero java 2010 365',
  },
  {
    fmt: 'MS Project XML (mspdi_pj12.xsd)',
    io: 'Import / Export',
    notes: 'MS Project 2007 XML schema (SaveVersion=12) with strict element ordering, UID 0 project notes, baselines 0–9, holiday exceptions, and ISO-8601 durations.',
    keywords: 'xml mspdi 2007 schema import export save',
  },
  {
    fmt: 'Legacy MPX (.mpx)',
    io: 'Import (Linux)',
    notes: 'Text-delimited MPX records (30/50/70/75) supported in the GanttRight Linux desktop application.',
    keywords: 'mpx legacy import linux',
  },
  {
    fmt: 'CSV (.csv)',
    io: 'Export',
    notes: 'Dynamically exports every exposable Task Sheet column containing values, respecting configured duration units and RFC-4180 escaping.',
    keywords: 'csv spreadsheet excel export columns',
  },
  {
    fmt: 'GanttRight JSON (.gantt.json)',
    io: 'Import / Export',
    notes: 'Lossless local project snapshot including baselines, colors, and task metadata.',
    keywords: 'json snapshot save local backup',
  },
];

const NAV_ITEMS: { id: HelpSectionId; label: string; icon: typeof Compass }[] = [
  { id: 'start', label: 'Getting Started', icon: Compass },
  { id: 'shortcuts', label: 'Shortcuts', icon: Keyboard },
  { id: 'scheduling', label: 'Scheduling & Undo', icon: Layers },
  { id: 'formats', label: 'File Formats', icon: FileSpreadsheet },
  { id: 'history', label: 'Undo History', icon: History },
  { id: 'roadmap', label: 'Release Roadmap', icon: Sparkles },
];

export function HelpPanel({
  initialSection = 'start',
  tokens,
  undoHistory,
  redoHistory,
  onClose,
  onAction,
  onUndoSteps,
}: HelpPanelProps) {
  const [section, setSection] = useState<HelpSectionId>(initialSection);
  const [query, setQuery] = useState('');
  const [completed, setCompleted] = useState<Record<string, boolean>>({});

  const q = query.trim().toLowerCase();

  const searchResults = useMemo(() => {
    if (!q) return null;
    const allTopics: HelpTopic[] = [
      ...GETTING_STARTED_STEPS,
      ...SCHEDULING_TOPICS,
      ...SHORTCUTS.map((s, i) => ({
        id: `sc_${i}`,
        section: 'shortcuts' as const,
        title: `${s.keys} — ${s.desc}`,
        body: 'Keyboard shortcut available globally when editing.',
        keywords: `${s.keys} ${s.desc} ${s.keywords}`,
      })),
      ...FORMAT_ROWS.map((f, i) => ({
        id: `fmt_${i}`,
        section: 'formats' as const,
        title: `${f.fmt} (${f.io})`,
        body: f.notes,
        keywords: `${f.fmt} ${f.io} ${f.notes} ${f.keywords}`,
      })),
    ];
    return allTopics.filter(
      (t) =>
        t.title.toLowerCase().includes(q) ||
        t.body.toLowerCase().includes(q) ||
        t.keywords.toLowerCase().includes(q)
    );
  }, [q]);

  const handleTry = (topic: HelpTopic) => {
    setCompleted((prev) => ({ ...prev, [topic.id]: true }));
    if (topic.actionId) {
      onAction(topic.actionId);
      onClose();
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/45"
      role="dialog"
      aria-modal="true"
      aria-label="GanttRight Interactive Help Center"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="w-full max-w-4xl h-[min(640px,88vh)] rounded-lg border shadow-2xl flex flex-col overflow-hidden"
        style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
      >
        {/* Header */}
        <div
          className="px-5 py-3.5 border-b flex items-center gap-3 shrink-0"
          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
        >
          <BookOpen className="w-5 h-5 shrink-0" style={{ color: tokens.accent }} aria-hidden="true" />
          <div className="min-w-0">
            <h2 className="text-sm font-bold leading-tight">GanttRight Interactive Help Center</h2>
            <p className="text-[11px]" style={{ color: tokens.muted }}>
              v1.1.0 baselined · Press F1 anytime · Click actions to jump straight to controls
            </p>
          </div>
          <div className="flex-1" />
          <div className="relative w-56">
            <Search
              className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none"
              style={{ color: tokens.muted }}
              aria-hidden="true"
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search help, .mpp, shortcuts..."
              className="w-full pl-8 pr-2.5 py-1.5 text-xs rounded border outline-none"
              style={{
                background: tokens.surface,
                borderColor: tokens.border,
                color: tokens.text,
              }}
            />
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Help Center"
            className="p-1.5 rounded hover:bg-black/10 cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        <div className="flex flex-1 min-h-0">
          {/* Sidebar */}
          <nav
            className="w-48 shrink-0 border-r p-2 space-y-0.5 overflow-auto"
            style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = !searchResults && section === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    setQuery('');
                    setSection(item.id);
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 rounded text-xs font-medium text-left cursor-pointer transition-colors"
                  style={{
                    background: active ? tokens.accent : 'transparent',
                    color: active ? '#FFFFFF' : tokens.text,
                  }}
                >
                  <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span className="truncate">{item.label}</span>
                  {item.id === 'history' && undoHistory.length > 0 && (
                    <span
                      className="ml-auto text-[10px] font-semibold tabular-nums px-1.5 py-0.2 rounded"
                      style={{
                        background: active ? 'rgba(255,255,255,0.25)' : 'rgba(0,0,0,0.08)',
                      }}
                    >
                      {undoHistory.length}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Main Content */}
          <div className="flex-1 p-5 overflow-auto space-y-4">
            {searchResults ? (
              <div className="space-y-3">
                <div className="text-xs font-semibold" style={{ color: tokens.muted }}>
                  {searchResults.length} result{searchResults.length === 1 ? '' : 's'} for &ldquo;{query}&rdquo;
                </div>
                {searchResults.length === 0 && (
                  <p className="text-sm" style={{ color: tokens.muted }}>
                    No matching topics found. Try searching for <code>mpp</code>, <code>undo</code>, <code>baseline</code>, or <code>xml</code>.
                  </p>
                )}
                {searchResults.map((t) => (
                  <div
                    key={t.id}
                    className="p-3.5 rounded-md border flex items-start justify-between gap-3"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  >
                    <div className="space-y-1">
                      <div className="text-xs font-bold">{t.title}</div>
                      <p className="text-xs leading-relaxed" style={{ color: tokens.muted }}>
                        {t.body}
                      </p>
                    </div>
                    {t.actionId && t.actionLabel && (
                      <button
                        type="button"
                        onClick={() => handleTry(t)}
                        className="px-2.5 py-1 text-[11px] font-semibold rounded text-white shrink-0 cursor-pointer"
                        style={{ background: tokens.accent }}
                      >
                        {t.actionLabel}
                      </button>
                    )}
                  </div>
                ))}
              </div>
            ) : section === 'start' ? (
              <div className="space-y-3">
                <h3 className="text-base font-bold">Interactive Quick-Start Checklist</h3>
                <p className="text-xs" style={{ color: tokens.muted }}>
                  Click any action button below to jump straight into that workflow.
                </p>
                <div className="space-y-2.5">
                  {GETTING_STARTED_STEPS.map((step) => {
                    const done = Boolean(completed[step.id]);
                    return (
                      <div
                        key={step.id}
                        className="p-3.5 rounded-md border flex flex-wrap items-center justify-between gap-3"
                        style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                      >
                        <div className="flex items-start gap-2.5 max-w-lg">
                          <button
                            type="button"
                            onClick={() => setCompleted((p) => ({ ...p, [step.id]: !p[step.id] }))}
                            aria-label={`Mark ${step.title} as done`}
                            className="mt-0.5 cursor-pointer"
                          >
                            <CheckCircle2
                              className="w-4 h-4"
                              style={{ color: done ? tokens.accent : tokens.muted }}
                              aria-hidden="true"
                            />
                          </button>
                          <div className="space-y-0.5">
                            <div className={`text-xs font-semibold ${done ? 'line-through opacity-70' : ''}`}>
                              {step.title}
                            </div>
                            <p className="text-[11px] leading-relaxed" style={{ color: tokens.muted }}>
                              {step.body}
                            </p>
                          </div>
                        </div>
                        {step.actionLabel && step.actionId && (
                          <button
                            type="button"
                            onClick={() => handleTry(step)}
                            className="px-3 py-1.5 text-[11px] font-semibold rounded text-white cursor-pointer whitespace-nowrap"
                            style={{ background: tokens.accent }}
                          >
                            {step.actionLabel}
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : section === 'shortcuts' ? (
              <div className="space-y-3">
                <h3 className="text-base font-bold">Keyboard Shortcuts</h3>
                <div className="border rounded-md overflow-hidden" style={{ borderColor: tokens.border }}>
                  <table className="w-full text-xs">
                    <thead>
                      <tr style={{ background: tokens.surfaceAlt }}>
                        <th className="text-left px-3 py-2 font-semibold border-b" style={{ borderColor: tokens.border }}>
                          Shortcut
                        </th>
                        <th className="text-left px-3 py-2 font-semibold border-b" style={{ borderColor: tokens.border }}>
                          Action
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {SHORTCUTS.map((s) => (
                        <tr key={s.keys} className="border-b last:border-b-0" style={{ borderColor: tokens.border }}>
                          <td className="px-3 py-2 font-mono font-semibold whitespace-nowrap">{s.keys}</td>
                          <td className="px-3 py-2" style={{ color: tokens.muted }}>
                            {s.desc}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : section === 'scheduling' ? (
              <div className="space-y-3">
                <h3 className="text-base font-bold">Scheduling Engine &amp; Grouped Leveling Undo</h3>
                {SCHEDULING_TOPICS.map((t) => (
                  <div
                    key={t.id}
                    className="p-3.5 rounded-md border space-y-1"
                    style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                  >
                    <div className="text-xs font-bold">{t.title}</div>
                    <p className="text-xs leading-relaxed" style={{ color: tokens.muted }}>
                      {t.body}
                    </p>
                  </div>
                ))}
              </div>
            ) : section === 'formats' ? (
              <div className="space-y-3">
                <h3 className="text-base font-bold">Supported File Formats</h3>
                <div className="space-y-2.5">
                  {FORMAT_ROWS.map((row) => (
                    <div
                      key={row.fmt}
                      className="p-3.5 rounded-md border space-y-1"
                      style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold">{row.fmt}</span>
                        <span className="text-[11px] font-semibold" style={{ color: tokens.accent }}>
                          {row.io}
                        </span>
                      </div>
                      <p className="text-xs leading-relaxed" style={{ color: tokens.muted }}>
                        {row.notes}
                      </p>
                    </div>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() => {
                    onAction('open_backstage_open');
                    onClose();
                  }}
                  className="px-3.5 py-1.5 text-xs font-semibold rounded text-white cursor-pointer"
                  style={{ background: tokens.accent }}
                >
                  Open .mpp / .xml / .json File
                </button>
              </div>
            ) : section === 'history' ? (
              <div className="space-y-4">
                <div>
                  <h3 className="text-base font-bold">Undo / Redo History</h3>
                  <p className="text-xs mt-0.5" style={{ color: tokens.muted }}>
                    Complex leveling runs are grouped into a single history entry. Click any item to undo back through that step.
                  </p>
                </div>
                <div className="space-y-1.5">
                  <div className="text-[11px] font-bold uppercase tracking-wide" style={{ color: tokens.muted }}>
                    Undo Stack ({undoHistory.length})
                  </div>
                  {undoHistory.length === 0 ? (
                    <p className="text-xs" style={{ color: tokens.muted }}>No edits recorded yet.</p>
                  ) : (
                    undoHistory.map((label, idx) => (
                      <div
                        key={`${idx}-${label}`}
                        className="px-3 py-2 rounded border flex items-center justify-between gap-2 text-xs"
                        style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                      >
                        <span className="truncate">{label}</span>
                        <button
                          type="button"
                          onClick={() => {
                            onUndoSteps(idx + 1);
                            onClose();
                          }}
                          className="text-[11px] font-semibold cursor-pointer shrink-0"
                          style={{ color: tokens.accent }}
                        >
                          Undo {idx === 0 ? 'this step' : `${idx + 1} steps`}
                        </button>
                      </div>
                    ))
                  )}
                </div>
                {redoHistory.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-[11px] font-bold uppercase tracking-wide" style={{ color: tokens.muted }}>
                      Redo Stack ({redoHistory.length})
                    </div>
                    {redoHistory.map((label, idx) => (
                      <div
                        key={`r-${idx}-${label}`}
                        className="px-3 py-1.5 rounded border text-xs opacity-75"
                        style={{ borderColor: tokens.border }}
                      >
                        {label}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-3">
                <h3 className="text-base font-bold">GanttRight Release Roadmap</h3>
                <div
                  className="p-3.5 rounded-md border space-y-1"
                  style={{ borderColor: tokens.accent, background: tokens.surfaceAlt }}
                >
                  <div className="text-xs font-bold" style={{ color: tokens.accent }}>
                    GanttRight 1.1 (Latest Baselined Release)
                  </div>
                  <p className="text-xs" style={{ color: tokens.muted }}>
                    Direct binary `.mpp` import on Web &amp; Linux (MPP14+ zero-Java native reader + optional MPXJ for Project 98–2007), spelled-out task constraints with Constraint Date toggling, tabbed Task Information (General, Predecessors table 5–30 rows, Resources rows 3–30 rows), multi-level grouped undo for complex leveling runs, and this interactive Help Center.
                  </p>
                </div>
                <div
                  className="p-3.5 rounded-md border space-y-1"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                >
                  <div className="text-xs font-bold">GanttRight 1.0 (Previous Baselined Release)</div>
                  <p className="text-xs" style={{ color: tokens.muted }}>
                    Core CPM scheduling, Fluent ribbon UI, File Settings, Main + 9 Baselines, Task Information inspector, MS Project 2007 XML (`mspdi_pj12.xsd`), dynamic CSV export, Linux AppImage packaging.
                  </p>
                </div>
                <div
                  className="p-3.5 rounded-md border space-y-1"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                >
                  <div className="text-xs font-bold">GanttRight 1.2 (Next Planned: 1.2.1, 1.2.2, ...)</div>
                  <p className="text-xs" style={{ color: tokens.muted }}>
                    Interactive drag-resizing of task bar duration edges and incremental custom columns/fields for tasks rolled out across sub-builds (1.2.1, 1.2.2, etc.).
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
