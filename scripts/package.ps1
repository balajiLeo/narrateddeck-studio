<# Builds the Windows distributable: PyInstaller one-dir app + Inno Setup installer. #>
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
& .\.venv\Scripts\python -m pip install pyinstaller==6.11.1 --quiet
Push-Location apps\web; npm run build; Pop-Location
& .\.venv\Scripts\pyinstaller --noconfirm --name NarratedDeckStudio --windowed `
    --add-data "apps/web/dist;apps/web/dist" `
    --add-data "src/narrateddeck/infrastructure/powerpoint/assets;narrateddeck/infrastructure/powerpoint/assets" `
    --collect-all espeakng_loader `
    --paths src apps\desktop\shell.py
if (Get-Command iscc -ErrorAction SilentlyContinue) {
    iscc installer\narrateddeck.iss
    Write-Host "Installer written to installer\Output" -ForegroundColor Green
} else {
    Write-Host "Inno Setup (iscc) not found; built app is in dist\NarratedDeckStudio." -ForegroundColor Yellow
}
