import { useMemo, useState } from 'react';
import { Minus, Square, X } from 'lucide-react';
import {
  getAccentByHex,
  type ProjectConfig,
} from '../types/project';

interface DesktopPreviewProps {
  config: ProjectConfig;
}

interface ThemePalette {
  windowBg: string;
  surface: string;
  surfaceAlt: string;
  border: string;
  text: string;
  muted: string;
  titleBar: string;
  menuBar: string;
  selection: string;
}

function getThemePalette(theme: ProjectConfig['theme']): ThemePalette {
  if (theme === 'dark-slate') {
    return {
      windowBg: '#0F141B',
      surface: '#161C25',
      surfaceAlt: '#1C2430',
      border: '#273140',
      text: '#E8EDF4',
      muted: '#8B98AB',
      titleBar: '#121821',
      menuBar: '#161C25',
      selection: '#223042',
    };
  }
  if (theme === 'breeze-light') {
    return {
      windowBg: '#F4F6F9',
      surface: '#FFFFFF',
      surfaceAlt: '#EDF0F5',
      border: '#D5DCE6',
      text: '#141922',
      muted: '#586475',
      titleBar: '#E9EDF3',
      menuBar: '#FFFFFF',
      selection: '#E2EAF4',
    };
  }
  return {
    windowBg: '#ECEEF1',
    surface: '#F7F8FA',
    surfaceAlt: '#E3E6EB',
    border: '#C6CCD4',
    text: '#1D2229',
    muted: '#5B6470',
    titleBar: '#DFE3E8',
    menuBar: '#F3F4F6',
    selection: '#D8E2EE',
  };
}

const SAMPLE_PROCESSES = [
  { pid: 1842, name: 'firefox-bin', user: 'dev', state: 'S', rss: 642.8 },
  { pid: 2104, name: 'code', user: 'dev', state: 'S', rss: 418.2 },
  { pid: 942, name: 'gnome-shell', user: 'dev', state: 'S', rss: 284.5 },
  { pid: 3180, name: 'python3', user: 'dev', state: 'R', rss: 96.4 },
  { pid: 612, name: 'pipewire', user: 'dev', state: 'S', rss: 34.1 },
  { pid: 401, name: 'systemd-journal', user: 'root', state: 'S', rss: 28.9 },
];

function SysBoardPreview({ config, palette, accent }: { config: ProjectConfig; palette: ThemePalette; accent: string }) {
  const [query, setQuery] = useState('');
  const [paused, setPaused] = useState(false);
  const [selectedPid, setSelectedPid] = useState<number | null>(1842);
  const [status, setStatus] = useState('Sample preview data · Linux app reads /proc live');

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return SAMPLE_PROCESSES.filter(
      (p) => !q || p.name.toLowerCase().includes(q) || String(p.pid).includes(q) || p.user.includes(q)
    );
  }, [query]);

  return (
    <div className="flex flex-col flex-1 min-h-0" style={{ background: palette.windowBg, color: palette.text }}>
      <div className="p-5 flex-1 flex flex-col gap-4 overflow-auto">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-lg font-semibold leading-tight">{config.appName}</div>
            <div className="text-xs mt-0.5" style={{ color: palette.muted }}>
              Live /proc metrics · v{config.version}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setPaused((v) => !v);
                setStatus(!paused ? 'Polling paused in preview' : 'Preview polling active');
              }}
              className="px-3 py-1.5 text-xs font-medium rounded-md border whitespace-nowrap shrink-0 cursor-pointer"
              style={{ background: palette.surfaceAlt, borderColor: palette.border, color: palette.text }}
            >
              {paused ? 'Resume' : 'Pause'}
            </button>
            <button
              type="button"
              onClick={() => setStatus(`Snapshot ready: ${config.packageSlug}-snapshot.csv`)}
              className="px-3 py-1.5 text-xs font-semibold rounded-md text-white whitespace-nowrap shrink-0 cursor-pointer"
              style={{ background: accent }}
            >
              Export CSV
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {[
            { label: 'CPU Usage', value: '24.6%', detail: 'Uptime 3d 04h 18m', pct: 25 },
            { label: 'Memory', value: '48.2%', detail: '7.7 / 16.0 GB', pct: 48 },
            { label: 'Root Disk (/)', value: '61.5%', detail: '154.2 / 250.8 GB', pct: 62 },
            { label: 'Load Average', value: '0.84', detail: '1m · 5m · 15m: 0.84 0.72 0.65', pct: null },
          ].map((card) => (
            <div
              key={card.label}
              className="rounded-lg p-3.5 border flex flex-col gap-1.5"
              style={{ background: palette.surface, borderColor: palette.border }}
            >
              <div className="text-xs" style={{ color: palette.muted }}>{card.label}</div>
              <div className="text-xl font-semibold font-mono tabular-nums">{card.value}</div>
              <div className="text-xs truncate" style={{ color: palette.muted }}>{card.detail}</div>
              {card.pct !== null && (
                <div className="h-1.5 w-full rounded-sm mt-1 overflow-hidden" style={{ background: palette.surfaceAlt }}>
                  <div className="h-full rounded-sm" style={{ width: `${card.pct}%`, background: accent }} />
                </div>
              )}
            </div>
          ))}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <div className="text-xs font-semibold">Top Processes by Resident Memory</div>
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter by name, PID, or user..."
              className="px-2.5 py-1.5 text-xs rounded-md border w-48 focus:outline-none"
              style={{ background: palette.surface, borderColor: palette.border, color: palette.text }}
            />
            <button
              type="button"
              onClick={() => {
                const target = SAMPLE_PROCESSES.find((p) => p.pid === selectedPid);
                setStatus(
                  target
                    ? `Preview: would send SIGTERM to ${target.name} (PID ${target.pid})`
                    : 'Select a process row first'
                );
              }}
              className="px-3 py-1.5 text-xs font-medium rounded-md border whitespace-nowrap shrink-0 cursor-pointer"
              style={{ borderColor: '#B91C1C', color: '#DC2626', background: 'transparent' }}
            >
              Send SIGTERM
            </button>
          </div>
        </div>

        <div className="rounded-lg border overflow-hidden" style={{ background: palette.surface, borderColor: palette.border }}>
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr style={{ background: palette.surfaceAlt, color: palette.muted }}>
                <th className="text-right font-semibold px-3 py-2 w-20">PID</th>
                <th className="text-left font-semibold px-3 py-2">Process</th>
                <th className="text-left font-semibold px-3 py-2 w-24">User</th>
                <th className="text-left font-semibold px-3 py-2 w-16">State</th>
                <th className="text-right font-semibold px-3 py-2 w-28">Memory (MB)</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((proc, idx) => {
                const selected = proc.pid === selectedPid;
                return (
                  <tr
                    key={proc.pid}
                    onClick={() => setSelectedPid(proc.pid)}
                    className="cursor-pointer transition-colors"
                    style={{
                      background: selected ? palette.selection : idx % 2 === 1 ? palette.surfaceAlt : palette.surface,
                    }}
                  >
                    <td className="px-3 py-2 text-right font-mono tabular-nums">{proc.pid}</td>
                    <td className="px-3 py-2 font-medium">{proc.name}</td>
                    <td className="px-3 py-2" style={{ color: palette.muted }}>{proc.user}</td>
                    <td className="px-3 py-2 font-mono">{proc.state}</td>
                    <td className="px-3 py-2 text-right font-mono tabular-nums">{proc.rss.toFixed(1)}</td>
                  </tr>
                );
              })}
              {rows.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-3 py-6 text-center" style={{ color: palette.muted }}>
                    No processes match "{query}".
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div
        className="px-4 py-1.5 text-[11px] border-t flex items-center justify-between gap-4"
        style={{ background: palette.surface, borderColor: palette.border, color: palette.muted }}
      >
        <span className="truncate">{status}</span>
        <span className="whitespace-nowrap shrink-0 tabular-nums">{rows.length} rows</span>
      </div>
    </div>
  );
}

interface DemoNote {
  id: number;
  title: string;
  folder: string;
  pinned: boolean;
  updated: string;
  body: string;
}

const INITIAL_NOTES: DemoNote[] = [
  {
    id: 1,
    title: 'Linux Packaging Checklist',
    folder: 'Linux',
    pinned: true,
    updated: '2026-12-29 14:20',
    body: '# Release Steps\n\nAll notes persist in SQLite under ~/.local/share.\n\n- Test inside a clean Python venv\n- Verify .desktop launcher icon\n- Run pytest with QT_QPA_PLATFORM=offscreen',
  },
  {
    id: 2,
    title: 'Keyboard Shortcuts',
    folder: 'Inbox',
    pinned: false,
    updated: '2026-12-28 09:12',
    body: 'Ctrl+N creates a note, Ctrl+F jumps to search, Ctrl+Q exits cleanly after flushing autosave.',
  },
  {
    id: 3,
    title: 'Kernel Upgrade Notes',
    folder: 'Work',
    pinned: false,
    updated: '2026-12-27 18:45',
    body: 'Check dmesg after reboot and confirm Wayland session variables.',
  },
];

function DeskNotesPreview({ config, palette, accent }: { config: ProjectConfig; palette: ThemePalette; accent: string }) {
  const [notes, setNotes] = useState<DemoNote[]>(INITIAL_NOTES);
  const [selectedId, setSelectedId] = useState(1);
  const [search, setSearch] = useState('');
  const [folder, setFolder] = useState('All');
  const [showPreview, setShowPreview] = useState(false);

  const visible = notes.filter((n) => {
    const matchFolder = folder === 'All' || n.folder === folder;
    const q = search.trim().toLowerCase();
    const matchQuery = !q || n.title.toLowerCase().includes(q) || n.body.toLowerCase().includes(q);
    return matchFolder && matchQuery;
  });

  const active = notes.find((n) => n.id === selectedId) ?? visible[0] ?? null;

  const handleNew = () => {
    const nextId = Math.max(0, ...notes.map((n) => n.id)) + 1;
    const created: DemoNote = {
      id: nextId,
      title: 'Untitled Note',
      folder: folder === 'All' ? 'Inbox' : folder,
      pinned: false,
      updated: 'Just now',
      body: 'Write in plain text or Markdown...',
    };
    setNotes([created, ...notes]);
    setSelectedId(nextId);
    setShowPreview(false);
  };

  return (
    <div className="flex flex-col flex-1 min-h-0" style={{ background: palette.windowBg, color: palette.text }}>
      <div className="flex flex-1 min-h-[380px] overflow-hidden">
        <div
          className="w-60 shrink-0 border-r p-3.5 flex flex-col gap-2.5"
          style={{ background: palette.surface, borderColor: palette.border }}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold">{config.appName}</span>
            <button
              type="button"
              onClick={handleNew}
              className="px-2.5 py-1 text-[11px] font-semibold rounded text-white whitespace-nowrap shrink-0 cursor-pointer"
              style={{ background: accent }}
            >
              New
            </button>
          </div>
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search notes..."
            className="px-2.5 py-1.5 text-xs rounded-md border focus:outline-none"
            style={{ background: palette.windowBg, borderColor: palette.border, color: palette.text }}
          />
          <select
            value={folder}
            onChange={(e) => setFolder(e.target.value)}
            className="px-2.5 py-1.5 text-xs rounded-md border focus:outline-none"
            style={{ background: palette.windowBg, borderColor: palette.border, color: palette.text }}
          >
            {['All', 'Inbox', 'Work', 'Linux', 'Archive'].map((f) => (
              <option key={f} value={f}>{f}</option>
            ))}
          </select>
          <div className="flex flex-col gap-1 overflow-auto mt-1">
            {visible.map((note) => {
              const selected = active?.id === note.id;
              return (
                <button
                  key={note.id}
                  type="button"
                  onClick={() => setSelectedId(note.id)}
                  className="text-left px-2.5 py-2 rounded-md cursor-pointer transition-colors"
                  style={{ background: selected ? palette.selection : 'transparent' }}
                >
                  <div className="text-xs font-medium truncate">
                    {note.pinned ? 'Pinned · ' : ''}{note.title}
                  </div>
                  <div className="text-[11px] truncate mt-0.5" style={{ color: palette.muted }}>
                    {note.folder} · {note.updated}
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex-1 p-4 flex flex-col gap-2.5 min-w-0">
          {active ? (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <input
                  value={active.title}
                  onChange={(e) =>
                    setNotes(notes.map((n) => (n.id === active.id ? { ...n, title: e.target.value, updated: 'Edited' } : n)))
                  }
                  className="flex-1 min-w-[160px] px-2.5 py-1.5 text-xs font-medium rounded-md border focus:outline-none"
                  style={{ background: palette.surface, borderColor: palette.border, color: palette.text }}
                />
                <button
                  type="button"
                  onClick={() =>
                    setNotes(notes.map((n) => (n.id === active.id ? { ...n, pinned: !n.pinned } : n)))
                  }
                  className="px-2.5 py-1.5 text-xs rounded-md border whitespace-nowrap shrink-0 cursor-pointer"
                  style={{
                    background: active.pinned ? accent : palette.surfaceAlt,
                    borderColor: active.pinned ? accent : palette.border,
                    color: active.pinned ? '#fff' : palette.text,
                  }}
                >
                  {active.pinned ? 'Pinned' : 'Pin'}
                </button>
                <button
                  type="button"
                  onClick={() => setShowPreview((v) => !v)}
                  className="px-2.5 py-1.5 text-xs rounded-md border whitespace-nowrap shrink-0 cursor-pointer"
                  style={{ background: palette.surfaceAlt, borderColor: palette.border, color: palette.text }}
                >
                  {showPreview ? 'Edit' : 'Preview'}
                </button>
              </div>
              {showPreview ? (
                <div
                  className="flex-1 rounded-md border p-4 text-xs leading-relaxed overflow-auto space-y-2"
                  style={{ background: palette.surface, borderColor: palette.border }}
                >
                  {active.body.split('\n').map((line, i) => {
                    if (line.startsWith('# ')) return <div key={i} className="text-base font-semibold">{line.slice(2)}</div>;
                    if (line.startsWith('- ')) return <div key={i} className="pl-3">• {line.slice(2)}</div>;
                    if (!line.trim()) return <div key={i} className="h-1" />;
                    return <div key={i}>{line}</div>;
                  })}
                </div>
              ) : (
                <textarea
                  value={active.body}
                  onChange={(e) =>
                    setNotes(notes.map((n) => (n.id === active.id ? { ...n, body: e.target.value, updated: 'Edited' } : n)))
                  }
                  className="flex-1 rounded-md border p-3 text-xs font-mono leading-relaxed resize-none focus:outline-none"
                  style={{ background: palette.surface, borderColor: palette.border, color: palette.text }}
                />
              )}
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center text-xs" style={{ color: palette.muted }}>
              Select or create a note.
            </div>
          )}
        </div>
      </div>
      <div
        className="px-4 py-1.5 text-[11px] border-t truncate"
        style={{ background: palette.surface, borderColor: palette.border, color: palette.muted }}
      >
        Database: ~/.local/share/{config.packageSlug}/notes.db
      </div>
    </div>
  );
}

const SAMPLE_FILES = [
  { name: 'architecture-notes.pdf', category: 'Documents', date: '2026/12', size: '2.4 MB', duplicate: false },
  { name: 'desktop-capture.png', category: 'Images', date: '2026/12', size: '1.1 MB', duplicate: false },
  { name: 'desktop-capture (copy).png', category: 'Images', date: '2026/12', size: '1.1 MB', duplicate: true },
  { name: 'backup-scripts.tar.gz', category: 'Archives', date: '2026/11', size: '18.6 MB', duplicate: false },
  { name: 'deploy_service.py', category: 'Code', date: '2026/12', size: '14 KB', duplicate: false },
];

function FileTidyPreview({ config, palette, accent }: { config: ProjectConfig; palette: ThemePalette; accent: string }) {
  const [mode, setMode] = useState<'category' | 'date'>('category');
  const [flagDupes, setFlagDupes] = useState(true);
  const [applied, setApplied] = useState(false);

  const planned = SAMPLE_FILES.map((file) => {
    const rule = flagDupes && file.duplicate ? 'Duplicates' : mode === 'category' ? file.category : file.date;
    return { ...file, rule, dest: `${rule}/${file.name}` };
  });

  const dupeCount = planned.filter((p) => p.rule === 'Duplicates').length;

  return (
    <div className="flex flex-col flex-1 min-h-0" style={{ background: palette.windowBg, color: palette.text }}>
      <div className="p-5 flex-1 flex flex-col gap-3.5 overflow-auto">
        <div>
          <div className="text-lg font-semibold leading-tight">{config.appName}</div>
          <div className="text-xs mt-0.5" style={{ color: palette.muted }}>
            Preview rule-based moves and SHA-256 duplicates before touching any file.
          </div>
        </div>
        <div className="flex items-center gap-2">
          <div
            className="flex-1 px-2.5 py-1.5 text-xs font-mono rounded-md border truncate"
            style={{ background: palette.surface, borderColor: palette.border }}
          >
            /home/dev/Downloads
          </div>
          <button
            type="button"
            onClick={() => setApplied(false)}
            className="px-3 py-1.5 text-xs font-medium rounded-md border whitespace-nowrap shrink-0 cursor-pointer"
            style={{ background: palette.surfaceAlt, borderColor: palette.border, color: palette.text }}
          >
            Browse...
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={mode}
            onChange={(e) => {
              setMode(e.target.value as 'category' | 'date');
              setApplied(false);
            }}
            className="px-2.5 py-1.5 text-xs rounded-md border focus:outline-none"
            style={{ background: palette.surface, borderColor: palette.border, color: palette.text }}
          >
            <option value="category">Sort by file category</option>
            <option value="date">Sort by modified date (YYYY/MM)</option>
          </select>
          <label className="flex items-center gap-1.5 text-xs cursor-pointer">
            <input
              type="checkbox"
              checked={flagDupes}
              onChange={(e) => {
                setFlagDupes(e.target.checked);
                setApplied(false);
              }}
            />
            Flag SHA-256 duplicates
          </label>
          <div className="ml-auto flex items-center gap-2">
            <button
              type="button"
              onClick={() => setApplied(true)}
              className="px-3 py-1.5 text-xs font-semibold rounded-md text-white whitespace-nowrap shrink-0 cursor-pointer"
              style={{ background: accent }}
            >
              {applied ? 'Moves Applied' : 'Apply Moves'}
            </button>
            <button
              type="button"
              disabled={!applied}
              onClick={() => setApplied(false)}
              className="px-3 py-1.5 text-xs font-medium rounded-md border whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-45"
              style={{ background: palette.surfaceAlt, borderColor: palette.border, color: palette.text }}
            >
              Undo Last
            </button>
          </div>
        </div>
        <div className="rounded-lg border overflow-hidden" style={{ background: palette.surface, borderColor: palette.border }}>
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr style={{ background: palette.surfaceAlt, color: palette.muted }}>
                <th className="text-left font-semibold px-3 py-2">File</th>
                <th className="text-left font-semibold px-3 py-2">Planned Destination</th>
                <th className="text-left font-semibold px-3 py-2">Rule</th>
                <th className="text-right font-semibold px-3 py-2">Size</th>
              </tr>
            </thead>
            <tbody>
              {planned.map((item, idx) => (
                <tr key={item.name} style={{ background: idx % 2 === 1 ? palette.surfaceAlt : palette.surface }}>
                  <td className="px-3 py-2 font-medium">{item.name}</td>
                  <td className="px-3 py-2 font-mono text-[11px]" style={{ color: palette.muted }}>{item.dest}</td>
                  <td className="px-3 py-2" style={{ color: item.rule === 'Duplicates' ? '#D97706' : palette.text }}>
                    {item.rule}
                  </td>
                  <td className="px-3 py-2 text-right font-mono tabular-nums">{item.size}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div
        className="px-4 py-1.5 text-[11px] border-t"
        style={{ background: palette.surface, borderColor: palette.border, color: palette.muted }}
      >
        {applied
          ? `Preview: moved ${planned.length} files · Undo journal written`
          : `Planned ${planned.length} moves (${dupeCount} duplicate flagged)`}
      </div>
    </div>
  );
}

const PRESET_OUTPUTS = [
  {
    name: 'System Info',
    cmd: 'uname -a && cat /etc/os-release',
    desc: 'Print kernel and Linux distribution details.',
    sample: 'Linux workstation 6.11.0-generic #1 SMP x86_64 GNU/Linux\nPRETTY_NAME="Ubuntu 24.04.1 LTS"',
  },
  {
    name: 'Disk Usage',
    cmd: 'df -h -x tmpfs -x devtmpfs',
    desc: 'Show mounted physical filesystem usage.',
    sample: 'Filesystem      Size  Used Avail Use% Mounted on\n/dev/nvme0n1p2  250G  154G   84G  65% /',
  },
  {
    name: 'Listening Ports',
    cmd: 'ss -tulpn',
    desc: 'List active TCP and UDP listening sockets.',
    sample: 'Netid  State   Local Address:Port   Process\ntcp    LISTEN  127.0.0.1:5432       users:(("postgres",pid=1012))',
  },
];

function ScriptPadPreview({ palette, accent }: { palette: ThemePalette; accent: string }) {
  const [idx, setIdx] = useState(0);
  const [log, setLog] = useState<string>('');
  const preset = PRESET_OUTPUTS[idx];

  return (
    <div className="flex flex-col flex-1 min-h-0" style={{ background: palette.windowBg, color: palette.text }}>
      <div className="flex flex-1 min-h-[380px] overflow-hidden">
        <div
          className="w-52 shrink-0 border-r p-3.5 flex flex-col gap-1.5"
          style={{ background: palette.surface, borderColor: palette.border }}
        >
          <div className="text-xs font-semibold mb-1">Saved Commands</div>
          {PRESET_OUTPUTS.map((p, i) => (
            <button
              key={p.name}
              type="button"
              onClick={() => setIdx(i)}
              className="text-left px-2.5 py-2 text-xs rounded-md cursor-pointer transition-colors"
              style={{
                background: i === idx ? palette.selection : 'transparent',
                color: palette.text,
              }}
            >
              {p.name}
            </button>
          ))}
        </div>
        <div className="flex-1 p-4 flex flex-col gap-2.5 min-w-0">
          <div className="text-xs" style={{ color: palette.muted }}>{preset.desc}</div>
          <div className="flex items-center gap-2">
            <div
              className="flex-1 px-2.5 py-1.5 text-xs font-mono rounded-md border truncate"
              style={{ background: palette.surface, borderColor: palette.border }}
            >
              {preset.cmd}
            </div>
            <button
              type="button"
              onClick={() => setLog((prev) => `${prev ? prev + '\n\n' : ''}$ ${preset.cmd}\n${preset.sample}`)}
              className="px-3.5 py-1.5 text-xs font-semibold rounded-md text-white whitespace-nowrap shrink-0 cursor-pointer"
              style={{ background: accent }}
            >
              Run
            </button>
          </div>
          <pre
            className="flex-1 rounded-md border p-3 text-xs font-mono leading-relaxed overflow-auto whitespace-pre-wrap"
            style={{ background: palette.surface, borderColor: palette.border, color: palette.text }}
          >
            {log || 'Click Run to preview QProcess stdout streaming.'}
          </pre>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setLog('')}
              className="px-2.5 py-1 text-xs rounded-md border cursor-pointer"
              style={{ background: palette.surfaceAlt, borderColor: palette.border, color: palette.text }}
            >
              Clear Output
            </button>
          </div>
        </div>
      </div>
      <div
        className="px-4 py-1.5 text-[11px] border-t"
        style={{ background: palette.surface, borderColor: palette.border, color: palette.muted }}
      >
        {log ? 'Finished with exit code 0 (simulated preview)' : 'Ready'}
      </div>
    </div>
  );
}

export function DesktopPreview({ config }: DesktopPreviewProps) {
  const palette = getThemePalette(config.theme);
  const accent = getAccentByHex(config.accentHex).hex;

  return (
    <div
      className="rounded-xl border overflow-hidden shadow-[0_18px_50px_-24px_rgba(15,23,42,0.35)] flex flex-col"
      style={{ borderColor: palette.border }}
    >
      {/* Simulated Linux Window Title Bar */}
      <div
        className="px-4 py-2.5 flex items-center justify-between border-b select-none"
        style={{ background: palette.titleBar, borderColor: palette.border, color: palette.text }}
      >
        <div className="flex items-center gap-2.5 min-w-0">
          <div
            className="w-4 h-4 rounded-[4px] flex items-center justify-center text-[10px] font-bold text-white shrink-0"
            style={{ background: accent }}
          >
            {(config.appName.trim().charAt(0) || 'Q').toUpperCase()}
          </div>
          <span className="text-xs font-medium truncate">
            {config.appName}
          </span>
        </div>
        <div className="flex items-center gap-3 shrink-0" style={{ color: palette.muted }}>
          <Minus className="w-3.5 h-3.5" aria-hidden="true" />
          <Square className="w-2.5 h-2.5" aria-hidden="true" />
          <X className="w-3.5 h-3.5" aria-hidden="true" />
        </div>
      </div>

      {/* Simulated Qt Menu Bar */}
      <div
        className="px-4 py-1 flex items-center gap-4 text-[11px] border-b select-none"
        style={{ background: palette.menuBar, borderColor: palette.border, color: palette.muted }}
      >
        <span>File</span>
        <span>View</span>
        <span>Help</span>
      </div>

      {config.templateId === 'sysboard' && (
        <SysBoardPreview config={config} palette={palette} accent={accent} />
      )}
      {config.templateId === 'desknotes' && (
        <DeskNotesPreview config={config} palette={palette} accent={accent} />
      )}
      {config.templateId === 'filetidy' && (
        <FileTidyPreview config={config} palette={palette} accent={accent} />
      )}
      {config.templateId === 'scriptpad' && (
        <ScriptPadPreview palette={palette} accent={accent} />
      )}
    </div>
  );
}
