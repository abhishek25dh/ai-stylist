FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
 && (apt-get install -y --no-install-recommends libegl1 libgles2 || echo "EGL/GLES not installed") \
 && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces runs the container as user 1000; the app writes its database,
# trained model and catalog pictures inside its own folder, so that user must own it.
RUN useradd -m -u 1000 user
WORKDIR /app
RUN chown user:user /app
USER user
ENV PATH="/home/user/.local/bin:$PATH"

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt
COPY --chown=user . .
RUN python scripts/setup_models.py || echo "pose model download failed; OpenCV fallback will be used"
# Check MediaPipe really runs here; the build log shows the result
RUN python -c "import numpy as np, sys; sys.path.insert(0, '.'); from stylist.profile import body; body._mediapipe(np.zeros((256, 256, 3), np.uint8)); print('MediaPipe check:', body.LAST_POSE_ERROR or 'ok')" || echo "MediaPipe check could not run"
# Draw the catalog pictures and train the models now, so the first visitor doesn't wait
RUN NO_BROWSER=1 python -c "import app" || echo "pre-training skipped; it will run on first start"

ENV HOST=0.0.0.0 NO_BROWSER=1 PORT=7860
EXPOSE 7860
# one worker: the model, try-on jobs and retraining live in memory
CMD gunicorn -w 1 --threads 8 -t 180 -b 0.0.0.0:${PORT} app:app
