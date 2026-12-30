#!/usr/bin/env bash
set -euo pipefail

APP_NAME="GanttRight"
APP_ID="io.ganttcraft.Desktop"
VERSION="1.0.0"
ARCH="$(uname -m)"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APPDIR="${ROOT_DIR}/build/${APP_NAME}.AppDir"
DIST_DIR="${ROOT_DIR}/dist"
WORK_DIR="${ROOT_DIR}/build/pyinstaller"
SPEC_DIR="${ROOT_DIR}/build"
OUT_IMAGE="${ROOT_DIR}/${APP_NAME}-${VERSION}-${ARCH}.AppImage"

echo "1/5 Creating isolated build venv..."
python3 -m venv "${ROOT_DIR}/.venv-build"
"${ROOT_DIR}/.venv-build/bin/pip" install --upgrade pip
"${ROOT_DIR}/.venv-build/bin/pip" install -r "${ROOT_DIR}/requirements.txt"

echo "2/5 Running test suite before packaging..."
PYTHONPATH="${ROOT_DIR}" "${ROOT_DIR}/.venv-build/bin/python" -m unittest discover -s "${ROOT_DIR}/tests" -v

echo "3/5 Building standalone bundle with PyInstaller..."
"${ROOT_DIR}/.venv-build/bin/pyinstaller" \
  --noconfirm \
  --clean \
  --onedir \
  --windowed \
  --distpath "${DIST_DIR}" \
  --workpath "${WORK_DIR}" \
  --specpath "${SPEC_DIR}" \
  --name "ganttcraft" \
  --add-data "${ROOT_DIR}/assets:assets" \
  "${ROOT_DIR}/ganttcraft/main.py"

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
if ! command -v appimagetool >/dev/null 2>&1; then
  echo "appimagetool not found on PATH. Install from https://github.com/AppImage/appimagetool" >&2
  echo "Staged AppDir is ready at: ${APPDIR}"
  echo "You can test the standalone binary directly via: ${APPDIR}/AppRun"
  exit 0
fi

ARCH="${ARCH}" appimagetool "${APPDIR}" "${OUT_IMAGE}"
if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "${OUT_IMAGE}" > "${OUT_IMAGE}.sha256"
  echo "Checksum written to: ${OUT_IMAGE}.sha256"
fi
echo "Done: ${OUT_IMAGE}"
