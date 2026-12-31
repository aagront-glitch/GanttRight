import type { ProjectData } from './types';

export const RECOVERY_SESSION_KEY = 'ganttcraft.recovery.session.v1';
export const RECOVERY_BACKUPS_KEY = 'ganttcraft.recovery.backups.v1';

export interface RecoverySnapshot {
  snapshotId: string;
  title: string;
  savedAt: string; // ISO timestamp
  taskCount: number;
  reason: 'autosave' | 'tab_hide';
  project: ProjectData;
}

interface RecoverySessionSentinel {
  dirty: boolean;
  title: string;
  savedAt: string;
  taskCount: number;
  snapshotId: string | null;
}

export function formatRecoveryTime(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function formatShortClock(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return '';
  return dt.toLocaleTimeString(undefined, {
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function listRecoverySnapshots(): RecoverySnapshot[] {
  try {
    const raw = localStorage.getItem(RECOVERY_BACKUPS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (item): item is RecoverySnapshot =>
        Boolean(item) &&
        typeof item === 'object' &&
        typeof item.snapshotId === 'string' &&
        typeof item.savedAt === 'string' &&
        Boolean(item.project) &&
        Array.isArray(item.project.tasks)
    );
  } catch {
    return [];
  }
}

function writeSnapshotsWithPruning(snapshots: RecoverySnapshot[]): void {
  let candidate = [...snapshots];
  while (candidate.length > 0) {
    try {
      localStorage.setItem(RECOVERY_BACKUPS_KEY, JSON.stringify(candidate));
      return;
    } catch {
      // If browser storage quota is tight, drop oldest snapshots until it fits
      candidate = candidate.slice(0, candidate.length - 1);
    }
  }
}

export function saveRecoverySnapshot(
  project: ProjectData,
  keepBackups = 5,
  reason: 'autosave' | 'tab_hide' = 'autosave',
  dirty = true
): RecoverySnapshot | null {
  const savedAt = new Date().toISOString();
  const maxKeep = Math.max(1, Math.min(30, Math.round(keepBackups)));
  const slug = (project.title || 'untitled')
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, '_')
    .slice(0, 32) || 'untitled';
  const snapshot: RecoverySnapshot = {
    snapshotId: `${Date.now()}_${slug}`,
    title: project.title || 'Untitled Project',
    savedAt,
    taskCount: project.tasks.length,
    reason,
    project,
  };

  try {
    const existing = listRecoverySnapshots();
    const next = [snapshot, ...existing].slice(0, maxKeep);
    writeSnapshotsWithPruning(next);
    const sentinel: RecoverySessionSentinel = {
      dirty,
      title: snapshot.title,
      savedAt,
      taskCount: snapshot.taskCount,
      snapshotId: snapshot.snapshotId,
    };
    localStorage.setItem(RECOVERY_SESSION_KEY, JSON.stringify(sentinel));
    return snapshot;
  } catch {
    return null;
  }
}

export function detectUnrecoveredSession(): RecoverySnapshot | null {
  try {
    const raw = localStorage.getItem(RECOVERY_SESSION_KEY);
    if (!raw) return null;
    const sentinel = JSON.parse(raw) as Partial<RecoverySessionSentinel>;
    if (!sentinel?.dirty) return null;
    const backups = listRecoverySnapshots();
    if (backups.length === 0) return null;
    if (sentinel.snapshotId) {
      const matched = backups.find((b) => b.snapshotId === sentinel.snapshotId);
      if (matched) return matched;
    }
    return backups[0];
  } catch {
    return null;
  }
}

export function deleteRecoverySnapshot(snapshotId: string): RecoverySnapshot[] {
  const next = listRecoverySnapshots().filter((s) => s.snapshotId !== snapshotId);
  try {
    localStorage.setItem(RECOVERY_BACKUPS_KEY, JSON.stringify(next));
  } catch {
    // ignore storage errors
  }
  return next;
}

export function clearRecoverySession(): void {
  try {
    localStorage.removeItem(RECOVERY_SESSION_KEY);
  } catch {
    // ignore storage errors
  }
}
