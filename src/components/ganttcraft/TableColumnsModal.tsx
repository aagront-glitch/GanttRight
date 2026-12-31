import { useState } from 'react';
import { Columns3, X } from 'lucide-react';
import type { ThemeTokens } from '../../ganttcraft/types';

export interface SelectableColumnDef {
  id: string;
  label: string;
  locked?: boolean;
}

interface TableColumnsModalProps {
  title: string;
  subtitle: string;
  columns: SelectableColumnDef[];
  hiddenColumnIds: string[];
  tokens: ThemeTokens;
  onApply: (hiddenColumnIds: string[]) => void;
  onResetDefaults?: () => void;
  onClose: () => void;
}

export function TableColumnsModal({
  title,
  subtitle,
  columns,
  hiddenColumnIds,
  tokens,
  onApply,
  onResetDefaults,
  onClose,
}: TableColumnsModalProps) {
  const [hiddenSet, setHiddenSet] = useState<Set<string>>(() => new Set(hiddenColumnIds));

  const toggle = (col: SelectableColumnDef) => {
    if (col.locked) return;
    setHiddenSet((prev) => {
      const next = new Set(prev);
      if (next.has(col.id)) next.delete(col.id);
      else next.add(col.id);
      return next;
    });
  };

  const showAll = () => setHiddenSet(new Set());

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ background: 'rgba(0,0,0,0.42)' }}
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-lg border shadow-2xl overflow-hidden flex flex-col"
        style={{
          background: tokens.surface,
          borderColor: tokens.border,
          color: tokens.text,
        }}
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div
          className="px-4 py-3 border-b flex items-center justify-between gap-3"
          style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
        >
          <div className="flex items-center gap-2 min-w-0">
            <span style={{ color: tokens.accent }}>
              <Columns3 className="w-4 h-4" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <h2 className="text-sm font-semibold truncate">{title}</h2>
              <p className="text-[11px] truncate" style={{ color: tokens.muted }}>
                {subtitle}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded hover:opacity-80 cursor-pointer"
            style={{ color: tokens.muted }}
            aria-label="Close"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <div className="p-4 space-y-3">
          <div className="flex items-center justify-between text-[11px]" style={{ color: tokens.muted }}>
            <span>Select columns to display in the Table Area:</span>
            <button
              type="button"
              onClick={showAll}
              className="font-medium hover:underline cursor-pointer"
              style={{ color: tokens.accent }}
            >
              Show all
            </button>
          </div>

          <div
            className="rounded-md border divide-y overflow-hidden"
            style={{ borderColor: tokens.border }}
          >
            {columns.map((col) => {
              const checked = col.locked || !hiddenSet.has(col.id);
              return (
                <label
                  key={col.id}
                  className={`px-3.5 py-2.5 flex items-center justify-between text-xs ${
                    col.locked ? 'opacity-70 cursor-default' : 'cursor-pointer hover:opacity-90'
                  }`}
                  style={{
                    borderColor: tokens.border,
                    background: tokens.surface,
                  }}
                >
                  <span className="flex items-center gap-2.5">
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={col.locked}
                      onChange={() => toggle(col)}
                    />
                    <span className={checked ? 'font-medium' : ''}>{col.label}</span>
                  </span>
                  {col.locked && (
                    <span className="text-[10px] font-medium" style={{ color: tokens.muted }}>
                      Always shown
                    </span>
                  )}
                </label>
              );
            })}
          </div>
        </div>

        <div
          className="px-4 py-3 border-t flex items-center justify-between gap-2"
          style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
        >
          <div>
            {onResetDefaults && (
              <button
                type="button"
                onClick={onResetDefaults}
                className="px-3 py-1.5 text-xs rounded border cursor-pointer hover:opacity-85"
                style={{
                  background: tokens.surface,
                  borderColor: tokens.border,
                  color: tokens.text,
                }}
              >
                Reset Columns to Default
              </button>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-3.5 py-1.5 text-xs rounded border cursor-pointer hover:opacity-85"
              style={{
                background: tokens.surface,
                borderColor: tokens.border,
                color: tokens.text,
              }}
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => onApply(Array.from(hiddenSet))}
              className="px-3.5 py-1.5 text-xs font-semibold rounded text-white cursor-pointer hover:opacity-90"
              style={{ background: tokens.accent }}
            >
              Apply Columns
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
