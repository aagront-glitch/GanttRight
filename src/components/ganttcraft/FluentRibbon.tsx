import { useState } from 'react';
import { ArrowDownRight, ChevronDown, Download } from 'lucide-react';
import {
  DATE_FORMAT_OPTIONS,
  resolveDateFormat,
  type UsageTimeScale,
} from '../../ganttcraft/timephased';
import {
  COMMAND_LABELS,
  type RibbonConfig,
  type RibbonGroupConfig,
  type ThemeTokens,
} from '../../ganttcraft/types';
import { RibbonChevron, RibbonIcon } from './RibbonIcon';

interface FluentRibbonProps {
  projectTitle: string;
  ribbon: RibbonConfig;
  tokens: ThemeTokens;
  canUndo: boolean;
  canRedo: boolean;
  showCritical: boolean;
  showInspector: boolean;
  keytipsVisible: boolean;
  usageZoomActive?: boolean;
  tableColumnsEnabled?: boolean;
  usageTimescale?: UsageTimeScale;
  usageDateFormat?: string;
  onUsageTimescaleChange?: (scale: UsageTimeScale) => void;
  onUsageDateFormatChange?: (fmt: string) => void;
  onCommand: (commandId: string) => void;
  onOpenBackstage: (initialSection?: string) => void;
  onToggleCollapse: () => void;
  onExportLinuxZip: () => void;
}

export function FluentRibbon({
  projectTitle,
  ribbon,
  tokens,
  canUndo,
  canRedo,
  showCritical,
  showInspector,
  keytipsVisible,
  usageZoomActive = false,
  tableColumnsEnabled = true,
  usageTimescale = 'day',
  usageDateFormat = 'day_short',
  onUsageTimescaleChange,
  onUsageDateFormatChange,
  onCommand,
  onOpenBackstage,
  onToggleCollapse,
  onExportLinuxZip,
}: FluentRibbonProps) {
  const visibleTabs = ribbon.tabs.filter((t) => t.visible);
  const [activeTabId, setActiveTabId] = useState<string>(visibleTabs[0]?.tabId ?? 'task');
  const [qatMenuOpen, setQatMenuOpen] = useState(false);

  const activeTab =
    visibleTabs.find((t) => t.tabId === activeTabId) ?? visibleTabs[0] ?? null;

  const isDisabled = (cid: string) =>
    (cid === 'undo' && !canUndo) ||
    (cid === 'redo' && !canRedo) ||
    (cid === 'table_columns' && !tableColumnsEnabled);
  const getTitle = (cid: string) =>
    cid === 'table_columns' && !tableColumnsEnabled
      ? 'Available only in views containing a table'
      : (COMMAND_LABELS[cid] ?? cid);
  const isToggled = (cid: string) =>
    (cid === 'toggle_critical' && showCritical) ||
    (cid === 'toggle_inspector' && showInspector);

  const renderGroup = (group: RibbonGroupConfig) => {
    if (group.groupId === 'view_zoom' && usageZoomActive) {
      const resolvedFmt = resolveDateFormat(usageTimescale, usageDateFormat);
      return (
        <div
          key={group.groupId}
          className="flex flex-col justify-between px-2.5 shrink-0 h-[86px]"
          style={{ borderRight: `1px solid ${tokens.border}` }}
        >
          <div className="flex flex-col justify-center gap-1.5 flex-1 min-h-0">
            <label className="flex items-center justify-end gap-1.5 text-[11px]" style={{ color: tokens.text }}>
              <span className="whitespace-nowrap" style={{ color: tokens.muted }}>View by:</span>
              <select
                value={usageTimescale}
                onChange={(e) => onUsageTimescaleChange?.(e.target.value as UsageTimeScale)}
                className="rounded-[4px] border px-1.5 py-0.5 text-[11px] w-[132px] cursor-pointer"
                style={{
                  background: tokens.surface,
                  borderColor: tokens.border,
                  color: tokens.text,
                }}
              >
                <option value="day">Days</option>
                <option value="week">Weeks</option>
                <option value="month">Months</option>
              </select>
            </label>

            <label className="flex items-center justify-end gap-1.5 text-[11px]" style={{ color: tokens.text }}>
              <span className="whitespace-nowrap" style={{ color: tokens.muted }}>Date format:</span>
              <select
                value={resolvedFmt}
                onChange={(e) => onUsageDateFormatChange?.(e.target.value)}
                className="rounded-[4px] border px-1.5 py-0.5 text-[11px] w-[132px] cursor-pointer"
                style={{
                  background: tokens.surface,
                  borderColor: tokens.border,
                  color: tokens.text,
                }}
              >
                {DATE_FORMAT_OPTIONS[usageTimescale].map((opt) => (
                  <option key={opt.key} value={opt.key}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="flex items-center justify-center relative pt-0.5">
            <span className="text-[10px] select-none truncate" style={{ color: tokens.muted }}>
              {group.label}
            </span>
          </div>
        </div>
      );
    }

    const columns: Array<{ kind: 'large'; cmd: string } | { kind: 'smallCol'; cmds: string[] }> = [];
    let pendingSmall: string[] = [];

    const flush = () => {
      if (pendingSmall.length > 0) {
        columns.push({ kind: 'smallCol', cmds: pendingSmall });
        pendingSmall = [];
      }
    };

    for (const item of group.items) {
      if (item.size === 'large') {
        flush();
        columns.push({ kind: 'large', cmd: item.commandId });
      } else {
        pendingSmall.push(item.commandId);
        if (pendingSmall.length === 3) flush();
      }
    }
    flush();

    return (
      <div
        key={group.groupId}
        className="flex flex-col justify-between px-2.5 shrink-0 h-[86px]"
        style={{ borderRight: `1px solid ${tokens.border}` }}
      >
        <div className="flex items-stretch gap-1 flex-1 min-h-0">
          {columns.map((col, idx) =>
            col.kind === 'large' ? (
              <button
                key={`${group.groupId}-${col.cmd}-${idx}`}
                type="button"
                disabled={isDisabled(col.cmd)}
                onClick={() => onCommand(col.cmd)}
                className="flex flex-col items-center justify-center gap-1 px-2.5 py-1 rounded-[4px] min-w-[56px] transition-colors cursor-pointer disabled:opacity-35 disabled:cursor-not-allowed"
                style={{
                  color: tokens.text,
                  background: isToggled(col.cmd) ? tokens.hover : 'transparent',
                }}
                onMouseEnter={(e) => {
                  if (!isDisabled(col.cmd)) e.currentTarget.style.background = tokens.hover;
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.background = isToggled(col.cmd) ? tokens.hover : 'transparent';
                }}
                title={getTitle(col.cmd)}
              >
                <span style={{ color: isToggled(col.cmd) ? tokens.accent : tokens.text }}>
                  <RibbonIcon id={col.cmd} className="w-[18px] h-[18px]" />
                </span>
                <span className="text-[11px] leading-[1.15] text-center whitespace-nowrap">
                  {COMMAND_LABELS[col.cmd] ?? col.cmd}
                </span>
              </button>
            ) : (
              <div key={`${group.groupId}-col-${idx}`} className="flex flex-col justify-center gap-[1px]">
                {col.cmds.map((cmd) => (
                  <button
                    key={cmd}
                    type="button"
                    disabled={isDisabled(cmd)}
                    onClick={() => onCommand(cmd)}
                    className="flex items-center gap-1.5 px-1.5 py-[2px] rounded-[3px] text-[11px] whitespace-nowrap transition-colors cursor-pointer disabled:opacity-35"
                    style={{
                      color: tokens.text,
                      background: isToggled(cmd) ? tokens.hover : 'transparent',
                    }}
                    onMouseEnter={(e) => {
                      if (!isDisabled(cmd)) e.currentTarget.style.background = tokens.hover;
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.background = isToggled(cmd) ? tokens.hover : 'transparent';
                    }}
                    title={getTitle(cmd)}
                  >
                    <span style={{ color: isToggled(cmd) ? tokens.accent : tokens.muted }}>
                      <RibbonIcon id={cmd} className="w-3.5 h-3.5" />
                    </span>
                    <span>{COMMAND_LABELS[cmd] ?? cmd}</span>
                  </button>
                ))}
              </div>
            )
          )}
        </div>

        <div className="flex items-center justify-center relative pt-0.5">
          <span className="text-[10px] select-none truncate" style={{ color: tokens.muted }}>
            {group.label}
          </span>
          {group.dialogLauncher && (
            <button
              type="button"
              onClick={() => onCommand(group.dialogLauncher!)}
              title={`${group.label} options`}
              className="absolute right-0 bottom-0 p-0.5 rounded hover:opacity-80 cursor-pointer"
              style={{ color: tokens.muted }}
            >
              <ArrowDownRight className="w-3 h-3" aria-hidden="true" />
            </button>
          )}
        </div>
      </div>
    );
  };

  return (
    <header className="select-none shrink-0" style={{ background: tokens.tabStripBg }}>
      {/* Quick Access Toolbar + Window Title Bar */}
      <div
        className="h-9 px-3 flex items-center justify-between gap-4 border-b"
        style={{
          color: tokens.tabStripFg,
          borderColor:
            tokens.tabStripBg === '#1D6F42' ? 'rgba(255,255,255,0.14)' : tokens.border,
        }}
      >
        <div className="flex items-center gap-1 relative shrink-0">
          {ribbon.qatCommands.map((cid) => (
            <button
              key={cid}
              type="button"
              disabled={isDisabled(cid)}
              onClick={() => onCommand(cid)}
              title={COMMAND_LABELS[cid] ?? cid}
              className="p-1.5 rounded hover:bg-black/10 transition-colors cursor-pointer disabled:opacity-35"
            >
              <RibbonIcon id={cid} className="w-3.5 h-3.5" />
            </button>
          ))}
          <button
            type="button"
            onClick={() => setQatMenuOpen((v) => !v)}
            aria-label="Customize Quick Access Toolbar"
            className="p-1 rounded hover:bg-black/10 cursor-pointer"
          >
            <ChevronDown className="w-3 h-3" aria-hidden="true" />
          </button>
          {qatMenuOpen && (
            <div
              className="absolute left-0 top-8 z-40 w-56 rounded-md border shadow-lg py-1"
              style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
            >
              <button
                type="button"
                onClick={() => {
                  setQatMenuOpen(false);
                  onOpenBackstage('options');
                }}
                className="w-full text-left px-3 py-1.5 text-xs hover:bg-black/5 cursor-pointer"
              >
                Customize Ribbon &amp; Toolbar...
              </button>
              <button
                type="button"
                onClick={() => {
                  setQatMenuOpen(false);
                  onToggleCollapse();
                }}
                className="w-full text-left px-3 py-1.5 text-xs hover:bg-black/5 cursor-pointer"
              >
                {ribbon.collapsed ? 'Show Ribbon Commands' : 'Collapse the Ribbon'}
              </button>
            </div>
          )}
        </div>

        <div className="font-display text-xs font-semibold tracking-tight truncate">
          GanttRight — {projectTitle}
        </div>

        <button
          type="button"
          onClick={onExportLinuxZip}
          className="px-2.5 py-1 text-[11px] font-semibold rounded-[4px] inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer transition-opacity hover:opacity-90"
          style={{
            background: tokens.tabStripBg === '#1D6F42' ? 'rgba(255,255,255,0.18)' : tokens.accent,
            color: '#FFFFFF',
          }}
        >
          <Download className="w-3 h-3" aria-hidden="true" />
          Export Linux App
        </button>
      </div>

      {/* Ribbon Tab Strip */}
      <div className="px-2 pt-1 flex items-center gap-1 overflow-x-auto">
        <button
          type="button"
          onClick={() => onOpenBackstage('info')}
          className="px-4 py-1 text-xs font-semibold rounded-t-[4px] whitespace-nowrap shrink-0 cursor-pointer relative"
          style={{
            background: tokens.backstageRailBg,
            color: '#FFFFFF',
          }}
        >
          File
          {keytipsVisible && (
            <span className="ml-1 px-1 py-0 text-[9px] font-mono bg-black/80 text-white rounded">
              F
            </span>
          )}
        </button>

        {visibleTabs.map((tab) => {
          const active = activeTab?.tabId === tab.tabId && !ribbon.collapsed;
          return (
            <button
              key={tab.tabId}
              type="button"
              onClick={() => {
                setActiveTabId(tab.tabId);
                if (ribbon.collapsed) onToggleCollapse();
              }}
              className="px-3.5 py-1 text-xs whitespace-nowrap shrink-0 cursor-pointer border-b-2 transition-colors rounded-t-[4px]"
              style={{
                color: tokens.tabStripFg,
                fontWeight: active ? 700 : 400,
                borderBottomColor: active ? tokens.tabActiveBorder : 'transparent',
                background:
                  active && tokens.tabStripBg !== '#1D6F42' ? tokens.ribbonBg : 'transparent',
              }}
            >
              {tab.label}
              {keytipsVisible && (
                <span className="ml-1 px-1 py-0 text-[9px] font-mono bg-black/80 text-white rounded">
                  {tab.keytip}
                </span>
              )}
            </button>
          );
        })}

        <div className="flex-1" />

        <button
          type="button"
          onClick={onToggleCollapse}
          title={ribbon.collapsed ? 'Expand ribbon' : 'Collapse ribbon'}
          className="p-1.5 rounded hover:bg-black/10 cursor-pointer shrink-0"
          style={{ color: tokens.tabStripFg }}
        >
          <RibbonChevron collapsed={ribbon.collapsed} />
        </button>
      </div>

      {/* Ribbon Command Surface */}
      {!ribbon.collapsed && activeTab && (
        <div
          className="flex items-stretch overflow-x-auto px-1.5 py-1.5 border-b"
          style={{ background: tokens.ribbonBg, borderColor: tokens.border }}
        >
          {activeTab.groups.map(renderGroup)}
        </div>
      )}
    </header>
  );
}
