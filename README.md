---
title: AI Personal Stylist
emoji: 👗
colorFrom: red
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
short_description: Body shape and skin tone outfit recommender
---

# AI Personal Stylist

Upload a full-body photo. The app works out your **body shape, build, skin depth and undertone**, asks what the outfit is for, and recommends outfits with a **machine-learning model that keeps learning from your ratings and swaps**. You can try outfits on (Runware), swap any piece, search real products on Google Shopping, and open "Shop similar" links.

AIML mini project · Python · Flask · scikit-learn · OpenCV · MediaPipe

---

## Run it on your computer

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/setup_models.py        # downloads the MediaPipe pose model (~9 MB)
cp .env.example .env                  # then put your keys in .env
python app.py                         # opens http://127.0.0.1:8000
```

The first start trains the models (about 20 s). Stop the app with Ctrl + C.

| Key in `.env` | What it turns on | Without it |
|---|---|---|
| `RUNWARE_API_KEY` | Virtual try-on (`prunaai:p-image@try-on`, about $0.03 a try-on) | The garments are shown instead |
| `SERPAPI_KEY` | Live Google Shopping search | The search box says it's off |

**More real clothes (optional):** download the Kaggle *Fashion Product Images (Small)* dataset, then run
`python scripts/import_kaggle.py --styles styles.csv --images-dir images`. Delete `instance/model.joblib` and restart.
Without it, the app uses a bundled starter catalog of 511 drawn garments, so it works offline.

## Host it (from GitHub)

**Render** (free): push this repo to GitHub, then on render.com choose New, then Blueprint, and pick the repo. `render.yaml` and the `Dockerfile` are already set up. Add `RUNWARE_API_KEY` and `SERPAPI_KEY` in the Render dashboard.
**Hugging Face Spaces** (free, recommended: 16 GB RAM, sleeps only after ~48 h idle): create a *Docker* Space and push this repo to it. The settings block at the top of this README configures the Space. Add `RUNWARE_API_KEY` and `SERPAPI_KEY` under the Space's *Settings → Variables and secrets* as **secrets**.
On free hosting the SQLite feedback database resets when the app redeploys. That's fine for a demo.

---

## How it works

```
photo ─► [1] body: MediaPipe pose + segmentation ─► our measurements ─► shape + build
      └► [2] skin: OpenCV face ─► skin pixels ─► K-Means in LAB ─► ITA depth + undertone
question ─► preset filters (occasion, style, colours to avoid)
profile + occasion + filters ─► [3] recommendation model ─► outfits ─► try-on / swap / rate / shop
                                        ▲                                      │
                                        └──────── retrains on feedback ◄───────┘
```

### 1. Body shape (`stylist/profile/body.py`)
* **Library:** MediaPipe Pose Landmarker gives 33 body points and a person mask. Without the model file it falls back to OpenCV GrabCut, framed from the face position.
* **Our feature engineering:** we measure the silhouette width at shoulder, waist and hip height, and make scale-free ratios: shoulder/hip, waist/hip, waist/shoulder, waist/height.
* **Our classifier:** the ratios go to a body shape (Women: hourglass, pear, inverted triangle, rectangle, apple. Men: inverted triangle, rectangle, triangle, oval) and a build (slim, average, heavy). It starts from standard body-shape definitions. When users correct their shape in the app, each correction is saved as a labelled example. After 30 of them, a **Decision Tree** is trained on them and replaces the rules.

### 2. Skin tone (`stylist/profile/skin.py`)
Haar-cascade face detection, then a YCrCb skin mask, then the pixels are converted to **CIE-LAB**. **K-Means clustering** (unsupervised ML) finds the dominant skin colour.
* **Depth** comes from the **ITA angle** = atan((L* − 50) / b*), a standard dermatology scale.
* **Undertone** comes from the LAB hue angle (more yellow means warm, more red/pink means cool).

### 3. Recommendation model (`stylist/recommender.py`): the core
* **Task:** regression. Predict the star rating (1–5) a person gives an item for an occasion.
* **Features:** one-hot person attributes (shape, build, skin, undertone, gender), item attributes (type, colour, fit, pattern), occasion, plus **cross features** like `undertone=warm × colour=olive` and `shape=pear × bottom × wide-leg` (938 features).
* **Cold start:** at first there are no users, so 5,000 seed ratings are simulated from expert styling rules (`stylist/rules.py`) plus noise.
* **Learning from users:** stars (weight 1.0), swapped-out item = 2★, swapped-in item = 4★, try-on = 4★, shop click = 4.5★ (implicit, weight 0.4). Real feedback counts 3× a seed row. The model retrains automatically after every 10 events.
* **Model comparison:** Linear Regression (Ridge), Decision Tree, Random Forest and KNN, on an 80/20 split. RMSE, MAE and "like accuracy" are shown on the **Model performance** page. The lowest RMSE wins.
* **Outfits:** outfit score = 75 % predicted stars + 25 % colour match. The best varied combinations are kept. Items you swapped away or rated ≤ 2 are pushed down.

### 4. App (`app.py`, `templates/`, `static/`)
Quick-question presets and filters (`stylist/questions.py`, keyword rules, not ML). TF-IDF search over the catalog. Live search through SerpApi: we don't scrape Google directly, because that breaks Google's terms and gets blocked. Live results are ranked by the same model. Runware try-on runs in a background thread. Google Shopping "Shop similar" links. SQLite logging (`stylist/feedback.py`).

---

## Viva guide: what is ours vs. libraries

| Part | Library / API | Our work |
|---|---|---|
| Body points & mask | MediaPipe | Measurements, ratios, shape/build classifier, correction-trained Decision Tree |
| Skin | OpenCV face detector | Skin mask, LAB conversion, K-Means, ITA + undertone classification |
| Recommendation | scikit-learn algorithms | Feature design, seed data, feedback-to-label design, training/comparison, outfit assembly |
| Try-on | Runware API | Request building, background job, fallback |
| Product search | SerpApi | Turning results into items, ranking them with our model |

**Likely questions**
* *Why simulate seed data?* No public dataset links body shape and skin tone to clothes. Seed rules solve the cold start, and real feedback then moves the model away from them. You can see this in "RMSE on real feedback" and the training history.
* *Why cross features?* A linear model can't learn "olive suits warm undertones" from separate colour and undertone columns. The cross feature makes that one column.
* *Why RMSE?* The target is a number of stars, and RMSE punishes big mistakes more.
* *Limitations:* single 2-D photo, loose clothes and arms touching the body change the widths, and lighting shifts skin colour. Users can correct the profile, and those corrections improve the classifier.
