<# Launches NarratedDeck Studio (backend + desktop window). #>
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
if (-not (Test-Path ".venv")) { Write-Error "Run .\scripts\setup.ps1 first."; exit 1 }
$env:PYTHONPATH = "src"
& .\.venv\Scripts\python apps\desktop\shell.py
