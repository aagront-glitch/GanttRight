import JSZip from 'jszip';

export interface LinuxSourceFile {
  path: string;
  content: string;
  executable: boolean;
}

export interface LinuxReleaseSpec {
  label: string;
  version: string;
  folder: string;
  zipFolder: string;
  zipFilename: string;
  preRelease: boolean;
}

/**
 * Latest officially baselined Linux amd64 release.
 * Update this constant and BASELINED_MODULES whenever a new release is baselined.
 */
export const BASELINED_LINUX_RELEASE: LinuxReleaseSpec = {
  label: 'GanttRight 1.1',
  version: '1.1.0',
  folder: 'GanttRight-1.1',
  zipFolder: 'GanttRight-1.1.0-linux-amd64',
  zipFilename: 'GanttRight-1.1.0-linux-amd64.zip',
  preRelease: false,
};

/**
 * Current unbaselined in-progress Linux amd64 pre-release for download & testing.
 */
export const PRE_RELEASE_LINUX_BUILD: LinuxReleaseSpec = {
  label: 'GanttRight 1.2.2 (Pre-Release)',
  version: '1.2.2',
  folder: 'GanttRight-1.2.2',
  zipFolder: 'GanttRight-1.2.2-linux-amd64-pre-release',
  zipFilename: 'GanttRight-1.2.2-linux-amd64-pre-release.zip',
  preRelease: true,
};

// Negative globs ensure Vite never attempts to bundle pre-packaged .zip archives
// or Python bytecode artifacts as raw text modules.
const BASELINED_MODULES = import.meta.glob(
  [
    '/linux_app/GanttRight-1.1/**/*',
    '!/linux_app/GanttRight-1.1/**/*.zip',
    '!/linux_app/GanttRight-1.1/**/__pycache__/**',
    '!/linux_app/GanttRight-1.1/**/*.pyc',
  ],
  {
    query: '?raw',
    import: 'default',
    eager: true,
  },
) as Record<string, string>;

const PRE_RELEASE_MODULES = import.meta.glob(
  [
    '/linux_app/GanttRight-1.2.2/**/*',
    '!/linux_app/GanttRight-1.2.2/**/*.zip',
    '!/linux_app/GanttRight-1.2.2/**/__pycache__/**',
    '!/linux_app/GanttRight-1.2.2/**/*.pyc',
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

function collectFiles(spec: LinuxReleaseSpec, modules: Record<string, string>): LinuxSourceFile[] {
  const prefix = `/linux_app/${spec.folder}/`;
  return Object.entries(modules)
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

export function getLinuxSourceFiles(): LinuxSourceFile[] {
  return collectFiles(BASELINED_LINUX_RELEASE, BASELINED_MODULES);
}

export function getLinuxPreReleaseFiles(): LinuxSourceFile[] {
  return collectFiles(PRE_RELEASE_LINUX_BUILD, PRE_RELEASE_MODULES);
}

async function downloadZipForSpec(
  spec: LinuxReleaseSpec,
  modules: Record<string, string>,
): Promise<void> {
  const files = collectFiles(spec, modules);
  const zip = new JSZip();
  const root = zip.folder(spec.zipFolder);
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
  a.download = spec.zipFilename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function downloadLinuxProjectZip(): Promise<void> {
  await downloadZipForSpec(BASELINED_LINUX_RELEASE, BASELINED_MODULES);
}

export async function downloadLinuxPreReleaseZip(): Promise<void> {
  await downloadZipForSpec(PRE_RELEASE_LINUX_BUILD, PRE_RELEASE_MODULES);
}
