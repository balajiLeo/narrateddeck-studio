@echo off
rem One-time install: copies NarratedDeck Studio to a permanent location,
rem prepares the runtime, and puts a "NarratedDeck Studio" shortcut on the
rem Desktop. After this, the product is a double-click experience.
setlocal
set "SRC=%~dp0.."
set "APPDIR=%LOCALAPPDATA%\NarratedDeckStudio\app"
set "DATA=%LOCALAPPDATA%\NarratedDeckStudio"
set "LOG=%DATA%\install-log.txt"
mkdir "%DATA%" 2>nul
echo === NarratedDeck Studio install %date% %time% === > "%LOG%"

echo Checking prerequisites (installed automatically if missing)...
echo [0/4] prerequisites >> "%LOG%"
where python >nul 2>&1 || py -3 -c "print(1)" >nul 2>&1 || (
  echo   installing Python via winget >> "%LOG%"
  winget install -e --id Python.Python.3.12 --scope user --silent --accept-source-agreements --accept-package-agreements >> "%LOG%" 2>&1
)
where node >nul 2>&1 || (
  echo   installing Node.js LTS via winget >> "%LOG%"
  winget install -e --id OpenJS.NodeJS.LTS --silent --accept-source-agreements --accept-package-agreements >> "%LOG%" 2>&1
)
where ffmpeg >nul 2>&1 || (
  echo   installing FFmpeg via winget >> "%LOG%"
  winget install -e --id Gyan.FFmpeg --silent --accept-source-agreements --accept-package-agreements >> "%LOG%" 2>&1
)
rem Refresh PATH additions made by winget for this session
set "PATH=%PATH%;%LOCALAPPDATA%\Programs\Python\Python312;%LOCALAPPDATA%\Programs\Python\Python312\Scripts;%ProgramFiles%\nodejs"

echo Building the user interface (first run only)...
if not exist "%SRC%\apps\web\dist\index.html" (
  echo [0.5/4] building web UI >> "%LOG%"
  robocopy "%SRC%\apps\web" "%DATA%\build\web" /MIR /NFL /NDL /NJH /NJS /XD node_modules dist tests >> "%LOG%" 2>&1
  cd /d "%DATA%\build\web"
  call npm install --no-audit --no-fund >> "%LOG%" 2>&1
  call npm run build >> "%LOG%" 2>&1
  robocopy "%DATA%\build\web\dist" "%SRC%\apps\web\dist" /MIR /NFL /NDL /NJH /NJS >> "%LOG%" 2>&1
  cd /d "%~dp0"
)
if not exist "%SRC%\apps\web\dist\index.html" (
  echo UI BUILD FAILED - see %LOG%
  pause
  exit /b 1
)

echo Copying application files... >> "%LOG%"
robocopy "%SRC%" "%APPDIR%" /MIR /NFL /NDL /NJH /NJS ^
  /XD node_modules .git __pycache__ .mypy_cache generated probe-out ^
  /XF *.log launch-log-copy.txt >> "%LOG%" 2>&1

rem Runtime venv (shared with dev launcher; created if missing)
set "PYEXE="
for %%V in (3.12 3.11 3.13) do (
  if not defined PYEXE (
    py -%%V -c "print(1)" >nul 2>&1 && set "PYEXE=py -%%V"
  )
)
if not defined PYEXE set "PYEXE=python"
if not exist "%DATA%\venv\Scripts\python.exe" (
  echo creating venv >> "%LOG%"
  %PYEXE% -m venv "%DATA%\venv" >> "%LOG%" 2>&1
)
"%DATA%\venv\Scripts\python.exe" -m pip install --quiet "fastapi>=0.115" "uvicorn>=0.32" "pydantic>=2.10" "pydantic-settings>=2.7" "sqlalchemy>=2.0.36" "lxml>=5.3" "numpy>=1.26" "keyring>=25" "espeakng-loader>=0.2.4" "python-multipart>=0.0.19" >> "%LOG%" 2>&1

echo Creating Desktop shortcut... >> "%LOG%"
powershell -NoProfile -NonInteractive -Command ^
  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\NarratedDeck Studio.lnk');" ^
  "$s.TargetPath='wscript.exe';" ^
  "$s.Arguments='\"'+$env:LOCALAPPDATA+'\NarratedDeckStudio\app\scripts\launcher.vbs\"';" ^
  "$s.WorkingDirectory=$env:LOCALAPPDATA+'\NarratedDeckStudio\app';" ^
  "$s.IconLocation='%%SystemRoot%%\System32\SpeechUXWiz.exe,0';" ^
  "$s.Description='NarratedDeck Studio - narrate your PowerPoint decks';" ^
  "$s.Save()" >> "%LOG%" 2>&1

echo Install finished. >> "%LOG%"
echo Done. Use the "NarratedDeck Studio" shortcut on your Desktop.
exit
