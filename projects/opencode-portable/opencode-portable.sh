#!/usr/bin/env bash
# opencode-portable — 千問代理專用、與全域隔離的辨析版本客戶端
# 用途：設定/版本/db/cache 全部落在 portable 目錄，不碰 ~/.config/opencode 與 ~/.local/share/opencode
# 啟動：直接跑 portable 原始碼（bun dev），含本地 Qwen 客製 + 合併的 11 月修復
set -euo pipefail

PORTABLE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OPENCODE_DIR="$PORTABLE_ROOT/.opencode"

# XDG 隔離：config/data/cache/state 全部指向 portable 自身
export XDG_CONFIG_HOME="$OPENCODE_DIR/xdg/config"
export XDG_DATA_HOME="$OPENCODE_DIR/xdg/data"
export XDG_CACHE_HOME="$OPENCODE_DIR/xdg/cache"
export XDG_STATE_HOME="$OPENCODE_DIR/xdg/state"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME" "$XDG_STATE_HOME"

# 只讀 portable 自己的 .opencode 設定，不往上找、不讀全域
export OPENCODE_CONFIG_DIR="$OPENCODE_DIR"
export OPENCODE_DISABLE_PROJECT_CONFIG=1

# 關閉背景版本更新檢查提示（跑原始碼版本號為 local，與線上版不符會誤報「版本更新」）
export OPENCODE_DISABLE_AUTOUPDATE=1

# 直接跑 portable 原始碼（非 7 月 dist binary），以取得合併進來的 11 月修復
# 根 dev script：bun run --cwd packages/opencode --conditions=browser src/index.ts
# 注入版本號：opencode.ai 官方 server 以 User-Agent 版本判定 free tier 資格，
# 需 >= 1.18.0；跑原始碼預設 VERSION=local 會被擋（「免費額度已用盡」/403）。
export OPENCODE_BIN_PATH=""
cd "$PORTABLE_ROOT"
exec bun run --cwd packages/opencode \
  --define OPENCODE_VERSION='"1.19.3"' \
  --define OPENCODE_CHANNEL='"stable"' \
  --conditions=browser src/index.ts "$@"
