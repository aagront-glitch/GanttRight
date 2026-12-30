import { useState } from 'react';
import { BookmarkCheck, Clock, Eye, Trash2, X } from 'lucide-react';
import {
  BASELINE_SLOT_COUNT,
  formatBaselineTimestamp,
  getBaselineLabel,
  type BaselineRecord,
  type ThemeTokens,
} from '../../ganttcraft/types';

interface SaveBaselineModalProps {
  baselines: Record<number, BaselineRecord>;
  activeBaselineSlot: number;
  selectedTaskName?: string;
  taskCount: number;
  tokens: ThemeTokens;
  onSaveBaseline: (slot: number, scope: 'project' | 'selected', showOnGantt: boolean) => void;
  onClearBaseline: (slot: number) => void;
  onSelectActiveBaseline: (slot: number) => void;
  onClose: () => void;
}

export function SaveBaselineModal({
  baselines,
  activeBaselineSlot,
  selectedTaskName,
  taskCount,
  tokens,
  onSaveBaseline,
  onClearBaseline,
  onSelectActiveBaseline,
  onClose,
}: SaveBaselineModalProps) {
  const [selectedSlot, setSelectedSlot] = useState<number>(activeBaselineSlot);
  const [scope, setScope] = useState<'project' | 'selected'>('project');
  const [showOnGantt, setShowOnGantt] = useState<boolean>(true);

  const slots = Array.from({ length: BASELINE_SLOT_COUNT }, (_, i) => i);
  const chosenRecord = baselines[selectedSlot];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/45"
      role="dialog"
      aria-modal="true"
      aria-labelledby="save-baseline-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="w-full max-w-2xl rounded-lg border shadow-xl flex flex-col max-h-[88vh] overflow-hidden"
        style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
      >
        {/* Header */}
        <header
          className="px-5 py-3.5 border-b flex items-center justify-between gap-3 shrink-0"
          style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
        >
          <div className="flex items-center gap-2.5 min-w-0">
            <BookmarkCheck className="w-4 h-4 shrink-0" style={{ color: tokens.accent }} aria-hidden="true" />
            <div className="min-w-0">
              <h2 id="save-baseline-title" className="text-sm font-semibold leading-tight">
                Save Baseline
              </h2>
              <p className="text-[11px] truncate" style={{ color: tokens.muted }}>
                Manage the Main Baseline and 9 additional snapshots with last-saved timestamps.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded hover:opacity-80 cursor-pointer shrink-0"
            style={{ color: tokens.muted }}
            aria-label="Close Save Baseline dialog"
          >
            <X className="w-4 h-4" />
          </button>
        </header>

        {/* Body */}
        <div className="p-5 overflow-y-auto flex-1 space-y-4">
          <div className="border rounded-md overflow-hidden" style={{ borderColor: tokens.border }}>
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr
                  className="text-left border-b text-[11px] font-semibold"
                  style={{ background: tokens.surfaceAlt, borderColor: tokens.border, color: tokens.muted }}
                >
                  <th className="py-2 px-3 w-8" aria-label="Select" />
                  <th className="py-2 px-2">Baseline</th>
                  <th className="py-2 px-2">Last Saved</th>
                  <th className="py-2 px-2 text-right">Tasks</th>
                  <th className="py-2 px-3 text-right">Gantt</th>
                </tr>
              </thead>
              <tbody>
                {slots.map((slot) => {
                  const rec = baselines[slot];
                  const isSelected = selectedSlot === slot;
                  const isDisplayed = activeBaselineSlot === slot;
                  const savedCount = rec ? Object.keys(rec.tasks).length : 0;

                  return (
                    <tr
                      key={slot}
                      onClick={() => setSelectedSlot(slot)}
                      className="border-b last:border-b-0 cursor-pointer transition-colors"
                      style={{
                        borderColor: tokens.border,
                        background: isSelected ? tokens.hover : 'transparent',
                      }}
                    >
                      <td className="py-2 px-3">
                        <input
                          type="radio"
                          name="baseline-slot"
                          checked={isSelected}
                          onChange={() => setSelectedSlot(slot)}
                          className="cursor-pointer accent-[#0F6CBD]"
                          aria-label={getBaselineLabel(slot)}
                        />
                      </td>
                      <td className="py-2 px-2 font-medium whitespace-nowrap">
                        {getBaselineLabel(slot)}
                      </td>
                      <td className="py-2 px-2 tabular-nums whitespace-nowrap" style={{ color: rec ? tokens.text : tokens.muted }}>
                        <span className="inline-flex items-center gap-1.5">
                          {rec && <Clock className="w-3 h-3 shrink-0" style={{ color: tokens.muted }} aria-hidden="true" />}
                          {formatBaselineTimestamp(rec?.savedAt)}
                        </span>
                      </td>
                      <td className="py-2 px-2 text-right tabular-nums" style={{ color: tokens.muted }}>
                        {rec ? savedCount : '—'}
                      </td>
                      <td className="py-2 px-3 text-right">
                        {isDisplayed ? (
                          <span
                            className="inline-flex items-center gap-1 text-[11px] font-medium whitespace-nowrap"
                            style={{ color: tokens.accent }}
                          >
                            <Eye className="w-3 h-3" aria-hidden="true" />
                            Showing
                          </span>
                        ) : (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onSelectActiveBaseline(slot);
                            }}
                            disabled={!rec}
                            className="text-[11px] font-medium cursor-pointer disabled:opacity-35 disabled:cursor-not-allowed hover:underline whitespace-nowrap"
                            style={{ color: tokens.muted }}
                          >
                            Show
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Save scope options */}
          <div
            className="rounded-md border p-3 flex flex-wrap items-center justify-between gap-3 text-xs"
            style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
          >
            <div className="flex items-center gap-4 flex-wrap">
              <span className="font-semibold text-[11px]" style={{ color: tokens.muted }}>
                Save for:
              </span>
              <label className="inline-flex items-center gap-1.5 cursor-pointer whitespace-nowrap">
                <input
                  type="radio"
                  name="baseline-scope"
                  checked={scope === 'project'}
                  onChange={() => setScope('project')}
                  className="accent-[#0F6CBD]"
                />
                Entire project ({taskCount} tasks)
              </label>
              <label
                className={`inline-flex items-center gap-1.5 whitespace-nowrap ${
                  selectedTaskName ? 'cursor-pointer' : 'opacity-45 cursor-not-allowed'
                }`}
              >
                <input
                  type="radio"
                  name="baseline-scope"
                  checked={scope === 'selected'}
                  disabled={!selectedTaskName}
                  onChange={() => setScope('selected')}
                  className="accent-[#0F6CBD]"
                />
                Selected task{selectedTaskName ? ` (${selectedTaskName})` : ''}
              </label>
            </div>

            <label className="inline-flex items-center gap-1.5 cursor-pointer whitespace-nowrap">
              <input
                type="checkbox"
                checked={showOnGantt}
                onChange={(e) => setShowOnGantt(e.target.checked)}
                className="accent-[#0F6CBD]"
              />
              Display on Gantt chart
            </label>
          </div>
        </div>

        {/* Footer */}
        <footer
          className="px-5 py-3 border-t flex items-center justify-between gap-3 shrink-0"
          style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
        >
          <button
            type="button"
            disabled={!chosenRecord}
            onClick={() => onClearBaseline(selectedSlot)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-medium border cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed whitespace-nowrap shrink-0"
            style={{ borderColor: tokens.border, color: tokens.text, background: tokens.surface }}
          >
            <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
            Clear {getBaselineLabel(selectedSlot)}
          </button>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={onClose}
              className="px-3.5 py-1.5 rounded text-xs font-medium border cursor-pointer whitespace-nowrap shrink-0"
              style={{ borderColor: tokens.border, background: tokens.surface, color: tokens.text }}
            >
              Close
            </button>
            <button
              type="button"
              onClick={() => {
                onSaveBaseline(selectedSlot, scope, showOnGantt);
                onClose();
              }}
              className="px-4 py-1.5 rounded text-xs font-semibold text-white cursor-pointer whitespace-nowrap shrink-0"
              style={{ background: tokens.accent }}
            >
              {chosenRecord ? `Overwrite ${getBaselineLabel(selectedSlot)}` : `Save ${getBaselineLabel(selectedSlot)}`}
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}
