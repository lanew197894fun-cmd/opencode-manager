#!/usr/bin/env bash
set -euo pipefail

# sync-to-windows.sh — push laptop git state to Windows bare repo
# Usage: ./scripts/sync-to-windows.sh
# Prerequisites: Windows bare repo at D:\Tools\opencode\opencode-bare.git

HOST="ReaMASTER@100.71.40.106"
BARE_PATH="D:\\Tools\\opencode\\opencode-bare.git"
BUNDLE="/tmp/opencode-sync.bundle"

echo "==> Creating git bundle..."
git bundle create "$BUNDLE" --all

echo "==> Copying bundle to Windows..."
scp -o StrictHostKeyChecking=no "$BUNDLE" "$HOST":"$BUNDLE"

echo "==> Fetching bundle into bare repo on Windows..."
ssh -o StrictHostKeyChecking=no "$HOST" \
  "cmd /c git -C $BARE_PATH fetch $BUNDLE refs/heads/dev:refs/heads/dev && git -C $BARE_PATH symbolic-ref HEAD refs/heads/dev"

echo "==> Updating Windows working tree..."
ssh -o StrictHostKeyChecking=no "$HOST" \
  "cmd /c git -C D:\\Tools\\opencode\\opencode-manager pull --ff-only"

echo "==> Cleaning up..."
rm -f "$BUNDLE"
ssh -o StrictHostKeyChecking=no "$HOST" "cmd /c del $BUNDLE"

echo "==> Done. Both machines now at: $(git rev-parse HEAD)"
