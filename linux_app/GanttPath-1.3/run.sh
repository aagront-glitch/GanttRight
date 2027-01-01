#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${ROOT_DIR}/.venv"

if [ ! -d "${VENV_DIR}" ]; then
  echo "Setting up GanttPath Python environment..."
  python3 -m venv "${VENV_DIR}"
  "${VENV_DIR}/bin/pip" install --upgrade pip
  "${VENV_DIR}/bin/pip" install -r "${ROOT_DIR}/requirements.txt"
fi

export QT_AUTO_SCREEN_SCALE_FACTOR=1
if [ "$(uname -s)" = "Linux" ]; then
  export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-wayland;xcb}"
fi
export PYTHONPATH="${ROOT_DIR}"

exec "${VENV_DIR}/bin/python" -m ganttcraft "$@"
