#Requires -Version 7.0
<#
.SYNOPSIS
    opencode-python 專用設置腳本（PowerShell 7）
.DESCRIPTION
    專用於此 opencode-python 專案的快速設置腳本。
    目標：建立可用的 Python 環境、安裝本專案、初始化 .opencode/.env。

    流程：
      1. 檢查 Python（建議 3.11+，最低 3.10）
      2. 建立或沿用 venv
      3. 安裝本專案（editable，含 dev）
      4. 初始化 .opencode/.env（不覆蓋）
      5. 執行 config --validate / doctor（可選）

.PARAMETER Recreate
    刪除既有 venv 後重建。
.PARAMETER SkipDoctor
    跳過 doctor 端點測試（仍會執行 config --validate）。
.PARAMETER NonInteractive
    不詢問是否執行 doctor。
.EXAMPLE
    pwsh -File .\setup-hermes.ps1
.EXAMPLE
    pwsh -File .\setup-hermes.ps1 -Recreate
.EXAMPLE
    pwsh -File .\setup-hermes.ps1 -NonInteractive -SkipDoctor
#>

param(
    [switch]$Recreate,
    [switch]$SkipDoctor,
    [switch]$NonInteractive,
    [string]$HermesHome
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

try {
    [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
    $OutputEncoding = [System.Text.UTF8Encoding]::new($false)
} catch { }

if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

$script:Warnings = [System.Collections.Generic.List[string]]::new()

function Write-Step { param([string]$Message) Write-Host "→ $Message" -ForegroundColor Cyan }
function Write-Ok   { param([string]$Message) Write-Host "✓ $Message" -ForegroundColor Green }
function Write-Warn { param([string]$Message) Write-Host "⚠ $Message" -ForegroundColor Yellow }
function Write-Fail { param([string]$Message) Write-Host "✗ $Message" -ForegroundColor Red }
function Add-Warning { param([string]$Item) $script:Warnings.Add($Item) | Out-Null; Write-Warn $Item }

function Read-YesNo {
    param([string]$Prompt)
    if ($NonInteractive) { return $false }
    if (-not [Environment]::UserInteractive) { return $false }
    try {
        $answer = Read-Host $Prompt
        if ([string]::IsNullOrWhiteSpace($answer)) { return $true }
        return $answer -match '^(?i:y|yes)$'
    } catch {
        return $false
    }
}

function Find-Python {
    $candidates = @(
        @("py", @("-3.12")),
        @("py", @("-3.11")),
        @("py", @("-3.10")),
        @("python3.12", @()),
        @("python3.11", @()),
        @("python3.10", @()),
        @("python3", @()),
        @("python", @())
    )
    foreach ($c in $candidates) {
        $cmd = Get-Command $c[0] -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        $args = @($c[1]) + @("-c", "import sys; print(sys.version_info >= (3,10))")
        try {
            $out = & $cmd.Source @args 2>$null
            if ($LASTEXITCODE -eq 0 -and "$out".Trim() -eq "True") {
                return @{ Cmd = $cmd.Source; Prefix = @($c[1]) }
            }
        } catch { }
    }
    return $null
}

function Invoke-Py {
    param($Py, [string[]]$PyArgs)
    & $Py.Cmd @($Py.Prefix) @PyArgs
}

$ScriptDir = $PSScriptRoot
if (-not $ScriptDir) { $ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path }
Set-Location -LiteralPath $ScriptDir

# Support configurable HermesHome via parameter or environment variable
$HermesHomeParam = $PSScriptParameters['HermesHome']
$HermesHome = if ($HermesHomeParam) { $HermesHomeParam } else { $env:HERMES_HOME or "$env:HOME\.hermes" }

Write-Host ""
Write-Host "opencode-python 專用設置" -ForegroundColor Cyan
Write-Host "專案目錄：$ScriptDir"
Write-Host ""

# ---------------------------------------------------------------------------
# 1) Python
# ---------------------------------------------------------------------------
Write-Step "檢查 Python（建議 3.11+，最低 3.10）..."
$Py = Find-Python
if (-not $Py) {
    Write-Fail "找不到 Python 3.10+。請先安裝 Python，或安裝 uv 後重試。"
    exit 1
}
$ver = (Invoke-Py $Py @("--version") 2>&1 | Select-Object -First 1)
Write-Ok "使用 Python：$ver ($($Py.Cmd) $($Py.Prefix -join ' '))"

# ---------------------------------------------------------------------------
# 2) venv
# ---------------------------------------------------------------------------
$VenvDir = Join-Path $ScriptDir "venv"
if ((Test-Path -LiteralPath $VenvDir) -and $Recreate) {
    Write-Step "移除舊 venv（-Recreate）..."
    Remove-Item -LiteralPath $VenvDir -Recurse -Force
}

if (-not (Test-Path -LiteralPath $VenvDir)) {
    Write-Step "建立虛擬環境（venv）..."
    Invoke-Py $Py @("-m", "venv", "venv")
    if ($LASTEXITCODE -ne 0) { Write-Fail "建立 venv 失敗"; exit 1 }
    Write-Ok "已建立 venv/"
} else {
    Write-Ok "沿用既有 venv/"
}

$VenvPy = Join-Path $VenvDir "Scripts/python.exe"
if (-not (Test-Path -LiteralPath $VenvPy)) { $VenvPy = Join-Path $VenvDir "bin/python" }
if (-not (Test-Path -LiteralPath $VenvPy)) { Write-Fail "找不到 venv Python：$VenvPy"; exit 1 }

# ---------------------------------------------------------------------------
# 3) 安裝本專案
# ---------------------------------------------------------------------------
Write-Step "安裝 opencode-python（editable）..."
& $VenvPy -m pip install --upgrade pip setuptools wheel *> $null
if ($LASTEXITCODE -ne 0) { Add-Warning "pip/setuptools 更新失敗（可忽略）" }

& $VenvPy -m pip install -e ".[dev]" *> $null
if ($LASTEXITCODE -ne 0) {
    & $VenvPy -m pip install -e "." *> $null
}
if ($LASTEXITCODE -ne 0) {
    Write-Fail "專案安裝失敗"
    exit 1
}
Write-Ok "專案安裝完成"

# ---------------------------------------------------------------------------
# 4) 初始化 .opencode/.env
# ---------------------------------------------------------------------------
Write-Step "檢查 .opencode 設定..."
$OpDir = Join-Path $ScriptDir ".opencode"
New-Item -ItemType Directory -Path $OpDir -Force | Out-Null

# Use configurable HermesHome for .env location
$EnvFile = Join-Path $HermesHome ".env"
$EnvExample = Join-Path $HermesHome ".env.example"
$JsoncFile = Join-Path $OpDir "opencode.jsonc"
$JsoncExample = Join-Path $OpDir "opencode.jsonc.example"

$EnvDir = Split-Path -Path $EnvFile
if (-not (Test-Path -LiteralPath $EnvDir)) { New-Item -ItemType Directory -Path $EnvDir -Force | Out-Null }

if (-not (Test-Path -LiteralPath $EnvExample)) {
    $envTemplate = @'
# Private credentials for this portable OpenCode install.
# Keep .env untracked and restrict access to your user account.
# Qwen2API / OpenAI-compatible chat proxy:
OPENCODE_PROXY_KEY=
# OpenCode Zen provider:
OPENCODE_ZEN_API_KEY=
# Optional embedding API used by the migrated LanceDB memory plugin.
MEMORY_EMBEDDING_API_KEY=
# Optional override; default is the existing shared LanceDB database.
# MEMORY_EMBEDDING_BASE_URL=https://your-embedding-service/v1
# MEMORY_EMBEDDING_MODEL=text-embedding-3-small
# Optional override; default is the existing shared LanceDB database.
# OPENCODE_MEMORY_DB_PATH=
@
    Set-Content -LiteralPath $EnvExample -Value $envTemplate -Encoding utf8
    Write-Ok "已建立 .opencode/.env.example"
}

if (-not (Test-Path -LiteralPath $EnvFile)) {
    Copy-Item -LiteralPath $EnvExample -Destination $EnvFile
    Write-Ok "已建立 .opencode/.env（請填入金鑰） - 路徑：$EnvFile"
} else {
    Write-Ok ".opencode/.env 已存在（未覆蓋） - 路徑：$EnvFile"
}

if (-not (Test-Path -LiteralPath $JsoncFile) -and (Test-Path -LiteralPath $JsoncExample)) {
    Copy-Item -LiteralPath $JsoncExample -Destination $JsoncFile
    Write-Ok "已建立 .opencode/opencode.jsonc（由範本）"
} elseif (Test-Path -LiteralPath $JsoncFile) {
    Write-Ok ".opencode/opencode.jsonc 已存在"
} else {
    Add-Warning "找不到 opencode.jsonc / 範本，請確認 .opencode 設定"
}

# ---------------------------------------------------------------------------
# 5) 健康檢查
# ---------------------------------------------------------------------------
Write-Step "執行設定檢查（config --validate）..."
& $VenvPy -m opencode_python.cli config --validate
if ($LASTEXITCODE -eq 0) {
    Write-Ok "設定檢查通過"
} else {
    Add-Warning "設定檢查有問題（可稍後修正 .opencode/.env 或 opencode.jsonc）"
}

if (-not $SkipDoctor) {
    if (Read-YesNo "要現在執行 doctor（會測試代理端點）嗎？ [Y/n]") {
        & $VenvPy -m opencode_python.cli doctor
        if ($LASTEXITCODE -ne 0) { Add-Warning "doctor 回報異常（通常是代理未啟動或金鑰未填）" }
    }
} else {
    Write-Step "已跳過 doctor（-SkipDoctor）"
}

# ---------------------------------------------------------------------------
# 完成
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "✓ opencode-python 設置完成" -ForegroundColor Green
Write-Host ""
Write-Host "下一步："
Write-Host "  1. 編輯金鑰：notepad .opencode\.env"
Write-Host "  2. 檢查設定：.\opencode-python.ps1 config --validate"
Write-Host "  3. 測試連線：.\opencode-python.ps1 doctor"
Write-Host "  4. 開始對話：.\opencode-python.ps1 repl"
Write-Host ""
Write-Host "常用指令："
Write-Host "  .\opencode-python.ps1 models"
Write-Host "  .\opencode-python.ps1 chat `"你好`""
Write-Host "  .\opencode-python.ps1 knowledge search <關鍵字>"
Write-Host ""
if ($script:Warnings.Count -gt 0) {
    Write-Host "注意：有 $($script:Warnings.Count) 個警告，請往上查看。" -ForegroundColor Yellow
}
