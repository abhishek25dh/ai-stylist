"""Expert styling knowledge written as scoring rules.

These rules are the *prior*: they give the model something sensible to learn
from before any real users have rated anything (the cold-start problem).
They also produce the human-readable "why this suits you" reasons.

Sources of the rules: standard colour-analysis guidance (warm / cool
undertones, contrast with skin depth) and common body-shape dressing advice
(balance proportions, add or remove visual volume). They are deliberately
simple; the ML model is what adapts them to real ratings.
"""
from .vocab import (WARM_COLOURS, COOL_COLOURS, NEUTRAL_COLOURS, DARK_COLOURS,
                    LIGHT_COLOURS, BRIGHT_COLOURS, colour_depth)

PRETTY_COLOUR = lambda c: c.replace("_", " ")


def colour_score(profile, colour):
    """How well a colour flatters the person's skin. Returns (score -1..1, reason)."""
    tone, depth = profile["undertone"], profile["skin_depth"]
    s, why = 0.0, None
    if colour in NEUTRAL_COLOURS:
        s += 0.15
    if tone == "warm":
        if colour in WARM_COLOURS and colour not in NEUTRAL_COLOURS:
            s += 0.6; why = f"{PRETTY_COLOUR(colour)} suits your warm undertone"
        elif colour in {"lavender", "pink", "light_blue", "purple"}:
            s -= 0.4
    elif tone == "cool":
        if colour in COOL_COLOURS and colour not in NEUTRAL_COLOURS:
            s += 0.6; why = f"{PRETTY_COLOUR(colour)} suits your cool undertone"
        elif colour in {"orange", "mustard", "rust", "yellow", "olive"}:
            s -= 0.4
    else:  # neutral wears most things
        s += 0.25
        if colour in {"teal", "maroon", "navy", "green", "pink"}:
            s += 0.2; why = f"{PRETTY_COLOUR(colour)} works well with a neutral undertone"

    # contrast with skin depth
    d = colour_depth(colour)
    if depth == "deep":
        if colour in BRIGHT_COLOURS or colour in {"white", "cream", "lavender", "pink", "light_blue"}:
            s += 0.3; why = why or f"{PRETTY_COLOUR(colour)} gives nice contrast with deeper skin"
        if colour in {"brown", "charcoal"}:
            s -= 0.2
    elif depth == "light":
        if colour in {"beige", "cream", "khaki"}:
            s -= 0.25  # washes light skin out
        if d in ("dark", "mid"):
            s += 0.15; why = why or f"{PRETTY_COLOUR(colour)} adds contrast to lighter skin"
    else:
        s += 0.05
    return max(-1.0, min(1.0, s)), why


def shape_score(profile, item):
    """Body shape + build vs. fit/pattern/colour placement. Returns (score -1..1, reason)."""
    shape, build, slot = profile["body_shape"], profile["build"], item["slot"]
    fit, pat, depth = item["fit"], item["pattern"], colour_depth(item["colour"])
    s, why = 0.0, None

    def add(v, r=None):
        nonlocal s, why
        s += v
        if r and v > 0 and why is None:
            why = r

    if shape == "pear" or shape == "triangle":  # wider hips: draw eye up
        if slot == "top" and (pat != "solid" or item["colour"] in BRIGHT_COLOURS):
            add(0.4, "a bright/patterned top balances wider hips")
        if slot == "bottom":
            if depth == "dark": add(0.3, "dark bottoms slim the hip line")
            if fit in ("a_line", "wide_leg", "straight", "flared"): add(0.3, "this cut balances your hips")
            if fit in ("skinny", "bodycon"): add(-0.4)
            if pat != "solid": add(-0.3)
        if slot == "onepiece" and fit in ("a_line", "flared"): add(0.4, "A-line/flared shapes flatter a pear shape")
    elif shape == "inverted_triangle":  # broad shoulders: add volume below
        if slot == "top":
            if depth == "dark" and pat == "solid": add(0.3, "a darker plain top softens broad shoulders")
            if pat == "horizontal_stripes": add(-0.4)
            if item["article"] == "blazer" and profile["gender"] == "Women": add(-0.2)
        if slot == "bottom":
            if fit in ("wide_leg", "flared", "a_line", "straight"): add(0.4, "volume below balances broad shoulders")
            if pat != "solid" or depth == "light": add(0.2)
        if slot == "onepiece" and fit in ("a_line", "flared"): add(0.3, "a flared hem balances your shoulders")
        if profile["gender"] == "Men" and slot == "top" and fit == "slim":
            add(0.3, "slim fits show off an athletic V-shape")
    elif shape == "hourglass":
        if fit in ("slim", "bodycon"): add(0.4, "fitted cuts follow your balanced curves")
        if fit in ("relaxed",): add(-0.3)
        if slot == "onepiece" and fit in ("bodycon", "a_line"): add(0.3, "defined waist suits an hourglass shape")
    elif shape == "rectangle":
        if slot == "top" and (pat != "solid" or item["article"] in ("blazer", "blouse_top", "casual_shirt")):
            add(0.3, "structure and pattern add shape to a straight frame")
        if fit in ("a_line", "flared", "wide_leg"): add(0.2, "this cut creates curves")
        if fit == "regular": add(0.1)
    elif shape in ("apple", "oval"):  # fuller middle
        if slot in ("top", "onepiece"):
            if fit in ("relaxed", "a_line", "regular", "straight"): add(0.3, "an easy fit through the middle is flattering")
            if fit in ("bodycon", "slim"): add(-0.4)
            if depth == "dark": add(0.2, "darker tops are slimming")
            if pat == "horizontal_stripes": add(-0.4)
            if pat == "vertical_stripes": add(0.3, "vertical stripes lengthen the torso")
        if slot == "bottom" and fit in ("straight", "slim", "regular"): add(0.2)
        if item["article"] in ("crop_top",): add(-0.6)

    # build
    if build == "slim":
        if pat == "horizontal_stripes" or item["article"] in ("blazer", "sweatshirt"):
            add(0.3, "layers/horizontal lines add presence to a slim build")
        if fit == "relaxed" and slot == "top": add(-0.1)
        if fit == "skinny": add(0.1)
    elif build == "heavy":
        if fit in ("skinny", "bodycon"): add(-0.5)
        if fit in ("slim",) and slot != "footwear": add(-0.2)
        if fit in ("regular", "straight", "relaxed", "a_line"): add(0.2, "a regular/straight fit sits comfortably")
        if pat == "horizontal_stripes": add(-0.3)
        if depth == "dark" and slot != "footwear": add(0.2, "dark solid colours are slimming")
    return max(-1.0, min(1.0, s)), why


def occasion_score(item, occasion):
    from .articles import ARTICLES
    occ = ARTICLES[item["article"]]["occasions"]
    if occasion in occ:
        return 1.0 if occ[0] == occasion else 0.7
    return -1.0


def rule_score(profile, item, occasion):
    """Combined expert score in 0..1 plus up to two reasons."""
    if item["gender"] != profile["gender"] and item["gender"] != "Unisex":
        return 0.0, []
    c, cwhy = colour_score(profile, item["colour"])
    if item["slot"] == "footwear":
        c *= 0.3  # shoe colour matters less for the face
    sh, swhy = shape_score(profile, item)
    o = occasion_score(item, occasion)
    raw = 0.40 * c + 0.40 * sh + 0.20 * o
    score = max(0.0, min(1.0, 0.5 + raw * 0.6))
    reasons = [r for r in (swhy, cwhy) if r]
    return score, reasons


def pair_harmony(top_colour, bottom_colour):
    """Rule prior for whether two garment colours go together (0..1)."""
    if top_colour == bottom_colour:
        return 0.35 if top_colour in ("black", "white", "navy", "cream") else 0.2
    a, b = top_colour in NEUTRAL_COLOURS, bottom_colour in NEUTRAL_COLOURS
    if a and b:
        return 0.75
    if a or b:
        return 0.85  # one statement colour + one neutral: the safest combo
    if colour_depth(top_colour) != colour_depth(bottom_colour):
        return 0.55
    return 0.3  # two loud colours
