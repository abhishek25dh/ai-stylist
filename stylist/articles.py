"""Article types: which slot they fill, who wears them, which fits/occasions they suit.

`occasions` lists where an item is appropriate at all (hard filter);
how *well* it suits a person is decided by the rules + the trained model.
"""

ARTICLES = {
    # ---------- tops ----------
    "tshirt":        dict(slot="top", genders=["Men", "Women"], fits=["slim", "regular", "relaxed"],
                          occasions=["college", "date", "gym"], shape="tee"),
    "polo":          dict(slot="top", genders=["Men"], fits=["slim", "regular"],
                          occasions=["college", "date"], shape="tee"),
    "casual_shirt":  dict(slot="top", genders=["Men", "Women"], fits=["slim", "regular", "relaxed"],
                          occasions=["college", "date", "party"], shape="shirt"),
    "formal_shirt":  dict(slot="top", genders=["Men", "Women"], fits=["slim", "regular"],
                          occasions=["interview", "wedding"], shape="shirt"),
    "blouse_top":    dict(slot="top", genders=["Women"], fits=["regular", "relaxed", "slim"],
                          occasions=["college", "date", "party", "interview"], shape="blouse"),
    "crop_top":      dict(slot="top", genders=["Women"], fits=["slim", "regular"],
                          occasions=["college", "party", "date"], shape="crop"),
    "kurta":         dict(slot="top", genders=["Men", "Women"], fits=["regular", "straight", "a_line"],
                          occasions=["wedding", "college", "date"], shape="kurta"),
    "sweatshirt":    dict(slot="top", genders=["Men", "Women"], fits=["regular", "relaxed"],
                          occasions=["college", "gym"], shape="tee"),
    "sports_tee":    dict(slot="top", genders=["Men", "Women"], fits=["slim", "regular"],
                          occasions=["gym"], shape="tee"),
    "blazer":        dict(slot="top", genders=["Men", "Women"], fits=["slim", "regular"],
                          occasions=["interview", "party", "wedding"], shape="blazer"),
    # ---------- bottoms ----------
    "jeans":         dict(slot="bottom", genders=["Men", "Women"], fits=["skinny", "slim", "straight", "wide_leg", "relaxed"],
                          occasions=["college", "date", "party"], shape="pants"),
    "chinos":        dict(slot="bottom", genders=["Men", "Women"], fits=["slim", "straight", "regular"],
                          occasions=["college", "date", "interview"], shape="pants"),
    "trousers":      dict(slot="bottom", genders=["Men", "Women"], fits=["slim", "straight", "wide_leg"],
                          occasions=["interview", "wedding", "party", "date"], shape="pants"),
    "shorts":        dict(slot="bottom", genders=["Men", "Women"], fits=["regular", "relaxed"],
                          occasions=["college", "gym"], shape="shorts"),
    "track_pants":   dict(slot="bottom", genders=["Men", "Women"], fits=["regular", "relaxed", "slim"],
                          occasions=["gym"], shape="pants"),
    "skirt":         dict(slot="bottom", genders=["Women"], fits=["a_line", "bodycon", "flared"],
                          occasions=["college", "party", "date"], shape="skirt"),
    "palazzo":       dict(slot="bottom", genders=["Women"], fits=["wide_leg"],
                          occasions=["wedding", "college"], shape="pants"),
    "churidar":      dict(slot="bottom", genders=["Men", "Women"], fits=["slim"],
                          occasions=["wedding"], shape="pants"),
    # ---------- one-piece ----------
    "dress":         dict(slot="onepiece", genders=["Women"], fits=["a_line", "bodycon", "flared", "relaxed"],
                          occasions=["party", "date", "college"], shape="dress"),
    "jumpsuit":      dict(slot="onepiece", genders=["Women"], fits=["regular", "wide_leg"],
                          occasions=["party", "date", "college"], shape="jumpsuit"),
    "anarkali":      dict(slot="onepiece", genders=["Women"], fits=["flared", "a_line"],
                          occasions=["wedding"], shape="dress"),
    # ---------- footwear ----------
    "sneakers":      dict(slot="footwear", genders=["Men", "Women"], fits=["regular"],
                          occasions=["college", "date", "party", "gym"], shape="sneaker"),
    "sports_shoes":  dict(slot="footwear", genders=["Men", "Women"], fits=["regular"],
                          occasions=["gym", "college"], shape="sneaker"),
    "formal_shoes":  dict(slot="footwear", genders=["Men", "Women"], fits=["regular"],
                          occasions=["interview", "wedding", "party"], shape="formal_shoe"),
    "loafers":       dict(slot="footwear", genders=["Men", "Women"], fits=["regular"],
                          occasions=["date", "party", "interview", "college"], shape="formal_shoe"),
    "heels":         dict(slot="footwear", genders=["Women"], fits=["regular"],
                          occasions=["party", "wedding", "date", "interview"], shape="heel"),
    "sandals":       dict(slot="footwear", genders=["Men", "Women"], fits=["regular"],
                          occasions=["college", "wedding", "date"], shape="sandal"),
    "mojari":        dict(slot="footwear", genders=["Men", "Women"], fits=["regular"],
                          occasions=["wedding"], shape="formal_shoe"),
}

# Colours that make sense per article (keeps the starter catalog realistic)
ARTICLE_COLOURS = {
    "formal_shirt": ["white", "light_blue", "pink", "lavender", "grey", "cream", "navy", "black"],
    "blazer": ["navy", "black", "charcoal", "grey", "beige", "maroon", "olive", "brown"],
    "jeans": ["blue", "navy", "black", "light_blue", "grey", "white"],
    "chinos": ["khaki", "beige", "olive", "navy", "black", "brown", "cream", "grey"],
    "trousers": ["black", "charcoal", "navy", "grey", "beige", "cream", "brown", "olive"],
    "track_pants": ["black", "navy", "grey", "charcoal", "olive"],
    "churidar": ["white", "cream", "beige", "black", "maroon"],
    "formal_shoes": ["black", "brown"],
    "loafers": ["brown", "black", "beige", "navy"],
    "sneakers": ["white", "black", "grey", "navy", "beige"],
    "sports_shoes": ["black", "grey", "white", "blue", "red"],
    "heels": ["black", "beige", "red", "pink", "white", "maroon"],
    "sandals": ["brown", "black", "beige", "white"],
    "mojari": ["maroon", "cream", "beige", "black", "mustard"],
}

ARTICLE_PATTERNS = {
    "formal_shirt": ["solid", "vertical_stripes", "checks"],
    "casual_shirt": ["solid", "checks", "print", "vertical_stripes", "floral"],
    "tshirt": ["solid", "horizontal_stripes", "print"],
    "polo": ["solid", "horizontal_stripes"],
    "blouse_top": ["solid", "floral", "print", "vertical_stripes"],
    "crop_top": ["solid", "print", "horizontal_stripes"],
    "kurta": ["solid", "print", "floral"],
    "dress": ["solid", "floral", "print", "vertical_stripes"],
    "skirt": ["solid", "floral", "print", "checks"],
    "anarkali": ["solid", "print", "floral"],
    "jumpsuit": ["solid", "print"],
}
DEFAULT_PATTERNS = ["solid"]

PRETTY = {
    "tshirt": "T-Shirt", "polo": "Polo T-Shirt", "casual_shirt": "Casual Shirt",
    "formal_shirt": "Formal Shirt", "blouse_top": "Top", "crop_top": "Crop Top", "kurta": "Kurta",
    "sweatshirt": "Sweatshirt", "sports_tee": "Sports T-Shirt", "blazer": "Blazer",
    "jeans": "Jeans", "chinos": "Chinos", "trousers": "Trousers", "shorts": "Shorts",
    "track_pants": "Track Pants", "skirt": "Skirt", "palazzo": "Palazzo", "churidar": "Churidar",
    "dress": "Dress", "jumpsuit": "Jumpsuit", "anarkali": "Anarkali Kurta",
    "sneakers": "Sneakers", "sports_shoes": "Sports Shoes", "formal_shoes": "Formal Shoes",
    "loafers": "Loafers", "heels": "Heels", "sandals": "Sandals", "mojari": "Mojari",
}
