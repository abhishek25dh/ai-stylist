"""Import the Kaggle "Fashion Product Images" dataset into the app's catalog.

1. Download from Kaggle: styles.csv plus either images.csv (image links) or the images/ folder
   (the "small" version of the dataset is enough).
2. Run:  python scripts/import_kaggle.py --styles path/to/styles.csv --images-csv path/to/images.csv
     or: python scripts/import_kaggle.py --styles path/to/styles.csv --images-dir path/to/images
3. Delete instance/model.joblib so the model retrains on the new catalog, then start the app.
"""
import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stylist.catalog import import_kaggle, DATA_DIR  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--styles", required=True)
ap.add_argument("--images-csv")
ap.add_argument("--images-dir")
ap.add_argument("--per-article", type=int, default=400)
a = ap.parse_args()
img_dir = None
if a.images_dir:
    img_dir = os.path.join(DATA_DIR, "kaggle_images")
    if os.path.abspath(a.images_dir) != os.path.abspath(img_dir):
        print("Linking images folder into data/kaggle_images ...")
        if not os.path.exists(img_dir):
            try:
                os.symlink(os.path.abspath(a.images_dir), img_dir)
            except OSError:
                shutil.copytree(a.images_dir, img_dir)
df = import_kaggle(a.styles, a.images_csv, img_dir, a.per_article)
print(df.groupby(["source", "gender", "slot"]).size())
print(f"Catalog now has {len(df)} items. Delete instance/model.joblib, then run: python app.py")
