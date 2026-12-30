import { useState } from 'react';
import { Check, Copy, Download } from 'lucide-react';
import type { ProjectConfig, ProjectFile } from '../types/project';
import { buildSelfExtractingBashScript } from '../generators/generateProject';

interface LinuxSetupPanelProps {
  config: ProjectConfig;
  files: ProjectFile[];
  onDownloadZip: () => void;
  onCopy: (label: string, text: string) => void;
}

type DistroId = 'debian' | 'fedora' | 'arch';

const DISTRO_PACKAGES: Record<DistroId, { label: string; cmd: string; note: string }> = {
  debian: {
    label: 'Ubuntu / Debian',
    cmd: 'sudo apt update && sudo apt install -y python3-venv python3-pip libxcb-cursor0 libgl1 libxkbcommon-x11-0',
    note: 'Includes libxcb-cursor0 required by Qt 6 on Ubuntu 24.04+ and Debian 12+.',
  },
  fedora: {
    label: 'Fedora',
    cmd: 'sudo dnf install -y python3-pip xcb-util-cursor mesa-libGL libxkbcommon-x11',
    note: 'Installs Qt xcb cursor and OpenGL runtime libraries for Fedora Workstation.',
  },
  arch: {
    label: 'Arch Linux',
    cmd: 'sudo pacman -S --needed python python-pip xcb-util-cursor libxkbcommon-x11',
    note: 'Lightweight base dependencies for running PyQt inside a virtual environment.',
  },
};

function CopyableCommand({
  code,
  label,
  onCopy,
}: {
  code: string;
  label: string;
  onCopy: (label: string, text: string) => void;
}) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="bg-[#11161D] border border-[#222B38] rounded-lg px-4 py-3 flex items-start justify-between gap-3">
      <pre className="font-mono text-xs text-[#E2E8F0] whitespace-pre-wrap break-all m-0 leading-relaxed flex-1">
        {code}
      </pre>
      <button
        type="button"
        onClick={() => {
          onCopy(label, code);
          setCopied(true);
          setTimeout(() => setCopied(false), 1600);
        }}
        className="text-[#94A3B8] hover:text-white p-1 shrink-0 cursor-pointer"
        aria-label={`Copy ${label}`}
      >
        {copied ? <Check className="w-4 h-4 text-[#4ADE80]" /> : <Copy className="w-4 h-4" />}
      </button>
    </div>
  );
}

export function LinuxSetupPanel({
  config,
  files,
  onDownloadZip,
  onCopy,
}: LinuxSetupPanelProps) {
  const [distro, setDistro] = useState<DistroId>('debian');
  const script = buildSelfExtractingBashScript(config, files);
  const slug = config.packageSlug;
  const zipName = `${slug}-${config.qtBinding.toLowerCase()}-linux.zip`;
  const activeDistro = DISTRO_PACKAGES[distro];

  const downloadBashInstaller = () => {
    const blob = new Blob([script], { type: 'text/x-shellscript' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `create_${slug}.sh`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  return (
    <div className="space-y-6">
      {/* Step 1: System Dependencies */}
      <section className="bg-white border border-[#DCE1E8] rounded-xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-[#111827]">01. Install Linux Qt Libraries</h2>
            <p className="text-xs text-[#64748B] mt-0.5">{activeDistro.note}</p>
          </div>
          <div className="flex items-center gap-1 p-1 bg-[#F1F4F8] rounded-lg">
            {(Object.keys(DISTRO_PACKAGES) as DistroId[]).map((id) => (
              <button
                key={id}
                type="button"
                onClick={() => setDistro(id)}
                className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap cursor-pointer ${
                  distro === id
                    ? 'bg-white text-[#111827] shadow-sm'
                    : 'text-[#5B6779] hover:text-[#111827]'
                }`}
              >
                {DISTRO_PACKAGES[id].label}
              </button>
            ))}
          </div>
        </div>
        <CopyableCommand
          code={activeDistro.cmd}
          label={`${activeDistro.label} packages`}
          onCopy={onCopy}
        />
      </section>

      {/* Step 2: Export Options */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-white border border-[#DCE1E8] rounded-xl p-6 space-y-4 flex flex-col">
          <div className="space-y-1">
            <h2 className="text-base font-semibold text-[#111827]">02. Option A — Export Zip Archive</h2>
            <p className="text-xs text-[#64748B]">
              Includes Unix executable bits on install.sh, run.sh{config.includePyInstaller ? ', and build_binary.sh' : ''}.
            </p>
          </div>
          <CopyableCommand
            code={`unzip ${zipName}\ncd ${slug}\n./install.sh\n./run.sh`}
            label="Unzip and run commands"
            onCopy={onCopy}
          />
          <div className="mt-auto pt-2">
            <button
              type="button"
              onClick={onDownloadZip}
              className="px-4 py-2 text-xs font-semibold rounded-lg bg-[#0F766E] hover:bg-[#115E59] text-white inline-flex items-center gap-2 whitespace-nowrap cursor-pointer transition-colors"
            >
              <Download className="w-3.5 h-3.5" aria-hidden="true" />
              Download {zipName}
            </button>
          </div>
        </section>

        <section className="bg-white border border-[#DCE1E8] rounded-xl p-6 space-y-4 flex flex-col">
          <div className="space-y-1">
            <h2 className="text-base font-semibold text-[#111827]">03. Option B — Self-Extracting Bash Script</h2>
            <p className="text-xs text-[#64748B]">
              Copy or download one script that recreates the entire folder directly from your terminal.
            </p>
          </div>
          <CopyableCommand
            code={`bash create_${slug}.sh\ncd ${slug} && ./install.sh && ./run.sh`}
            label="Bash installer commands"
            onCopy={onCopy}
          />
          <div className="mt-auto pt-2 flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => onCopy('Self-extracting Bash script', script)}
              className="px-4 py-2 text-xs font-semibold rounded-lg border border-[#D1D8E2] text-[#111827] hover:bg-[#F4F6F9] inline-flex items-center gap-2 whitespace-nowrap cursor-pointer"
            >
              <Copy className="w-3.5 h-3.5" aria-hidden="true" />
              Copy Full Script
            </button>
            <button
              type="button"
              onClick={downloadBashInstaller}
              className="px-4 py-2 text-xs font-medium rounded-lg border border-[#D1D8E2] text-[#475569] hover:bg-[#F4F6F9] inline-flex items-center gap-2 whitespace-nowrap cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" aria-hidden="true" />
              Download .sh
            </button>
          </div>
        </section>
      </div>

      {/* Troubleshooting */}
      <section className="bg-white border border-[#DCE1E8] rounded-xl p-6 space-y-4">
        <h2 className="text-base font-semibold text-[#111827]">Common Linux Troubleshooting</h2>
        <div className="divide-y divide-[#EAEEF4] text-xs">
          <div className="py-3 grid grid-cols-1 md:grid-cols-[240px_1fr] gap-2">
            <div className="font-medium text-[#111827]">xcb platform plugin error</div>
            <div className="text-[#526071] leading-relaxed">
              Install <code className="font-mono bg-[#F1F4F8] px-1.5 py-0.5 rounded">libxcb-cursor0</code> on Debian/Ubuntu, or force XWayland using <code className="font-mono bg-[#F1F4F8] px-1.5 py-0.5 rounded">QT_QPA_PLATFORM=xcb ./run.sh</code>.
            </div>
          </div>
          <div className="py-3 grid grid-cols-1 md:grid-cols-[240px_1fr] gap-2">
            <div className="font-medium text-[#111827]">Headless or SSH smoke test</div>
            <div className="text-[#526071] leading-relaxed">
              Run <code className="font-mono bg-[#F1F4F8] px-1.5 py-0.5 rounded">QT_QPA_PLATFORM=offscreen pytest</code> to verify window construction without an active display server.
            </div>
          </div>
          <div className="py-3 grid grid-cols-1 md:grid-cols-[240px_1fr] gap-2">
            <div className="font-medium text-[#111827]">Permission denied on scripts</div>
            <div className="text-[#526071] leading-relaxed">
              Some archive managers strip Unix mode bits. Restore them with <code className="font-mono bg-[#F1F4F8] px-1.5 py-0.5 rounded">chmod +x *.sh</code> inside the extracted folder.
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
