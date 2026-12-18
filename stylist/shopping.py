"""'Shop similar' links: a Google Shopping search built from the item's attributes (no API needed)."""
from urllib.parse import quote_plus

from .articles import PRETTY


def shop_query(item):
    words = [item["gender"].lower().rstrip("s") if item["gender"] in ("Men", "Women") else "",
             item["colour"].replace("_", " ")]
    if item["fit"] not in ("regular",) and item["slot"] != "footwear":
        words.append(item["fit"].replace("_", " ") + " fit")
    if item["pattern"] != "solid":
        words.append(item["pattern"].replace("_", " "))
    words.append(PRETTY.get(item["article"], item["article"]).lower())
    return " ".join(w for w in words if w)


def shop_url(item, country="in"):
    return f"https://www.google.com/search?tbm=shop&gl={country}&q={quote_plus(shop_query(item))}"
