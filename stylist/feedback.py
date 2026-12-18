"""SQLite store for everything users do: ratings, swaps, try-ons, shop clicks, profile corrections.

Each event is turned into a training label for the recommendation model:
  explicit:  star rating 1-5 (weight 1.0)
  implicit:  swapped-out item -> 2.0, swapped-in item -> 4.0,
             try-on clicked -> 4.0, shop link clicked -> 4.5 (weight 0.4 each)
"""
import json
import os
import sqlite3
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("STYLIST_DB", os.path.join(ROOT, "instance", "stylist.db"))

IMPLICIT = {"swap_out": 2.0, "swap_in": 4.0, "tryon": 4.0, "shop": 4.5}
IMPLICIT_WEIGHT = 0.4
_lock = threading.Lock()


def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.execute("""CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, uid TEXT, action TEXT, item_ids TEXT,
        rating REAL, occasion TEXT, profile TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS body_labels (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, uid TEXT, gender TEXT, features TEXT,
        predicted TEXT, corrected TEXT)""")
    return c


def log_event(uid, action, item_ids, profile, occasion, rating=None):
    with _lock, _conn() as c:
        c.execute("INSERT INTO events (ts, uid, action, item_ids, rating, occasion, profile) VALUES (?,?,?,?,?,?,?)",
                  (time.time(), uid, action, json.dumps(list(item_ids)), rating, occasion, json.dumps(profile)))


def log_body_label(uid, gender, features, predicted, corrected):
    with _lock, _conn() as c:
        c.execute("INSERT INTO body_labels (ts, uid, gender, features, predicted, corrected) VALUES (?,?,?,?,?,?)",
                  (time.time(), uid, gender, json.dumps(features), predicted, corrected))


def body_samples():
    with _conn() as c:
        rows = c.execute("SELECT features, gender, corrected FROM body_labels").fetchall()
    return [(json.loads(f), g, s) for f, g, s in rows]


def events(uid=None):
    q = "SELECT ts, uid, action, item_ids, rating, occasion, profile FROM events"
    args = ()
    if uid:
        q += " WHERE uid=?"
        args = (uid,)
    with _conn() as c:
        rows = c.execute(q + " ORDER BY id", args).fetchall()
    return [dict(ts=r[0], uid=r[1], action=r[2], item_ids=json.loads(r[3]), rating=r[4],
                 occasion=r[5], profile=json.loads(r[6])) for r in rows]


def count_events():
    with _conn() as c:
        return c.execute("SELECT COUNT(*) FROM events").fetchone()[0]


def training_rows():
    """Expand events into (profile, item_id, occasion, label, weight, kind) rows."""
    out = []
    for e in events():
        if e["action"] == "rate" and e["rating"] is not None:
            for iid in e["item_ids"]:
                out.append((e["profile"], iid, e["occasion"], float(e["rating"]), 1.0, "explicit"))
        elif e["action"] in IMPLICIT:
            for iid in e["item_ids"]:
                out.append((e["profile"], iid, e["occasion"], IMPLICIT[e["action"]], IMPLICIT_WEIGHT, "implicit"))
    return out
