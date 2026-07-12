<#
.SYNOPSIS
  NarratedDeck Studio developer setup. Idempotent: safe to run repeatedly.
#>
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$failures = @()

function Step($name, [scriptblock]$body) {
    Write-Host "==> $name" -ForegroundColor Cyan
    try { & $body; Write-Host "    OK" -ForegroundColor Green }
    catch { $script:failures += "$name -- $($_.Exception.Message)"; Write-Host "    FAILED: $_" -ForegroundColor Red }
}

Step "Check prerequisites" {
    $py = Get-Command python -ErrorAction SilentlyContinue
    if (-not $py) { throw "Python 3.11 not found. Install from https://python.org and re-run." }
    $ver = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
    if ([version]$ver -lt [version]"3.10") { throw "Python $ver found; 3.11 required." }
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw "Node.js LTS not found (needed for development only)." }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "Git not found." }
}

Step "Create virtual environment" {
    if (-not (Test-Path ".venv")) { python -m venv .venv }
}

Step "Install backend dependencies (pinned)" {
    & .\.venv\Scripts\python -m pip install --upgrade pip --quiet
    & .\.venv\Scripts\python -m pip install -e ".[dev,windows]" --quiet
}

Step "Install FFmpeg if missing" {
    if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
        winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
    }
}

Step "Install frontend dependencies" {
    Push-Location apps\web
    npm install --no-audit --no-fund
    Pop-Location
}

Step "Build frontend" {
    Push-Location apps\web
    npm run build
    Pop-Location
}

Step "Initialize database" {
    & .\.venv\Scripts\python -m alembic upgrade head
}

Step "Offer TTS model download" {
    Write-Host "    High-quality voice engines (Chatterbox ~3.2 GB, Kokoro ~330 MB) are optional."
    $answer = Read-Host "    Download them now? [y/N]"
    if ($answer -eq "y") {
        & .\.venv\Scripts\python -m pip install -e ".[tts]" --quiet
        & .\.venv\Scripts\python scripts\download_models.py
    } else { Write-Host "    Skipped. Run scripts\download_models.py any time." }
}

Step "Smoke test" {
    $env:PYTHONPATH = "src"
    & .\.venv\Scripts\python -m pytest tests/unit -q -x
}

Write-Host ""
if ($failures.Count -eq 0) {
    Write-Host "Setup complete. Launch with .\scripts\start.ps1" -ForegroundColor Green
} else {
    Write-Host "Setup finished with failures:" -ForegroundColor Red
    $failures | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    exit 1
}
