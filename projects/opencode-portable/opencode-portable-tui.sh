#!/usr/bin/env bash
# opencode-portable TUI 一鍵啟動器（輕量，無 server、無瀏覽器）
# 用途：在 ptyxis 開新終端機視窗跑便攜版原始碼（含 hy4-flash-free UA 修復）
set -euo pipefail

PORTABLE_ROOT="/home/reamaster/opencode-manager/projects/opencode-portable"

exec ptyxis --new-window \
  --working-directory="$PORTABLE_ROOT" \
  --title="opencode-portable TUI" \
  -x "bash -c 'cd \"$PORTABLE_ROOT\" && exec ./opencode-portable.sh'"
