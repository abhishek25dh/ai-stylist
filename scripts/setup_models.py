"""Download the MediaPipe pose model used for body-shape measurement (~9 MB)."""
import os
import urllib.request

URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
       "pose_landmarker_full/float16/latest/pose_landmarker_full.task")
dst = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "pose_landmarker_full.task")
if os.path.exists(dst):
    print("Already there:", dst)
else:
    print("Downloading MediaPipe pose model...")
    urllib.request.urlretrieve(URL, dst)
    print("Saved", dst, os.path.getsize(dst) // 1024, "KB")
