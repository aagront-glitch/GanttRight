import JSZip from 'jszip';
import type { ProjectConfig, ProjectFile } from '../types/project';
import { buildCommonFiles } from './templates/common';
import { buildDeskNotesFiles } from './templates/desknotes';
import { buildFileTidyFiles } from './templates/filetidy';
import { buildScriptPadFiles } from './templates/scriptpad';
import { buildSysBoardFiles } from './templates/sysboard';

export function generateProjectFiles(
  config: ProjectConfig,
  overrides: Record<string, string> = {}
): ProjectFile[] {
  const common = buildCommonFiles(config);

  let templateFiles: ProjectFile[];
  switch (config.templateId) {
    case 'sysboard':
      templateFiles = buildSysBoardFiles(config);
      break;
    case 'desknotes':
      templateFiles = buildDeskNotesFiles(config);
      break;
    case 'filetidy':
      templateFiles = buildFileTidyFiles(config);
      break;
    case 'scriptpad':
      templateFiles = buildScriptPadFiles(config);
      break;
  }

  const all = [...common, ...templateFiles].sort((a, b) => a.path.localeCompare(b.path));

  return all.map((file) =>
    Object.prototype.hasOwnProperty.call(overrides, file.path)
      ? { ...file, content: overrides[file.path] }
      : file
  );
}

export function buildSelfExtractingBashScript(
  config: ProjectConfig,
  files: ProjectFile[]
): string {
  const slug = config.packageSlug;
  const lines: string[] = [
    '#!/usr/bin/env bash',
    'set -euo pipefail',
    '',
    `ROOT_DIR="${slug}"`,
    'echo "Creating project directory ./${ROOT_DIR}..."',
    'mkdir -p "${ROOT_DIR}"',
    '',
  ];

  for (const file of files) {
    const marker = 'QTFORGE_EOF';
    const dir = file.path.includes('/')
      ? file.path.slice(0, file.path.lastIndexOf('/'))
      : '';
    if (dir) {
      lines.push(`mkdir -p "\${ROOT_DIR}/${dir}"`);
    }
    lines.push(`cat <<'${marker}' > "\${ROOT_DIR}/${file.path}"`);
    lines.push(file.content.replace(/\n$/, ''));
    lines.push(marker);
    if (file.executable) {
      lines.push(`chmod +x "\${ROOT_DIR}/${file.path}"`);
    }
    lines.push('');
  }

  lines.push('echo ""');
  lines.push(`echo "Done! Next steps:"`);
  lines.push(`echo "  cd ${slug} && ./install.sh && ./run.sh"`);

  return lines.join('\n') + '\n';
}

export async function downloadProjectZip(
  config: ProjectConfig,
  files: ProjectFile[]
): Promise<void> {
  const zip = new JSZip();
  const root = zip.folder(config.packageSlug);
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
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = `${config.packageSlug}-${config.qtBinding.toLowerCase()}-linux.zip`;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function getProjectStats(files: ProjectFile[]) {
  const totalLines = files.reduce(
    (sum, file) => sum + file.content.split('\n').length,
    0
  );
  const pythonFiles = files.filter((f) => f.language === 'python').length;
  const totalBytes = files.reduce((sum, f) => sum + new Blob([f.content]).size, 0);
  return {
    fileCount: files.length,
    pythonFiles,
    totalLines,
    totalKb: (totalBytes / 1024).toFixed(1),
  };
}
