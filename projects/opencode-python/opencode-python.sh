#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export OPENCODE_PORTABLE_ROOT="$ROOT"
export XDG_CONFIG_HOME="$ROOT/.opencode/xdg/config"
export XDG_DATA_HOME="$ROOT/.opencode/xdg/data"
export XDG_CACHE_HOME="$ROOT/.opencode/xdg/cache"
export XDG_STATE_HOME="$ROOT/.opencode/xdg/state"
export OPENCODE_CONFIG_DIR="$ROOT/.opencode"
export OPENCODE_DISABLE_PROJECT_CONFIG=1
export OPENCODE_DISABLE_AUTOUPDATE=1

mkdir -p "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME" "$XDG_STATE_HOME"

if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "找不到 python3/python" >&2
  exit 127
fi

export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
cd "$ROOT"
set +e
"$PY" -m opencode_python.cli "$@"
code=$?
set -e
if [ -t 0 ] && { [ $# -eq 0 ] || [ $code -ne 0 ]; }; then
  echo
  read -r -p "按 Enter 關閉..." _ || true
fi
exit $code
