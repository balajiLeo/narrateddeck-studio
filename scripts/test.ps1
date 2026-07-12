<# Runs the full local test suite (unit + integration + regression). #>
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$env:PYTHONPATH = "src;."
& .\.venv\Scripts\python -m pytest tests/unit tests/integration tests/regression `
    --cov=narrateddeck.domain --cov=narrateddeck.application --cov-report=term -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Push-Location apps\web
npm run typecheck
Pop-Location
Write-Host "To include PowerPoint COM tests on this machine: pytest -m com" -ForegroundColor Yellow
