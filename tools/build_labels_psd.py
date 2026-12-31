"""Build docs/art/playfield/labels_noir.psd — playfield labels in the screens' noir
vocabulary (Marcellus zone names, BebasNeue annotations, Cinzel digits; gold/cream
on transparent), one layer per label, positioned per the reference map
(docs/art/playfield/labels_reference.jpg, embedded hidden).

Canvas is the composite space: 4x the 749x1468 field mask space.
Run: ~/tools/psd-venv/bin/python tools/build_labels_psd.py
"""

import os

from PIL import Image, ImageDraw, ImageFont
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAYFIELD = os.path.join(ROOT, "docs", "art", "playfield")
OUT = os.path.join(PLAYFIELD, "labels_noir.psd")

FIELD_W, FIELD_H = 749, 1468
SCALE = 4
W, H = FIELD_W * SCALE, FIELD_H * SCALE  # 2996 x 5872

# Reference map is 518x1024 px in the same aspect; positions below are map pixels
# scaled up to the canvas.
MAP_W, MAP_H = 518.0, 1024.0
SX, SY = W / MAP_W, H / MAP_H

# The screens' noir palette (slides/classic.gd, slides/modern/song_stage.gd).
GOLD = "#e8c568"
CREAM = "#f6ecd8"
NAVY = "#0d1424"

MARCELLUS = os.path.join(ROOT, "fonts", "modern", "Marcellus-Regular.ttf")
BEBAS = os.path.join(ROOT, "fonts", "modern", "BebasNeue-Regular.ttf")
CINZEL = os.path.join(ROOT, "fonts", "modern", "Cinzel-Variable.ttf")


def font(path, size, weight=None):
    f = ImageFont.truetype(path, size)
    if weight:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def render(text, font_path, size, color, angle=0, weight=None):
    """Render text (newlines ok) to a tight RGBA tile, rotated `angle` degrees
    counter-clockwise; returns the tile image."""
    f = font(font_path, size, weight)
    probe = Image.new("RGBA", (8, 8))
    d = ImageDraw.Draw(probe)
    lines = text.split("\n")
    line_boxes = [d.textbbox((0, 0), ln, font=f) for ln in lines]
    tw = max(b[2] - b[0] for b in line_boxes)
    line_h = d.textbbox((0, 0), "Ag", font=f)[3] + int(size * 0.28)
    th = line_h * len(lines)
    pad = int(size * 0.5)
    tile = Image.new("RGBA", (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    y = pad
    for ln in lines:
        d.text((pad, y), ln, font=f, fill=color)
        y += line_h
    if angle:
        tile = tile.rotate(angle, expand=True, resample=Image.BICUBIC)
    return tile


# (layer name, text, font, size, color, angle_degrees_ccw, map_x, map_y, weight)
# x/y = label centre on the 518x1024 reference map.
LABELS = [
    # --- Zone names: Marcellus (the handbill's wood type) ---
    ("BAR", "BAR", MARCELLUS, 150, CREAM, 0, 278, 107, None),
    ("COAT CHECK", "COAT\nCHECK", MARCELLUS, 150, CREAM, 0, 285, 268, None),
    ("BANSTAND", "BANSTAND", MARCELLUS, 120, CREAM, 103, 95, 307, None),
    ("KITCHEN", "KITCHEN", MARCELLUS, 120, CREAM, 42, 62, 445, None),
    ("BOOTHS", "BOOTHS", MARCELLUS, 120, CREAM, 93, 485, 378, None),
    ("SIDE DOOR", "SIDE DOOR", MARCELLUS, 120, CREAM, 90, 445, 655, None),
    ("BOUNCER", "BOUNCER", MARCELLUS, 120, CREAM, -21, 78, 812, None),
    # --- Crater numbers: Cinzel digits ---
    ("crater 4", "4", CINZEL, 70, GOLD, 0, 478, 95, 500),
    ("crater 3", "3", CINZEL, 70, GOLD, 0, 476, 160, 500),
    ("crater 2", "2", CINZEL, 70, GOLD, 0, 474, 225, 500),
    ("crater 1", "1", CINZEL, 70, GOLD, 0, 472, 290, 500),
    # --- Feature annotations: BebasNeue, gold lead / cream subline ---
    ("special when lit", "SPECIAL\nWHEN LIT", BEBAS, 48, GOLD, 8, 210, 70, None),
    ("collect", "COLLECT", BEBAS, 48, GOLD, 8, 268, 80, None),
    ("5000 when lit top", "5000\nWHEN LIT", BEBAS, 48, GOLD, 55, 110, 145, None),
    ("targets score top", "TARGETS\nSCORE", BEBAS, 48, GOLD, 60, 205, 240, None),
    ("1000 when lit top", "1000\nWHEN LIT", BEBAS, 48, GOLD, 8, 248, 195, None),
    ("lock instruction", "HIT LIT TO LOCK\nFREEZE WITH RIGHT GREEN BUTTON",
     BEBAS, 44, GOLD, 0, 430, 254, None),
    ("open gate", "OPEN\nGATE", BEBAS, 48, GOLD, 0, 330, 340, None),
    ("juke multiplier", "JUKE\nMULTIPLIER", BEBAS, 48, GOLD, 60, 295, 380, None),
    ("targets score right", "TARGETS\nSCORE", BEBAS, 48, GOLD, 60, 310, 470, None),
    ("1000 when lit right", "1000\nWHEN LIT", BEBAS, 48, GOLD, 0, 355, 500, None),
    ("5000 when lit right", "5000\nWHEN LIT", BEBAS, 48, GOLD, 68, 452, 380, None),
    ("extra ball when lit", "EXTRA BALL\nWHEN LIT", BEBAS, 48, GOLD, 0, 105, 532, None),
    ("ball save when lit", "BALL SAVE\nWHEN LIT", BEBAS, 44, GOLD, -72, 50, 650, None),
    ("1000 when lit left", "1000\nWHEN LIT", BEBAS, 48, GOLD, 0, 162, 518, None),
    ("encore multiplier", "ENCORE\nMULTIPLIER", BEBAS, 48, GOLD, 0, 228, 560, None),
    ("record value", "RECORD\nVALUE", BEBAS, 48, GOLD, 0, 222, 800, None),
]


def build():
    psd = PSDImage.new(mode="RGB", size=(W, H))

    for name, text, fpath, size, color, angle, mx, my, weight in LABELS:
        tile = render(text, fpath, size, color, angle, weight)
        x = int(mx * SX - tile.width / 2)
        y = int(my * SY - tile.height / 2)
        psd.append(PixelLayer.frompil(tile, psd, name, left=x, top=y))

    # Hidden navy backdrop so contrast can be previewed inside the file.
    navy = Image.new("RGBA", (W, H), NAVY)
    back = PixelLayer.frompil(navy, psd, "preview - navy backdrop (hidden)")
    back.visible = False
    psd.append(back)

    # Hidden position-reference guide at the bottom of the stack.
    ref_path = os.path.join(PLAYFIELD, "labels_reference.jpg")
    if os.path.exists(ref_path):
        ref = Image.open(ref_path).convert("RGBA").resize((W, H), Image.LANCZOS)
        guide = PixelLayer.frompil(ref, psd, "guide - reference map (hidden)")
        guide.visible = False
        psd.append(guide)

    psd.save(OUT)
    print(f"wrote {OUT}")
    r = PSDImage.open(OUT)
    for l in r:
        print("  ", l.name, "hidden" if not l.visible else "")


if __name__ == "__main__":
    build()
