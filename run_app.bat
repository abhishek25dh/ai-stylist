@echo off
REM Attyra. First run: creates a virtual environment, installs packages, downloads the pose model. Later runs just start the app.
cd /d "%~dp0"
where python >nul 2>nul || (echo Python is not installed. Get Python 3.11 from https://www.python.org/downloads/ and tick "Add Python to PATH". & pause & exit /b)
if not exist .venv\Scripts\python.exe (
  echo Setting up Attyra, this takes a few minutes the first time...
  python -m venv .venv || (echo Could not create the virtual environment. & pause & exit /b)
  .venv\Scripts\python -m pip install --upgrade pip
  .venv\Scripts\pip install -r requirements.txt || (echo Installing packages failed. Check your internet and run this again. & pause & exit /b)
  .venv\Scripts\python scripts\setup_models.py
)
if not exist .env (
  copy .env.example .env >nul
  echo Created .env. The app works without keys; to turn on try-on and live search, open .env in Notepad, paste your keys and restart.
)
echo Starting Attyra at http://127.0.0.1:8000 (press Ctrl+C to stop)
.venv\Scripts\python app.py
pause
