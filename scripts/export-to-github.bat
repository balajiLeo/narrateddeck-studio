@echo off
rem Copies the project to a permanent dev location and prepares the first
rem git commit. After it finishes, add your GitHub remote and push:
rem     cd C:\Users\balaj\Projects\narrateddeck-studio
rem     git remote add origin https://github.com/<you>/narrateddeck-studio.git
rem     git push -u origin main
setlocal
set "SRC=%~dp0.."
set "DEST=C:\Users\balaj\Projects\narrateddeck-studio"
set "LOG=%SRC%\github-export-log.txt"
echo === GitHub export %date% %time% === > "%LOG%"

echo [1/3] copying project to %DEST% >> "%LOG%"
robocopy "%SRC%" "%DEST%" /E /NFL /NDL /NJH /NJS ^
  /XD node_modules .git __pycache__ .mypy_cache .pytest_cache .ruff_cache generated probe-out dist ^
  /XF *.log *.wav *.tsbuildinfo .coverage* launch-log-copy.txt update-log.txt engine-install-log.txt github-export-log.txt ^
     probe*.py probe*.bat debug_espeak.* debug-espeak.* copy_log.bat stop_server.bat dev-launch-windows.bat >> "%LOG%" 2>&1

echo [2/3] initializing git >> "%LOG%"
cd /d "%DEST%"
if not exist ".git" git init -b main >> "%LOG%" 2>&1
git add -A >> "%LOG%" 2>&1
git -c user.name="Balaji Sampath" -c user.email="balaji.leo@gmail.com" ^
  commit -m "feat: NarratedDeck Studio v0.1.0 - local narrated-presentation builder" >> "%LOG%" 2>&1

echo [3/3] done >> "%LOG%"
git log --oneline -1 >> "%LOG%" 2>&1
echo EXPORT DONE >> "%LOG%"
echo.
echo Project ready at %DEST%
echo Next: git remote add origin ^<your-repo-url^> ^&^& git push -u origin main
pause
