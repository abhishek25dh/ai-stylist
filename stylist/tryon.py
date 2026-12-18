"""Virtual try-on through Runware's REST API (runs in a background thread; the UI polls).

Docs: POST https://api.runware.ai/v1, header `Authorization: Bearer <key>`, body = list of tasks.
Model default: prunaai:p-image@try-on (person + several garments in one request).
Set RUNWARE_API_KEY (and optionally RUNWARE_MODEL) in .env.
"""
import base64
import mimetypes
import os
import threading
import time
import uuid

import requests

API_URL = os.environ.get("RUNWARE_API_URL", "https://api.runware.ai/v1")
_jobs = {}


def enabled():
    return bool(os.environ.get("RUNWARE_API_KEY"))


def _image_ref(src, static_dir):
    """URL stays a URL; local files are sent as data URIs."""
    if src.startswith("http://") or src.startswith("https://") or src.startswith("data:"):
        return src
    path = src if os.path.isabs(src) else os.path.join(static_dir, src)
    mime = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def _person_ref(path, max_side=1024):
    """Smaller JPEG of the person photo: less to upload, so the try-on comes back sooner."""
    import cv2
    img = cv2.imread(path)
    if img is None:
        return _image_ref(path, "")
    s = max_side / max(img.shape[:2])
    if s < 1:
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()


def _run(job_id, person_path, garment_srcs, static_dir):
    job = _jobs[job_id]
    try:
        refs = [{"image": _person_ref(person_path), "role": "person"}]
        refs += [{"image": _image_ref(g, static_dir), "role": "garment"} for g in garment_srcs]
        task = {
            "taskType": "imageInference",
            "taskUUID": str(uuid.uuid4()),
            "model": os.environ.get("RUNWARE_MODEL", "prunaai:p-image@try-on"),
            "inputs": {"referenceImages": refs},
        }
        if "p-image" in task["model"]:
            task["settings"] = {"turbo": True}
        r = requests.post(API_URL, json=[task], timeout=180,
                          headers={"Authorization": f"Bearer {os.environ['RUNWARE_API_KEY']}"})
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.status_code >= 400 or body.get("errors"):
            err = (body.get("errors") or [{}])[0]
            raise RuntimeError(err.get("message") or f"HTTP {r.status_code}: {r.text[:300]}")
        data = (body.get("data") or [{}])[0]
        url = data.get("imageURL") or data.get("imageDataURI")
        if not url and data.get("imageBase64Data"):
            url = "data:image/jpeg;base64," + data["imageBase64Data"]
        if not url:
            raise RuntimeError("Runware returned no image")
        job.update(status="done", image=url, cost=data.get("cost"))
    except Exception as e:
        job.update(status="error", error=str(e))
    job["seconds"] = round(time.time() - job["started"], 1)


def start(person_path, garment_srcs, static_dir):
    job_id = uuid.uuid4().hex[:12]
    _jobs[job_id] = dict(status="running", started=time.time())
    threading.Thread(target=_run, args=(job_id, person_path, garment_srcs, static_dir), daemon=True).start()
    return job_id


def status(job_id):
    j = _jobs.get(job_id)
    return {k: v for k, v in j.items() if k != "started"} if j else None
