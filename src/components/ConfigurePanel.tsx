import {
  ACCENT_OPTIONS,
  sanitizeSlug,
  TEMPLATES,
  type DesktopTheme,
  type ProjectConfig,
  type QtBinding,
  type TemplateId,
} from '../types/project';

interface ConfigurePanelProps {
  config: ProjectConfig;
  onChange: (next: ProjectConfig) => void;
  onSelectTemplate: (templateId: TemplateId) => void;
  onResetDefaults: () => void;
}

const THEME_OPTIONS: { id: DesktopTheme; title: string; detail: string }[] = [
  { id: 'dark-slate', title: 'Dark Slate', detail: 'High-contrast low-glare QSS theme suited for long sessions.' },
  { id: 'breeze-light', title: 'Breeze Light', detail: 'Crisp light surface palette inspired by KDE Breeze.' },
  { id: 'system-native', title: 'System Native', detail: 'Defers colors directly to your desktop Qt theme.' },
];

export function ConfigurePanel({
  config,
  onChange,
  onSelectTemplate,
  onResetDefaults,
}: ConfigurePanelProps) {
  const update = <K extends keyof ProjectConfig>(key: K, value: ProjectConfig[K]) => {
    onChange({ ...config, [key]: value });
  };

  return (
    <div className="space-y-8">
      {/* Template Picker */}
      <section className="space-y-3">
        <div className="flex items-end justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-[#111827]">Application Template</h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Switching templates regenerates the full Python package and preview window.
            </p>
          </div>
          <button
            type="button"
            onClick={onResetDefaults}
            className="text-xs font-medium text-[#475569] hover:text-[#111827] underline underline-offset-4 cursor-pointer whitespace-nowrap shrink-0"
          >
            Reset defaults
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3.5">
          {TEMPLATES.map((tpl) => {
            const active = tpl.id === config.templateId;
            return (
              <button
                key={tpl.id}
                type="button"
                onClick={() => onSelectTemplate(tpl.id)}
                className={`text-left p-4 rounded-xl border transition-colors cursor-pointer flex flex-col gap-2 ${
                  active
                    ? 'bg-white border-[#0F766E] ring-1 ring-[#0F766E]/20'
                    : 'bg-white border-[#DCE1E8] hover:border-[#94A3B8]'
                }`}
              >
                <div className="text-xs text-[#64748B]">{tpl.category}</div>
                <div className="text-sm font-semibold text-[#111827]">{tpl.title}</div>
                <p className="text-xs text-[#526071] leading-relaxed">{tpl.summary}</p>
              </button>
            );
          })}
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Identity & Metadata */}
        <section className="bg-white border border-[#DCE1E8] rounded-xl p-6 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-[#111827]">Project Identity</h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Used in pyproject.toml, the window title, and the FreeDesktop launcher.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[#334155]">App Display Name</span>
              <input
                type="text"
                value={config.appName}
                onChange={(e) => {
                  const name = e.target.value;
                  onChange({
                    ...config,
                    appName: name,
                    packageSlug: sanitizeSlug(name),
                  });
                }}
                className="w-full px-3 py-2 text-sm rounded-lg border border-[#D1D8E2] focus:border-[#0F766E] focus:outline-none"
              />
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[#334155]">Python Package Slug</span>
              <input
                type="text"
                value={config.packageSlug}
                onChange={(e) => update('packageSlug', sanitizeSlug(e.target.value))}
                className="w-full px-3 py-2 text-sm font-mono rounded-lg border border-[#D1D8E2] focus:border-[#0F766E] focus:outline-none"
              />
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[#334155]">Version</span>
              <input
                type="text"
                value={config.version}
                onChange={(e) => update('version', e.target.value)}
                className="w-full px-3 py-2 text-sm font-mono tabular-nums rounded-lg border border-[#D1D8E2] focus:border-[#0F766E] focus:outline-none"
              />
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[#334155]">Author</span>
              <input
                type="text"
                value={config.author}
                onChange={(e) => update('author', e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-[#D1D8E2] focus:border-[#0F766E] focus:outline-none"
              />
            </label>
          </div>

          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-[#334155]">Description</span>
            <textarea
              rows={2}
              value={config.description}
              onChange={(e) => update('description', e.target.value)}
              className="w-full px-3 py-2 text-sm rounded-lg border border-[#D1D8E2] focus:border-[#0F766E] focus:outline-none resize-none"
            />
          </label>
        </section>

        {/* Runtime & Theme */}
        <section className="bg-white border border-[#DCE1E8] rounded-xl p-6 space-y-5">
          <div>
            <h2 className="text-base font-semibold text-[#111827]">Qt Binding & Appearance</h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Adjusts Python imports, enum syntax, requirements.txt, and style.qss.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <span className="text-xs font-medium text-[#334155]">Toolkit Version</span>
              <div className="grid grid-cols-2 gap-1 p-1 bg-[#F1F4F8] rounded-lg">
                {(['PyQt6', 'PyQt5'] as QtBinding[]).map((binding) => (
                  <button
                    key={binding}
                    type="button"
                    onClick={() => update('qtBinding', binding)}
                    className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors cursor-pointer whitespace-nowrap ${
                      config.qtBinding === binding
                        ? 'bg-white text-[#111827] shadow-sm'
                        : 'text-[#5B6779] hover:text-[#111827]'
                    }`}
                  >
                    {binding}
                  </button>
                ))}
              </div>
            </div>

            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[#334155]">Minimum Python</span>
              <select
                value={config.pythonMin}
                onChange={(e) => update('pythonMin', e.target.value as ProjectConfig['pythonMin'])}
                className="w-full px-3 py-2 text-sm font-mono rounded-lg border border-[#D1D8E2] focus:border-[#0F766E] focus:outline-none bg-white"
              >
                <option value="3.10">Python &gt;= 3.10</option>
                <option value="3.11">Python &gt;= 3.11</option>
                <option value="3.12">Python &gt;= 3.12</option>
              </select>
            </label>
          </div>

          <div className="space-y-2">
            <span className="text-xs font-medium text-[#334155]">Desktop Window Theme</span>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              {THEME_OPTIONS.map((opt) => {
                const active = opt.id === config.theme;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => update('theme', opt.id)}
                    className={`text-left p-3 rounded-lg border transition-colors cursor-pointer ${
                      active
                        ? 'border-[#0F766E] bg-[#F0FDFA]/50'
                        : 'border-[#E2E7EE] hover:border-[#CBD5E1]'
                    }`}
                  >
                    <div className="text-xs font-semibold text-[#111827]">{opt.title}</div>
                    <div className="text-[11px] text-[#64748B] mt-1 leading-snug">{opt.detail}</div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="space-y-2">
            <span className="text-xs font-medium text-[#334155]">Accent Color</span>
            <div className="flex flex-wrap items-center gap-2.5">
              {ACCENT_OPTIONS.map((opt) => {
                const selected = opt.hex.toLowerCase() === config.accentHex.toLowerCase();
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => update('accentHex', opt.hex)}
                    className={`px-3 py-1.5 rounded-lg border text-xs flex items-center gap-2 cursor-pointer transition-colors ${
                      selected
                        ? 'border-[#111827] bg-[#F8FAFC] font-medium text-[#111827]'
                        : 'border-[#E2E7EE] text-[#475569] hover:border-[#CBD5E1]'
                    }`}
                  >
                    <span
                      className="w-3 h-3 rounded-full shrink-0"
                      style={{ backgroundColor: opt.hex }}
                      aria-hidden="true"
                    />
                    <span className="whitespace-nowrap">{opt.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </section>
      </div>

      {/* Packaging Options */}
      <section className="bg-white border border-[#DCE1E8] rounded-xl p-6 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-[#111827]">Linux Packaging & Extras</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Include only the files you need in the exported project archive.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
          {[
            {
              key: 'includeDesktopEntry' as const,
              title: 'FreeDesktop Launcher',
              detail: `Adds ${config.packageSlug}.desktop and scalable SVG icon.`,
            },
            {
              key: 'includePyInstaller' as const,
              title: 'PyInstaller Build Script',
              detail: 'Adds build_binary.sh for standalone Linux packaging.',
            },
            {
              key: 'includeSettings' as const,
              title: 'Window Geometry Save',
              detail: 'Persists window size via QSettings on exit.',
            },
            {
              key: 'includeTests' as const,
              title: 'Pytest Smoke Test',
              detail: 'Adds headless test runnable with offscreen Qt.',
            },
          ].map((item) => (
            <label
              key={item.key}
              className="flex items-start gap-3 p-3.5 rounded-lg border border-[#E2E7EE] hover:border-[#CBD5E1] cursor-pointer transition-colors"
            >
              <input
                type="checkbox"
                checked={config[item.key]}
                onChange={(e) => update(item.key, e.target.checked)}
                className="mt-0.5 accent-[#0F766E]"
              />
              <div>
                <div className="text-xs font-semibold text-[#111827]">{item.title}</div>
                <div className="text-[11px] text-[#64748B] mt-0.5 leading-snug">{item.detail}</div>
              </div>
            </label>
          ))}
        </div>
      </section>
    </div>
  );
}
