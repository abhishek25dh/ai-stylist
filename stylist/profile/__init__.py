import cv2

from .body import analyze_body
from .skin import analyze_skin


def load_image(path, max_side=1280):
    bgr = cv2.imread(path)
    if bgr is None:
        raise ValueError("Could not read the image")
    s = max_side / max(bgr.shape[:2])
    return cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else bgr


def analyze_photo(path, gender):
    bgr = load_image(path)
    skin = analyze_skin(bgr)
    body = analyze_body(bgr, gender, face=skin.get("face_box"))
    profile = dict(gender=gender,
                   body_shape=body.get("body_shape") or ("rectangle"),
                   build=body.get("build") or "average",
                   skin_depth=skin.get("skin_depth") or "medium",
                   undertone=skin.get("undertone") or "neutral")
    return dict(profile=profile, skin=skin, body=body)
