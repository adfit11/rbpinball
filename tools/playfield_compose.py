#!/usr/bin/env python3
"""Assemble the playfield composite: one continuous generated scene + the
crater-box jukebox + raised plastics (cast panels masked to their shapes)
+ feature treatments and rule-semantic lamp badges, all aligned to the
749x1468 wireframe (monitor/playfield.jpg).

    ~/art/bin/python tools/playfield_compose.py [--zones a b ...]

Writes docs/art/playfield/preview.png (ghosted wireframe), preview_flat.png
(art only) and composite.png (full 4x resolution flat).
"""

import argparse
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "docs" / "art" / "playfield"
FIELD = (749, 1468)
S = 4  # working scale
W, H = FIELD[0] * S, FIELD[1] * S

NAVY = (24, 38, 66)
NAVY_DARK = (14, 22, 40)
OXBLOOD = (122, 46, 38)
TEAL = (46, 168, 160)
AMBER = (255, 154, 44)
GOLD = (217, 168, 52)
CREAM = (244, 227, 189)

RYE = ROOT / "fonts" / "modern" / "Rye-Regular.ttf"
GOTHIC = ROOT / "fonts" / "modern" / "Oswald-Variable.ttf"

# --- the base: one continuous generated scene --------------------------------

FIELD_SCENE = "field_b.png"

# --- the crater box is the jukebox --------------------------------------------

BOX = (495, 60, 205, 285)
JUKEBOX_ART = "zone_jukebox.png"
CRATERS = [(593, 135), (591, 190), (588, 243), (586, 293)]
CRATER_ARROWS = [(640, 123), (637, 178), (635, 228), (633, 278)]
CRATER_VALUES = ["1K", "4K", "9K", "16K"]

# --- raised plastics: cast panels masked to their physical shapes --------------
# mask_<name>.png (749x1468, white = plastic area) + <name>.png art.

# (mask name, art file, source crop fractions) — crops aim the generated art's
# subject into each plastic's thin irregular shape.
PLASTICS = [
    ("topleft", "pl_topleft.png", (0.02, 0.02, 0.98, 0.98)),   # needle / DROP THE NEEDLE
    ("yellow", "pl_yellow.png", (0.20, 0.08, 0.69, 0.83)),     # Velma, THE BAR
    ("red", "pl_red.png", (0.30, 0.18, 0.66, 1.0)),            # Lena, THE BOOTHS
    ("green", "pl_green.png", (0.10, 0.03, 0.70, 0.97)),       # Earl, KITCHEN
    ("teal", "pl_teal.png", (0.20, 0.03, 0.80, 0.93)),         # Cornelius, BANDSTAND
    ("violet", "pl_violet.png", (0.02, 0.02, 0.98, 0.95)),     # Big Otis, SIDE DOOR
    ("magenta", "pl_magenta.png", (0.02, 0.02, 0.98, 0.98)),   # Smooth Sam
]

# Panel-per-region pass (user's second coloured map): each panel is a discrete
# shaped piece designed to borrow its composition from the region's outline.
PANELS = [
    ("sling_left", "sling_left.png", (0.03, 0.02, 0.97, 0.98), {"scale": 0.72, "y": 0.52}),
    ("sling_right", "sling_right.png", (0.18, 0.03, 0.86, 0.95), {"scale": 0.70, "y": 0.50, "x": 0.53}),
]

# --- lamps and physical features, from the game rules --------------------------
# crater arrows L24-27 = next crater; L19-23 = lit drop target; L28/29 = bank
# done; L30/31/32 = playfield multiplier x2/x3/x4; L33-42/4-7/17/18 = bonus
# ladder; L46 = spinner 1000; L45/46 = fire-pit shot arrows.

DROP_LAMPS = [(324, 208), (297, 233), (274, 254), (258, 288), (235, 315)]  # L23..L19
DROP_ARROW_LAMPS = [(528, 623, -70), (533, 645, -70), (545, 675, -70), (558, 700, -70), (573, 730, -70)]
SPECIAL_LAMPS = [(329, 304), (495, 458), (500, 783), (458, 824)]  # L28, L43, L42, L40
MULT_LAMPS = [(439, 500, "x2"), (453, 548, "x3"), (473, 593, "x4")]  # L30, L31, L32
SPINNER_LAMP = [(493, 718)]  # L29? -> see below; L46 handled as arrow
BONUS_LAMPS = [
    (296, 777), (388, 778), (211, 806), (314, 839), (374, 839), (260, 868), (340, 881),  # L6,7,41,4,5,39,18
    (400, 914), (340, 934), (304, 959), (362, 1005), (332, 1049), (332, 1094), (336, 1140),  # L38,17,37,36,35,34,33
    (338, 1260),  # L1
]
PILL_LAMPS = [(320, 83), (375, 85)]  # L44, L47 top lane guides
FIREPIT_ARROWS = [(148, 740, -20), (233, 710, -20)]  # L45, L46
DROP_PILLS_TOP = [(145, 253), (175, 230), (200, 205), (223, 180), (243, 150)]
DROP_PILLS_RIGHT = [(630, 485), (630, 515), (630, 545), (630, 578), (630, 610)]

BUMPERS = [(335, 540, 52), (390, 690, 52)]
KICKERS = [(164, 914, 30), (554, 904, 30)]
SAUCER = (425, 100, 16)
SPINNER = (150, 548, 10)
FIREPIT = [(58, 620, 22), (75, 660, 18)]

# zone captions the plastics don't carry
CAPTIONS = [
    ("PRIVATE", 90, 442, 11, 0),
]

# apron cards stay: physical props, not scene
ZONES = [
    {"name": "card_l",   "src": "zone_cards.png",    "rect": (36, 1308, 178, 122), "blend": 4,
     "crop": (0.0, 0.0, 0.5, 1.0)},
    {"name": "card_r",   "src": "zone_cards.png",    "rect": (465, 1314, 229, 122), "blend": 4,
     "crop": (0.5, 0.0, 1.0, 1.0)},
]


def crop_to(img: Image.Image, w: int, h: int, box=None) -> Image.Image:
    """Scale img to cover (w,h) keeping aspect, then centre-crop."""
    if box:
        l, t, r, b = box
        img = img.crop((int(l * img.width), int(t * img.height),
                        int(r * img.width), int(b * img.height)))
    s = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x = (img.width - w) // 2
    y = (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def paste_jukebox(canvas: Image.Image) -> None:
    """The crater box becomes the jukebox's selector panel: jukebox art inside
    the box, a navy button column over its centre, bezels on the craters."""
    x, y, w, h = (v * S for v in BOX)
    art = Image.open(ART / JUKEBOX_ART).convert("RGB")
    canvas.paste(crop_to(art, w, h), (x, y))
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([558 * S, 58 * S, 622 * S, 345 * S], radius=10 * S,
                        fill=NAVY_DARK, outline=GOLD, width=2 * S)
    for yy in (95, 150, 205, 258, 310):
        d.line([(562 * S, yy * S), (618 * S, yy * S)], fill=OXBLOOD, width=S)


def paste_plastic(canvas: Image.Image, name: str, art_name: str, crop,
                  folder: str = "plastics", fit=None) -> None:
    mask_f = ART / folder / f"{name}.mask.png" if folder == "panels" else ART / folder / f"mask_{name}.png"
    art_f = ART / folder / art_name
    if not art_f.exists() or not mask_f.exists():
        print(f"  (missing plastic {name})")
        return
    mask = Image.open(mask_f).convert("L").resize((W, H), Image.BILINEAR)
    if folder == "panels":
        # 5mm print bleed beyond each panel's trim edge (~7 field px)
        mask = mask.filter(ImageFilter.MaxFilter(2 * 7 * S + 1))
    a = np.asarray(mask)
    ys, xs = np.where(a > 128)
    if len(xs) == 0:
        return
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1

    # soft drop shadow under the plastic edge
    shadow = mask.filter(ImageFilter.GaussianBlur(6 * S)).point(lambda v: v * 0.45)
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    canvas.paste(dark, (2 * S, 4 * S), shadow)

    # art cover-cropped to the plastic's bounding box, masked to the shape
    src0 = Image.open(art_f).convert("RGB")
    piece = Image.new("RGB", (W, H),
                      src0.getpixel((src0.width // 2, int(src0.height * 0.04))) if fit else NAVY)
    if fit:
        # contain-fit the art inside the mask's bbox: scale * bbox height,
        # centred at y_frac of the bbox (leaves the wedge's narrow tips navy)
        src = src0
        if crop:
            cx0, cy0, cx1, cy1 = crop
            src = src.crop((int(cx0 * src.width), int(cy0 * src.height),
                            int(cx1 * src.width), int(cy1 * src.height)))
        th = int((y1 - y0) * fit["scale"])
        tw = int(th * src.width / src.height)
        x1c, y1c = x1 - x0, y1 - y0
        if tw > x1c:
            tw, th = x1c, int(x1c * src.height / src.width)
        piece.paste(src.resize((tw, th), Image.LANCZOS),
                    (x0 + int(x1c * fit.get("x", 0.5)) - tw // 2,
                     y0 + int(y1c * fit["y"]) - th // 2))
    else:
        piece.paste(crop_to(src0, x1 - x0, y1 - y0, crop), (x0, y0))
    edge = mask.filter(ImageFilter.GaussianBlur(2 * S))
    canvas.paste(piece, (0, 0), edge)

    # thin keyline round the plastic edge
    solid = mask.point(lambda v: 255 if v > 110 else 0)
    rim = np.asarray(solid).astype(int) - np.asarray(
        solid.filter(ImageFilter.MinFilter(3 * S + 1))).astype(int)
    rim_img = Image.fromarray(np.clip(rim * 3, 0, 255).astype("uint8"))
    canvas.paste(Image.new("RGB", (W, H), CREAM), (0, 0), rim_img)


def ring(d: ImageDraw.ImageDraw, cx: int, cy: int, r: int, fill, line) -> None:
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=line, width=max(2, r // 5))


def arrow(d: ImageDraw.ImageDraw, cx: int, cy: int, ang_deg: float, size: int, fill) -> None:
    a = math.radians(ang_deg)
    ca, sa = math.cos(a), math.sin(a)
    p = [(1.0, 0), (-0.5, 0.65), (-0.5, -0.65)]
    pts = [(cx + (px * ca - py * sa) * size, cy + (px * sa + py * ca) * size) for px, py in p]
    d.polygon(pts, fill=fill)


def note(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, fill) -> None:
    """A small quaver for the bonus ladder lamps."""
    d.ellipse([cx - size // 2, cy + size // 6, cx, cy + size // 2], fill=fill)
    d.line([cx, cy + size // 3, cx, cy - size // 2], fill=fill, width=max(2, size // 6))
    d.line([cx, cy - size // 2, cx + size // 2, cy - size // 3], fill=fill, width=max(2, size // 6))


def text_at(canvas: Image.Image, text: str, cx: int, cy: int, size: int,
            fill=CREAM, ang: float = 0, font_path=GOTHIC) -> None:
    font = ImageFont.truetype(str(font_path), size * S)
    tile = Image.new("RGBA", (len(text) * size * S + 40, size * 2 * S), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    w = td.textlength(text, font=font)
    td.text(((tile.width - w) / 2, tile.height * 0.2), text, font=font, fill=fill + (255,))
    if ang:
        tile = tile.rotate(ang, expand=True, resample=Image.BICUBIC)
    canvas.paste(tile, (cx * S - tile.width // 2, cy * S - tile.height // 2), tile)


def features(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    # crater bezels + arrows + values: the jukebox's selector panel
    for i, (cx, cy) in enumerate(CRATERS):
        cx, cy = cx * S, cy * S
        ring(d, cx, cy, 24 * S, NAVY_DARK, GOLD)
        d.ellipse([cx - 14 * S, cy - 14 * S, cx + 14 * S, cy + 14 * S], fill=(8, 12, 24))
        ring(d, cx, cy, 30 * S, (0, 0, 0, 0), AMBER)
    for i, (cx, cy) in enumerate(CRATER_ARROWS):
        arrow(d, cx * S, cy * S, 180, 13 * S, AMBER)
        arrow(d, cx * S, cy * S, 180, 8 * S, CREAM)
        text_at(canvas, CRATER_VALUES[i], cx + 26, cy, 11, GOLD)

    # bumpers = stage spotlights; kickers/saucer/spinner/firepit = scoops
    for bx, by, _ in BUMPERS:
        cx, cy = bx * S, by * S
        ring(d, cx, cy, 52 * S, NAVY_DARK, GOLD)
        ring(d, cx, cy, 40 * S, (10, 16, 30), AMBER)
        ring(d, cx, cy, 10 * S, CREAM, AMBER)
    for cx, cy, r in KICKERS:
        cx, cy, r = cx * S, cy * S, r * S
        ring(d, cx, cy, r, NAVY_DARK, GOLD)
        d.ellipse([cx - r // 2, cy - r // 2, cx + r // 2, cy + r // 2], fill=(8, 12, 24))
    ring(d, SAUCER[0] * S, SAUCER[1] * S, SAUCER[2] * S, (10, 16, 30), GOLD)
    d.ellipse([SPINNER[0] * S - 4 * S, SPINNER[1] * S - 3 * S,
               SPINNER[0] * S + 4 * S, SPINNER[1] * S + 3 * S], fill=(8, 12, 24), outline=AMBER, width=S)
    for cx, cy, r in FIREPIT:
        ring(d, cx * S, cy * S, r * S, (10, 16, 30), GOLD)

    # drop-target lamps: gold ring + needle mark
    for cx, cy in DROP_LAMPS:
        cx, cy = cx * S, cy * S
        ring(d, cx, cy, 14 * S, NAVY_DARK, GOLD)
        d.line([cx, cy - 6 * S, cx, cy + 5 * S], fill=CREAM, width=2 * S)
        d.ellipse([cx - 3 * S, cy + 3 * S, cx + 3 * S, cy + 9 * S], outline=CREAM, width=S)
    for cx, cy, ang in DROP_ARROW_LAMPS:
        arrow(d, cx * S, cy * S, ang, 13 * S, TEAL)
        arrow(d, cx * S, cy * S, ang, 9 * S, CREAM)

    # special / bank-complete lamps
    for cx, cy in SPECIAL_LAMPS:
        cx, cy = cx * S, cy * S
        ring(d, cx, cy, 14 * S, NAVY_DARK, TEAL)
        d.polygon([(cx, cy - 7 * S), (cx + 5 * S, cy + 5 * S), (cx - 5 * S, cy + 5 * S)], fill=TEAL)

    # multiplier lamps: x2 / x3 / x4
    for cx, cy, val in MULT_LAMPS:
        ring(d, cx * S, cy * S, 16 * S, (60, 20, 20), AMBER)
        text_at(canvas, val, cx, cy + 1, 12, AMBER)

    # spinner-1000 lamp
    for cx, cy in SPINNER_LAMP:
        ring(d, cx * S, cy * S, 14 * S, NAVY_DARK, AMBER)
        note(d, cx * S, cy * S, 12 * S, CREAM)

    # bonus ladder lamps: note badge
    for cx, cy in BONUS_LAMPS:
        cx, cy = cx * S, cy * S
        ring(d, cx, cy, 14 * S, NAVY_DARK, AMBER)
        note(d, cx, cy, 13 * S, (255, 200, 90))

    # lane pills + fire-pit arrows + drop target markers
    for cx, cy in PILL_LAMPS:
        d.rounded_rectangle([cx * S - 18 * S, cy * S - 7 * S, cx * S + 18 * S, cy * S + 7 * S],
                            radius=5 * S, fill=NAVY_DARK, outline=TEAL, width=2 * S)
    for cx, cy, ang in FIREPIT_ARROWS:
        arrow(d, cx * S, cy * S, ang, 14 * S, AMBER)
        arrow(d, cx * S, cy * S, ang, 9 * S, CREAM)
    for cx, cy in DROP_PILLS_TOP + DROP_PILLS_RIGHT:
        d.rounded_rectangle([cx * S - 5 * S, cy * S - 14 * S, cx * S + 5 * S, cy * S + 14 * S],
                            radius=3 * S, fill=NAVY_DARK, outline=AMBER, width=2 * S)


def captions(canvas: Image.Image) -> None:
    for text, cx, cy, size, ang in CAPTIONS:
        text_at(canvas, text, cx, cy, size, CREAM, ang, RYE)


# Field is 749px = 603mm wide -> 9.51 px/field-px at 300dpi. Panels are rendered
# as standalone print pieces at this scale.
FIELD_MM = 603.0
PRINT_K = 300 / 25.4 * FIELD_MM / FIELD[0]   # ~9.51
BLEED_PX = 5 / FIELD_MM * FIELD[0]           # 5mm in field px (~6.2)


def render_panel(name: str, art_name: str, crop, fit, out: Path) -> None:
    """Standalone print piece: art masked to the bleed-expanded panel shape,
    transparent elsewhere, at 300dpi panel size."""
    K = PRINT_K
    bleed_f = int(math.ceil(BLEED_PX))
    trim = Image.open(ART / "panels" / f"{name}.mask.png").convert("L")
    bleed = trim.filter(ImageFilter.MaxFilter(2 * bleed_f + 1))
    ta = np.asarray(trim); tys, txs = np.where(ta > 128)
    tx0, ty0, tx1, ty1 = txs.min(), tys.min(), txs.max() + 1, tys.max() + 1
    ba = np.asarray(bleed); bys, bxs = np.where(ba > 128)
    bx0, by0, bx1, by1 = bxs.min(), bys.min(), bxs.max() + 1, bys.max() + 1

    bleed_r = bleed.crop((bx0, by0, bx1, by1)).resize(
        (int((bx1 - bx0) * K), int((by1 - by0) * K)), Image.BILINEAR)
    pw, ph = bleed_r.size
    bw, bh = (tx1 - tx0) * K, (ty1 - ty0) * K

    src0 = Image.open(ART / "panels" / art_name).convert("RGB")
    bg = src0.getpixel((src0.width // 2, int(src0.height * 0.04)))
    piece = Image.new("RGB", (pw, ph), bg)
    src = src0
    if crop:
        src = src0.crop((int(crop[0] * src0.width), int(crop[1] * src0.height),
                         int(crop[2] * src0.width), int(crop[3] * src0.height)))
    if fit:
        th = int(bh * fit["scale"]); tw = int(th * src.width / src.height)
        if tw > bw:
            tw, th = bw, int(bw * src.height / src.width)
        ox = int((tx0 - bx0) * K + bw * fit.get("x", 0.5) - tw / 2)
        oy = int((ty0 - by0) * K + bh * fit["y"] - th / 2)
    else:
        tw, th = pw, ph
        ox = oy = 0
        src = crop_to(src, pw, ph, None)
    piece.paste(src.resize((tw, th), Image.LANCZOS), (ox, oy))

    panel = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    panel.paste(piece, (0, 0), bleed_r)
    panel.save(out)
    print(out, f"{pw}x{ph}px = {(pw / K / FIELD[0] * FIELD_MM):.0f}x{(ph / K / FIELD[0] * FIELD_MM):.0f}mm")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zones", nargs="*", default=None)
    ap.add_argument("--panel", default=None,
                    help="render one standalone print panel to docs/art/playfield/panels/<name>_panel.png")
    args = ap.parse_args()

    if args.panel:
        for name, art_name, crop, fit in PANELS:
            if name == args.panel:
                render_panel(name, art_name, crop, fit,
                             ART / "panels" / f"{name}_panel.png")
                return 0
        print(f"unknown panel {args.panel}")
        return 1

    scene = ART / FIELD_SCENE
    canvas = crop_to(Image.open(scene).convert("RGB"), W, H) if scene.exists() \
        else Image.new("RGB", (W, H), NAVY)

    paste_jukebox(canvas)
    for zone in ZONES:
        x, y, w, h = (v * S for v in zone["rect"])
        art = crop_to(Image.open(ART / zone["src"]).convert("RGB"), w, h, zone.get("crop"))
        canvas.paste(art, (x, y),
                     Image.new("L", (w, h), 255).filter(ImageFilter.GaussianBlur(zone["blend"] * S)))
    for name, art_name, crop in PLASTICS:
        paste_plastic(canvas, name, art_name, crop)
    for name, art_name, crop, fit in PANELS:
        paste_plastic(canvas, name, art_name, crop, folder="panels", fit=fit)
    features(canvas)
    captions(canvas)

    canvas.resize(FIELD, Image.LANCZOS).save(ART / "preview_flat.png")
    canvas.save(ART / "composite.png")

    wire = np.asarray(Image.open(ROOT / "monitor" / "playfield.jpg").convert("L"))
    ghost = np.asarray(canvas.resize(FIELD, Image.LANCZOS)).astype(int)
    guide = (255 - wire)[:, :, None] // 4
    Image.fromarray(np.clip(ghost + guide, 0, 255).astype("uint8")).save(ART / "preview.png")
    print(ART / "preview.png", ART / "preview_flat.png", ART / "composite.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
