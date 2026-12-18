#!/usr/bin/env bash
# Attyra. First run: creates a virtual environment, installs packages, downloads the pose model. Later runs just start the app.
set -e
cd "$(dirname "$0")"
PY=$(command -v python3 || command -v python || true)
[ -z "$PY" ] && { echo "Python is not installed. Get Python 3.11 from https://www.python.org/downloads/"; exit 1; }
if [ ! -x .venv/bin/python ]; then
  echo "Setting up Attyra, this takes a few minutes the first time..."
  "$PY" -m venv .venv
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/pip install -r requirements.txt
  .venv/bin/python scripts/setup_models.py || echo "Pose model download failed; the OpenCV fallback will be used"
fi
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env. The app works without keys; to turn on try-on and live search, put your keys in .env and restart."
fi
echo "Starting Attyra at http://127.0.0.1:8000 (press Ctrl+C to stop)"
exec .venv/bin/python app.py
