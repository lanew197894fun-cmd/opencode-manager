#!/usr/bin/env bash
# opencode-portable-doctor — 唯讀健檢：設定解析 / XDG 隔離 / 代理連線 / 模型可用性
# 不修改任何檔案與設定，只輸出檢查結果。
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CFG="$ROOT/.opencode/opencode.jsonc"
KEY="${OPENCODE_PROXY_KEY:-${QWEN2API_KEY:-}}"

pass() { printf '  [OK]   %s\n' "$*"; }
fail() { printf '  [FAIL] %s\n' "$*"; }
warn() { printf '  [WARN] %s\n' "$*"; }
info() { printf '  [INFO] %s\n' "$*"; }

echo "=== opencode-portable doctor ==="
echo "root: $ROOT"

echo
echo "[1/5] 啟動器與設定檔"
[ -f "$ROOT/opencode-portable.sh" ] && pass "opencode-portable.sh 存在" || fail "opencode-portable.sh 缺失"
[ -x "$ROOT/opencode-portable.sh" ] && pass "啟動器可執行" || warn "啟動器不可執行（chmod +x）"
[ -f "$CFG" ] && pass "opencode.jsonc 存在" || fail "opencode.jsonc 缺失"
if grep -q 'OPENCODE_DISABLE_PROJECT_CONFIG=1' "$ROOT/opencode-portable.sh"; then pass "專案設定隔離已設"; else fail "缺 OPENCODE_DISABLE_PROJECT_CONFIG"; fi
if grep -q 'OPENCODE_CONFIG_DIR' "$ROOT/opencode-portable.sh"; then pass "設定目錄指向 portable"; else fail "缺 OPENCODE_CONFIG_DIR"; fi
if grep -q '^export XDG_CONFIG_HOME' "$ROOT/opencode-portable.sh"; then pass "XDG 隔離已設"; else fail "缺 XDG 隔離"; fi

echo
echo "[2/5] 模型設定"
for m in qwen3.6-plus qwen3.7-plus qwen3.7-plus-thinking qwen3.8-omni-flash; do
  grep -q "\"$m\"" "$CFG" && pass "設定含 $m" || warn "設定缺 $m"
done

echo
echo "[3/5] 代理連線（/v1/models）"
for port in 3456 3000; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 -H "Authorization: Bearer $KEY" "http://127.0.0.1:$port/v1/models" 2>/dev/null)
  case "$code" in
    200) pass "port $port 回 200" ;;
    401) warn "port $port 回 401（檢查 Bearer key）" ;;
    "")  fail "port $port 無回應（代理未啟動？）" ;;
    *)   warn "port $port 回 $code" ;;
  esac
done

echo
echo "[4/5] 模型可用性（chat 探測 port 3456）"
for m in qwen3.7-plus-thinking qwen3.7-plus qwen3.8-omni-flash qwen3.6-plus; do
  r=$(curl -s --max-time 8 -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
    -d "{\"model\":\"$m\",\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"max_tokens\":5}" \
    http://127.0.0.1:3456/v1/chat/completions 2>/dev/null)
  parsed=$(printf '%s' "$r" | python3 -c '
import sys,json
try:
  d=json.load(sys.stdin)
except Exception:
  print("PARSE_FAIL"); raise SystemExit
if d.get("error"):
  t=d["error"].get("type","")
  if "waf" in t or "quota" in t or "overload" in t:
    print("BUSY:"+t)
  else:
    print("ERR:"+str(d["error"].get("message",""))[:50])
else:
  print("OK:"+str(d.get("model","")))
' 2>/dev/null)
  case "$parsed" in
    OK:*)
      actual="${parsed#OK:}"
      if [ "$actual" = "$m" ]; then pass "$m -> $actual"
      else warn "$m -> 映射為 $actual（非真實模型，考慮改用 $actual）"; fi ;;
    BUSY:*) warn "$m 上游繁忙/風控（${parsed#BUSY:}），非設定問題，稍後重試" ;;
    ERR:*)  warn "$m ${parsed#ERR:}" ;;
    *)      fail "$m 無效回應" ;;
  esac
done

echo
echo "[5/5] XDG 隔離目錄"
for d in config data cache state; do
  p="$ROOT/.opencode/xdg/$d"
  [ -d "$p" ] && pass "xdg/$d 存在" || warn "xdg/$d 尚不存在（首次啟動後建立）"
done

echo
echo "=== 結束（唯讀，未修改任何檔案）==="
