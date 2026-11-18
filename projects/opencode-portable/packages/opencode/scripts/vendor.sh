#!/usr/bin/env bash
# ── Vendor 相依稽核與版本鎖定 ─────────────────────────────────────────────────
# 三種模式：
#   check   — 稽核自製 lib 是否存在、無殘留直接 import（預設）
#   lock    — 鎖定關鍵依賴版本寫入 lockfile
#   restore — 從 lockfile 還原關鍵依賴
#
# 使用方式：
#   bash scripts/vendor.sh [check|lock|restore]
#
# 參考自 projects/independent/scripts/sync-vendor.sh（軟連結模式）
# 與 embed-server.ts（零外部依賴）的設計模式

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODE="${1:-check}"

# ── 自製 lib 清單（零外部依賴取代） ─────────────────────────────────────────
SELF_BAKED=(
  "src/lib/mime.ts:export function lookup"
  "src/lib/strip-ansi.ts:export function stripAnsi"
  "src/lib/ulid.ts:export function ulid"
  "src/lib/zod.ts:export { z }"
  "src/lib/which.ts:export function which"
  "src/lib/xdg.ts:export const xdgData"
  "src/lib/open.ts:export default async function open"
  "src/lib/minimatch.ts:export function minimatch"
  "src/lib/gray-matter.ts:export default"
  "src/lib/semver.ts:export function valid"
)

# ── 已取代的外部套件（禁止直接 import） ─────────────────────────────────────
BANNED_PKGS=(
  "mime-types"
  "strip-ansi"
  "ulid"
  "which"
  "xdg-basedir"
  "open"
  "minimatch"
  "clipboardy"
  "gray-matter"
  "semver"
)

# ── 關鍵鎖定依賴 ─────────────────────────────────────────────────────────────
LOCKED_DEPS=(
  "effect"
  "zod"
  "ai"
  "hono"
  "typescript"
)

LOCKFILE="$ROOT/.vendor-lock.json"

check_mode() {
  local err=0

  echo "🔍 Vendor 稽核..."

  # 1. 檢查 self-baked lib 是否存在
  for entry in "${SELF_BAKED[@]}"; do
    local file="${entry%%:*}"
    local expect="${entry#*:}"
    local full="$ROOT/$file"
    if [ ! -f "$full" ]; then
      echo "  ❌ 缺少自製 lib: $file"
      err=1
    elif grep -q "$expect" "$full" 2>/dev/null; then
      echo "  ✅ $file"
    else
      echo "  ⚠️  $file 存在但缺少預期 export"
      err=1
    fi
  done

  # 2. 檢查是否有殘留直接 import 已取代套件
  local src_dir="$ROOT/src"
  for pkg in "${BANNED_PKGS[@]}"; do
    local matches
    matches=$(grep -l "from [\"']${pkg}[\"']" "$src_dir" 2>/dev/null || true)
    if [ -n "$matches" ]; then
      echo "  ❌ 殘留直接 import \"$pkg\" 在："
      echo "$matches" | sed 's/^/      /'
      err=1
    else
      echo "  ✅ 無殘留 import \"$pkg\""
    fi
  done

  # 3. 檢查是否有測試檔案殘留
  local test_dir="$ROOT/test"
  if [ -d "$test_dir" ]; then
    for pkg in "${BANNED_PKGS[@]}"; do
      local matches
      matches=$(grep -l "from [\"']${pkg}[\"']" "$test_dir" 2>/dev/null || true)
      if [ -n "$matches" ]; then
        echo "  ❌ 測試殘留 import \"$pkg\" 在："
        echo "$matches" | sed 's/^/      /'
        err=1
      fi
    done
  fi

  if [ "$err" -eq 0 ]; then
    echo "✅ Vendor 稽核通過"
  else
    echo "❌ Vendor 稽核失敗"
  fi
  return "$err"
}

lock_mode() {
  echo "🔒 鎖定關鍵依賴版本..."

  local pkg_json="$ROOT/package.json"
  if [ ! -f "$pkg_json" ]; then
    echo "❌ 找不到 package.json"
    return 1
  fi

  local lock="{}"
  for dep in "${LOCKED_DEPS[@]}"; do
    local ver
    ver=$(grep "\"${dep}\": " "$pkg_json" | head -1 | sed 's/.*": "\(.*\)",*/\1/' || true)
    if [ -n "$ver" ]; then
      lock=$(echo "$lock" | jq --arg d "$dep" --arg v "$ver" '.[$d] = $v')
      echo "  📌 $dep → $ver"
    else
      echo "  ⚠️  找不到 $dep"
    fi
  done

  # 加入自製 lib 版本資訊
  lock=$(echo "$lock" | jq '.["_self_baked"] = ["mime", "strip-ansi", "ulid", "zod", "which", "xdg", "open", "minimatch", "clipboard", "gray-matter", "semver"]')
  lock=$(echo "$lock" | jq '.["_generated_at"] = "'"$(date -u +%Y-%m-%dT%H:%M:%SZ)"'"')

  echo "$lock" > "$LOCKFILE"
  echo "✅ 版本鎖定寫入 $LOCKFILE"
}

restore_mode() {
  if [ ! -f "$LOCKFILE" ]; then
    echo "❌ 無 lockfile: $LOCKFILE"
    return 1
  fi

  echo "♻️  從 lockfile 還原版本檢查..."
  local pkg_json="$ROOT/package.json"
  local fail=0

  for dep in "${LOCKED_DEPS[@]}"; do
    local expect
    expect=$(jq -r ".[\"$dep\"] // empty" "$LOCKFILE")
    if [ -z "$expect" ]; then
      continue
    fi
    local actual
    actual=$(grep "\"${dep}\": " "$pkg_json" | head -1 | sed 's/.*": "\(.*\)",*/\1/' || true)
    if [ "$actual" != "$expect" ]; then
      echo "  ⚠️  $dep 版本不符：期望 $expect，實際 $actual"
      fail=1
    else
      echo "  ✅ $dep $expect"
    fi
  done

  if [ "$fail" -eq 0 ]; then
    echo "✅ 版本檢查通過"
  else
    echo "❌ 版本不一致！建議更新 package.json"
    return "$fail"
  fi
}

case "$MODE" in
  check)   check_mode ;;
  lock)    lock_mode ;;
  restore) restore_mode ;;
  *)
    echo "用法: bash $0 [check|lock|restore]"
    echo "  check   — 稽核自製 lib（預設）"
    echo "  lock    — 鎖定版本寫入 lockfile"
    echo "  restore — 從 lockfile 還原檢查"
    exit 1
    ;;
esac
