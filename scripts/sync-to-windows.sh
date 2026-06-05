#!/usr/bin/env bash
set -euo pipefail

# sync-to-windows.sh — push laptop git state to Windows bare repo
# Usage: ./scripts/sync-to-windows.sh
# Prerequisites: Windows bare repo at D:\Tools\opencode\opencode-bare.git
# Auth: Uses SSH Key (~/.ssh/id_ed25519_opencode_main)

HOST="ReaMasTer@100.71.40.106"
SSH_KEY="$HOME/.ssh/id_ed25519_opencode_main"
BARE_PATH="D:\\Tools\\opencode\\opencode-bare.git"
WIN_TMP="C:\\Users\\ReaMasTer\\opencode-sync.bundle"
LUX_TMP="/tmp/opencode-sync.bundle"

# Ensure SSH key exists
if [ ! -f "$SSH_KEY" ]; then
  echo "❌ SSH Key not found at $SSH_KEY. Please generate it first."
  exit 1
fi

# Check connectivity
echo "==> Checking connection to $HOST..."
if ! ssh -i "$SSH_KEY" -o ConnectTimeout=5 -o StrictHostKeyChecking=no "$HOST" "echo ok" > /dev/null 2>&1; then
  echo "❌ Cannot connect to $HOST using SSH Key. Check authorized_keys on remote."
  exit 1
fi

echo "==> Creating git bundle..."
git bundle create "$LUX_TMP" --all

echo "==> Copying bundle to Windows..."
scp -i "$SSH_KEY" -o StrictHostKeyChecking=no "$LUX_TMP" "$HOST:$WIN_TMP"

echo "==> Fetching bundle into bare repo on Windows..."
ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "$HOST" \
  "cmd /c git -C $BARE_PATH fetch $WIN_TMP refs/heads/dev:refs/heads/dev && git -C $BARE_PATH symbolic-ref HEAD refs/heads/dev"

echo "==> Updating Windows working tree..."
ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "$HOST" \
  "cmd /c git -C D:\\Tools\\opencode\\opencode-manager pull --ff-only"

echo "==> Syncing knowledge base to Windows..."
WIN_KB="D:\\Tools\\opencode\\opencode-manager\\projects\\.opencode\\skill\\knowledge-autosave\\scripts"
# Sync all subdirectories to avoid missing files
scp -i "$SSH_KEY" -o StrictHostKeyChecking=no -rq projects/.opencode/skill/knowledge-autosave/scripts/ "$HOST:$WIN_KB/"

echo "==> Cleaning up..."
rm -f "$LUX_TMP"
ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "$HOST" "cmd /c del $WIN_TMP"

echo "==> Done. Both machines now at: $(git rev-parse HEAD)"
