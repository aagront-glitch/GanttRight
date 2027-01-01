#!/usr/bin/env bash
set -euo pipefail

APP_NAME="GanttPath"
APP_ID="io.ganttcraft.Desktop"
VERSION="1.3.0"
ARCH="$(uname -m)"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APPDIR="${ROOT_DIR}/build/${APP_NAME}.AppDir"
DIST_DIR="${ROOT_DIR}/dist"
WORK_DIR="${ROOT_DIR}/build/pyinstaller"
SPEC_DIR="${ROOT_DIR}/build"
TOOLS_DIR="${ROOT_DIR}/build/tools"
ENTRY_SCRIPT="${ROOT_DIR}/build/pyinstaller_entry.py"
OUT_IMAGE="${ROOT_DIR}/${APP_NAME}-${VERSION}-${ARCH}.AppImage"

echo "1/5 Creating isolated build venv..."
python3 -m venv "${ROOT_DIR}/.venv-build"
"${ROOT_DIR}/.venv-build/bin/pip" install --upgrade pip
"${ROOT_DIR}/.venv-build/bin/pip" install -r "${ROOT_DIR}/requirements.txt"

echo "2/5 Running test suite before packaging..."
PYTHONPATH="${ROOT_DIR}" "${ROOT_DIR}/.venv-build/bin/python" -m unittest discover -s "${ROOT_DIR}/tests" -v

echo "3/5 Building standalone bundle with PyInstaller..."
mkdir -p "${SPEC_DIR}"
# Top-level wrapper avoids PyInstaller relative-import error on ganttcraft/main.py
cat > "${ENTRY_SCRIPT}" <<'EOF'
import sys
from ganttcraft.main import main

if __name__ == "__main__":
    raise SystemExit(main())
EOF

"${ROOT_DIR}/.venv-build/bin/pyinstaller" \
  --noconfirm \
  --clean \
  --onedir \
  --windowed \
  --paths "${ROOT_DIR}" \
  --distpath "${DIST_DIR}" \
  --workpath "${WORK_DIR}" \
  --specpath "${SPEC_DIR}" \
  --name "ganttcraft" \
  --hidden-import "PyQt6.QtPrintSupport" \
  --add-data "${ROOT_DIR}/assets:assets" \
  --add-data "${ROOT_DIR}/samples:samples" \
  --add-data "${ROOT_DIR}/ganttcraft/locales:locales" \
  "${ENTRY_SCRIPT}"

echo "4/5 Assembling AppDir with desktop entry, icon, and AppStream metainfo..."
rm -rf "${APPDIR}"
mkdir -p "${APPDIR}/usr/bin" \
         "${APPDIR}/usr/share/applications" \
         "${APPDIR}/usr/share/icons/hicolor/scalable/apps" \
         "${APPDIR}/usr/share/metainfo"

cp -a "${DIST_DIR}/ganttcraft/." "${APPDIR}/usr/bin/"
cp "${ROOT_DIR}/packaging/${APP_ID}.desktop" "${APPDIR}/${APP_ID}.desktop"
cp "${ROOT_DIR}/packaging/${APP_ID}.desktop" "${APPDIR}/usr/share/applications/"
cp "${ROOT_DIR}/assets/${APP_ID}.svg" "${APPDIR}/${APP_ID}.svg"
cp "${ROOT_DIR}/assets/${APP_ID}.svg" "${APPDIR}/.DirIcon"
cp "${ROOT_DIR}/assets/${APP_ID}.svg" "${APPDIR}/usr/share/icons/hicolor/scalable/apps/"
cp "${ROOT_DIR}/packaging/${APP_ID}.metainfo.xml" "${APPDIR}/usr/share/metainfo/"

cat > "${APPDIR}/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "${0}")")"
export QT_AUTO_SCREEN_SCALE_FACTOR=1
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-wayland;xcb}"
exec "${HERE}/usr/bin/ganttcraft" "$@"
EOF
chmod +x "${APPDIR}/AppRun"

echo "5/5 Packaging ${OUT_IMAGE}..."
APPIMAGETOOL=""
if command -v appimagetool >/dev/null 2>&1; then
  APPIMAGETOOL="$(command -v appimagetool)"
else
  mkdir -p "${TOOLS_DIR}"
  LOCAL_TOOL="${TOOLS_DIR}/appimagetool-${ARCH}.AppImage"
  if [[ ! -x "${LOCAL_TOOL}" ]]; then
    TOOL_URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
    echo "appimagetool not found on PATH — downloading ${TOOL_URL}..."
    if command -v curl >/dev/null 2>&1; then
      curl -fsSL -o "${LOCAL_TOOL}" "${TOOL_URL}"
    elif command -v wget >/dev/null 2>&1; then
      wget -q -O "${LOCAL_TOOL}" "${TOOL_URL}"
    else
      echo "Neither curl nor wget is installed. Install appimagetool manually from https://github.com/AppImage/appimagetool/releases" >&2
      echo "Staged AppDir is ready at: ${APPDIR}"
      echo "You can test the standalone binary directly via: ${APPDIR}/AppRun"
      exit 1
    fi
    chmod +x "${LOCAL_TOOL}"
  fi
  APPIMAGETOOL="${LOCAL_TOOL}"
fi

# Run with APPIMAGE_EXTRACT_AND_RUN=1 so packaging succeeds without FUSE / libfuse2 (e.g. Ubuntu 24.04+)
APPIMAGE_EXTRACT_AND_RUN=1 ARCH="${ARCH}" "${APPIMAGETOOL}" "${APPDIR}" "${OUT_IMAGE}"
if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "${OUT_IMAGE}" > "${OUT_IMAGE}.sha256"
  echo "Checksum written to: ${OUT_IMAGE}.sha256"
fi
echo "Done: ${OUT_IMAGE}"
