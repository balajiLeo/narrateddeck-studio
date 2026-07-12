@echo off
rem Rebuilds the web UI and updates the installed app, then relaunches.
setlocal
set "SRC=%~dp0.."
set "DATA=%LOCALAPPDATA%\NarratedDeckStudio"
set "LOG=%SRC%\update-log.txt"
echo === NarratedDeck update %date% %time% === > "%LOG%"

echo [1/5] preparing build workspace >> "%LOG%"
robocopy "%SRC%\apps\web" "%DATA%\build\web" /MIR /NFL /NDL /NJH /NJS /XD node_modules dist tests >> "%LOG%" 2>&1

echo [2/5] building web UI (npm install + build) >> "%LOG%"
cd /d "%DATA%\build\web"
call npm install --no-audit --no-fund >> "%LOG%" 2>&1
call npm run build >> "%LOG%" 2>&1
if not exist "%DATA%\build\web\dist\index.html" (
  echo BUILD FAILED >> "%LOG%"
  exit /b 1
)
echo build ok >> "%LOG%"

echo [3/5] stopping server >> "%LOG%"
powershell -NoProfile -NonInteractive -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*narrateddeck.api.app*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >> "%LOG%" 2>&1

echo [4/5] syncing installed app >> "%LOG%"
robocopy "%SRC%" "%DATA%\app" /MIR /NFL /NDL /NJH /NJS /XD node_modules .git __pycache__ .mypy_cache generated probe-out /XF *.log launch-log-copy.txt update-log.txt >> "%LOG%" 2>&1
robocopy "%DATA%\build\web\dist" "%DATA%\app\apps\web\dist" /MIR /NFL /NDL /NJH /NJS >> "%LOG%" 2>&1
robocopy "%DATA%\build\web\dist" "%SRC%\apps\web\dist" /MIR /NFL /NDL /NJH /NJS >> "%LOG%" 2>&1

echo [5/5] relaunching >> "%LOG%"
wscript "%DATA%\app\scripts\launcher.vbs"
echo UPDATE DONE >> "%LOG%"
exit
