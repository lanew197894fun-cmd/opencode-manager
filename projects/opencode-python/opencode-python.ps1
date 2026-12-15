# opencode-python — Windows/PowerShell 啟動器（與 .sh 同等隔離）
param(
  [Parameter(ValueFromRemainingArguments = $true)]
  [string[]]$ArgsRest
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:OPENCODE_PORTABLE_ROOT = $Root
$env:XDG_CONFIG_HOME = Join-Path $Root '.opencode/xdg/config'
$env:XDG_DATA_HOME = Join-Path $Root '.opencode/xdg/data'
$env:XDG_CACHE_HOME = Join-Path $Root '.opencode/xdg/cache'
$env:XDG_STATE_HOME = Join-Path $Root '.opencode/xdg/state'
$env:OPENCODE_CONFIG_DIR = Join-Path $Root '.opencode'
$env:OPENCODE_DISABLE_PROJECT_CONFIG = '1'
$env:OPENCODE_DISABLE_AUTOUPDATE = '1'

foreach ($p in @($env:XDG_CONFIG_HOME,$env:XDG_DATA_HOME,$env:XDG_CACHE_HOME,$env:XDG_STATE_HOME)) {
  if (-not (Test-Path $p)) { New-Item -ItemType Directory -Path $p -Force | Out-Null }
}

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command python3 -ErrorAction SilentlyContinue).Source }
if (-not $py) { throw 'python not found in PATH' }

Set-Location $Root
$env:PYTHONPATH = "$Root$([IO.Path]::PathSeparator)$($env:PYTHONPATH)"
& $py -m opencode_python.cli @ArgsRest
exit $LASTEXITCODE
