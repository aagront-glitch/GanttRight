import { useState } from 'react';
import { History, RotateCcw, Trash2, X } from 'lucide-react';
import { formatRecoveryTime, type RecoverySnapshot } from '../../ganttcraft/recovery';
import type { ThemeTokens } from '../../ganttcraft/types';

interface CrashRecoveryModalProps {
  snapshot: RecoverySnapshot;
  backupCount: number;
  tokens: ThemeTokens;
  onRecover: (snapshot: RecoverySnapshot) => void;
  onDiscard: () => void;
  onBrowseAll: () => void;
}

export function CrashRecoveryModal({
  snapshot,
  backupCount,
  tokens,
  onRecover,
  onDiscard,
  onBrowseAll,
}: CrashRecoveryModalProps) {
  return (
    <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4">
      <div
        className="w-full max-w-lg rounded-lg border shadow-2xl overflow-hidden"
        style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
      >
        <div
          className="px-5 py-3.5 border-b flex items-center gap-2"
          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
        >
          <History className="w-4 h-4 shrink-0" style={{ color: tokens.accent }} aria-hidden="true" />
          <h2 className="text-sm font-semibold">Recover Unsaved Work</h2>
        </div>

        <div className="p-5 space-y-3 text-xs">
          <p className="font-medium text-[13px]">
            GanttRight found an auto-saved schedule from your last session.
          </p>
          <p style={{ color: tokens.muted }}>
            It looks like the page was closed or reloaded before your latest changes were saved.
            Recover the snapshot to pick up where you left off, or discard it to keep the current workspace.
          </p>
          <div
            className="rounded-md border p-3 space-y-1 font-mono text-[11px]"
            style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
          >
            <div>
              <span style={{ color: tokens.muted }}>Project: </span>
              <span className="font-semibold">{snapshot.title}</span>
            </div>
            <div>
              <span style={{ color: tokens.muted }}>Tasks: </span>
              <span>{snapshot.taskCount}</span>
            </div>
            <div>
              <span style={{ color: tokens.muted }}>Auto-saved: </span>
              <span>{formatRecoveryTime(snapshot.savedAt)}</span>
            </div>
          </div>
        </div>

        <div
          className="px-5 py-3 border-t flex items-center justify-between gap-2"
          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
        >
          <div>
            {backupCount > 1 && (
              <button
                type="button"
                onClick={onBrowseAll}
                className="px-3 py-1.5 text-xs rounded border cursor-pointer"
                style={{ borderColor: tokens.border, background: tokens.surface }}
              >
                View All Backups ({backupCount})
              </button>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onDiscard}
              className="px-3 py-1.5 text-xs rounded border cursor-pointer"
              style={{ borderColor: tokens.border, background: tokens.surface }}
            >
              Discard
            </button>
            <button
              type="button"
              onClick={() => onRecover(snapshot)}
              className="px-3.5 py-1.5 text-xs font-semibold rounded text-white inline-flex items-center gap-1.5 cursor-pointer"
              style={{ background: tokens.accent }}
            >
              <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
              Recover Schedule
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

interface RecoverySnapshotsModalProps {
  snapshots: RecoverySnapshot[];
  tokens: ThemeTokens;
  onRestore: (snapshot: RecoverySnapshot) => void;
  onDelete: (snapshotId: string) => void;
  onClose: () => void;
}

export function RecoverySnapshotsModal({
  snapshots,
  tokens,
  onRestore,
  onDelete,
  onClose,
}: RecoverySnapshotsModalProps) {
  const [selectedId, setSelectedId] = useState<string | null>(snapshots[0]?.snapshotId ?? null);
  const selected = snapshots.find((s) => s.snapshotId === selectedId) ?? snapshots[0] ?? null;

  return (
    <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4">
      <div
        className="w-full max-w-xl max-h-[82vh] rounded-lg border shadow-2xl flex flex-col overflow-hidden"
        style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
      >
        <div
          className="px-5 py-3.5 border-b flex items-center justify-between"
          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
        >
          <h2 className="text-sm font-semibold">Auto-Save &amp; Recovery Snapshots</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close recovery snapshots"
            className="p-1 rounded hover:bg-black/10 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 flex-1 overflow-auto space-y-3 text-xs">
          <p style={{ color: tokens.muted }}>
            Select a rolling auto-save snapshot to restore into the workspace. Restoring does not overwrite
            your saved schedule until you click Save.
          </p>

          {snapshots.length === 0 ? (
            <div
              className="rounded-md border p-6 text-center"
              style={{ borderColor: tokens.border, color: tokens.muted, background: tokens.surfaceAlt }}
            >
              No recovery snapshots saved yet. Snapshots are created automatically while you edit.
            </div>
          ) : (
            <div className="border rounded-md divide-y" style={{ borderColor: tokens.border }}>
              {snapshots.map((snap) => {
                const isSelected = selected?.snapshotId === snap.snapshotId;
                return (
                  <button
                    key={snap.snapshotId}
                    type="button"
                    onClick={() => setSelectedId(snap.snapshotId)}
                    onDoubleClick={() => onRestore(snap)}
                    className="w-full text-left px-3.5 py-2.5 flex items-center justify-between gap-3 cursor-pointer"
                    style={{
                      background: isSelected ? tokens.hover : 'transparent',
                    }}
                  >
                    <div className="min-w-0">
                      <div className="font-semibold truncate">{snap.title}</div>
                      <div className="text-[11px] font-mono" style={{ color: tokens.muted }}>
                        {formatRecoveryTime(snap.savedAt)} · {snap.taskCount} tasks
                      </div>
                    </div>
                    <span
                      className="text-[10px] px-1.5 py-0.5 rounded border shrink-0"
                      style={{ borderColor: tokens.border, color: tokens.muted }}
                    >
                      {snap.reason === 'tab_hide' ? 'Exit Backup' : 'Auto-Save'}
                    </span>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div
          className="px-5 py-3 border-t flex items-center justify-between gap-2"
          style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
        >
          <button
            type="button"
            disabled={!selected}
            onClick={() => {
              if (!selected) return;
              onDelete(selected.snapshotId);
              setSelectedId(null);
            }}
            className="px-3 py-1.5 text-xs rounded border inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed"
            style={{ borderColor: tokens.border, background: tokens.surface }}
          >
            <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
            Delete Selected
          </button>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-3.5 py-1.5 text-xs rounded border cursor-pointer"
              style={{ borderColor: tokens.border, background: tokens.surface }}
            >
              Close
            </button>
            <button
              type="button"
              disabled={!selected}
              onClick={() => selected && onRestore(selected)}
              className="px-3.5 py-1.5 text-xs font-semibold rounded text-white inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed"
              style={{ background: tokens.accent }}
            >
              <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
              Restore Selected
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
