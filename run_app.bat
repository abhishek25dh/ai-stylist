@echo off
REM First run: creates a virtual environment, installs packages, downloads the pose model. Later runs just start the app.
cd /d "%~dp0"
where python >nul 2>nul || (echo Python is not installed. Get Python 3.11 from https://www.python.org/downloads/ & pause & exit /b)
if not exist .venv (
  echo Setting up, this takes a few minutes the first time...
  python -m venv .venv
  .venv\Scripts\python -m pip install --upgrade pip
  .venv\Scripts\pip install -r requirements.txt
  .venv\Scripts\python scripts\setup_models.py
)
if not exist .env (
  copy .env.example .env >nul
  echo Created .env - open it in Notepad and paste your RUNWARE_API_KEY and SERPAPI_KEY, then run this again.
  notepad .env
)
.venv\Scripts\python app.py
pause
