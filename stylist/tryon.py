"""Virtual try-on, run in a background thread while the page polls. Two providers:

  runpod  - Pruna P-Image Edit on Runpod (default): about 5 s and $0.01. A multi-image editor, so the
            prompt names each garment and its colour. POST https://api.runpod.ai/v2/p-image-edit/runsync.
            Key: RUNPOD_API_KEY.
  runware - Pruna p-image try-on on Runware: about 10 s and $0.02, a dedicated try-on model that stays
            closest to the product photo. POST https://api.runware.ai/v1. Key: RUNWARE_API_KEY.

If the chosen provider has no key, or fails, the other one is used.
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


RUNPOD_URL = os.environ.get("RUNPOD_TRYON_URL", "https://api.runpod.ai/v2/p-image-edit/runsync")
PROVIDERS = {"runpod": "RUNPOD_API_KEY", "runware": "RUNWARE_API_KEY"}
DEFAULT = "runpod"


def available():
    return [p for p, key in PROVIDERS.items() if os.environ.get(key)]


def enabled():
    return bool(available())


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


def _runware(person_path, garments, static_dir):
    refs = [{"image": _person_ref(person_path), "role": "person"}]
    refs += [{"image": _image_ref(g["src"], static_dir), "role": "garment"} for g in garments]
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
    return url, data.get("cost")


def runpod_prompt(garments):
    """e.g. 'Dress the person from image 1 in the maroon blazer from image 2 and the charcoal trousers from image 3'.
    Naming the colour matters: without it the editor may drift (charcoal trousers came out navy in tests)."""
    parts = [f"the {g['desc']} from image {i + 2}" for i, g in enumerate(garments)]
    wear = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return (f"Virtual try-on. Image 1 is the person. Dress the person from image 1 in {wear}. Keep the person's "
            "face, hair, body shape, pose, hands and the background exactly the same. Show the full body from head "
            "to feet. Match each garment's colour, fabric and details exactly. Realistic fit.")


def _runpod(person_path, garments, static_dir):
    images = [_person_ref(person_path)] + [_image_ref(g["src"], static_dir) for g in garments[:4]]
    r = requests.post(RUNPOD_URL, timeout=120,
                      headers={"Authorization": f"Bearer {os.environ['RUNPOD_API_KEY']}"},
                      json={"input": {"prompt": runpod_prompt(garments[:4]), "images": images,
                                      "aspect_ratio": "match_input_image", "seed": -1}})
    try:
        body = r.json()
    except ValueError:
        raise RuntimeError(f"Runpod HTTP {r.status_code}")
    out = body.get("output") if isinstance(body.get("output"), dict) else {}
    url = out.get("result")
    if r.status_code >= 400 or not url:
        raise RuntimeError(body.get("detail") or body.get("error") or f"Runpod status {body.get('status')}")
    return url, out.get("cost")


def _inline(url, max_side=900):
    """Fetch the result and send it to the page as a small JPEG data URI. The page keeps it in its history,
    so saved looks still show after the provider's link expires (and Runpod's links can't be copied by the page)."""
    if url.startswith("data:"):
        return url
    try:
        import cv2
        import numpy as np
        img = cv2.imdecode(np.frombuffer(requests.get(url, timeout=30).content, np.uint8), cv2.IMREAD_COLOR)
        s = max_side / max(img.shape[:2])
        if s < 1:
            img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()
    except Exception:
        return url


CALL = {"runpod": _runpod, "runware": _runware}
LABEL = {"runpod": "Runpod · P-Image Edit", "runware": "Runware · Pruna Try-On"}


def _run(job_id, person_path, garments, static_dir, provider):
    job = _jobs[job_id]
    order = [provider] + [p for p in available() if p != provider]
    errors = []
    for p in order:
        if p not in available():
            continue
        try:
            url, cost = CALL[p](person_path, garments, static_dir)
            url = _inline(url)
            job.update(status="done", image=url, cost=cost, provider=p, provider_label=LABEL[p],
                       fallback=p != provider, note="; ".join(errors))
            break
        except Exception as e:
            errors.append(f"{LABEL[p]}: {e}")
    else:
        job.update(status="error", error="; ".join(errors) or "No try-on provider is set up")
    job["seconds"] = round(time.time() - job["started"], 1)


def start(person_path, garments, static_dir, provider=DEFAULT):
    """garments: list of dict(src=image path or URL, desc='maroon blazer')."""
    provider = provider if provider in PROVIDERS else DEFAULT
    job_id = uuid.uuid4().hex[:12]
    _jobs[job_id] = dict(status="running", started=time.time(), provider=provider)
    threading.Thread(target=_run, args=(job_id, person_path, garments, static_dir, provider), daemon=True).start()
    return job_id


def status(job_id):
    j = _jobs.get(job_id)
    return {k: v for k, v in j.items() if k != "started"} if j else None
