import { useState } from 'react';
import { Check, Copy, FileCode, Pencil, RotateCcw } from 'lucide-react';
import type { ProjectFile } from '../types/project';
import { renderHighlightedLine } from '../utils/highlight';

interface CodeExplorerProps {
  files: ProjectFile[];
  selectedPath: string;
  onSelectPath: (path: string) => void;
  overrides: Record<string, string>;
  onUpdateFile: (path: string, content: string) => void;
  onResetFile: (path: string) => void;
  onCopy: (label: string, text: string) => void;
}

export function CodeExplorer({
  files,
  selectedPath,
  onSelectPath,
  overrides,
  onUpdateFile,
  onResetFile,
  onCopy,
}: CodeExplorerProps) {
  const [editing, setEditing] = useState(false);
  const [copiedPath, setCopiedPath] = useState<string | null>(null);

  const activeFile = files.find((f) => f.path === selectedPath) ?? files[0];
  if (!activeFile) return null;

  const isModified = Object.prototype.hasOwnProperty.call(overrides, activeFile.path);
  const lines = activeFile.content.split('\n');

  const handleCopy = () => {
    onCopy(activeFile.path, activeFile.content);
    setCopiedPath(activeFile.path);
    setTimeout(() => setCopiedPath(null), 1600);
  };

  return (
    <div className="bg-white border border-[#DCE1E8] rounded-xl overflow-hidden grid grid-cols-1 lg:grid-cols-[260px_1fr] min-h-[600px]">
      {/* Left File Tree */}
      <aside className="border-b lg:border-b-0 lg:border-r border-[#DCE1E8] bg-[#FAFBFD] p-3 flex flex-col gap-1 overflow-auto max-h-[300px] lg:max-h-[720px]">
        <div className="px-2.5 py-1.5 text-xs font-semibold text-[#556070]">
          Project Files
        </div>
        {files.map((file) => {
          const active = file.path === activeFile.path;
          const modified = Object.prototype.hasOwnProperty.call(overrides, file.path);
          const lineCount = file.content.split('\n').length;
          return (
            <button
              key={file.path}
              type="button"
              onClick={() => {
                onSelectPath(file.path);
                setEditing(false);
              }}
              className={`w-full text-left px-2.5 py-2 rounded-lg text-xs flex items-center justify-between gap-2 transition-colors cursor-pointer ${
                active
                  ? 'bg-[#E9EEF5] text-[#111827] font-medium'
                  : 'text-[#4B5563] hover:bg-[#F0F3F8]'
              }`}
            >
              <span className="flex items-center gap-2 min-w-0">
                <FileCode className="w-3.5 h-3.5 shrink-0 text-[#64748B]" aria-hidden="true" />
                <span className="truncate font-mono text-[11.5px]">{file.path}</span>
              </span>
              <span className="text-[10.5px] text-[#7A8699] tabular-nums shrink-0">
                {modified ? 'edited' : lineCount}
              </span>
            </button>
          );
        })}
      </aside>

      {/* Right Code Viewer / Editor */}
      <div className="flex flex-col min-w-0">
        <div className="px-5 py-3 border-b border-[#DCE1E8] flex flex-wrap items-center justify-between gap-3 bg-white">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs font-semibold text-[#111827] truncate">
                {activeFile.path}
              </span>
              {activeFile.executable && (
                <span className="text-[11px] text-[#64748B] whitespace-nowrap shrink-0">
                  · executable (chmod +x)
                </span>
              )}
              {isModified && (
                <span className="text-[11px] text-[#B45309] whitespace-nowrap shrink-0">
                  · edited
                </span>
              )}
            </div>
            <div className="text-xs text-[#64748B] mt-0.5 truncate">
              {activeFile.description}
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {isModified && (
              <button
                type="button"
                onClick={() => onResetFile(activeFile.path)}
                className="px-3 py-1.5 text-xs font-medium rounded-md border border-[#D4DAE3] text-[#475569] hover:bg-[#F4F6F9] flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                Reset
              </button>
            )}
            <button
              type="button"
              onClick={() => setEditing((v) => !v)}
              className={`px-3 py-1.5 text-xs font-medium rounded-md border flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer ${
                editing
                  ? 'bg-[#111827] text-white border-[#111827]'
                  : 'border-[#D4DAE3] text-[#334155] hover:bg-[#F4F6F9]'
              }`}
            >
              <Pencil className="w-3.5 h-3.5" aria-hidden="true" />
              {editing ? 'Done Editing' : 'Edit'}
            </button>
            <button
              type="button"
              onClick={handleCopy}
              className="px-3 py-1.5 text-xs font-medium rounded-md border border-[#D4DAE3] text-[#334155] hover:bg-[#F4F6F9] flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer"
            >
              {copiedPath === activeFile.path ? (
                <Check className="w-3.5 h-3.5 text-[#15803D]" aria-hidden="true" />
              ) : (
                <Copy className="w-3.5 h-3.5" aria-hidden="true" />
              )}
              {copiedPath === activeFile.path ? 'Copied' : 'Copy'}
            </button>
          </div>
        </div>

        <div className="flex-1 bg-[#11161D] text-[#D6DEEB] overflow-auto max-h-[640px]">
          {editing ? (
            <textarea
              value={activeFile.content}
              onChange={(e) => onUpdateFile(activeFile.path, e.target.value)}
              spellCheck={false}
              className="w-full h-full min-h-[540px] p-5 bg-[#11161D] text-[#E6EDF3] font-mono text-[12.5px] leading-relaxed focus:outline-none resize-y"
            />
          ) : (
            <pre className="p-4 text-[12.5px] leading-[1.6] font-mono m-0">
              <code>
                {lines.map((line, i) => (
                  <div key={i} className="table-row hover:bg-white/[0.03]">
                    <span className="table-cell pr-4 text-right select-none text-[#536073] tabular-nums w-10">
                      {i + 1}
                    </span>
                    <span className="table-cell whitespace-pre">
                      {renderHighlightedLine(line, activeFile.language)}
                    </span>
                  </div>
                ))}
              </code>
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
