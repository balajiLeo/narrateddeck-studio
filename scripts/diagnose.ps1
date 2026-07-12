<# Prints the System Check report; -ExportZip writes a privacy-filtered bundle. #>
param([switch]$ExportZip)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$env:PYTHONPATH = "src"
& .\.venv\Scripts\python - @"
import json
from narrateddeck.infrastructure.system.diagnostics import collect_report
from narrateddeck.infrastructure.tts.registry import TtsRegistry
print(json.dumps(collect_report(TtsRegistry()).to_dict(), indent=2))
"@
if ($ExportZip) {
    $out = Join-Path $env:USERPROFILE "Desktop\narrateddeck-diagnostic.zip"
    & .\.venv\Scripts\python - @"
import json, platform, zipfile
from narrateddeck.infrastructure.system.diagnostics import collect_report
from narrateddeck.infrastructure.tts.registry import TtsRegistry
# Privacy: report contains NO scripts, recordings, deck contents or credentials.
with zipfile.ZipFile(r"$out", "w") as z:
    z.writestr("system-report.json", json.dumps(collect_report(TtsRegistry()).to_dict(), indent=2))
    z.writestr("platform.txt", platform.platform())
print(r"Diagnostic bundle: $out")
"@
}
