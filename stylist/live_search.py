"""Live product search: real Google Shopping results through SerpApi (SERPAPI_KEY) or Serper.dev
(SERPER_API_KEY). With both keys, SerpApi is tried first and Serper is the backup.

We don't scrape Google directly: that breaks Google's terms and gets blocked by CAPTCHAs.
SerpApi returns the same results as clean JSON. Each result is turned into a catalog-style item
(colour/article guessed from its title) so it can be swapped into an outfit, rated, and tried on.
"""
import hashlib
import os
import re

import requests

from .articles import ARTICLES

ENDPOINT = os.environ.get("SERPAPI_URL", "https://serpapi.com/search.json")
SERPER_ENDPOINT = os.environ.get("SERPER_URL", "https://google.serper.dev/shopping")

ARTICLE_WORDS = [  # checked in order: more specific first
    ("t-shirt", "tshirt"), ("tshirt", "tshirt"), ("tee", "tshirt"), ("polo", "polo"),
    ("formal shirt", "formal_shirt"), ("shirt", "casual_shirt"), ("crop top", "crop_top"),
    ("sweatshirt", "sweatshirt"), ("hoodie", "sweatshirt"), ("blazer", "blazer"), ("jacket", "blazer"),
    ("anarkali", "anarkali"), ("kurta", "kurta"), ("kurti", "kurta"), ("jumpsuit", "jumpsuit"),
    ("dress", "dress"), ("jeans", "jeans"), ("chino", "chinos"), ("trouser", "trousers"),
    ("pants", "trousers"), ("jogger", "track_pants"), ("track", "track_pants"), ("shorts", "shorts"),
    ("skirt", "skirt"), ("palazzo", "palazzo"), ("churidar", "churidar"), ("loafer", "loafers"),
    ("heel", "heels"), ("sandal", "sandals"), ("mojari", "mojari"), ("sports shoe", "sports_shoes"),
    ("running shoe", "sports_shoes"), ("sneaker", "sneakers"), ("formal shoe", "formal_shoes"),
    ("shoe", "sneakers"), ("top", "blouse_top"),
]
COLOUR_WORDS = [("light blue", "light_blue"), ("sky blue", "light_blue"), ("navy", "navy"), ("off white", "cream"),
                ("olive", "olive"), ("mustard", "mustard"), ("maroon", "maroon"), ("burgundy", "maroon"),
                ("lavender", "lavender"), ("charcoal", "charcoal"), ("beige", "beige"), ("cream", "cream"),
                ("khaki", "khaki"), ("teal", "teal"), ("rust", "rust"), ("black", "black"), ("white", "white"),
                ("grey", "grey"), ("gray", "grey"), ("blue", "blue"), ("green", "green"), ("yellow", "yellow"),
                ("orange", "orange"), ("red", "red"), ("pink", "pink"), ("purple", "purple"), ("brown", "brown")]


def enabled():
    return bool(os.environ.get("SERPAPI_KEY") or os.environ.get("SERPER_API_KEY"))


def _guess(title, words, default):
    t = title.lower()
    for w, v in words:
        if re.search(r"\b" + re.escape(w), t):
            return v
    return default


def to_item(r, gender):
    title = r.get("title", "")
    article = _guess(title, ARTICLE_WORDS, "casual_shirt")
    meta = ARTICLES[article]
    fit = next((f for f in meta["fits"] if f.replace("_", " ") in title.lower()), meta["fits"][0])
    pattern = ("checks" if "check" in title.lower() else "vertical_stripes" if "stripe" in title.lower()
               else "floral" if "floral" in title.lower() else "print" if "print" in title.lower() else "solid")
    link = r.get("product_link") or r.get("link") or ""
    iid = "w" + hashlib.md5((link or title).encode()).hexdigest()[:10]
    return dict(id=iid, name=title, gender=gender, article=article, slot=meta["slot"],
                colour=_guess(title, COLOUR_WORDS, "grey"), fit=fit, pattern=pattern,
                occasions="|".join(meta["occasions"]), image=r.get("thumbnail", ""), source="live",
                price=r.get("price", ""), store=r.get("source", ""), link=link)


def _serpapi(q, country):
    r = requests.get(ENDPOINT, timeout=25, params=dict(engine="google_shopping", q=q, gl=country, hl="en",
                                                       api_key=os.environ["SERPAPI_KEY"]))
    data = r.json()
    if data.get("error"):
        raise RuntimeError(data["error"])
    return data.get("shopping_results") or data.get("inline_shopping_results") or []


def _serper(q, country):
    r = requests.post(SERPER_ENDPOINT, timeout=25, json=dict(q=q, gl=country, hl="en"),
                      headers={"X-API-KEY": os.environ["SERPER_API_KEY"], "Content-Type": "application/json"})
    data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code >= 400:
        raise RuntimeError(data.get("message") or f"Serper HTTP {r.status_code}")
    # Serper names a few fields differently from SerpApi
    return [dict(x, thumbnail=x.get("imageUrl") or x.get("thumbnail"), product_link=x.get("link"))
            for x in data.get("shopping", [])]


PROVIDERS = (("serpapi", "SERPAPI_KEY", "_serpapi"), ("serper", "SERPER_API_KEY", "_serper"))
LAST = {}  # which service answered the last search, shown in the API reply


def available():
    return [name for name, key, _ in PROVIDERS if os.environ.get(key)]


def search(query, gender, country="in", n=20, only=None):
    if not enabled():
        raise RuntimeError("Live search is off: add SERPAPI_KEY or SERPER_API_KEY and restart")
    q = query if gender.lower() in query.lower() else f"{gender.lower()} {query}"
    providers = [(name, globals()[fn]) for name, key, fn in PROVIDERS
                 if os.environ.get(key) and (not only or name == only)]
    if not providers:
        raise RuntimeError(f"{only} has no key set")
    results, errors = [], []
    LAST.clear()
    for name, provider in providers:  # SerpApi first; Serper if SerpApi fails or finds nothing
        try:
            results = provider(q, country)
        except Exception as e:
            errors.append(f"{name}: {e}")
            continue
        if results:
            LAST.update(provider=name, skipped=errors)
            break
    if not results and errors:
        raise RuntimeError("; ".join(errors))
    return [to_item(x, gender) for x in results[:n] if x.get("thumbnail")]
