import { useEffect, useMemo, useState } from 'react';
import { ArrowLeft, Check, Clock, Copy, Download, FileJson, HardDrive, Save, Upload } from 'lucide-react';
import {
  BASELINED_LINUX_RELEASE,
  PRE_RELEASE_LINUX_BUILD,
  getLinuxPreReleaseFiles,
  getLinuxSourceFiles,
} from '../../ganttcraft/linuxBundle';
import { fmtShortDate, type OverallocationSlot } from '../../ganttcraft/scheduler';
import { formatBaselineTimestamp, type ProjectData, type ThemeTokens } from '../../ganttcraft/types';
import { DesktopTestingDrivePanel } from './DesktopTestingDrivePanel';
import { renderHighlightedLine } from '../../utils/highlight';
import type { FileLanguage } from '../../types/project';

interface BackstageViewProps {
  initialSection: string;
  project: ProjectData;
  overallocations: OverallocationSlot[];
  tokens: ThemeTokens;
  lastSavedAt?: string | null;
  hasSavedSnapshot?: boolean;
  onClose: () => void;
  onNewProject: () => void;
  onSaveLocal: (customTitle?: string) => void;
  onRestoreLocal: () => void;
  onSaveJson: (customTitle?: string) => void;
  onImportXml: (xmlText: string) => void;
  onImportMpp: (bytes: ArrayBuffer, filename: string) => void;
  onImportJson: (jsonText: string) => void;
  onExportXml: (customTitle?: string) => void;
  onExportCsv: (customTitle?: string) => void;
  onExportLinuxZip: () => void;
  onExportLinuxPreReleaseZip: () => void;
  onOpenOptions: () => void;
  onNotify: (msg: string) => void;
}

const NAV_ITEMS = [
  { id: 'info', label: 'Info' },
  { id: 'new', label: 'New' },
  { id: 'open', label: 'Open' },
  { id: 'save', label: 'Save' },
  { id: 'export', label: 'Export' },
  { id: 'linux', label: 'Linux Source' },
  { id: 'testing', label: 'Testing & Drive' },
  { id: 'options', label: 'Options' },
  { id: 'about', label: 'About' },
];

function detectLang(path: string): FileLanguage {
  if (path.endsWith('.py')) return 'python';
  if (path.endsWith('.sh')) return 'bash';
  if (path.endsWith('.md')) return 'markdown';
  if (path.endsWith('.toml')) return 'toml';
  if (path.endsWith('.desktop')) return 'desktop';
  if (path.endsWith('.svg') || path.endsWith('.xml')) return 'svg';
  return 'text';
}

export function BackstageView({
  initialSection,
  project,
  overallocations,
  tokens,
  lastSavedAt,
  hasSavedSnapshot,
  onClose,
  onNewProject,
  onSaveLocal,
  onRestoreLocal,
  onSaveJson,
  onImportXml,
  onImportMpp,
  onImportJson,
  onExportXml,
  onExportCsv,
  onExportLinuxZip,
  onExportLinuxPreReleaseZip,
  onOpenOptions,
  onNotify,
}: BackstageViewProps) {
  const [section, setSection] = useState(initialSection || 'info');
  const [saveName, setSaveName] = useState(project.title);
  const linuxFiles = useMemo(() => getLinuxSourceFiles(), []);
  const preReleaseFiles = useMemo(() => getLinuxPreReleaseFiles(), []);
  const [selectedFile, setSelectedFile] = useState<string>(
    linuxFiles.find((f) => f.path.endsWith('scheduler.py'))?.path ?? linuxFiles[0]?.path ?? ''
  );
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setSaveName(project.title);
  }, [project.title]);

  const activeSource = linuxFiles.find((f) => f.path === selectedFile) ?? linuxFiles[0];
  const finishDay = Math.max(0, ...project.tasks.map((t) => t.earlyFinishDay));
  const savedBaselineCount = Object.keys(project.baselines ?? {}).length;

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const lower = file.name.toLowerCase();
    const reader = new FileReader();
    if (lower.endsWith('.mpp')) {
      reader.onload = () => {
        if (reader.result instanceof ArrayBuffer) {
          onImportMpp(reader.result, file.name);
        }
        onClose();
      };
      reader.readAsArrayBuffer(file);
      return;
    }
    reader.onload = () => {
      const content = String(reader.result ?? '');
      if (lower.endsWith('.json')) {
        onImportJson(content);
      } else {
        onImportXml(content);
      }
      onClose();
    };
    reader.readAsText(file);
  };

  return (
    <div className="fixed inset-0 z-40 flex" style={{ background: tokens.windowBg, color: tokens.text }}>
      {/* Colored Left Navigation Rail */}
      <aside
        className="w-56 shrink-0 flex flex-col py-4 select-none"
        style={{ background: tokens.backstageRailBg, color: '#FFFFFF' }}
      >
        <button
          type="button"
          onClick={onClose}
          className="px-5 py-2.5 text-left text-xs font-medium inline-flex items-center gap-2 hover:bg-white/15 cursor-pointer mb-3"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          Back to Project
        </button>

        {NAV_ITEMS.map((item) => {
          const active = section === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                if (item.id === 'options') {
                  onOpenOptions();
                  return;
                }
                setSection(item.id);
              }}
              className="px-5 py-2.5 text-left text-sm cursor-pointer transition-colors"
              style={{
                background: active ? 'rgba(255,255,255,0.2)' : 'transparent',
                fontWeight: active ? 700 : 400,
              }}
            >
              {item.label}
            </button>
          );
        })}
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 overflow-auto p-8" style={{ background: tokens.surface }}>
        {section === 'info' && (
          <div className="max-w-2xl space-y-6">
            <div>
              <h1 className="text-2xl font-bold">{project.title}</h1>
              <p className="text-xs mt-1" style={{ color: tokens.muted }}>
                Local-first CPM project schedule · zero telemetry · zero cloud accounts
              </p>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              {[
                { label: 'Tasks', value: String(project.tasks.length) },
                { label: 'Resources', value: String(project.resources.length) },
                { label: 'Finish', value: fmtShortDate(project.startDate, finishDay, project.holidays) },
                { label: 'Overallocations', value: String(overallocations.length) },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="p-4 rounded-md border"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                >
                  <div className="text-[11px]" style={{ color: tokens.muted }}>{stat.label}</div>
                  <div className="text-lg font-bold font-mono tabular-nums mt-1">{stat.value}</div>
                </div>
              ))}
            </div>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={onExportLinuxZip}
                className="px-4 py-2 text-xs font-semibold rounded text-white inline-flex items-center gap-2 cursor-pointer"
                style={{ background: tokens.accent }}
              >
                <Download className="w-3.5 h-3.5" aria-hidden="true" />
                Download Baselined Linux amd64 — {BASELINED_LINUX_RELEASE.label} (.zip)
              </button>
              <button
                type="button"
                onClick={onExportLinuxPreReleaseZip}
                className="px-4 py-2 text-xs font-semibold rounded border inline-flex items-center gap-2 cursor-pointer"
                style={{ borderColor: tokens.accent, color: tokens.accent }}
              >
                <Download className="w-3.5 h-3.5" aria-hidden="true" />
                Download Pre-Release — {PRE_RELEASE_LINUX_BUILD.label} amd64 (.zip)
              </button>
              <button
                type="button"
                onClick={() => setSection('linux')}
                className="px-4 py-2 text-xs font-medium rounded border cursor-pointer"
                style={{ borderColor: tokens.border }}
              >
                Browse Baselined Linux Source ({linuxFiles.length})
              </button>
              <button
                type="button"
                onClick={() => setSection('testing')}
                className="px-4 py-2 text-xs font-medium rounded border cursor-pointer"
                style={{ borderColor: tokens.border }}
              >
                Desktop Test Plan &amp; Drive
              </button>
            </div>
          </div>
        )}

        {section === 'new' && (
          <div className="max-w-xl space-y-4">
            <h1 className="text-2xl font-bold">New Project</h1>
            <p className="text-sm" style={{ color: tokens.muted }}>
              Reset the workspace to a clean starter schedule with a standard Monday–Friday working calendar.
            </p>
            <button
              type="button"
              onClick={() => {
                onNewProject();
                onClose();
              }}
              className="px-4 py-2 text-xs font-semibold rounded text-white cursor-pointer"
              style={{ background: tokens.accent }}
            >
              Create Blank Project
            </button>
          </div>
        )}

        {section === 'open' && (
          <div className="max-w-xl space-y-5">
            <div>
              <h1 className="text-2xl font-bold">Open Project</h1>
              <p className="text-sm mt-1" style={{ color: tokens.muted }}>
                Import a Microsoft Project <strong>.mpp</strong> (Project 2010–365 / MPP14+), MS Project 2007 <strong>.xml</strong> (mspdi_pj12), or GanttRight <strong>.gantt.json</strong> file directly into the live scheduler. Older Project 98–2007 `.mpp` and legacy `.mpx` files are supported in the Linux desktop app.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <label
                className="inline-flex items-center gap-2 px-4 py-2.5 text-xs font-semibold rounded text-white cursor-pointer"
                style={{ background: tokens.accent }}
              >
                <Upload className="w-4 h-4" aria-hidden="true" />
                Choose .mpp, .xml, or .json File
                <input type="file" accept=".mpp,.xml,.json,.gantt.json" onChange={handleFileInput} className="sr-only" />
              </label>
              {hasSavedSnapshot && (
                <button
                  type="button"
                  onClick={() => {
                    onRestoreLocal();
                    onClose();
                  }}
                  className="inline-flex items-center gap-2 px-4 py-2.5 text-xs font-semibold rounded border cursor-pointer"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt, color: tokens.text }}
                >
                  <HardDrive className="w-4 h-4" aria-hidden="true" />
                  Open Last Saved Browser Copy
                </button>
              )}
            </div>
          </div>
        )}

        {section === 'save' && (
          <div className="max-w-2xl space-y-6">
            <div>
              <h1 className="text-2xl font-bold">Save Project</h1>
              <p className="text-xs mt-1 inline-flex items-center gap-1.5 tabular-nums" style={{ color: tokens.muted }}>
                <Clock className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                {lastSavedAt
                  ? `Last saved: ${formatBaselineTimestamp(lastSavedAt)}`
                  : 'Not yet saved in this browser'}
                {' · '}
                {project.tasks.length} tasks
                {' · '}
                {savedBaselineCount} baseline{savedBaselineCount === 1 ? '' : 's'}
              </p>
            </div>

            <div
              className="p-4 rounded-md border space-y-2"
              style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
            >
              <label htmlFor="backstage-save-name" className="block text-xs font-semibold">
                Project Name / Filename
              </label>
              <input
                id="backstage-save-name"
                type="text"
                value={saveName}
                onChange={(e) => setSaveName(e.target.value)}
                placeholder="Enter project name"
                className="w-full max-w-md px-3 py-2 text-sm rounded border focus:outline-none focus:ring-1"
                style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
              />
            </div>

            <div className="space-y-3">
              <div
                className="p-4 rounded-md border flex flex-wrap items-center justify-between gap-4"
                style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
              >
                <div className="flex items-start gap-3 max-w-md">
                  <Save className="w-4 h-4 mt-0.5 shrink-0" style={{ color: tokens.accent }} aria-hidden="true" />
                  <div>
                    <div className="text-sm font-semibold">Save to Browser Workspace</div>
                    <div className="text-xs" style={{ color: tokens.muted }}>
                      Saves your full schedule, resources, notes, and all 10 baseline slots locally so it persists when you reload.
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onSaveLocal(saveName.trim() || project.title)}
                  className="px-4 py-2 text-xs font-semibold rounded text-white cursor-pointer whitespace-nowrap"
                  style={{ background: tokens.accent }}
                >
                  Save Now
                </button>
              </div>

              <div
                className="p-4 rounded-md border flex flex-wrap items-center justify-between gap-4"
                style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
              >
                <div className="flex items-start gap-3 max-w-md">
                  <FileJson className="w-4 h-4 mt-0.5 shrink-0" style={{ color: tokens.accent }} aria-hidden="true" />
                  <div>
                    <div className="text-sm font-semibold">Save As Project Snapshot (.gantt.json)</div>
                    <div className="text-xs" style={{ color: tokens.muted }}>
                      Downloads a lossless backup file containing every task, link, resource, and saved baseline with timestamps.
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onSaveJson(saveName.trim() || project.title)}
                  className="px-3.5 py-1.5 text-xs font-semibold rounded border cursor-pointer whitespace-nowrap"
                  style={{ borderColor: tokens.border, background: tokens.surface, color: tokens.text }}
                >
                  Save .gantt.json
                </button>
              </div>

              <div
                className="p-4 rounded-md border flex flex-wrap items-center justify-between gap-4"
                style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
              >
                <div className="max-w-md">
                  <div className="text-sm font-semibold">Save As MS Project XML (.xml)</div>
                  <div className="text-xs" style={{ color: tokens.muted }}>
                    Standard MSPDI XML format compatible with the GanttRight Linux app and other CPM tools.
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onExportXml(saveName.trim() || project.title)}
                  className="px-3.5 py-1.5 text-xs font-semibold rounded border cursor-pointer whitespace-nowrap"
                  style={{ borderColor: tokens.border, background: tokens.surface, color: tokens.text }}
                >
                  Save .xml
                </button>
              </div>

              <div
                className="p-4 rounded-md border flex flex-wrap items-center justify-between gap-4"
                style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
              >
                <div className="max-w-md">
                  <div className="text-sm font-semibold">Save As CSV Schedule (.csv)</div>
                  <div className="text-xs" style={{ color: tokens.muted }}>
                    Spreadsheet-friendly export with WBS, duration, completion, slack, and critical path status.
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onExportCsv(saveName.trim() || project.title)}
                  className="px-3.5 py-1.5 text-xs font-semibold rounded border cursor-pointer whitespace-nowrap"
                  style={{ borderColor: tokens.border, background: tokens.surface, color: tokens.text }}
                >
                  Save .csv
                </button>
              </div>
            </div>
          </div>
        )}

        {section === 'export' && (
          <div className="max-w-xl space-y-4">
            <h1 className="text-2xl font-bold">Export &amp; Package</h1>
            <div className="space-y-3">
              {[
                {
                  title: `Linux Desktop App (amd64) — ${BASELINED_LINUX_RELEASE.label} (Latest Baselined)`,
                  desc: `Packaged baselined release (${linuxFiles.length} source files, no nested zip): ${BASELINED_LINUX_RELEASE.zipFilename}`,
                  cta: 'Download .zip',
                  action: onExportLinuxZip,
                },
                {
                  title: `Linux Desktop App (amd64) — ${PRE_RELEASE_LINUX_BUILD.label}`,
                  desc: `Unbaselined test build (${preReleaseFiles.length} files, incl. splash screen, blank startup & samples/sample_schedule.xml): ${PRE_RELEASE_LINUX_BUILD.zipFilename}`,
                  cta: 'Download Pre-Release',
                  action: onExportLinuxPreReleaseZip,
                },
                {
                  title: 'MS Project XML (MSPDI)',
                  desc: 'Exports tasks, WBS, FS/SS/FF/SF links with lag, resources, and assignments.',
                  cta: 'Export XML',
                  action: () => onExportXml(),
                },
                {
                  title: 'Task Schedule CSV',
                  desc: 'Flat spreadsheet export with WBS, duration, work hours, critical path, and slack.',
                  cta: 'Export CSV',
                  action: () => onExportCsv(),
                },
                {
                  title: 'Print / PDF Report',
                  desc: 'Uses the browser print pipeline to save a formatted PDF summary.',
                  cta: 'Print / PDF',
                  action: () => window.print(),
                },
              ].map((card) => (
                <div
                  key={card.title}
                  className="p-4 rounded-md border flex flex-wrap items-center justify-between gap-4"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                >
                  <div className="max-w-md space-y-0.5">
                    <div className="text-sm font-semibold">{card.title}</div>
                    <div className="text-xs" style={{ color: tokens.muted }}>{card.desc}</div>
                  </div>
                  <button
                    type="button"
                    onClick={card.action}
                    className="px-3.5 py-1.5 text-xs font-semibold rounded text-white cursor-pointer whitespace-nowrap"
                    style={{ background: tokens.accent }}
                  >
                    {card.cta}
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {section === 'testing' && (
          <DesktopTestingDrivePanel tokens={tokens} onNotify={onNotify} />
        )}

        {section === 'linux' && activeSource && (
          <div className="flex flex-col h-full min-h-[540px] gap-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 className="text-xl font-bold">Linux PyQt6 Source Tree ({BASELINED_LINUX_RELEASE.label} — Baselined)</h1>
                <p className="text-xs mt-0.5" style={{ color: tokens.muted }}>
                  Latest baselined release (`20/20` Python tests passing). Packaged cleanly without any nested `.zip` archive.
                </p>
              </div>
              <button
                type="button"
                onClick={onExportLinuxZip}
                className="px-4 py-2 text-xs font-semibold rounded text-white inline-flex items-center gap-2 cursor-pointer"
                style={{ background: tokens.accent }}
              >
                <Download className="w-3.5 h-3.5" aria-hidden="true" />
                Download Zip ({linuxFiles.length} files)
              </button>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-[270px_1fr] flex-1 min-h-0 border rounded-lg overflow-hidden" style={{ borderColor: tokens.border }}>
              <div className="border-r p-2 overflow-auto max-h-[600px]" style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}>
                {linuxFiles.map((file) => (
                  <button
                    key={file.path}
                    type="button"
                    onClick={() => setSelectedFile(file.path)}
                    className="w-full text-left px-2.5 py-1.5 rounded text-[11px] font-mono truncate block cursor-pointer"
                    style={{
                      background: file.path === activeSource.path ? tokens.hover : 'transparent',
                      fontWeight: file.path === activeSource.path ? 700 : 400,
                    }}
                  >
                    {file.path}
                  </button>
                ))}
              </div>
              <div className="flex flex-col min-w-0 bg-[#11161D] text-[#D6DEEB]">
                <div className="px-4 py-2 border-b border-[#222B38] flex items-center justify-between">
                  <span className="font-mono text-xs">{activeSource.path}</span>
                  <button
                    type="button"
                    onClick={async () => {
                      await navigator.clipboard.writeText(activeSource.content);
                      setCopied(true);
                      onNotify(`Copied ${activeSource.path}`);
                      setTimeout(() => setCopied(false), 1500);
                    }}
                    className="px-2.5 py-1 text-[11px] rounded border border-[#334155] text-[#CBD5E1] hover:text-white inline-flex items-center gap-1.5 cursor-pointer"
                  >
                    {copied ? <Check className="w-3 h-3" /> : <Copy className="w-3 h-3" />}
                    {copied ? 'Copied' : 'Copy'}
                  </button>
                </div>
                <pre className="flex-1 overflow-auto p-4 text-[12px] font-mono leading-relaxed m-0 max-h-[560px]">
                  <code>
                    {activeSource.content.split('\n').map((line, idx) => (
                      <div key={idx} className="table-row">
                        <span className="table-cell pr-4 text-right select-none text-[#536073] tabular-nums w-9">
                          {idx + 1}
                        </span>
                        <span className="table-cell whitespace-pre">
                          {renderHighlightedLine(line, detectLang(activeSource.path))}
                        </span>
                      </div>
                    ))}
                  </code>
                </pre>
              </div>
            </div>
          </div>
        )}

        {section === 'about' && (
          <div className="max-w-2xl space-y-4">
            <h1 className="text-2xl font-bold">About GanttRight 1.1.0</h1>
            <p className="text-sm leading-relaxed" style={{ color: tokens.text }}>
              GanttRight is an original, clean-room desktop project management suite for Linux built with Python 3.10+ and PyQt6 (paired with this interactive browser workbench).
            </p>
            <p className="text-sm leading-relaxed" style={{ color: tokens.muted }}>
              <strong>Clean-Room Attribution:</strong> The scheduling engine is a clean-room re-implementation inspired by the documented CPM behavior of open-source ProjectLibre. No Microsoft code, icons, fonts, or trademarks are used, and zero telemetry or cloud sign-in services exist. All ribbon icons use open-source Lucide vector assets (web) and procedurally drawn QPainter vector shapes (Linux desktop).
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
