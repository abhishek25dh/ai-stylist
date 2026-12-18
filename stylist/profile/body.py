"""Body shape + build from a full-body, front-facing photo.

Step 1 (library): get a person silhouette and key points.
   - Preferred: MediaPipe Pose Landmarker (33 body landmarks + segmentation mask).
   - Fallback (no model file / no person found): OpenCV HOG person detector + GrabCut.
Step 2 (our feature engineering): measure silhouette widths at shoulder, waist and
   hip height; turn them into scale-free ratios.
Step 3 (our classifier): ratios -> body shape + build. Starts rule-based (standard
   body-shape definitions); once users correct their shape in the app, those
   corrections become labelled data for `train_body_classifier()` (Decision Tree).
"""
import base64
import json
import os

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
POSE_MODEL = os.path.join(ROOT, "models", "pose_landmarker_full.task")
BODY_CLF = os.path.join(ROOT, "instance", "body_classifier.joblib")

# MediaPipe landmark ids
L_SH, R_SH, L_HIP, R_HIP, NOSE, L_ANK, R_ANK = 11, 12, 23, 24, 0, 27, 28


# ---------------- Step 1: silhouette ----------------
LAST_POSE_ERROR = None  # why MediaPipe was skipped last time, shown in the analysis result


def _mediapipe(rgb):
    global LAST_POSE_ERROR
    LAST_POSE_ERROR = None
    if not os.path.exists(POSE_MODEL):
        LAST_POSE_ERROR = "pose model file missing (run scripts/setup_models.py)"
        return None
    try:
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision
        opts = vision.PoseLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=POSE_MODEL),
            running_mode=vision.RunningMode.IMAGE, output_segmentation_masks=True)
        with vision.PoseLandmarker.create_from_options(opts) as lm:
            res = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
        if not res.pose_landmarks:
            LAST_POSE_ERROR = "no person found by MediaPipe"
            return None
        h, w = rgb.shape[:2]
        pts = {i: (p.x * w, p.y * h, getattr(p, "visibility", 1.0)) for i, p in enumerate(res.pose_landmarks[0])}
        mask = (res.segmentation_masks[0].numpy_view().squeeze() > 0.5).astype(np.uint8)
        return dict(mask=mask, pts=pts, method="mediapipe_pose")
    except Exception as e:  # model/API problems -> fall back
        print("MediaPipe failed:", e)
        LAST_POSE_ERROR = f"MediaPipe failed: {e}"
        return None


def _opencv_fallback(bgr, face=None):
    h, w = bgr.shape[:2]
    hog = cv2.HOGDescriptor()
    hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    scale = 640 / max(h, w)
    small = cv2.resize(bgr, None, fx=scale, fy=scale) if scale < 1 else bgr
    s = scale if scale < 1 else 1.0
    rects, _ = hog.detectMultiScale(small, winStride=(8, 8), padding=(16, 16), scale=1.05)
    if face is not None:  # frame the body from the face: people are ~7.5 heads tall, ~2.5 heads wide
        fx, fy, fw, fh = face
        cx = fx + fw / 2
        x, y = int(cx - fw * 2.4), int(fy - fh * 0.4)
        rw, rh = int(fw * 4.8), int(h - y)
    elif len(rects):
        x, y, rw, rh = max(rects, key=lambda r: r[2] * r[3])
        x, y, rw, rh = [int(v / s) for v in (x, y, rw, rh)]
    else:  # assume the person stands in the middle of the photo
        x, y, rw, rh = int(w * 0.15), int(h * 0.02), int(w * 0.7), int(h * 0.96)
    x, y = max(1, x), max(1, y)
    rw, rh = max(10, rw), max(10, rh)
    rw, rh = min(rw, w - x - 1), min(rh, h - y - 1)
    gc_scale = 600 / max(h, w)
    sm = cv2.resize(bgr, None, fx=gc_scale, fy=gc_scale)
    rect = tuple(max(1, int(v * gc_scale)) for v in (x, y, rw, rh))
    mask = np.zeros(sm.shape[:2], np.uint8)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.setRNGSeed(0)  # GrabCut starts from random clusters: fix the seed so results repeat
    cv2.grabCut(sm, mask, rect, bgd, fgd, 5, cv2.GC_INIT_WITH_RECT)
    m = np.where((mask == 1) | (mask == 3), 1, 0).astype(np.uint8)
    m = cv2.resize(m, (w, h), interpolation=cv2.INTER_NEAREST)
    return dict(mask=m, pts=None, method="opencv_grabcut (approximate)")


# ---------------- Step 2: measurements ----------------
def _largest_run(row):
    """Width of the longest continuous run of 1s in a mask row (ignores separated arms)."""
    if row.max() == 0:
        return 0, 0, 0
    d = np.diff(np.concatenate([[0], row, [0]]))
    starts, ends = np.where(d == 1)[0], np.where(d == -1)[0]
    i = int(np.argmax(ends - starts))
    return int(ends[i] - starts[i]), int(starts[i]), int(ends[i])


def _band_width(mask, y0, y1, how):
    ys = range(max(0, int(y0)), min(mask.shape[0], int(y1) + 1))
    runs = [(_largest_run(mask[y])[0], y) for y in ys]
    runs = [r for r in runs if r[0] > 0]
    if not runs:
        return 0, int((y0 + y1) / 2)
    return (max if how == "max" else min)(runs)


def measure(seg):
    mask = seg["mask"]
    rows = np.where(mask.any(axis=1))[0]
    if len(rows) < 50:
        return None
    top, bottom = int(rows[0]), int(rows[-1])
    H = float(bottom - top)
    pts = seg["pts"]
    if pts:
        sh_y = (pts[L_SH][1] + pts[R_SH][1]) / 2
        hip_y = (pts[L_HIP][1] + pts[R_HIP][1]) / 2
        ank = [pts[i] for i in (L_ANK, R_ANK) if pts[i][2] > 0.3]
        if ank:
            H = max(H, max(a[1] for a in ank) - top)
        joint_sh = abs(pts[L_SH][0] - pts[R_SH][0])
    else:
        sh_y, hip_y, joint_sh = top + 0.19 * H, top + 0.52 * H, None
    torso = hip_y - sh_y
    shoulder, sh_row = _band_width(mask, sh_y + 0.03 * torso, sh_y + 0.12 * torso, "max")
    if joint_sh:  # landmarks sit at the joints; outer shoulder edge is ~1.2x wider
        shoulder = max(min(shoulder, joint_sh * 1.45), joint_sh * 1.15)
    waist, w_row = _band_width(mask, sh_y + 0.45 * torso, sh_y + 0.95 * torso, "min")  # wide band: skips a hand resting on the waist
    hip, h_row = _band_width(mask, hip_y - 0.05 * torso, hip_y + 0.2 * torso, "max")
    if min(shoulder, waist, hip) <= 0:
        return None
    return dict(height_px=int(H), shoulder_px=int(shoulder), waist_px=int(waist), hip_px=int(hip),
                rows=dict(shoulder=int(sh_row), waist=int(w_row), hip=int(h_row)),
                features=dict(shoulder_hip=round(float(shoulder / hip), 3), waist_hip=round(waist / hip, 3),
                              waist_shoulder=round(waist / shoulder, 3), waist_height=round(float(waist / H), 3),
                              hip_height=round(float(hip / H), 3)))


# ---------------- Step 3: classification ----------------
FEATURES = ["shoulder_hip", "waist_hip", "waist_shoulder", "waist_height", "hip_height"]


def rule_shape(f, gender):
    sh, wh = f["shoulder_hip"], f["waist_hip"]
    if gender == "Women":
        if wh >= 0.88 and f["waist_shoulder"] >= 0.85:
            return "apple"
        if sh < 0.95:
            return "pear"
        if sh > 1.12:
            return "inverted_triangle"
        if wh < 0.78:
            return "hourglass"
        return "rectangle"
    if wh >= 0.97:
        return "oval"
    if sh > 1.22:
        return "inverted_triangle"
    if sh < 1.04:
        return "triangle"
    return "rectangle"


def rule_build(f, gender):
    r = f["waist_height"]
    slim, heavy = (0.15, 0.22) if gender == "Women" else (0.16, 0.23)  # loose clothes add width
    return "slim" if r < slim else "heavy" if r > heavy else "average"


def classify(f, gender):
    shape, how = rule_shape(f, gender), "rules"
    if os.path.exists(BODY_CLF):
        try:
            import joblib
            clf = joblib.load(BODY_CLF)
            g = 1.0 if gender == "Women" else 0.0
            shape = clf.predict([[f[k] for k in FEATURES] + [g]])[0]
            how = "trained decision tree"
        except Exception:
            pass
    return shape, rule_build(f, gender), how


def train_body_classifier(samples, min_samples=30):
    """samples: list of (features dict, gender, corrected_shape). Returns a report or None."""
    if len(samples) < min_samples:
        return None
    import joblib
    from sklearn.model_selection import cross_val_score
    from sklearn.tree import DecisionTreeClassifier
    X = [[f[k] for k in FEATURES] + [1.0 if g == "Women" else 0.0] for f, g, _ in samples]
    y = [s for _, _, s in samples]
    clf = DecisionTreeClassifier(max_depth=4, random_state=0)
    cv = min(5, min(np.unique(y, return_counts=True)[1]))
    acc = float(np.mean(cross_val_score(clf, X, y, cv=cv))) if cv >= 2 else None
    clf.fit(X, y)
    os.makedirs(os.path.dirname(BODY_CLF), exist_ok=True)
    joblib.dump(clf, BODY_CLF)
    return dict(samples=len(y), cv_accuracy=acc)


def _annotate(bgr, m, method):
    vis = bgr.copy()
    w = vis.shape[1]
    for name, colour in (("shoulder", (60, 180, 255)), ("waist", (90, 220, 90)), ("hip", (255, 120, 60))):
        y = m["rows"][name]
        cv2.line(vis, (0, y), (w, y), colour, max(2, w // 300))
        cv2.putText(vis, f"{name}: {m[name + '_px']}px", (10, max(20, y - 8)), cv2.FONT_HERSHEY_SIMPLEX,
                    max(0.5, w / 1200), colour, max(1, w // 500), cv2.LINE_AA)
    scale = 520 / vis.shape[0]
    vis = cv2.resize(vis, None, fx=scale, fy=scale) if scale < 1 else vis
    ok, buf = cv2.imencode(".jpg", vis, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return "data:image/jpeg;base64," + base64.b64encode(buf).decode()


def analyze_body(bgr, gender, face=None):
    seg = _mediapipe(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)) or _opencv_fallback(bgr, face)
    m = measure(seg)
    if m is None:
        return dict(ok=False, reason="Couldn't find a full body. Use a front-facing, head-to-toe photo.")
    shape, build, how = classify(m["features"], gender)
    return dict(ok=True, body_shape=shape, build=build, classifier=how, silhouette_method=seg["method"],
                features=m["features"], measurements={k: m[k] for k in ("height_px", "shoulder_px", "waist_px", "hip_px")},
                annotated=_annotate(bgr, m, seg["method"]),
                **({"pose_error": LAST_POSE_ERROR} if LAST_POSE_ERROR else {}))
