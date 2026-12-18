"""Draws simple flat-lay garment pictures for the starter catalog (no internet needed).

Real product photos come in when you import the Kaggle dataset; these
drawings just let the app run and be tested straight away.
"""
from PIL import Image, ImageDraw, ImageFilter

S = 320  # canvas size


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _shade(rgb, f):
    return tuple(max(0, min(255, int(c * f))) for c in rgb)


def _shape_polys(shape):
    """Return list of polygons (and ellipses) making the garment silhouette."""
    P = []
    if shape in ("tee", "shirt", "blouse", "crop", "blazer"):
        body_bottom = 210 if shape == "crop" else 285
        P.append([(95, 60), (130, 45), (190, 45), (225, 60), (285, 110), (255, 145), (225, 125),
                  (225, body_bottom), (95, body_bottom), (95, 125), (65, 145), (35, 110)])
    elif shape == "kurta":
        P.append([(100, 40), (135, 30), (185, 30), (220, 40), (280, 95), (255, 125), (225, 105),
                  (235, 300), (85, 300), (95, 105), (65, 125), (40, 95)])
    elif shape == "pants":
        P.append([(100, 30), (220, 30), (235, 300), (175, 300), (160, 110), (145, 300), (85, 300)])
    elif shape == "shorts":
        P.append([(95, 70), (225, 70), (245, 220), (170, 230), (160, 140), (150, 230), (75, 220)])
    elif shape == "skirt":
        P.append([(115, 50), (205, 50), (260, 270), (60, 270)])
    elif shape == "dress":
        P.append([(120, 30), (140, 25), (180, 25), (200, 30), (215, 70), (205, 130), (265, 300),
                  (55, 300), (115, 130), (105, 70)])
    elif shape == "jumpsuit":
        P.append([(120, 30), (200, 30), (215, 80), (205, 150), (230, 300), (172, 300), (160, 185),
                  (148, 300), (90, 300), (115, 150), (105, 80)])
    elif shape == "sneaker":
        P.append([(40, 200), (60, 150), (120, 140), (160, 110), (205, 115), (250, 165), (285, 185),
                  (285, 225), (40, 225)])
    elif shape == "formal_shoe":
        P.append([(40, 210), (55, 175), (130, 165), (175, 140), (215, 145), (260, 180), (285, 200),
                  (280, 222), (40, 222)])
    elif shape == "heel":
        P.append([(50, 230), (60, 160), (90, 140), (150, 175), (230, 200), (270, 215), (270, 232),
                  (215, 232), (90, 200), (80, 280), (68, 280)])
    elif shape == "sandal":
        P.append([(40, 215), (285, 215), (285, 232), (40, 232)])
        P.append([(90, 215), (120, 165), (150, 165), (130, 215)])
        P.append([(170, 215), (200, 170), (230, 170), (215, 215)])
    return P


def _pattern_layer(pattern, base, accent):
    layer = Image.new("RGB", (S, S), base)
    d = ImageDraw.Draw(layer)
    if pattern == "vertical_stripes":
        for x in range(0, S, 22):
            d.rectangle([x, 0, x + 7, S], fill=accent)
    elif pattern == "horizontal_stripes":
        for y in range(0, S, 24):
            d.rectangle([0, y, S, y + 9], fill=accent)
    elif pattern == "checks":
        for x in range(0, S, 30):
            d.rectangle([x, 0, x + 9, S], fill=accent)
        for y in range(0, S, 30):
            d.rectangle([0, y, S, y + 9], fill=accent)
    elif pattern == "print":
        for i, y in enumerate(range(10, S, 34)):
            for x in range(10 + (i % 2) * 17, S, 34):
                d.rectangle([x, y, x + 10, y + 10], fill=accent)
    elif pattern == "floral":
        for i, y in enumerate(range(15, S, 40)):
            for x in range(15 + (i % 2) * 20, S, 40):
                for dx, dy in ((0, -6), (6, 0), (0, 6), (-6, 0)):
                    d.ellipse([x + dx - 5, y + dy - 5, x + dx + 5, y + dy + 5], fill=accent)
                d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(250, 230, 120))
    return layer


def draw_garment(shape, colour_hex, pattern, path):
    base = _hex(colour_hex)
    lum = sum(base) / 3
    accent = _shade(base, 0.55) if lum > 120 else tuple(min(255, c + 90) for c in base)
    img = Image.new("RGB", (S, S), (246, 244, 240))
    mask = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(mask)
    for poly in _shape_polys(shape):
        md.polygon(poly, fill=255)
    # soft shadow
    shadow = mask.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * 0.25))
    img.paste((180, 175, 168), (6, 8), shadow)
    img.paste(_pattern_layer(pattern, base, accent), (0, 0), mask)
    d = ImageDraw.Draw(img)
    outline = _shade(base, 0.6)
    for poly in _shape_polys(shape):
        d.line(poly + [poly[0]], fill=outline, width=3)
    # details
    if shape in ("shirt", "blazer"):
        d.polygon([(130, 45), (160, 85), (190, 45)], fill=(246, 244, 240) if shape == "shirt" else _shade(base, 0.8))
        d.line([(160, 85), (160, 280)], fill=outline, width=2)
        for y in range(105, 280, 35):
            d.ellipse([156, y, 164, y + 8], fill=outline)
    if shape in ("tee", "blouse", "crop"):
        d.arc([130, 25, 190, 70], 0, 180, fill=outline, width=4)
    if shape == "kurta":
        d.line([(160, 30), (160, 110)], fill=outline, width=2)
    if shape in ("pants", "shorts", "jumpsuit") and shape != "jumpsuit":
        d.line([(100, 50), (220, 50)], fill=outline, width=3)
    if shape == "sneaker":
        d.rectangle([40, 215, 285, 228], fill=(250, 250, 250))
        for x in range(140, 200, 14):
            d.line([(x, 130), (x + 12, 150)], fill=outline, width=3)
    img.save(path, "PNG")
