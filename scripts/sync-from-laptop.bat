@echo off
REM sync-from-laptop.bat — pull latest git state from laptop (to be run on laptop side)
REM This script is deployed to Windows, invoked via SSH by sync-to-windows.sh
echo Syncing Windows working tree from bare repo...
cd /d D:\Tools\opencode\opencode-manager
git pull --ff-only
if %ERRORLEVEL% NEQ 0 (
  echo Pull failed. You may need to commit or stash local changes.
  exit /b 1
)
echo Windows working tree updated successfully.
git log --oneline -3
