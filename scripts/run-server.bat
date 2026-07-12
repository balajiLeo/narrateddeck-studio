@echo off
rem Starts the NarratedDeck Studio server from the installed app location.
rem Invoked hidden by launcher.vbs; logs to %LOCALAPPDATA%\NarratedDeckStudio.
setlocal
set "REPO=%~dp0.."
set "DATA=%LOCALAPPDATA%\NarratedDeckStudio"
set "LOG=%DATA%\launch-log.txt"
mkdir "%DATA%" 2>nul
echo === NarratedDeck Studio launch %date% %time% === > "%LOG%"
set "VPY=%DATA%\venv\Scripts\python.exe"
if not exist "%VPY%" (
  echo venv missing - run install-app.bat first >> "%LOG%"
  exit /b 1
)
set "NDS_DATA_ROOT=%DATA%"
set "PYTHONPATH=%REPO%\src"
cd /d "%DATA%"
echo starting server on http://127.0.0.1:8471 >> "%LOG%"
"%VPY%" -m uvicorn --factory narrateddeck.api.app:create_app --host 127.0.0.1 --port 8471 >> "%LOG%" 2>&1
