#!/usr/bin/env bash
# opencode-portable Web 一鍵啟動器
# 用途：起便攜版 web server（含 hy4-flash-free UA 修復），自动開瀏覽器
set -euo pipefail

PORTABLE_ROOT="/home/reamaster/opencode-manager/projects/opencode-portable"
PORT=4096
URL="http://127.0.0.1:${PORT}/"

# 已在跑 → 直接開瀏覽器，不重複起 server
if curl -s -o /dev/null --max-time 2 "$URL"; then
  echo "opencode web 已在运行，開啟瀏覽器： $URL"
  xdg-open "$URL" >/dev/null 2>&1 || true
  exit 0
fi

echo "啟動 opencode-portable web server ..."
cd "$PORTABLE_ROOT"
nohup ./opencode-portable.sh web --port "$PORT" > /tmp/opencode-portable-web.log 2>&1 &

# 等待 server 就緒（最多 30 秒）
for i in $(seq 1 30); do
  if curl -s -o /dev/null --max-time 2 "$URL"; then
    echo "就緒： $URL"
    xdg-open "$URL" >/dev/null 2>&1 || true
    exit 0
  fi
  sleep 1
done

echo "啟動失敗，查看日誌： /tmp/opencode-portable-web.log" >&2
tail -20 /tmp/opencode-portable-web.log >&2
exit 1
