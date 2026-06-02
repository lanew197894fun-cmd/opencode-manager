#!/usr/bin/env bash
set -euo pipefail

# sync-to-windows.sh — push laptop git state to Windows bare repo
# Usage: ./scripts/sync-to-windows.sh
# Prerequisites: Windows bare repo at D:\Tools\opencode\opencode-bare.git

HOST="ReaMASTER@100.71.40.106"
BARE_PATH="D:\\Tools\\opencode\\opencode-bare.git"
WIN_TMP="C:\\Users\\ReaMasTer\\opencode-sync.bundle"
LUX_TMP="/tmp/opencode-sync.bundle"

echo "==> Creating git bundle..."
git bundle create "$LUX_TMP" --all

echo "==> Copying bundle to Windows..."
scp -o StrictHostKeyChecking=no "$LUX_TMP" "$HOST:$WIN_TMP"

echo "==> Fetching bundle into bare repo on Windows..."
ssh -o StrictHostKeyChecking=no "$HOST" \
  "cmd /c git -C $BARE_PATH fetch $WIN_TMP refs/heads/dev:refs/heads/dev && git -C $BARE_PATH symbolic-ref HEAD refs/heads/dev"

echo "==> Updating Windows working tree..."
ssh -o StrictHostKeyChecking=no "$HOST" \
  "cmd /c git -C D:\\Tools\\opencode\\opencode-manager pull --ff-only"

echo "==> Syncing knowledge base to Windows..."
WIN_KB="D:\\Tools\\opencode\\opencode-manager\\projects\\.opencode\\skill\\knowledge-autosave\\scripts"
scp -o StrictHostKeyChecking=no -rq projects/.opencode/skill/knowledge-autosave/scripts/0[0-9]-*/ "$HOST:$WIN_KB"

echo "==> Cleaning up..."
rm -f "$LUX_TMP"
ssh -o StrictHostKeyChecking=no "$HOST" "cmd /c del $WIN_TMP"

echo "==> Done. Both machines now at: $(git rev-parse HEAD)"
