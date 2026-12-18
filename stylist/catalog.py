"""Clothes catalog: build the starter catalog, import Kaggle, load and search."""
import os
import random
import re

import pandas as pd

from .articles import ARTICLES, ARTICLE_COLOURS, ARTICLE_PATTERNS, DEFAULT_PATTERNS, PRETTY
from .vocab import COLOURS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
CATALOG_CSV = os.path.join(DATA_DIR, "catalog.csv")
STARTER_IMG_DIR = os.path.join(ROOT, "static", "catalog")
COLUMNS = ["id", "name", "gender", "article", "slot", "colour", "fit", "pattern", "occasions",
           "image", "source"]


def item_name(colour, fit, pattern, article):
    parts = [colour.replace("_", " ").title()]
    if fit not in ("regular",):
        parts.append(fit.replace("_", "-").title() + " Fit" if fit in ("slim", "skinny", "relaxed", "straight")
                     else fit.replace("_", "-").title())
    if pattern != "solid":
        parts.append(pattern.replace("_", " ").title())
    parts.append(PRETTY[article])
    return " ".join(parts)


def build_starter_catalog(per_article=14, seed=7, draw=True):
    from .garment_art import draw_garment
    rnd = random.Random(seed)
    os.makedirs(STARTER_IMG_DIR, exist_ok=True)
    rows, n = [], 0
    for art, meta in ARTICLES.items():
        colours = ARTICLE_COLOURS.get(art, list(COLOURS))
        patterns = ARTICLE_PATTERNS.get(art, DEFAULT_PATTERNS)
        for g in meta["genders"]:
            seen = set()
            for _ in range(per_article * 3):
                if len(seen) >= per_article:
                    break
                c, f, p = rnd.choice(colours), rnd.choice(meta["fits"]), rnd.choice(patterns)
                if (c, f, p) in seen:
                    continue
                seen.add((c, f, p))
                n += 1
                iid = f"s{n:04d}"
                img_rel = f"catalog/{iid}.png"
                if draw:
                    draw_garment(meta["shape"], COLOURS[c], p, os.path.join(STARTER_IMG_DIR, f"{iid}.png"))
                rows.append(dict(id=iid, name=item_name(c, f, p, art), gender=g, article=art,
                                 slot=meta["slot"], colour=c, fit=f, pattern=p,
                                 occasions="|".join(meta["occasions"]), image=img_rel, source="starter"))
    df = pd.DataFrame(rows, columns=COLUMNS)
    os.makedirs(DATA_DIR, exist_ok=True)
    df.to_csv(CATALOG_CSV, index=False)
    return df


# ---------------- Kaggle "Fashion Product Images" importer ----------------
KAGGLE_ARTICLE_MAP = {
    "Tshirts": "tshirt", "Shirts": None, "Tops": "blouse_top", "Kurtas": "kurta", "Kurtis": "kurta",
    "Sweatshirts": "sweatshirt", "Blazers": "blazer", "Jeans": "jeans", "Trousers": "trousers",
    "Shorts": "shorts", "Track Pants": "track_pants", "Skirts": "skirt", "Palazzos": "palazzo",
    "Churidar": "churidar", "Dresses": "dress", "Jumpsuit": "jumpsuit", "Casual Shoes": "sneakers",
    "Sports Shoes": "sports_shoes", "Formal Shoes": "formal_shoes", "Heels": "heels",
    "Sandals": "sandals", "Flats": "sandals", "Flip Flops": None, "Capris": "trousers",
    "Leggings": "churidar", "Tunics": "kurta", "Waistcoat": "blazer", "Tracksuits": "track_pants",
}
KAGGLE_COLOUR_MAP = {
    "Black": "black", "White": "white", "Grey": "grey", "Grey Melange": "grey", "Charcoal": "charcoal",
    "Navy Blue": "navy", "Blue": "blue", "Turquoise Blue": "teal", "Teal": "teal", "Sea Green": "teal",
    "Green": "green", "Lime Green": "green", "Fluorescent Green": "green", "Olive": "olive",
    "Mustard": "mustard", "Yellow": "yellow", "Orange": "orange", "Rust": "rust", "Copper": "rust",
    "Red": "red", "Maroon": "maroon", "Burgundy": "maroon", "Wine": "maroon", "Magenta": "pink",
    "Pink": "pink", "Rose": "pink", "Peach": "pink", "Lavender": "lavender", "Mauve": "lavender",
    "Purple": "purple", "Brown": "brown", "Coffee Brown": "brown", "Mushroom Brown": "brown",
    "Tan": "khaki", "Khaki": "khaki", "Beige": "beige", "Nude": "beige", "Skin": "beige",
    "Cream": "cream", "Off White": "cream", "Taupe": "khaki", "Steel": "grey", "Silver": "grey",
}
USAGE_MAP = {"Casual": ["college", "date"], "Formal": ["interview"], "Ethnic": ["wedding"],
             "Sports": ["gym"], "Smart Casual": ["date", "college", "party"], "Party": ["party", "date"],
             "Travel": ["college"]}


def _fit_from_name(name, default):
    n = name.lower()
    for k, v in [("skinny", "skinny"), ("slim", "slim"), ("super slim", "skinny"), ("relaxed", "relaxed"),
                 ("loose", "relaxed"), ("oversized", "relaxed"), ("straight", "straight"),
                 ("wide", "wide_leg"), ("flare", "flared"), ("a-line", "a_line"), ("bodycon", "bodycon"),
                 ("regular", "regular")]:
        if k in n:
            return v
    return default


def _pattern_from_name(name):
    n = name.lower()
    if "check" in n: return "checks"
    if "stripe" in n: return "vertical_stripes" if any(k in n for k in ("shirt", "kurta", "dress")) else "horizontal_stripes"
    if "floral" in n: return "floral"
    if "print" in n or "graphic" in n: return "print"
    return "solid"


def import_kaggle(styles_csv, images_csv=None, images_dir=None, limit_per_article=400, merge_starter=True):
    """Convert Kaggle styles.csv (+ images.csv links or a local images folder) into our catalog."""
    st = pd.read_csv(styles_csv, on_bad_lines="skip")
    links = {}
    if images_csv and os.path.exists(images_csv):
        im = pd.read_csv(images_csv)
        links = {str(r["filename"]).split(".")[0]: r["link"] for _, r in im.iterrows()}
    rows = []
    counts = {}
    for _, r in st.iterrows():
        at = str(r.get("articleType", ""))
        if at not in KAGGLE_ARTICLE_MAP:
            continue
        name = str(r.get("productDisplayName", ""))
        art = KAGGLE_ARTICLE_MAP[at]
        if at == "Shirts":
            art = "formal_shirt" if str(r.get("usage")) == "Formal" else "casual_shirt"
        if art is None:
            continue
        gender = {"Men": "Men", "Boys": None, "Women": "Women", "Girls": None, "Unisex": "Unisex"}.get(r.get("gender"))
        if gender is None:
            continue
        colour = KAGGLE_COLOUR_MAP.get(str(r.get("baseColour")))
        if colour is None:
            continue
        key = (art, gender)
        if counts.get(key, 0) >= limit_per_article:
            continue
        iid = str(r["id"])
        image = None
        if images_dir and os.path.exists(os.path.join(images_dir, f"{iid}.jpg")):
            image = "kaggle_img/" + f"{iid}.jpg"
        elif iid in links and isinstance(links[iid], str) and links[iid].startswith("http"):
            image = links[iid]
        if image is None:
            continue
        meta = ARTICLES[art]
        occ = USAGE_MAP.get(str(r.get("usage")), meta["occasions"])
        occ = [o for o in occ if o in meta["occasions"]] or meta["occasions"]
        default_fit = next((f for f in ("regular", "straight") if f in meta["fits"]), meta["fits"][0])
        fit = _fit_from_name(name, default_fit)
        if fit not in meta["fits"]:
            fit = default_fit
        genders = ["Men", "Women"] if gender == "Unisex" else [gender]
        for g in genders:
            counts[(art, g)] = counts.get((art, g), 0) + 1
            rows.append(dict(id=f"k{iid}{g[0]}" if gender == "Unisex" else f"k{iid}", name=name,
                             gender=g, article=art, slot=meta["slot"], colour=colour, fit=fit,
                             pattern=_pattern_from_name(name), occasions="|".join(occ), image=image,
                             source="kaggle"))
    df = pd.DataFrame(rows, columns=COLUMNS)
    if merge_starter and os.path.exists(CATALOG_CSV):
        old = pd.read_csv(CATALOG_CSV)
        df = pd.concat([old[old.source == "starter"], df], ignore_index=True)
    df.to_csv(CATALOG_CSV, index=False)
    return df


class Catalog:
    def __init__(self, path=CATALOG_CSV):
        first = os.path.join(STARTER_IMG_DIR, "s0001.png")
        if not os.path.exists(path) or not os.path.exists(first):
            print("Drawing the starter catalog pictures (first run only)...")
            build_starter_catalog()  # same seed -> same items and ids every time
        self.df = pd.read_csv(path, dtype=str).fillna("")
        self.items = {r["id"]: r for r in self.df.to_dict("records")}
        for it in self.items.values():
            it["occasion_list"] = it["occasions"].split("|")
        # TF-IDF index for the local search box
        from sklearn.feature_extraction.text import TfidfVectorizer
        docs = [self._doc(it) for it in self.items.values()]
        self.ids = list(self.items)
        self.vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1)
        self.mat = self.vec.fit_transform(docs)

    @staticmethod
    def _doc(it):
        return " ".join([it["name"], it["article"].replace("_", " "), it["colour"].replace("_", " "),
                         it["fit"].replace("_", " "), it["pattern"].replace("_", " "), it["gender"],
                         it["slot"], it["occasions"].replace("|", " ")])

    def add_live(self, item):
        """Live shopping results are kept in memory so they can be swapped in, rated and tried on."""
        item["occasion_list"] = item["occasions"].split("|")
        self.items[item["id"]] = item
        return item

    def get(self, iid):
        return self.items.get(iid)

    def candidates(self, gender, occasion=None, slot=None):
        out = []
        for it in self.items.values():
            if it["gender"] != gender or it["source"] == "live":
                continue
            if slot and it["slot"] != slot:
                continue
            if occasion and occasion not in it["occasion_list"]:
                continue
            out.append(it)
        return out

    def search(self, query, gender=None, slot=None, k=12):
        q = re.sub(r"[^a-z0-9 ]", " ", query.lower())
        if not q.strip():
            return []
        sims = (self.mat @ self.vec.transform([q]).T).toarray().ravel()
        order = sims.argsort()[::-1]
        out = []
        for i in order:
            if sims[i] <= 0:
                break
            it = self.items[self.ids[i]]
            if gender and it["gender"] != gender:
                continue
            if slot and it["slot"] != slot:
                continue
            out.append(it)
            if len(out) >= k:
                break
        return out
