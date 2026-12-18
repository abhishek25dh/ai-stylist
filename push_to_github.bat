@echo off
REM Pushes this project to a GitHub repo using YOUR git login. .env (your keys) is never uploaded.
cd /d "%~dp0"
where git >nul 2>nul || (echo Git is not installed. Get it from https://git-scm.com/download/win & pause & exit /b)
echo Create an EMPTY repo on github.com first (no README), then paste its URL here.
set /p REPO=Repo URL (e.g. https://github.com/yourname/ai-stylist.git):
if not exist .git git init
git add .
git commit -m "AI Personal Stylist - AIML mini project"
git branch -M main
git remote remove origin >nul 2>nul
git remote add origin %REPO%
git push -u origin main
echo.
echo Done. If a GitHub login window appeared, sign in there.
pause
