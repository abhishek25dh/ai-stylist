FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python scripts/setup_models.py || echo "pose model download failed; OpenCV fallback will be used"
ENV HOST=0.0.0.0 NO_BROWSER=1 PORT=8000
EXPOSE 8000
# one worker: the model, try-on jobs and retraining live in memory
CMD gunicorn -w 1 --threads 8 -t 180 -b 0.0.0.0:${PORT} app:app
