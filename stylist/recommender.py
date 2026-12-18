"""The recommendation model: predicts how much a person will like an item for an occasion.

  rating = f(person features, item features, occasion)      (regression, 1-5 stars)

Features are one-hot categories plus *cross features* (e.g. "undertone=warm x colour=olive",
"body=pear x slot=bottom x fit=wide_leg") so even simple models can learn style rules.

Training data = seed ratings simulated from expert rules (cold start)
              + real feedback from the app (stars, swaps, try-ons, shop clicks).
Four models are trained and compared on a held-out test set; the best (lowest RMSE) is used.
"""
import json
import os
import random
import threading
import time

import joblib
import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.tree import DecisionTreeRegressor

from . import feedback
from .rules import rule_score, pair_harmony
from .vocab import BODY_SHAPES, BUILDS, SKIN_DEPTHS, UNDERTONES, OCCASIONS, NEUTRAL_COLOURS, colour_depth

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(ROOT, "instance", "model.joblib")
HISTORY_PATH = os.path.join(ROOT, "instance", "training_history.json")
REAL_WEIGHT = 3.0  # a real rating counts 3x a simulated seed rating


# ---------------- features ----------------
def features(profile, item, occasion):
    g, sh, b, d, u = profile["gender"], profile["body_shape"], profile["build"], profile["skin_depth"], profile["undertone"]
    col, art, slot, fit, pat = item["colour"], item["article"], item["slot"], item["fit"], item["pattern"]
    cd = colour_depth(col)
    in_occ = occasion in item["occasions"].split("|")
    return {
        "gender=" + g: 1, "shape=" + sh: 1, "build=" + b: 1, "skin=" + d: 1, "tone=" + u: 1, "occ=" + occasion: 1,
        "art=" + art: 1, "slot=" + slot: 1, "colour=" + col: 1, "cdepth=" + cd: 1, "fit=" + fit: 1, "pat=" + pat: 1,
        "occ_match": 1.0 if in_occ else 0.0,
        f"tone*colour={u}|{col}": 1, f"skin*colour={d}|{col}": 1, f"skin*cdepth={d}|{cd}": 1,
        f"shape*slot*fit={sh}|{slot}|{fit}": 1, f"shape*slot*pat={sh}|{slot}|{pat}": 1,
        f"shape*slot*cdepth={sh}|{slot}|{cd}": 1, f"build*fit={b}|{fit}": 1, f"build*pat={b}|{pat}": 1,
        f"build*cdepth={b}|{cd}": 1, f"occ*art={occasion}|{art}": 1, f"shape*art={sh}|{art}": 1,
    }


def random_profile(rnd, gender=None):
    g = gender or rnd.choice(["Men", "Women"])
    return dict(gender=g, body_shape=rnd.choice(BODY_SHAPES[g]), build=rnd.choice(BUILDS),
                skin_depth=rnd.choice(SKIN_DEPTHS), undertone=rnd.choice(UNDERTONES))


def seed_rows(catalog, n=5000, seed=1):
    """Simulated users rating items, labelled by the expert rules + noise (cold-start data)."""
    rnd = random.Random(seed)
    nprnd = np.random.default_rng(seed)
    by_gender = {g: catalog.candidates(g) for g in ("Men", "Women")}
    rows = []
    for _ in range(n):
        p = random_profile(rnd)
        occ = rnd.choice(OCCASIONS)
        pool = by_gender[p["gender"]]
        on = [it for it in pool if occ in it["occasion_list"]]
        it = rnd.choice(on if (on and rnd.random() < 0.85) else pool)
        s, _ = rule_score(p, it, occ)
        rating = float(np.clip(np.round((1 + 4 * s + nprnd.normal(0, 0.45)) * 2) / 2, 1, 5))
        rows.append((p, it["id"], occ, rating, 1.0, "seed"))
    return rows


# ---------------- training ----------------
def candidate_models():
    return {
        "Linear Regression (Ridge)": Ridge(alpha=1.0),
        "Decision Tree": DecisionTreeRegressor(max_depth=14, min_samples_leaf=3, random_state=0),
        "Random Forest": RandomForestRegressor(n_estimators=80, min_samples_leaf=2, n_jobs=-1, random_state=0),
        "KNN (k=15)": KNeighborsRegressor(n_neighbors=15, weights="distance", metric="cosine", algorithm="brute"),
    }


def _metrics(y, p):
    return dict(rmse=round(float(np.sqrt(mean_squared_error(y, p))), 3),
                mae=round(float(mean_absolute_error(y, p)), 3),
                like_accuracy=round(float(np.mean((np.array(y) >= 3.5) == (np.array(p) >= 3.5))), 3))


def train(catalog, n_seed=5000):
    rows = seed_rows(catalog, n_seed)
    real = [r for r in feedback.training_rows() if catalog.get(r[1])]
    rows += real
    X_dicts, y, w, kind = [], [], [], []
    for p, iid, occ, label, weight, k in rows:
        X_dicts.append(features(p, catalog.get(iid), occ))
        y.append(label)
        w.append(weight * (REAL_WEIGHT if k != "seed" else 1.0))
        kind.append(k)
    vec = DictVectorizer(sparse=True)
    X = vec.fit_transform(X_dicts)
    y, w, kind = np.array(y), np.array(w), np.array(kind)
    idx = np.arange(len(y))
    tr, te = train_test_split(idx, test_size=0.2, random_state=42)

    report, best_name, best_rmse = {}, None, 1e9
    fitted = {}
    for name, m in candidate_models().items():
        t0 = time.time()
        if isinstance(m, KNeighborsRegressor):
            m.fit(X[tr], y[tr])
        else:
            m.fit(X[tr], y[tr], sample_weight=w[tr])
        pred = m.predict(X[te])
        r = _metrics(y[te], pred)
        real_te = te[kind[te] != "seed"]
        if len(real_te) >= 10:
            r["rmse_real_feedback"] = _metrics(y[real_te], m.predict(X[real_te]))["rmse"]
        r["train_seconds"] = round(time.time() - t0, 2)
        report[name] = r
        fitted[name] = m
        if r["rmse"] < best_rmse:
            best_name, best_rmse = name, r["rmse"]

    best = fitted[best_name]
    # refit the winner on all data
    if isinstance(best, KNeighborsRegressor):
        best.fit(X, y)
    else:
        best.fit(X, y, sample_weight=w)

    importances = []
    if hasattr(best, "feature_importances_"):
        imp = best.feature_importances_
    elif hasattr(best, "coef_"):
        imp = np.abs(best.coef_)
    else:
        imp = None
    if imp is not None:
        names = vec.get_feature_names_out()
        importances = [(names[i], round(float(imp[i]), 4)) for i in np.argsort(imp)[::-1][:15]]

    info = dict(ts=time.time(), best_model=best_name, models=report, n_rows=len(y),
                n_seed=int((kind == "seed").sum()), n_explicit=int((kind == "explicit").sum()),
                n_implicit=int((kind == "implicit").sum()), n_features=len(vec.vocabulary_),
                top_features=importances, rating_hist=np.histogram(y, bins=[1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5.01])[0].tolist())
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    joblib.dump(dict(model=best, vec=vec, info=info), MODEL_PATH)
    hist = load_history()
    hist.append({k: info[k] for k in ("ts", "best_model", "n_rows", "n_seed", "n_explicit", "n_implicit")}
                | {"best_rmse": best_rmse})
    with open(HISTORY_PATH, "w") as f:
        json.dump(hist[-100:], f)
    return info


def load_history():
    if os.path.exists(HISTORY_PATH):
        with open(HISTORY_PATH) as f:
            return json.load(f)
    return []


# ---------------- inference ----------------
class Recommender:
    """Simple 3-step recommender:
      1. score every allowed item with the trained model (predicted stars),
      2. push down items this user swapped away or rated <= 2,
      3. build outfits (top+bottom+shoes or dress+shoes), score = 75% item stars + 25% colour match,
         and keep the best varied ones.
    """
    RETRAIN_EVERY = 10  # retrain after this many new feedback events

    def __init__(self, catalog):
        self.catalog = catalog
        self.lock = threading.Lock()
        self.training = False
        if not os.path.exists(MODEL_PATH):
            train(catalog)
        self.load()
        self.events_at_train = feedback.count_events()

    def load(self):
        b = joblib.load(MODEL_PATH)
        self.model, self.vec, self.info = b["model"], b["vec"], b["info"]

    def maybe_retrain(self, force=False):
        """Retrain in the background once enough new feedback has come in."""
        n = feedback.count_events()
        if self.training or (not force and n - self.events_at_train < self.RETRAIN_EVERY):
            return False
        self.training = True

        def job():
            try:
                train(self.catalog)
                with self.lock:
                    self.load()
                self.events_at_train = n
            finally:
                self.training = False
        threading.Thread(target=job, daemon=True).start()
        return True

    # step 1 ---------------------------------------------------------------
    def predict(self, profile, items, occasion):
        X = self.vec.transform([features(profile, it, occasion) for it in items])
        with self.lock:
            return np.clip(self.model.predict(X), 1, 5)

    def filter_items(self, items, filters):
        f = filters or {}
        ethnic = {"kurta", "anarkali", "churidar", "palazzo", "mojari"}
        out = []
        for it in items:
            if it["colour"] in (f.get("avoid_colours") or []):
                continue
            if f.get("solid_only") and it["pattern"] != "solid" and it["slot"] != "footwear":
                continue
            if f.get("style") == "ethnic" and it["slot"] != "footwear" and it["article"] not in ethnic:
                continue
            if f.get("style") == "western" and it["article"] in ethnic:
                continue
            out.append(it)
        return out

    def score_items(self, profile, occasion, uid=None, slot=None, filters=None):
        items = self.filter_items(self.catalog.candidates(profile["gender"], occasion, slot), filters)
        if not items:
            return []
        stars = self.predict(profile, items, occasion)
        # step 2: things you swapped away or disliked go down the list
        disliked = set()
        if uid:
            for e in feedback.events(uid):
                if e["action"] == "swap_out" or (e["action"] == "rate" and (e["rating"] or 5) <= 2):
                    disliked.update(e["item_ids"])
        out = []
        for it, p in zip(items, stars):
            score = float(p) - (1.0 if it["id"] in disliked else 0.0)
            out.append(dict(item=it, score=max(1.0, score), reasons=rule_score(profile, it, occasion)[1]))
        out.sort(key=lambda r: r["score"], reverse=True)
        return out

    # step 3 ---------------------------------------------------------------
    def outfit_score(self, parts):
        items = [p["item"] for p in parts]
        top = next((i for i in items if i["slot"] in ("top", "onepiece")), None)
        bottom = next((i for i in items if i["slot"] == "bottom"), None)
        shoe = next((i for i in items if i["slot"] == "footwear"), None)
        match = []
        if top and bottom:
            match.append(pair_harmony(top["colour"], bottom["colour"]))
        if shoe:
            match.append(0.9 if shoe["colour"] in NEUTRAL_COLOURS else 0.45)  # neutral shoes go with more
        colour_match = float(np.mean(match)) if match else 0.7
        stars = float(np.mean([p["score"] for p in parts]))
        return 0.75 * stars + 0.25 * (1 + 4 * colour_match), colour_match

    def recommend(self, profile, occasion, uid=None, filters=None, n=6):
        best = {s: self.score_items(profile, occasion, uid, s, filters) for s in ("top", "bottom", "onepiece", "footwear")}
        shoes = best["footwear"][:4]
        if not shoes:
            return []
        combos = [[t, b, f] for t in best["top"][:12] for b in best["bottom"][:10] for f in shoes]
        combos += [[o, f] for o in best["onepiece"][:8] for f in shoes]
        scored = sorted(((self.outfit_score(c), c) for c in combos), key=lambda x: x[0][0], reverse=True)
        chosen, used = [], {}
        for (score, colour_match), parts in scored:
            # variety: each top/bottom once, same shoe or same kind of top at most twice
            keys = []
            for p in parts:
                it = p["item"]
                if it["slot"] == "footwear":
                    keys.append((("shoe", it["id"]), 2))
                else:
                    keys.append((("item", it["id"]), 1))
                if it["slot"] in ("top", "onepiece"):
                    keys.append((("kind", it["article"] + it["pattern"]), 2))
            if any(used.get(k, 0) >= limit for k, limit in keys):
                continue
            for k, _ in keys:
                used[k] = used.get(k, 0) + 1
            reasons = list(dict.fromkeys(r for p in parts for r in p["reasons"]))[:3]
            chosen.append(dict(score=round(score, 2), compatibility=round(colour_match, 2), reasons=reasons,
                               items=[dict(id=p["item"]["id"], score=round(p["score"], 2)) for p in parts]))
            if len(chosen) >= n:
                break
        return chosen

    def alternatives(self, profile, occasion, outfit_ids, slot, uid=None, filters=None, k=8):
        """Other items for one slot, ranked by how good the whole outfit becomes."""
        current = [self.catalog.get(i) for i in outfit_ids if self.catalog.get(i)]
        others = [dict(item=i, score=3.5, reasons=[]) for i in current if i["slot"] != slot]
        ids = {i["id"] for i in current}
        res = []
        for s in self.score_items(profile, occasion, uid, slot, filters)[:40]:
            if s["item"]["id"] in ids:
                continue
            score, colour_match = self.outfit_score([s] + others)
            res.append(dict(id=s["item"]["id"], score=round(s["score"], 2), outfit_score=round(score, 2),
                            compatibility=round(colour_match, 2), reasons=s["reasons"][:2]))
        return sorted(res, key=lambda r: r["outfit_score"], reverse=True)[:k]
