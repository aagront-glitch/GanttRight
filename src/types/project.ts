export type TemplateId = 'sysboard' | 'desknotes' | 'filetidy' | 'scriptpad';
export type QtBinding = 'PyQt6' | 'PyQt5';
export type DesktopTheme = 'dark-slate' | 'breeze-light' | 'system-native';
export type ActiveTab = 'preview' | 'code' | 'configure' | 'setup';
export type FileLanguage = 'python' | 'bash' | 'qss' | 'toml' | 'desktop' | 'markdown' | 'svg' | 'text';

export interface AccentOption {
  id: string;
  label: string;
  hex: string;
  hoverHex: string;
  softHex: string;
}

export const ACCENT_OPTIONS: AccentOption[] = [
  { id: 'teal', label: 'Slate Teal', hex: '#0F766E', hoverHex: '#115E59', softHex: '#CCFBF1' },
  { id: 'emerald', label: 'Pine Green', hex: '#15803D', hoverHex: '#166534', softHex: '#DCFCE7' },
  { id: 'cobalt', label: 'Cobalt Blue', hex: '#1D4ED8', hoverHex: '#1E40AF', softHex: '#DBEAFE' },
  { id: 'amber', label: 'Warm Amber', hex: '#B45309', hoverHex: '#92400E', softHex: '#FEF3C7' },
  { id: 'slate', label: 'Steel Graphite', hex: '#334155', hoverHex: '#1E293B', softHex: '#E2E8F0' },
];

export interface ProjectConfig {
  templateId: TemplateId;
  appName: string;
  packageSlug: string;
  version: string;
  author: string;
  description: string;
  qtBinding: QtBinding;
  pythonMin: '3.10' | '3.11' | '3.12';
  theme: DesktopTheme;
  accentHex: string;
  includeDesktopEntry: boolean;
  includePyInstaller: boolean;
  includeSettings: boolean;
  includeTests: boolean;
  windowWidth: number;
  windowHeight: number;
}

export interface ProjectFile {
  path: string;
  content: string;
  language: FileLanguage;
  executable?: boolean;
  description: string;
}

export interface TemplateMetadata {
  id: TemplateId;
  title: string;
  shortLabel: string;
  defaultAppName: string;
  defaultSlug: string;
  defaultDescription: string;
  category: string;
  summary: string;
  linuxFeatures: string[];
  desktopCategory: string;
}

export const TEMPLATES: TemplateMetadata[] = [
  {
    id: 'sysboard',
    title: 'Linux System Monitor',
    shortLabel: 'System Monitor',
    defaultAppName: 'SysBoard',
    defaultSlug: 'sysboard',
    defaultDescription: 'Lightweight Linux CPU, memory, disk, and process monitor reading /proc directly.',
    category: 'System Utility',
    summary: 'Reads /proc/stat, /proc/meminfo, and /proc/*/stat with zero heavy background daemons.',
    linuxFeatures: ['Direct /proc polling', 'Sortable process table', 'Safe SIGTERM action', 'CSV snapshot export'],
    desktopCategory: 'System;Monitor;',
  },
  {
    id: 'desknotes',
    title: 'DeskNotes Workspace',
    shortLabel: 'Notes & Tasks',
    defaultAppName: 'DeskNotes',
    defaultSlug: 'desknotes',
    defaultDescription: 'Local SQLite-backed desktop notes and task checklist with live Markdown preview.',
    category: 'Productivity',
    summary: 'Stores every note in ~/.local/share with instant search, pinning, and keyboard shortcuts.',
    linuxFeatures: ['Local SQLite storage', 'Live Markdown preview', 'XDG data directory', 'Ctrl+N / Ctrl+F shortcuts'],
    desktopCategory: 'Office;Utility;',
  },
  {
    id: 'filetidy',
    title: 'FileTidy Organizer',
    shortLabel: 'File Organizer',
    defaultAppName: 'FileTidy',
    defaultSlug: 'filetidy',
    defaultDescription: 'Rule-based batch file sorter with SHA-256 duplicate detection and safe dry-run previews.',
    category: 'File Utility',
    summary: 'Uses a QThread background worker so hashing large folders never freezes the Qt event loop.',
    linuxFeatures: ['QThread SHA-256 scanner', 'Dry-run preview table', 'Date & extension rules', 'Undo move manifest'],
    desktopCategory: 'Utility;FileManager;',
  },
  {
    id: 'scriptpad',
    title: 'ScriptPad Runner',
    shortLabel: 'Command Runner',
    defaultAppName: 'ScriptPad',
    defaultSlug: 'scriptpad',
    defaultDescription: 'Native GUI launcher for saved Bash scripts and CLI workflows with live output streaming.',
    category: 'Developer Tool',
    summary: 'Runs local shell tasks inside QProcess with real-time stdout/stderr capture and JSON presets.',
    linuxFeatures: ['Live QProcess streaming', 'Saved command presets', 'Working directory picker', 'Exportable run logs'],
    desktopCategory: 'Development;Utility;',
  },
];

export const DEFAULT_CONFIG: ProjectConfig = {
  templateId: 'sysboard',
  appName: 'SysBoard',
  packageSlug: 'sysboard',
  version: '0.1.0',
  author: 'Linux Developer',
  description: 'Lightweight Linux CPU, memory, disk, and process monitor reading /proc directly.',
  qtBinding: 'PyQt6',
  pythonMin: '3.10',
  theme: 'dark-slate',
  accentHex: '#0F766E',
  includeDesktopEntry: true,
  includePyInstaller: true,
  includeSettings: true,
  includeTests: true,
  windowWidth: 1080,
  windowHeight: 700,
};

export function sanitizeSlug(input: string): string {
  const cleaned = input
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
  if (!cleaned) return 'my_qt_app';
  if (/^[0-9]/.test(cleaned)) return `app_${cleaned}`;
  return cleaned;
}

export function getAccentByHex(hex: string): AccentOption {
  return ACCENT_OPTIONS.find((opt) => opt.hex.toLowerCase() === hex.toLowerCase()) ?? ACCENT_OPTIONS[0];
}
