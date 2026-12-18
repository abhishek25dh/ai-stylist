<p align="center"><img src="static/logo.svg" width="72" alt="Attyra logo"></p>

# Attyra: AI Personal Stylist

Upload a full-body photo. Attyra works out your **body shape, build, skin depth and undertone**, asks what the outfit is for, and recommends outfits with a **machine-learning model that keeps learning from your ratings and swaps**. You can try outfits on with AI (Runpod or Runware), swap any piece, search real products on Google Shopping, and save items to a wardrobe.

AIML mini project · Python · Flask · scikit-learn · OpenCV · MediaPipe

**Live app:** https://ai-stylist-8phn.onrender.com · **Full explanation for the viva:** [docs/Attyra_Explained.pdf](docs/Attyra_Explained.pdf)

> The live app is on Render's free plan: if nobody has opened it for 15 minutes, the first visit takes about a minute to wake it up.

---

## Download and run it on your computer

You need **Python 3.10 or 3.11** ([python.org/downloads](https://www.python.org/downloads/); on Windows tick "Add Python to PATH") and **Git** ([git-scm.com](https://git-scm.com/downloads)).

**1. Download the code**

```bash
git clone https://github.com/abhishek25dh/ai-stylist.git
cd ai-stylist
```

No Git? On the GitHub page click **Code → Download ZIP**, then unzip it.

**2. Start it**

* **Windows:** double-click **`run_app.bat`**.
* **Mac / Linux:** run `bash run_app.sh`.

The first run takes a few minutes: it makes a virtual environment, installs the packages, downloads the pose model (about 9 MB) and trains the models (about 20 s). The browser then opens **http://127.0.0.1:8000**. Later runs start in seconds. Stop it with **Ctrl + C**.

**3. Add your keys (optional)**

The first run creates a file called **`.env`**. The app works without any keys; keys only turn on the online extras. Open `.env` in Notepad, paste the keys you have after the `=`, save, and start the app again.

| Key in `.env` | What it turns on | Without it |
|---|---|---|
| `RUNPOD_API_KEY` | Virtual try-on with Runpod · P-Image Edit, the default (about 5 s, $0.01) | Runware is used, if set |
| `RUNWARE_API_KEY` | Virtual try-on with Runware · Pruna Try-On (about 10 s, $0.02); also the backup if Runpod fails | With neither key, the garments are shown instead |
| `SERPAPI_KEY` | Live Google Shopping search | The search box says it's off |
| `SERPER_API_KEY` | Backup live search through Serper.dev (2,500 free searches), used if SerpApi fails or runs out | SerpApi only |

`.env` is ignored by Git, so your keys never go to GitHub.

**Get the latest version later:** in the `ai-stylist` folder run `git pull`, then start the app again.

<details><summary>Manual setup (any system)</summary>

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/setup_models.py        # downloads the MediaPipe pose model (~9 MB)
cp .env.example .env                  # optional: put your keys in .env
python app.py                         # opens http://127.0.0.1:8000
```
</details>

**More real clothes (optional):** download the Kaggle *Fashion Product Images (Small)* dataset, then run
`python scripts/import_kaggle.py --styles styles.csv --images-dir images`. Delete `instance/model.joblib` and restart.
Without it, the app uses a bundled starter catalog of 511 drawn garments, so it works offline.

## Host it (from GitHub)

**Render** (free, already set up for this repo: every push to `main` redeploys the live app). To host your own copy: fork the repo, then on render.com choose New, then Blueprint, and pick the repo. `render.yaml` and the `Dockerfile` are already set up. Add `RUNPOD_API_KEY`, `RUNWARE_API_KEY`, `SERPAPI_KEY` and `SERPER_API_KEY` in the Render dashboard.
Render's free plan sleeps after 15 minutes with no visitors. The first visit after that takes about a minute to wake it, so open the link a minute before you need it.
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
Quick-question presets and filters (`stylist/questions.py`, keyword rules, not ML). TF-IDF search over the catalog. Live search through SerpApi: we don't scrape Google directly, because that breaks Google's terms and gets blocked. Live results are ranked by the same model. Try-on (Runpod · P-Image Edit or Runware · Pruna Try-On, the user picks; each is the other's backup) runs in a background thread. Google Shopping "Shop similar" links. SQLite logging (`stylist/feedback.py`).

---

## Viva guide: what is ours vs. libraries

| Part | Library / API | Our work |
|---|---|---|
| Body points & mask | MediaPipe | Measurements, ratios, shape/build classifier, correction-trained Decision Tree |
| Skin | OpenCV face detector | Skin mask, LAB conversion, K-Means, ITA + undertone classification |
| Recommendation | scikit-learn algorithms | Feature design, seed data, feedback-to-label design, training/comparison, outfit assembly |
| Try-on | Runpod and Runware APIs | Model comparison, prompt with garment colours, background job, fallback between the two |
| Product search | SerpApi, Serper | Turning results into items, ranking them with our model, fallback |

**Likely questions**
* *Why simulate seed data?* No public dataset links body shape and skin tone to clothes. Seed rules solve the cold start, and real feedback then moves the model away from them. You can see this in "RMSE on real feedback" and the training history.
* *Why cross features?* A linear model can't learn "olive suits warm undertones" from separate colour and undertone columns. The cross feature makes that one column.
* *Why RMSE?* The target is a number of stars, and RMSE punishes big mistakes more.
* *Limitations:* single 2-D photo, loose clothes and arms touching the body change the widths, and lighting shifts skin colour. Users can correct the profile, and those corrections improve the classifier.
