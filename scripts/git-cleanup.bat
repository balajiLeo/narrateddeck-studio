@echo off
cd /d "C:\Users\balaj\Projects\narrateddeck-studio"
git rm -q debug-espeak.wav apps/web/tsconfig.tsbuildinfo 2>nul
echo *.wav>> .gitignore
echo *.tsbuildinfo>> .gitignore
git add .gitignore
git -c user.name="Balaji Sampath" -c user.email="balaji.leo@gmail.com" commit -m "chore: remove stray debug artifacts from version control" > "%~dp0..\github-export-log.txt" 2>&1
git log --oneline >> "%~dp0..\github-export-log.txt" 2>&1
exit
