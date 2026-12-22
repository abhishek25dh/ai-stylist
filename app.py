"""Attyra (AI Personal Stylist) - Flask web app.

Run:  python app.py      then open http://127.0.0.1:8000
"""
import os
import uuid

import cv2
from flask import Flask, jsonify, make_response, render_template, request, send_from_directory

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from stylist import feedback, live_search, tryon
from stylist.articles import PRETTY
from stylist.catalog import Catalog, DATA_DIR
from stylist.profile import analyze_photo, load_image
from stylist.profile.body import train_body_classifier
from stylist.questions import PRESETS, parse_question
from stylist.recommender import Recommender, load_history
from stylist.shopping import shop_url
from stylist.vocab import (BODY_SHAPES, BUILDS, COLOURS, OCCASION_LABELS, OCCASIONS, SKIN_DEPTHS,
                           UNDERTONES)

ROOT = os.path.dirname(os.path.abspath(__file__))
UPLOADS = os.path.join(ROOT, "instance", "uploads")
KAGGLE_IMG = os.path.join(DATA_DIR, "kaggle_images")
os.makedirs(UPLOADS, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024

print("Loading catalog and model (first run trains the models, ~20 s)...")
catalog = Catalog()
rec = Recommender(catalog)
print(f"Ready: {len(catalog.items)} catalog items, best model = {rec.info['best_model']}")

# Demo: a stock photo with its outfit and a ready-made try-on (static/demo). Its real products are added
# to the catalog so they can also be swapped, rated and tried on again.
DEMO_PATH = os.path.join(ROOT, "static", "demo", "demo.json")
DEMO = None
if os.path.exists(DEMO_PATH):
    import json
    with open(DEMO_PATH, encoding="utf-8") as f:
        DEMO = json.load(f)
    for it in DEMO.get("items", []):
        catalog.add_live({k: v for k, v in it.items() if k != "score"})


def uid():
    return request.cookies.get("uid") or "anon"


def item_json(iid, extra=None):
    it = catalog.get(iid)
    if not it:
        return None
    img = it["image"]
    if not img.startswith("http"):
        img = "/static/" + img if not img.startswith("kaggle_img/") else "/" + img
    d = dict(id=it["id"], name=it["name"], slot=it["slot"], article=PRETTY.get(it["article"], it["article"]),
             colour=it["colour"], colour_hex=COLOURS.get(it["colour"], "#999"), fit=it["fit"],
             pattern=it["pattern"], image=img, source=it["source"],
             shop_url=it.get("link") or shop_url(it), price=it.get("price", ""), store=it.get("store", ""))
    if extra:
        d.update(extra)
    return d


def clean_profile(p):
    g = p.get("gender") if p.get("gender") in BODY_SHAPES else "Women"
    shape = p.get("body_shape") if p.get("body_shape") in BODY_SHAPES[g] else BODY_SHAPES[g][0]
    return dict(gender=g, body_shape=shape,
                build=p.get("build") if p.get("build") in BUILDS else "average",
                skin_depth=p.get("skin_depth") if p.get("skin_depth") in SKIN_DEPTHS else "medium",
                undertone=p.get("undertone") if p.get("undertone") in UNDERTONES else "neutral")


def clean_occasion(o):
    return o if o in OCCASIONS else "college"


# ---------------- pages ----------------
@app.route("/")
def index():
    resp = make_response(render_template(
        "index.html", presets=PRESETS, occasions=OCCASION_LABELS, shapes=BODY_SHAPES, builds=BUILDS,
        depths=SKIN_DEPTHS, undertones=UNDERTONES, colours=COLOURS, tryon_enabled=tryon.enabled(), tryon_providers=tryon.available(), live_enabled=live_search.enabled()))
    if not request.cookies.get("uid"):
        resp.set_cookie("uid", uuid.uuid4().hex[:16], max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@app.route("/model")
def model_page():
    return render_template("model.html")


@app.route("/favicon.ico")
def favicon():
    return "", 204


@app.route("/kaggle_img/<path:name>")
def kaggle_img(name):
    return send_from_directory(KAGGLE_IMG, name)


# ---------------- API ----------------
@app.get("/api/demo")
def api_demo():
    if not DEMO:
        return jsonify(error="No demo here"), 404
    d = {k: v for k, v in DEMO.items() if k != "items"}
    d["outfit"] = dict(DEMO["outfit"], items=[item_json(i["id"], dict(score=i.get("score", 4.0)))
                                              for i in DEMO.get("items", []) if catalog.get(i["id"])])
    return jsonify(d)


@app.post("/api/analyze")
def api_analyze():
    f = request.files.get("photo")
    gender = request.form.get("gender", "Women")
    if not f:
        return jsonify(error="Please choose a photo"), 400
    photo_id = uuid.uuid4().hex[:12]
    raw = os.path.join(UPLOADS, photo_id + "_raw")
    f.save(raw)
    try:
        bgr = load_image(raw, max_side=1024)
    except ValueError:
        os.remove(raw)
        return jsonify(error="That file isn't an image we can read"), 400
    path = os.path.join(UPLOADS, photo_id + ".jpg")
    cv2.imwrite(path, bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
    os.remove(raw)
    if request.form.get("analyse") == "0":  # try-on only needs the server to have a copy: skip the slow analysis
        return jsonify(photo_id=photo_id)
    res = analyze_photo(path, gender)
    res["photo_id"] = photo_id
    return jsonify(res)


@app.post("/api/profile/correct")
def api_correct():
    d = request.get_json(force=True)
    feats, pred, corr = d.get("features"), d.get("predicted_shape"), d.get("corrected_shape")
    gender = d.get("gender", "Women")
    if feats and corr and corr in BODY_SHAPES.get(gender, []):
        feedback.log_body_label(uid(), gender, feats, pred, corr)
        report = train_body_classifier(feedback.body_samples())
        return jsonify(ok=True, body_classifier=report)
    return jsonify(ok=True)


@app.post("/api/question")
def api_question():
    return jsonify(parse_question(request.get_json(force=True).get("text", "")))


@app.post("/api/recommend")
def api_recommend():
    d = request.get_json(force=True)
    profile, occasion = clean_profile(d.get("profile", {})), clean_occasion(d.get("occasion"))
    outfits = rec.recommend(profile, occasion, uid(), d.get("filters") or {}, n=int(d.get("n", 6)))
    for o in outfits:
        o["items"] = [item_json(i["id"], dict(score=i["score"])) for i in o["items"]]
    return jsonify(outfits=outfits, model=rec.info["best_model"], profile=profile, occasion=occasion)


@app.post("/api/alternatives")
def api_alternatives():
    d = request.get_json(force=True)
    profile, occasion = clean_profile(d.get("profile", {})), clean_occasion(d.get("occasion"))
    alts = rec.alternatives(profile, occasion, d.get("outfit_ids", []), d.get("slot", "top"), uid(),
                            d.get("filters") or {})
    return jsonify(alternatives=[item_json(a["id"], a) for a in alts])


@app.get("/api/search")
def api_search():
    res = catalog.search(request.args.get("q", ""), request.args.get("gender") or None,
                         request.args.get("slot") or None)
    return jsonify(results=[item_json(it["id"]) for it in res])


@app.get("/api/live_search")
def api_live_search():
    q = request.args.get("q", "").strip()
    if len(q) < 2:
        return jsonify(results=[])
    try:
        items = live_search.search(q, request.args.get("gender", "Women"), only=request.args.get("provider"))
    except Exception as e:
        return jsonify(error=str(e)), 400
    slot = request.args.get("slot")
    items = [catalog.add_live(it) for it in items]
    items = [it for it in items if not slot or it["slot"] == slot]
    profile = clean_profile(request.args)
    occasion = clean_occasion(request.args.get("occasion"))
    stars = rec.predict(profile, items, occasion) if items else []
    out = [item_json(it["id"], dict(score=round(float(p), 2))) for it, p in zip(items, stars)]
    out.sort(key=lambda r: r["score"], reverse=True)  # best match for you first
    return jsonify(results=out, provider=live_search.LAST.get("provider"), skipped=live_search.LAST.get("skipped", []))


@app.get("/api/status")
def api_status():
    """Which services have a key set (names only, never the keys)."""
    return jsonify(tryon=tryon.available(), live_search=live_search.available())


@app.post("/api/event")
def api_event():
    d = request.get_json(force=True)
    action = d.get("action")
    if action not in ("rate", "swap_out", "swap_in", "tryon", "shop"):
        return jsonify(error="unknown action"), 400
    ids = [i for i in d.get("item_ids", []) if catalog.get(i)]
    rating = d.get("rating")
    if action == "rate":
        try:
            rating = max(1.0, min(5.0, float(rating)))
        except (TypeError, ValueError):
            return jsonify(error="rating must be 1-5"), 400
    feedback.log_event(uid(), action, ids, clean_profile(d.get("profile", {})),
                       clean_occasion(d.get("occasion")), rating)
    started = rec.maybe_retrain()
    return jsonify(ok=True, retraining=started or rec.training, total_events=feedback.count_events())


def restore_live_items(items):
    """Live shopping items only live in memory, so a restarted server forgets them. The page sends the
    ones it uses (from the wardrobe or history) and they are added back. Only web images are accepted."""
    from stylist.articles import ARTICLES
    raw_article = {v: k for k, v in PRETTY.items()}
    for d in items or []:
        if not isinstance(d, dict):
            continue
        iid, img = str(d.get("id", "")), str(d.get("image", ""))
        if catalog.get(iid) or not iid.startswith("w") or not img.startswith(("http://", "https://")):
            continue
        art = raw_article.get(d.get("article"), d.get("article"))
        if art not in ARTICLES:
            continue
        meta = ARTICLES[art]
        catalog.add_live(dict(
            id=iid[:40], name=str(d.get("name", ""))[:200], gender=d.get("gender") or "Women", article=art,
            slot=meta["slot"], colour=d.get("colour") if d.get("colour") in COLOURS else "grey",
            fit=d.get("fit") if d.get("fit") in meta["fits"] else meta["fits"][0],
            pattern=str(d.get("pattern") or "solid")[:30], occasions="|".join(meta["occasions"]),
            image=img, source="live", price=str(d.get("price", ""))[:40], store=str(d.get("store", ""))[:80],
            link=str(d.get("shop_url", "")) if str(d.get("shop_url", "")).startswith("http") else ""))


@app.post("/api/tryon")
def api_tryon():
    if not tryon.enabled():
        return jsonify(error="Try-on is off: add RUNPOD_API_KEY or RUNWARE_API_KEY and restart"), 400
    d = request.get_json(force=True)
    restore_live_items(d.get("items"))
    photo = os.path.join(UPLOADS, os.path.basename(d.get("photo_id", "")) + ".jpg")
    if not os.path.exists(photo):
        return jsonify(error="Upload your photo first"), 400
    srcs = []
    for iid in d.get("item_ids", []):
        it = catalog.get(iid)
        # Drawn starter shoes confuse the try-on model (they come out as a band at the waist); skip them
        if it and it.get("source") == "starter" and it.get("slot") == "footwear":
            continue
        if it:
            img = it["image"]
            src = (img if img.startswith("http") else
                   os.path.join(KAGGLE_IMG, img.split("/", 1)[1]) if img.startswith("kaggle_img/") else img)
            desc = f'{it["colour"].replace("_", " ")} {PRETTY.get(it["article"], it["article"]).lower()}'
            # Only Lite's fixed garment illustrations carry sleeve information.
            lite_types = {
                "0": "short-sleeved crew-neck T-shirt with hems above the elbows",
                "1": "long-sleeved crew-neck T-shirt with both sleeves covering the arms to the wrists, cuffs down",
                "2": "short-sleeved collared button-up shirt with hems above the elbows",
                "3": "long-sleeved collared button-up shirt with both sleeves down to the wrists, no rolling",
                "4": "formal button-up shirt with both sleeves down to the wrists",
            }
            if isinstance(iid, str) and iid.startswith("wpair3x"):
                codes = iid[7:].split("x")
                if len(codes) == 2 and codes[0] in lite_types and codes[1].isdigit():
                    expected = f"https://attyra-lite.vercel.app/assets/a{codes[0]}_{codes[1]}.png"
                    if src == expected:
                        desc = it["colour"].replace("_", " ") + " " + lite_types[codes[0]]
            srcs.append(dict(src=src, desc=desc))
    if not srcs:
        return jsonify(error="Nothing to try on in this outfit"), 400
    job = tryon.start(photo, srcs, os.path.join(ROOT, "static"), d.get("provider") or tryon.DEFAULT)
    feedback.log_event(uid(), "tryon", [i for i in d.get("item_ids", []) if catalog.get(i)],
                       clean_profile(d.get("profile", {})), clean_occasion(d.get("occasion")))
    return jsonify(job=job)


@app.get("/api/tryon/<job>")
def api_tryon_status(job):
    s = tryon.status(job)
    return (jsonify(s), 200) if s else (jsonify(error="no such job"), 404)


@app.get("/api/model_info")
def api_model_info():
    return jsonify(info=rec.info, history=load_history(), training=rec.training,
                   total_events=feedback.count_events(), body_labels=len(feedback.body_samples()),
                   catalog=dict(items=len(catalog.items),
                                sources=catalog.df["source"].value_counts().to_dict()))


@app.post("/api/retrain")
def api_retrain():
    return jsonify(started=rec.maybe_retrain(force=True))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    host = os.environ.get("HOST", "127.0.0.1")
    if host == "127.0.0.1" and not os.environ.get("NO_BROWSER"):
        import threading, webbrowser
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    app.run(host=host, port=port, debug=False, threaded=True)
