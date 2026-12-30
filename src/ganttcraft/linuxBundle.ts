import JSZip from 'jszip';

export interface LinuxSourceFile {
  path: string;
  content: string;
  executable: boolean;
}

const RAW_MODULES = import.meta.glob('/linux_app/**/*', {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>;

export function getLinuxSourceFiles(): LinuxSourceFile[] {
  return Object.entries(RAW_MODULES)
    .filter(([fullPath]) => !fullPath.includes('__pycache__') && !fullPath.endsWith('.pyc'))
    .map(([fullPath, content]) => {
      const rel = fullPath.replace(/^\/linux_app\//, '');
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
  const root = zip.folder('GanttRight-1.0.0-linux');
  if (!root) return;

  for (const file of files) {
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
  a.download = 'GanttRight-1.0.0-linux.zip';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
