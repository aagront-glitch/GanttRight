import { useState } from 'react';
import { X } from 'lucide-react';
import {
  COMMAND_LABELS,
  SUPPORTED_LANGUAGE_OPTIONS,
  createDefaultRibbon,
  type AppSettings,
  type AppTheme,
  type ThemeTokens,
} from '../../ganttcraft/types';

interface OptionsModalProps {
  settings: AppSettings;
  tokens: ThemeTokens;
  onSave: (next: AppSettings) => void;
  onClose: () => void;
  onOpenRecovery?: () => void;
}

export function OptionsModal({ settings, tokens, onSave, onClose, onOpenRecovery }: OptionsModalProps) {
  const [draft, setDraft] = useState<AppSettings>(() => JSON.parse(JSON.stringify(settings)));
  const [section, setSection] = useState<'general' | 'ribbon'>('ribbon');
  const [selectedTabIdx, setSelectedTabIdx] = useState(0);
  const [selectedCmdId, setSelectedCmdId] = useState('recalculate');
  const [newTabName, setNewTabName] = useState('');
  const [newGroupName, setNewGroupName] = useState('');

  const activeTab = draft.ribbon.tabs[selectedTabIdx] ?? draft.ribbon.tabs[0];

  const moveTab = (delta: number) => {
    const target = selectedTabIdx + delta;
    if (target < 0 || target >= draft.ribbon.tabs.length) return;
    const tabs = [...draft.ribbon.tabs];
    [tabs[selectedTabIdx], tabs[target]] = [tabs[target], tabs[selectedTabIdx]];
    setDraft({ ...draft, ribbon: { ...draft.ribbon, tabs } });
    setSelectedTabIdx(target);
  };

  const toggleTabVisible = () => {
    const tabs = draft.ribbon.tabs.map((t, i) =>
      i === selectedTabIdx ? { ...t, visible: !t.visible } : t
    );
    setDraft({ ...draft, ribbon: { ...draft.ribbon, tabs } });
  };

  const addCustomTab = () => {
    const label = newTabName.trim();
    if (!label) return;
    const slug = label.toLowerCase().replace(/[^a-z0-9]+/g, '_');
    const tabs = [
      ...draft.ribbon.tabs,
      {
        tabId: `custom_${slug}_${Date.now()}`,
        label,
        keytip: label[0].toUpperCase(),
        visible: true,
        custom: true,
        groups: [{ groupId: `grp_${slug}`, label: 'Custom Group', items: [] }],
      },
    ];
    setDraft({ ...draft, ribbon: { ...draft.ribbon, tabs } });
    setSelectedTabIdx(tabs.length - 1);
    setNewTabName('');
  };

  const addGroupToTab = () => {
    const label = newGroupName.trim();
    if (!label || !activeTab) return;
    const tabs = draft.ribbon.tabs.map((t, i) =>
      i === selectedTabIdx
        ? {
            ...t,
            groups: [
              ...t.groups,
              { groupId: `grp_${Date.now()}`, label, items: [] },
            ],
          }
        : t
    );
    setDraft({ ...draft, ribbon: { ...draft.ribbon, tabs } });
    setNewGroupName('');
  };

  const addCommand = (groupIdx: number) => {
    const tabs = draft.ribbon.tabs.map((t, i) =>
      i === selectedTabIdx
        ? {
            ...t,
            groups: t.groups.map((g, gi) =>
              gi === groupIdx
                ? { ...g, items: [...g.items, { commandId: selectedCmdId, size: 'large' as const }] }
                : g
            ),
          }
        : t
    );
    setDraft({ ...draft, ribbon: { ...draft.ribbon, tabs } });
  };

  const toggleItemSize = (groupIdx: number, itemIdx: number) => {
    const tabs = draft.ribbon.tabs.map((t, i) =>
      i === selectedTabIdx
        ? {
            ...t,
            groups: t.groups.map((g, gi) =>
              gi === groupIdx
                ? {
                    ...g,
                    items: g.items.map((it, ii) =>
                      ii === itemIdx
                        ? { ...it, size: it.size === 'large' ? ('small' as const) : ('large' as const) }
                        : it
                    ),
                  }
                : g
            ),
          }
        : t
    );
    setDraft({ ...draft, ribbon: { ...draft.ribbon, tabs } });
  };

  const removeItem = (groupIdx: number, itemIdx: number) => {
    const tabs = draft.ribbon.tabs.map((t, i) =>
      i === selectedTabIdx
        ? {
            ...t,
            groups: t.groups.map((g, gi) =>
              gi === groupIdx
                ? { ...g, items: g.items.filter((_, ii) => ii !== itemIdx) }
                : g
            ),
          }
        : t
    );
    setDraft({ ...draft, ribbon: { ...draft.ribbon, tabs } });
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4">
      <div
        className="w-full max-w-4xl max-h-[86vh] rounded-lg border shadow-2xl flex flex-col overflow-hidden"
        style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
      >
        <div
          className="px-5 py-3.5 border-b flex items-center justify-between"
          style={{ borderColor: tokens.border }}
        >
          <h2 className="text-sm font-semibold">GanttPath Options</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close options"
            className="p-1 rounded hover:bg-black/10 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex flex-1 min-h-0 overflow-hidden">
          <aside
            className="w-48 shrink-0 border-r p-3 space-y-1"
            style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
          >
            {[
              { id: 'general' as const, label: 'General & Theme' },
              { id: 'ribbon' as const, label: 'Customize Ribbon' },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setSection(item.id)}
                className="w-full text-left px-3 py-2 text-xs rounded cursor-pointer font-medium"
                style={{
                  background: section === item.id ? tokens.hover : 'transparent',
                  color: section === item.id ? tokens.accent : tokens.text,
                }}
              >
                {item.label}
              </button>
            ))}
          </aside>

          <div className="flex-1 p-5 overflow-auto">
            {section === 'general' ? (
              <div className="space-y-5">
                <div className="space-y-2">
                  <div className="text-xs font-semibold">Application Theme</div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    {(
                      [
                        { id: 'light', title: 'Light', desc: 'Clean bright Fluent canvas' },
                        { id: 'dark', title: 'Dark', desc: 'Low-glare dark workspace' },
                        { id: 'colorful', title: 'Colorful', desc: 'Classic green header bar' },
                      ] as { id: AppTheme; title: string; desc: string }[]
                    ).map((opt) => (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => setDraft({ ...draft, theme: opt.id })}
                        className="text-left p-3.5 rounded-md border cursor-pointer"
                        style={{
                          borderColor: draft.theme === opt.id ? tokens.accent : tokens.border,
                          background: draft.theme === opt.id ? tokens.surfaceAlt : tokens.surface,
                        }}
                      >
                        <div className="text-xs font-semibold">{opt.title}</div>
                        <div className="text-[11px] mt-1" style={{ color: tokens.muted }}>
                          {opt.desc}
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
                <div className="space-y-2">
                  <div className="text-xs font-semibold">Language</div>
                  <div className="flex flex-wrap items-center gap-3">
                    <select
                      value={draft.language ?? 'auto'}
                      onChange={(e) => setDraft({ ...draft, language: e.target.value })}
                      className="px-2.5 py-1.5 text-xs rounded border min-w-[260px]"
                      style={{ borderColor: tokens.border, background: tokens.surface, color: tokens.text }}
                    >
                      {SUPPORTED_LANGUAGE_OPTIONS.map((opt) => (
                        <option key={opt.code} value={opt.code}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                    <span className="text-[11px]" style={{ color: tokens.muted }}>
                      All 8 languages are built into the Linux &amp; macOS desktop &amp; CLI release (no extra install needed).
                    </span>
                  </div>
                </div>
                <div
                  className="rounded-md border p-4 space-y-3"
                  style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                >
                  <div className="text-xs font-semibold">Auto Save &amp; Crash Recovery</div>
                  <label className="flex items-center gap-2 text-xs cursor-pointer select-none">
                    <input
                      type="checkbox"
                      checked={draft.autoSaveEnabled ?? true}
                      onChange={(e) =>
                        setDraft({ ...draft, autoSaveEnabled: e.target.checked })
                      }
                      className="cursor-pointer"
                    />
                    <span>Enable automatic recovery snapshots in the background</span>
                  </label>

                  <div className="flex flex-wrap items-center gap-4 text-xs">
                    <label className="inline-flex items-center gap-2">
                      <span style={{ color: tokens.muted }}>Save snapshot every:</span>
                      <select
                        disabled={!(draft.autoSaveEnabled ?? true)}
                        value={draft.autoSaveIntervalMinutes ?? 2}
                        onChange={(e) =>
                          setDraft({ ...draft, autoSaveIntervalMinutes: Number(e.target.value) })
                        }
                        className="px-2 py-1 text-xs rounded border disabled:opacity-50"
                        style={{ borderColor: tokens.border, background: tokens.surface, color: tokens.text }}
                      >
                        {[1, 2, 5, 10, 15].map((mins) => (
                          <option key={mins} value={mins}>
                            {mins} minute{mins !== 1 ? 's' : ''}
                          </option>
                        ))}
                      </select>
                    </label>

                    <label className="inline-flex items-center gap-2">
                      <span style={{ color: tokens.muted }}>Keep rolling backups:</span>
                      <input
                        type="number"
                        min={1}
                        max={30}
                        disabled={!(draft.autoSaveEnabled ?? true)}
                        value={draft.autoSaveKeepBackups ?? 5}
                        onChange={(e) =>
                          setDraft({
                            ...draft,
                            autoSaveKeepBackups: Math.max(1, Math.min(30, Number(e.target.value) || 5)),
                          })
                        }
                        className="w-16 px-2 py-1 text-xs rounded border disabled:opacity-50"
                        style={{ borderColor: tokens.border, background: tokens.surface, color: tokens.text }}
                      />
                    </label>
                  </div>

                  <p className="text-[11px]" style={{ color: tokens.muted }}>
                    Snapshots are saved locally and never overwrite your saved schedule until you explicitly click Save.
                  </p>

                  {onOpenRecovery && (
                    <button
                      type="button"
                      onClick={onOpenRecovery}
                      className="px-3 py-1.5 text-xs rounded border cursor-pointer"
                      style={{ borderColor: tokens.border, background: tokens.surface }}
                    >
                      View Recovery Snapshots...
                    </button>
                  )}
                </div>

                <div className="text-xs" style={{ color: tokens.muted }}>
                  All preferences and Ribbon customizations persist in your browser locally and in{' '}
                  <code className="font-mono">~/.config/ganttcraft/config.json</code> on Linux.
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-[200px_1fr] gap-4">
                {/* Tabs list */}
                <div className="space-y-2">
                  <div className="text-xs font-semibold">Ribbon Tabs</div>
                  <div
                    className="border rounded-md divide-y"
                    style={{ borderColor: tokens.border }}
                  >
                    {draft.ribbon.tabs.map((tab, idx) => (
                      <button
                        key={tab.tabId}
                        type="button"
                        onClick={() => setSelectedTabIdx(idx)}
                        className="w-full text-left px-3 py-2 text-xs flex items-center justify-between cursor-pointer"
                        style={{
                          background: idx === selectedTabIdx ? tokens.hover : 'transparent',
                          opacity: tab.visible ? 1 : 0.55,
                        }}
                      >
                        <span>{tab.label}</span>
                        <span className="text-[10px]" style={{ color: tokens.muted }}>
                          {tab.visible ? '' : 'hidden'}
                        </span>
                      </button>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <button
                      type="button"
                      onClick={() => moveTab(-1)}
                      className="px-2 py-1 text-[11px] border rounded cursor-pointer"
                      style={{ borderColor: tokens.border }}
                    >
                      Up
                    </button>
                    <button
                      type="button"
                      onClick={() => moveTab(1)}
                      className="px-2 py-1 text-[11px] border rounded cursor-pointer"
                      style={{ borderColor: tokens.border }}
                    >
                      Down
                    </button>
                    <button
                      type="button"
                      onClick={toggleTabVisible}
                      className="px-2 py-1 text-[11px] border rounded cursor-pointer"
                      style={{ borderColor: tokens.border }}
                    >
                      {activeTab?.visible ? 'Hide' : 'Show'}
                    </button>
                  </div>
                  <div className="flex gap-1.5 pt-2">
                    <input
                      value={newTabName}
                      onChange={(e) => setNewTabName(e.target.value)}
                      placeholder="New tab..."
                      className="flex-1 min-w-0 px-2 py-1 text-xs border rounded"
                      style={{ borderColor: tokens.border, background: tokens.surface }}
                    />
                    <button
                      type="button"
                      onClick={addCustomTab}
                      className="px-2 py-1 text-xs border rounded cursor-pointer whitespace-nowrap"
                      style={{ borderColor: tokens.border }}
                    >
                      Add
                    </button>
                  </div>
                </div>

                {/* Groups & commands inside selected tab */}
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="text-xs font-semibold">
                      Groups in "{activeTab?.label}"
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setDraft({ ...draft, ribbon: createDefaultRibbon() });
                        setSelectedTabIdx(0);
                      }}
                      className="text-xs underline underline-offset-4 cursor-pointer"
                      style={{ color: tokens.muted }}
                    >
                      Reset to defaults
                    </button>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={selectedCmdId}
                      onChange={(e) => setSelectedCmdId(e.target.value)}
                      className="px-2.5 py-1 text-xs border rounded"
                      style={{ borderColor: tokens.border, background: tokens.surface }}
                    >
                      {Object.entries(COMMAND_LABELS)
                        .sort((a, b) => a[1].localeCompare(b[1]))
                        .map(([id, label]) => (
                          <option key={id} value={id}>
                            {label}
                          </option>
                        ))}
                    </select>
                    <input
                      value={newGroupName}
                      onChange={(e) => setNewGroupName(e.target.value)}
                      placeholder="New group name..."
                      className="px-2 py-1 text-xs border rounded w-40"
                      style={{ borderColor: tokens.border, background: tokens.surface }}
                    />
                    <button
                      type="button"
                      onClick={addGroupToTab}
                      className="px-2.5 py-1 text-xs border rounded cursor-pointer"
                      style={{ borderColor: tokens.border }}
                    >
                      + Group
                    </button>
                  </div>

                  <div className="space-y-2.5">
                    {activeTab?.groups.map((grp, gi) => (
                      <div
                        key={grp.groupId}
                        className="p-3 rounded-md border space-y-2"
                        style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-semibold">{grp.label}</span>
                          <button
                            type="button"
                            onClick={() => addCommand(gi)}
                            className="px-2 py-0.5 text-[11px] rounded text-white cursor-pointer"
                            style={{ background: tokens.accent }}
                          >
                            + Add Selected Command
                          </button>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {grp.items.map((it, ii) => (
                            <div
                              key={`${it.commandId}-${ii}`}
                              className="inline-flex items-center gap-1.5 px-2 py-1 rounded border text-[11px]"
                              style={{ background: tokens.surface, borderColor: tokens.border }}
                            >
                              <span>{COMMAND_LABELS[it.commandId] ?? it.commandId}</span>
                              <button
                                type="button"
                                onClick={() => toggleItemSize(gi, ii)}
                                className="font-mono text-[10px] underline cursor-pointer"
                                style={{ color: tokens.accent }}
                              >
                                {it.size}
                              </button>
                              <button
                                type="button"
                                onClick={() => removeItem(gi, ii)}
                                className="hover:text-red-600 cursor-pointer"
                                aria-label="Remove command"
                              >
                                ×
                              </button>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>

        <div
          className="px-5 py-3 border-t flex items-center justify-end gap-2"
          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
        >
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 text-xs rounded border cursor-pointer"
            style={{ borderColor: tokens.border, background: tokens.surface }}
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => onSave(draft)}
            className="px-4 py-1.5 text-xs font-semibold rounded text-white cursor-pointer"
            style={{ background: tokens.accent }}
          >
            OK
          </button>
        </div>
      </div>
    </div>
  );
}
