"""Quick questions -> pre-built filters. Plain keyword rules (not ML), so it's predictable."""
import re

PRESETS = [
    dict(id="college", label="Outfit for college", occasion="college", filters={}),
    dict(id="party", label="Party tonight", occasion="party", filters={}),
    dict(id="interview", label="Job interview", occasion="interview", filters={"solid_only": True}),
    dict(id="wedding", label="Wedding / festival", occasion="wedding", filters={"style": "ethnic"}),
    dict(id="date", label="Dinner date", occasion="date", filters={}),
    dict(id="gym", label="Gym / sports", occasion="gym", filters={}),
]

KEYWORDS = {
    "college": ["college", "class", "campus", "casual", "daily", "everyday", "university", "lecture"],
    "party": ["party", "club", "night out", "birthday", "celebration"],
    "interview": ["interview", "office", "formal", "work", "meeting", "presentation", "job"],
    "wedding": ["wedding", "festival", "diwali", "puja", "ethnic", "traditional", "sangeet", "haldi", "eid"],
    "date": ["date", "dinner", "restaurant", "romantic"],
    "gym": ["gym", "workout", "run", "running", "sports", "yoga", "football", "cricket"],
}
COLOUR_WORDS = ["black", "white", "grey", "navy", "blue", "red", "maroon", "pink", "green", "olive",
                "yellow", "mustard", "orange", "brown", "beige", "cream", "purple", "lavender", "teal"]


def parse_question(text):
    t = text.lower()
    occasion = None
    for occ, words in KEYWORDS.items():
        if any(re.search(r"\b" + re.escape(w) + r"\b", t) for w in words):
            occasion = occ
            break
    filters = {}
    if re.search(r"\b(no|avoid|not|without|hate)\b", t):
        m = re.findall(r"\b(?:no|avoid|not|without|hate)\s+(\w+)", t)
        avoid = [c for c in m if c in COLOUR_WORDS]
        if avoid:
            filters["avoid_colours"] = avoid
    if any(w in t for w in ("plain", "solid", "simple", "minimal")):
        filters["solid_only"] = True
    if any(w in t for w in ("ethnic", "traditional", "kurta", "indian")):
        filters["style"] = "ethnic"
    elif any(w in t for w in ("western", "jeans", "dress")):
        filters["style"] = "western"
    preset = next((p for p in PRESETS if p["occasion"] == occasion), None)
    if preset:
        filters = {**preset["filters"], **filters}
    return dict(occasion=occasion or "college", filters=filters, matched=bool(occasion))
