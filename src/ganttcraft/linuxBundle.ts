import JSZip from 'jszip';

export interface LinuxSourceFile {
  path: string;
  content: string;
  executable: boolean;
}

/**
 * Pinned to the latest baselined Linux release so in-app downloads never
 * accidentally bundle an unbaselined development folder (e.g. GanttRight-1.1).
 * Update this constant and the import.meta.glob paths below only when a new
 * release is officially baselined.
 */
export const BASELINED_LINUX_RELEASE = {
  label: 'GanttRight 1.0',
  version: '1.0.0',
  folder: 'GanttRight-1.0',
  zipFolder: 'GanttRight-1.0.0-linux',
  zipFilename: 'GanttRight-1.0.0-linux.zip',
} as const;

// Negative globs ensure Vite never attempts to bundle pre-packaged .zip archives
// or Python bytecode artifacts as raw text modules.
const RAW_MODULES = import.meta.glob(
  [
    '/linux_app/GanttRight-1.0/**/*',
    '!/linux_app/GanttRight-1.0/**/*.zip',
    '!/linux_app/GanttRight-1.0/**/__pycache__/**',
    '!/linux_app/GanttRight-1.0/**/*.pyc',
  ],
  {
    query: '?raw',
    import: 'default',
    eager: true,
  },
) as Record<string, string>;

function isExcludedPath(fullPath: string): boolean {
  const lower = fullPath.toLowerCase();
  return (
    lower.endsWith('.zip') ||
    lower.includes('__pycache__') ||
    lower.endsWith('.pyc') ||
    lower.endsWith('.ds_store')
  );
}

export function getLinuxSourceFiles(): LinuxSourceFile[] {
  const prefix = `/linux_app/${BASELINED_LINUX_RELEASE.folder}/`;
  return Object.entries(RAW_MODULES)
    .filter(([fullPath]) => !isExcludedPath(fullPath))
    .map(([fullPath, content]) => {
      const rel = fullPath.startsWith(prefix) ? fullPath.slice(prefix.length) : fullPath;
      return {
        path: rel,
        content: typeof content === 'string' ? content : String(content),
        executable: rel.endsWith('.sh'),
      };
    })
    .sort((a, b) => a.path.localeCompare(b.path));
}

export async function downloadLinuxProjectZip(): Promise<void> {
  const files = getLinuxSourceFiles();
  const zip = new JSZip();
  const root = zip.folder(BASELINED_LINUX_RELEASE.zipFolder);
  if (!root) return;

  for (const file of files) {
    if (isExcludedPath(file.path)) continue;
    root.file(file.path, file.content, {
      unixPermissions: file.executable ? '755' : '644',
    });
  }

  const blob = await zip.generateAsync({
    type: 'blob',
    platform: 'UNIX',
    compression: 'DEFLATE',
    compressionOptions: { level: 6 },
  });

  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = BASELINED_LINUX_RELEASE.zipFilename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
