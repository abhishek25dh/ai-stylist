"""Skin tone + undertone from a photo.

Pipeline (all our own code, OpenCV + scikit-learn):
 1. Detect the face with OpenCV's Haar cascade (pretrained detector).
 2. Keep only skin-coloured pixels of the face using a YCrCb skin mask.
 3. Convert pixels to CIE-LAB (perceptual colour space, separates lightness).
 4. K-Means clustering (unsupervised ML) finds the dominant skin colour.
 5. ITA angle (Individual Typology Angle, used in dermatology) gives skin depth.
 6. LAB hue angle (yellow vs. red balance) gives the undertone.
"""
import math

import cv2
import numpy as np
from sklearn.cluster import KMeans

_FACE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")


def _skin_ratio(bgr):
    ycc = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
    return float((cv2.inRange(ycc, (0, 133, 77), (255, 173, 127)) > 0).mean())


def detect_face(bgr):
    """Largest face that is really skin-coloured and in the upper part of the photo."""
    h, w = bgr.shape[:2]
    up = max(1.0, 900 / max(h, w))  # small photos: enlarge so the detector can see the face
    img = cv2.resize(bgr, None, fx=up, fy=up, interpolation=cv2.INTER_CUBIC) if up > 1 else bgr
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Plain greyscale first: on bright studio backgrounds, histogram equalisation washes the face out.
    # Equalised greyscale second: it helps dim or low-contrast photos.
    for g in (gray, cv2.equalizeHist(gray)):
        faces = _FACE.detectMultiScale(g, scaleFactor=1.08, minNeighbors=6,
                                       minSize=(max(30, img.shape[1] // 30),) * 2)
        good = []
        for (x, y, fw, fh) in faces:
            x, y, fw, fh = [int(v / up) for v in (x, y, fw, fh)]
            if y > h * 0.6 or fw > w * 0.45:
                continue
            if _skin_ratio(bgr[y:y + fh, x:x + fw]) < 0.3:
                continue
            good.append((x, y, fw, fh))
        if good:
            return max(good, key=lambda f: f[2] * f[3])
    return None


def skin_pixels(face_bgr):
    """Inner face region, YCrCb skin mask, drop shadows/highlights."""
    h, w = face_bgr.shape[:2]
    inner = face_bgr[int(h * 0.18):int(h * 0.92), int(w * 0.15):int(w * 0.85)]
    ycc = cv2.cvtColor(inner, cv2.COLOR_BGR2YCrCb)
    mask = cv2.inRange(ycc, (0, 133, 77), (255, 173, 127))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    px = inner[mask > 0]
    if len(px) < 50:  # mask too strict (unusual lighting): use the whole inner face
        px = inner.reshape(-1, 3)
    lum = px.mean(axis=1)
    lo, hi = np.percentile(lum, [8, 95])
    return px[(lum >= lo) & (lum <= hi)]


def bgr_to_lab(px):
    lab = cv2.cvtColor(px.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(float)
    lab[:, 0] = lab[:, 0] * 100.0 / 255.0   # L* 0..100
    lab[:, 1] -= 128.0                       # a*
    lab[:, 2] -= 128.0                       # b*
    return lab


def dominant_lab(px, k=3):
    lab = bgr_to_lab(px)
    if len(lab) > 6000:
        lab = lab[np.random.default_rng(0).choice(len(lab), 6000, replace=False)]
    km = KMeans(n_clusters=min(k, len(lab)), n_init=4, random_state=0).fit(lab)
    counts = np.bincount(km.labels_)
    order = counts.argsort()[::-1]
    return km.cluster_centers_[order[0]], (counts[order] / counts.sum()).round(3).tolist()


def lab_to_hex(L, a, b):
    arr = np.array([[[L * 255 / 100, a + 128, b + 128]]], dtype=np.uint8)
    bgr = cv2.cvtColor(arr, cv2.COLOR_LAB2BGR)[0, 0]
    return "#%02x%02x%02x" % (bgr[2], bgr[1], bgr[0])


def classify_lab(L, a, b):
    ita = math.degrees(math.atan2(L - 50.0, b if abs(b) > 1e-6 else 1e-6))
    # ITA classes: >55 very light, 41-55 light, 28-41 intermediate, 10-28 tan, -30-10 brown, <-30 dark
    if ita > 41:
        depth, ita_class = "light", "very light" if ita > 55 else "light"
    elif ita > 10:
        depth, ita_class = "medium", "intermediate" if ita > 28 else "tan"
    else:
        depth, ita_class = "deep", "brown" if ita > -30 else "dark"
    hue = math.degrees(math.atan2(b, a))  # higher = more yellow (warm), lower = more red/pink (cool)
    # typical facial skin hue angles are ~45-65 degrees; split that range in three
    if hue >= 58:
        undertone = "warm"
    elif hue <= 49:
        undertone = "cool"
    else:
        undertone = "neutral"
    return dict(ita=round(ita, 1), ita_class=ita_class, skin_depth=depth,
                hue_angle=round(hue, 1), undertone=undertone)


def analyze_skin(bgr):
    face = detect_face(bgr)
    if face is None:
        return dict(ok=False, reason="No face found. Use a clear, front-facing photo in daylight.")
    x, y, w, h = face
    px = skin_pixels(bgr[y:y + h, x:x + w])
    (L, a, b), props = dominant_lab(px)
    out = classify_lab(L, a, b)
    out.update(ok=True, method="haar+ycrcb+kmeans(LAB)", face_box=[int(x), int(y), int(w), int(h)],
               lab=[round(float(L), 1), round(float(a), 1), round(float(b), 1)], skin_hex=lab_to_hex(L, a, b),
               cluster_shares=props)
    return out
