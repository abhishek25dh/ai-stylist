"""Shared vocabulary: every attribute value used by the catalog, profile and model.

Keeping these in one place means the catalog builder, the Kaggle importer,
the styling rules and the ML feature encoder all speak the same language.
"""

GENDERS = ["Men", "Women"]

# Body shapes. Women use the classic five; men use four.
BODY_SHAPES = {
    "Women": ["hourglass", "pear", "inverted_triangle", "rectangle", "apple"],
    "Men": ["inverted_triangle", "rectangle", "triangle", "oval"],
}
ALL_SHAPES = sorted({s for v in BODY_SHAPES.values() for s in v})
BUILDS = ["slim", "average", "heavy"]
SKIN_DEPTHS = ["light", "medium", "deep"]
UNDERTONES = ["warm", "neutral", "cool"]

OCCASIONS = ["college", "party", "interview", "wedding", "date", "gym"]
OCCASION_LABELS = {
    "college": "College / casual",
    "party": "Party",
    "interview": "Interview / office",
    "wedding": "Wedding / festive",
    "date": "Date / dinner",
    "gym": "Gym / sports",
}

# Outfit slots. An outfit is top+bottom+footwear, or onepiece+footwear.
SLOTS = ["top", "bottom", "onepiece", "footwear"]

COLOURS = {
    # name: (hex, family flags)
    "black": "#1d1d1f", "white": "#f5f5f2", "grey": "#8e8e93", "charcoal": "#3a3a3c",
    "navy": "#1f2a4d", "blue": "#2f5fb3", "light_blue": "#9cc3e6", "teal": "#147a7a",
    "green": "#2e7d32", "olive": "#6b6b2a", "mustard": "#d4a017", "yellow": "#f2d13c",
    "orange": "#e07a2e", "rust": "#a4471f", "red": "#c62828", "maroon": "#6d1b2b",
    "pink": "#e88aa8", "lavender": "#b9a7d9", "purple": "#6a3d9a", "brown": "#6d4c33",
    "beige": "#d8c3a0", "cream": "#f1e6cc", "khaki": "#bba574",
}
NEUTRAL_COLOURS = {"black", "white", "grey", "charcoal", "navy", "beige", "cream", "khaki", "brown"}
WARM_COLOURS = {"olive", "mustard", "yellow", "orange", "rust", "red", "maroon", "brown", "beige",
                "cream", "khaki", "teal"}
COOL_COLOURS = {"navy", "blue", "light_blue", "pink", "lavender", "purple", "grey", "charcoal",
                "white", "black", "teal", "green", "maroon"}
DARK_COLOURS = {"black", "charcoal", "navy", "maroon", "brown", "olive", "purple", "green", "teal", "rust"}
LIGHT_COLOURS = {"white", "cream", "beige", "light_blue", "lavender", "pink", "yellow", "khaki"}
BRIGHT_COLOURS = {"red", "yellow", "orange", "pink", "blue", "mustard", "teal", "purple", "green"}

FITS = ["slim", "regular", "relaxed", "skinny", "straight", "wide_leg", "a_line", "bodycon", "flared"]
PATTERNS = ["solid", "vertical_stripes", "horizontal_stripes", "checks", "print", "floral"]


def colour_depth(colour):
    if colour in DARK_COLOURS:
        return "dark"
    if colour in LIGHT_COLOURS:
        return "light"
    return "mid"
