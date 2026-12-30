import {
  getAccentByHex,
  TEMPLATES,
  type ProjectConfig,
  type ProjectFile,
} from '../../types/project';
import { getQtTokens, pyEsc } from './qtCompat';

function getTemplateMeta(id: ProjectConfig['templateId']) {
  return TEMPLATES.find((t) => t.id === id) ?? TEMPLATES[0];
}

export function buildStylesheet(config: ProjectConfig): string {
  const accent = getAccentByHex(config.accentHex);

  if (config.theme === 'system-native') {
    return `/* ${config.appName} — Minimal System Native Overrides */
/* Uses your Linux desktop's native Qt theme (Fusion / Breeze / Kvantum). */

QLabel#pageTitle {
    font-size: 18px;
    font-weight: 600;
}

QLabel#mutedText {
    color: palette(placeholder-text);
    font-size: 12px;
}

QLabel#metricValue {
    font-size: 22px;
    font-weight: 600;
}

QPushButton#primaryButton {
    background-color: ${accent.hex};
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
}

QPushButton#primaryButton:hover {
    background-color: ${accent.hoverHex};
}
`;
  }

  const isDark = config.theme === 'dark-slate';
  const bg = isDark ? '#0F141B' : '#F4F6F9';
  const surface = isDark ? '#161C25' : '#FFFFFF';
  const surfaceAlt = isDark ? '#1C2430' : '#EDF0F5';
  const border = isDark ? '#273140' : '#D5DCE6';
  const text = isDark ? '#E8EDF4' : '#141922';
  const muted = isDark ? '#8B98AB' : '#586475';
  const selectionBg = isDark ? '#223042' : '#E2EAF4';

  return `/* ${config.appName} — ${isDark ? 'Dark Slate' : 'Breeze Light'} Theme */

QMainWindow, QWidget {
    background-color: ${bg};
    color: ${text};
    font-size: 13px;
}

QFrame#surfaceCard {
    background-color: ${surface};
    border: 1px solid ${border};
    border-radius: 8px;
}

QFrame#sidebar {
    background-color: ${surface};
    border-right: 1px solid ${border};
}

QMenuBar {
    background-color: ${surface};
    color: ${text};
    border-bottom: 1px solid ${border};
    padding: 2px 6px;
}

QMenuBar::item:selected {
    background-color: ${surfaceAlt};
    border-radius: 4px;
}

QMenu {
    background-color: ${surface};
    border: 1px solid ${border};
    padding: 4px;
}

QMenu::item {
    padding: 6px 18px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: ${accent.hex};
    color: #ffffff;
}

QStatusBar {
    background-color: ${surface};
    color: ${muted};
    border-top: 1px solid ${border};
    font-size: 12px;
}

QLabel {
    background-color: transparent;
}

QLabel#pageTitle {
    font-size: 18px;
    font-weight: 600;
    color: ${text};
}

QLabel#sectionTitle {
    font-size: 13px;
    font-weight: 600;
    color: ${text};
}

QLabel#mutedText {
    color: ${muted};
    font-size: 12px;
}

QLabel#metricValue {
    font-size: 24px;
    font-weight: 600;
    color: ${text};
}

QPushButton {
    background-color: ${surfaceAlt};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 500;
}

QPushButton:hover {
    border-color: ${accent.hex};
}

QPushButton:disabled {
    color: ${muted};
    opacity: 0.6;
}

QPushButton#primaryButton {
    background-color: ${accent.hex};
    color: #ffffff;
    border: 1px solid ${accent.hex};
    font-weight: 600;
}

QPushButton#primaryButton:hover {
    background-color: ${accent.hoverHex};
    border-color: ${accent.hoverHex};
}

QPushButton#dangerButton {
    background-color: transparent;
    color: ${isDark ? '#F87171' : '#B91C1C'};
    border: 1px solid ${isDark ? '#7F1D1D' : '#FCA5A5'};
}

QPushButton#dangerButton:hover {
    background-color: ${isDark ? '#450A0A' : '#FEF2F2'};
}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {
    background-color: ${surface};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: ${accent.hex};
    selection-color: #ffffff;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    border-color: ${accent.hex};
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}

QTableWidget, QListWidget {
    background-color: ${surface};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 6px;
    gridline-color: ${border};
    alternate-background-color: ${surfaceAlt};
    outline: none;
}

QTableWidget::item, QListWidget::item {
    padding: 6px 8px;
}

QTableWidget::item:selected, QListWidget::item:selected {
    background-color: ${selectionBg};
    color: ${text};
}

QHeaderView::section {
    background-color: ${surfaceAlt};
    color: ${muted};
    border: none;
    border-bottom: 1px solid ${border};
    border-right: 1px solid ${border};
    padding: 6px 8px;
    font-weight: 600;
    font-size: 12px;
}

QTabWidget::pane {
    border: 1px solid ${border};
    border-radius: 6px;
    background-color: ${surface};
    top: -1px;
}

QTabBar::tab {
    background-color: transparent;
    color: ${muted};
    padding: 7px 14px;
    border-bottom: 2px solid transparent;
    margin-right: 4px;
    font-weight: 500;
}

QTabBar::tab:selected {
    color: ${text};
    border-bottom: 2px solid ${accent.hex};
}

QProgressBar {
    background-color: ${surfaceAlt};
    border: none;
    border-radius: 4px;
    height: 8px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: ${accent.hex};
    border-radius: 4px;
}

QCheckBox {
    spacing: 8px;
}

QSplitter::handle {
    background-color: ${border};
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: ${border};
    border-radius: 5px;
    min-height: 24px;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
`;
}

export function buildIconSvg(config: ProjectConfig): string {
  const accent = getAccentByHex(config.accentHex);
  const initial = (config.appName.trim().charAt(0) || 'Q').toUpperCase();
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <rect x="8" y="8" width="112" height="112" rx="24" fill="${accent.hex}" />
  <rect x="20" y="20" width="88" height="88" rx="16" fill="none" stroke="rgba(255,255,255,0.22)" stroke-width="3" />
  <text x="64" y="80" text-anchor="middle" fill="#FFFFFF" font-family="sans-serif" font-size="56" font-weight="700">${initial}</text>
</svg>
`;
}

export function buildCommonFiles(config: ProjectConfig): ProjectFile[] {
  const qt = getQtTokens(config.qtBinding);
  const meta = getTemplateMeta(config.templateId);
  const slug = config.packageSlug;
  const reqLine = config.qtBinding === 'PyQt6' ? 'PyQt6>=6.6.0' : 'PyQt5>=5.15.9';
  const files: ProjectFile[] = [];

  files.push({
    path: 'requirements.txt',
    language: 'text',
    description: `Python package requirement for ${config.qtBinding}.`,
    content: `${reqLine}
${config.includeTests ? 'pytest>=8.0.0\n' : ''}`,
  });

  files.push({
    path: 'pyproject.toml',
    language: 'toml',
    description: 'PEP 621 project metadata and console entrypoint.',
    content: `[build-system]
requires = ["setuptools>=68.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "${slug.replace(/_/g, '-')}"
version = "${config.version}"
description = "${pyEsc(config.description)}"
readme = "README.md"
requires-python = ">=${config.pythonMin}"
authors = [{ name = "${pyEsc(config.author)}" }]
dependencies = [
    "${reqLine}",
]

[project.gui-scripts]
${slug} = "${slug}.main:main"

[tool.setuptools.packages.find]
where = ["."]
include = ["${slug}*"]

[tool.setuptools.package-data]
${slug} = ["*.qss"]
`,
  });

  files.push({
    path: 'README.md',
    language: 'markdown',
    description: 'Linux installation, launch, and packaging instructions.',
    content: `# ${config.appName}

${config.description}

- **Toolkit:** ${config.qtBinding}
- **Python:** >= ${config.pythonMin}
- **Theme:** ${config.theme}

## Quick Start (Linux)

\`\`\`bash
chmod +x install.sh run.sh
./install.sh
./run.sh
\`\`\`

Or run manually in a virtual environment:

\`\`\`bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m ${slug}
\`\`\`

## System Prerequisites

- **Ubuntu / Debian:** \`sudo apt install python3-venv python3-pip libxcb-cursor0 libgl1\`
- **Fedora:** \`sudo dnf install python3-pip xcb-util-cursor mesa-libGL\`
- **Arch Linux:** \`sudo pacman -S python python-pip xcb-util-cursor\`
${
  config.includePyInstaller
    ? `
## Build Standalone Linux Binary

\`\`\`bash
chmod +x build_binary.sh
./build_binary.sh
\`\`\`

The compiled application is written to \`dist/${slug}/${slug}\`.
`
    : ''
}${
  config.includeDesktopEntry
    ? `
## Desktop Launcher

Running \`./install.sh\` installs \`${slug}.desktop\` into \`~/.local/share/applications/\` so **${config.appName}** appears in your GNOME, KDE, or XFCE application menu.
`
    : ''
}${
  config.includeTests
    ? `
## Run Smoke Tests

\`\`\`bash
source .venv/bin/activate
QT_QPA_PLATFORM=offscreen pytest
\`\`\`
`
    : ''
}`,
  });

  files.push({
    path: 'install.sh',
    language: 'bash',
    executable: true,
    description: 'Sets up Python virtual environment, installs dependencies, and registers the desktop launcher.',
    content: `#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="\${APP_DIR}/.venv"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is not installed." >&2
  exit 1
fi

echo "Creating virtual environment in \${VENV_DIR}..."
python3 -m venv "\${VENV_DIR}"

echo "Installing ${config.qtBinding} dependencies..."
"\${VENV_DIR}/bin/pip" install --upgrade pip
"\${VENV_DIR}/bin/pip" install -r "\${APP_DIR}/requirements.txt"
"\${VENV_DIR}/bin/pip" install -e "\${APP_DIR}" --no-deps
${
  config.includeDesktopEntry
    ? `
DESKTOP_DIR="\${HOME}/.local/share/applications"
ICON_DIR="\${HOME}/.local/share/icons/hicolor/scalable/apps"
mkdir -p "\${DESKTOP_DIR}" "\${ICON_DIR}"
cp "\${APP_DIR}/assets/icon.svg" "\${ICON_DIR}/${slug}.svg"

cat > "\${DESKTOP_DIR}/${slug}.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=${config.appName}
Comment=${config.description}
Exec=\${APP_DIR}/run.sh
Icon=\${ICON_DIR}/${slug}.svg
Terminal=false
Categories=${meta.desktopCategory}
StartupWMClass=${slug}
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "\${DESKTOP_DIR}" || true
fi
echo "Installed desktop launcher: \${DESKTOP_DIR}/${slug}.desktop"`
    : ''
}

echo ""
echo "${config.appName} is ready. Launch it with:"
echo "  ./run.sh"
`,
  });

  files.push({
    path: 'run.sh',
    language: 'bash',
    executable: true,
    description: 'Launches the desktop app using the local virtual environment.',
    content: `#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="\${APP_DIR}/.venv/bin/python"

if [ ! -x "\${PYTHON_BIN}" ]; then
  echo "Virtual environment not found. Running ./install.sh first..."
  "\${APP_DIR}/install.sh"
fi

cd "\${APP_DIR}"
exec "\${PYTHON_BIN}" -m ${slug} "$@"
`,
  });

  if (config.includePyInstaller) {
    files.push({
      path: 'build_binary.sh',
      language: 'bash',
      executable: true,
      description: 'Packages the application into a standalone Linux bundle using PyInstaller.',
      content: `#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="\${APP_DIR}/.venv"

if [ ! -x "\${VENV_DIR}/bin/python" ]; then
  "\${APP_DIR}/install.sh"
fi

"\${VENV_DIR}/bin/pip" install pyinstaller
"\${VENV_DIR}/bin/pyinstaller" \\
  --noconfirm \\
  --windowed \\
  --name "${slug}" \\
  --add-data "${slug}/style.qss:${slug}" \\
  --add-data "assets/icon.svg:assets" \\
  "\${APP_DIR}/${slug}/main.py"

echo ""
echo "Build complete: \${APP_DIR}/dist/${slug}/${slug}"
`,
    });
  }

  if (config.includeDesktopEntry) {
    files.push({
      path: `${slug}.desktop`,
      language: 'desktop',
      description: 'FreeDesktop.org launcher template for Linux desktop menus.',
      content: `[Desktop Entry]
Type=Application
Name=${config.appName}
Comment=${config.description}
Exec=${slug}
Icon=${slug}
Terminal=false
Categories=${meta.desktopCategory}
StartupWMClass=${slug}
`,
    });

    files.push({
      path: 'assets/icon.svg',
      language: 'svg',
      description: 'Scalable SVG icon installed into ~/.local/share/icons/.',
      content: buildIconSvg(config),
    });
  }

  files.push({
    path: `${slug}/__init__.py`,
    language: 'python',
    description: 'Package version and metadata exports.',
    content: `"""${config.appName} — ${config.description}"""

__app_name__ = "${pyEsc(config.appName)}"
__version__ = "${pyEsc(config.version)}"
__author__ = "${pyEsc(config.author)}"
`,
  });

  files.push({
    path: `${slug}/__main__.py`,
    language: 'python',
    description: `Enables running via python -m ${slug}.`,
    content: `import sys
from .main import main

if __name__ == "__main__":
    sys.exit(main())
`,
  });

  files.push({
    path: `${slug}/style.qss`,
    language: 'qss',
    description: 'Qt Style Sheet matching your selected desktop theme and accent color.',
    content: buildStylesheet(config),
  });

  files.push({
    path: `${slug}/main.py`,
    language: 'python',
    description: 'Application entrypoint configuring QApplication, icon, stylesheet, and window.',
    content: `"""Entrypoint for ${config.appName}."""

from __future__ import annotations

import sys
from pathlib import Path

from ${qt.pkg}.QtGui import QIcon
from ${qt.pkg}.QtWidgets import QApplication

from . import __app_name__, __version__
from .window import MainWindow


def _resource_path(relative: str) -> Path:
    """Resolve resources in both source checkouts and PyInstaller bundles."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / relative
    return Path(__file__).resolve().parent.parent / relative


def _load_stylesheet(app: QApplication) -> None:
    qss_path = Path(__file__).resolve().parent / "style.qss"
    if qss_path.exists():
        app.setStyleSheet(qss_path.read_text(encoding="utf-8"))


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("${pyEsc(slug)}")
    app.setDesktopFileName("${pyEsc(slug)}")

    # Fusion provides consistent cross-distro rendering on GNOME, KDE, and tiling WMs.
    ${config.theme !== 'system-native' ? 'app.setStyle("Fusion")' : '# Keeping system native Qt style'}
    _load_stylesheet(app)

    icon_path = _resource_path("assets/icon.svg")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = MainWindow()
    window.resize(${config.windowWidth}, ${config.windowHeight})
    window.show()
    return app.${qt.execCall}


if __name__ == "__main__":
    raise SystemExit(main())
`,
  });

  if (config.includeTests) {
    files.push({
      path: 'tests/test_smoke.py',
      language: 'python',
      description: 'Headless pytest smoke test verifying MainWindow initializes cleanly.',
      content: `"""Smoke test runnable on Linux CI or locally with QT_QPA_PLATFORM=offscreen."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ${qt.pkg}.QtWidgets import QApplication
from ${slug}.window import MainWindow


def test_main_window_initializes():
    app = QApplication.instance() or QApplication(sys.argv)
    assert app is not None
    window = MainWindow()
    assert window.windowTitle() != ""
    window.close()
`,
    });
  }

  return files;
}
