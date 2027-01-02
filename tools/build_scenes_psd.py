"""Build docs/art/playfield/scenes_noir.psd — zone scene vignettes in the current
painted-noir style (docs/art/playfield/zone_*.png, same art direction as
final/backglass.png), edges feathered into the deep navy field, each scene on
its own movable layer, placed in the open regions near its zone per the
reference map.

Canvas is the composite space: 4x the 749x1468 field mask space.
Run: ~/tools/psd-venv/bin/python tools/build_scenes_psd.py
"""

import os

from PIL import Image, ImageDraw, ImageFilter
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAYFIELD = os.path.join(ROOT, "docs", "art", "playfield")
OUT = os.path.join(PLAYFIELD, "scenes_noir.psd")

FIELD_W, FIELD_H = 749, 1468
SCALE = 4
W, H = FIELD_W * SCALE, FIELD_H * SCALE  # 2996 x 5872

# Reference map is 518x1024 px in the same aspect; boxes below are map pixels.
MAP_W, MAP_H = 518.0, 1024.0
SX, SY = W / MAP_W, H / MAP_H

NAVY = "#0d1424"  # the screens' deep midnight blue (slides/classic.gd)

FEATHER = 0.16  # edge fade, as a share of the smaller tile dimension


def scene_tile(path, box, pre_crop=(0, 0, 0, 0)):
    """Zone art centre-cropped to the box's aspect, scaled to fill it, edges
    feathered to transparent. `pre_crop` trims (left, top, right, bottom)
    fractions off the source first, e.g. to remove baked-in signage."""
    x1, y1, x2, y2 = box
    tw, th = int((x2 - x1) * SX), int((y2 - y1) * SY)
    im = Image.open(path).convert("RGBA")
    l, t, r, b = pre_crop
    im = im.crop((int(im.width * l), int(im.height * t),
                  int(im.width * (1 - r)), int(im.height * (1 - b))))
    target = tw / th
    if im.width / im.height > target:  # too wide: crop sides
        cw = int(im.height * target)
        im = im.crop(((im.width - cw) // 2, 0, (im.width + cw) // 2, im.height))
    else:  # too tall: crop top/bottom
        ch = int(im.width / target)
        im = im.crop((0, (im.height - ch) // 2, im.width, (im.height + ch) // 2))
    im = im.resize((tw, th), Image.LANCZOS)
    inset = int(min(im.size) * FEATHER)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rectangle((inset, inset, im.width - inset, im.height - inset), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(inset * 0.9))
    im.putalpha(mask)
    return im, int(x1 * SX), int(y1 * SY)


# (layer name, art, map-pixel box x1,y1,x2,y2 on the 518x1024 reference map,
#  optional source pre-crop (l,t,r,b fractions) to drop baked-in signage)
# All art is generated empty (no people) in the backglass painted-noir style.
SCENES = [
    ("scene bar", "scene_bar.png", (160, 35, 325, 160)),
    ("scene coat check", "scene_coatcheck.png", (200, 270, 350, 335)),
    ("scene bandstand", "scene_bandstand.png", (25, 245, 145, 385), (0, 0.16, 0, 0)),
    ("scene kitchen", "scene_kitchen.png", (30, 395, 160, 520)),
    ("scene booths", "scene_booths.png", (395, 415, 495, 555), (0, 0.18, 0, 0)),
    ("scene side door", "scene_sidedoor.png", (400, 560, 490, 660)),
    ("scene back door", "scene_backdoor.png", (45, 695, 170, 795)),
    ("scene jukebox corner", "scene_jukecorner.png", (290, 780, 390, 865)),
]

def cutout(im, global_key=None):
    """Crisp cut-out: flood-fill the background colour in from every edge point
    so only the border-connected backdrop goes transparent (interior darks
    survive), then tighten and lightly soften the edge. With `global_key` =
    (r, g, b, dist), pixels within `dist` of that colour anywhere — including
    enclosed pockets — are also removed (use for art lifted from a scene)."""
    seeds = ([(x, 0) for x in range(0, im.width, 25)] +
             [(x, im.height - 1) for x in range(0, im.width, 25)] +
             [(0, y) for y in range(0, im.height, 25)] +
             [(im.width - 1, y) for y in range(0, im.height, 25)])
    px = im.load()
    import numpy as np
    bgc = np.array(px[2, 2][:3], dtype=np.float32)
    for s in seeds:
        # only flood where the seed is actually backdrop, so we never spill
        # into foreground shapes touching the frame
        if np.sqrt(((np.array(px[s[0], s[1]][:3], dtype=np.float32) - bgc) ** 2).sum()) < 60:
            ImageDraw.floodfill(im, s, (0, 255, 0, 255), thresh=70)
    a = np.array(im)
    flooded = (a[:, :, 1] == 255) & (a[:, :, 0] == 0)
    if global_key:
        bg = np.array(global_key[:3], dtype=np.float32)
        dist = np.sqrt(((a[:, :, :3].astype(np.float32) - bg) ** 2).sum(axis=2))
        flooded |= dist < global_key[3]
    alpha = np.where(flooded, 0, 255).astype(np.uint8)
    a[:, :, 3] = alpha
    im = Image.fromarray(a)
    # morphological open: erase specks/stars, keep large shapes; then tighten
    a3 = im.getchannel("A").filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(9))
    a3 = a3.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    im.putalpha(a3)
    return im


def sign_tile(path, map_w, pre_crop=(0, 0, 0, 0), angle=0):
    """Cut-out art generated on flat navy: remove the border-connected
    background, crop to the alpha bounds and scale to `map_w` map px wide.
    `pre_crop` trims (left, top, right, bottom) fractions off the source first;
    `angle` rotates the finished cut-out counter-clockwise."""
    im = Image.open(path).convert("RGBA")
    l, t, r, b = pre_crop
    im = im.crop((int(im.width * l), int(im.height * t),
                  int(im.width * (1 - r)), int(im.height * (1 - b))))
    if im.getchannel("A").getextrema()[0] > 16:  # no transparency yet
        im = cutout(im)
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    w = int(map_w * SX)
    im = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
    if angle:
        im = im.rotate(angle, expand=True, resample=Image.BICUBIC)
    return im


# Bespoke zone signage (transparent cut-outs), placed near each zone.
# (layer name, art, map-width, centre x,y on the 518x1024 map)
SIGNS = [
    ("scene jukebox", "scene_jukebox.png", 150, 432, 175),
    ("logo juke joint", "logo_backglass.png", 200, 185, 50),
    ("sign bar", "sign_bar.png", 55, 305, 95, (0, 0, 0, 0.42)),
    ("sign coat check", "sign_coatcheck.png", 55, 362, 280),
    ("sign bandstand", "sign_bandstand.png", 60, 85, 252),
    ("sign kitchen", "sign_kitchen.png", 50, 150, 370, (0, 0, 0, 0.38)),
    ("sign booths", "sign_booths.png", 55, 445, 402),
    ("sign side door", "sign_sidedoor.png", 55, 448, 552, (0, 0, 0, 0.35)),
    ("sign bouncer", "sign_bouncer.png", 60, 105, 682),
]

# Extra dancers — transparent cut-outs (keyed like the signage) scattered in the
# remaining open floor pockets.
EXTRA_DANCERS = [
    ("dancers 5", "dance_5.png", 80, 200, 530),
    ("dancers 6", "dance_6.png", 85, 95, 700),
    ("dancers 7", "dance_7.png", 80, 385, 745),
    ("dancer solo 1", "dancer_1.png", 55, 100, 570),
    ("dancer solo 2", "dancer_2.png", 55, 420, 600),
    ("dancer solo 3", "dancer_3.png", 55, 280, 830),
    ("dancer solo 4", "dancer_4.png", 55, 105, 835),
]

# Playfield arrows aimed at shots, plus small club props to scatter on the
# vignettes. Same cut-out spec, 6th field = pre_crop, 7th = rotation degrees.
ARROWS = [
    ("arrow left orbit", "arrow_straight.png", 30, 60, 240, (0, 0, 0, 0), 80),
    ("arrow bar lane", "arrow_straight.png", 30, 290, 180, (0, 0, 0, 0), 90),
    ("arrow gate", "arrow_curved.png", 32, 235, 455, (0, 0, 0, 0), 45),
    ("arrow right orbit", "arrow_chevron.png", 30, 480, 545, (0, 0, 0, 0), 90),
    ("arrow kitchen", "arrow_curved.png", 30, 95, 590, (0, 0, 0, 0), 120),
]

PROPS = [
    ("prop cocktail", "prop_cocktail.png", 28, 300, 120),
    ("prop bottle", "prop_bottle.png", 22, 445, 480),
    ("prop ashtray", "prop_ashtray.png", 26, 450, 500),
    ("prop mic", "prop_mic.png", 30, 85, 330),
    ("prop record", "prop_record.png", 28, 330, 820),
    ("prop hat", "prop_hat.png", 30, 330, 320),
    ("prop tickets", "prop_tickets.png", 26, 240, 330),
    ("prop sax", "prop_sax.png", 28, 95, 360),
    ("prop candle", "prop_candle.png", 22, 430, 540),
    ("prop jukebox", "prop_jukebox.png", 40, 148, 295),
]

# Dancing couples on the open floor, flanking the centre lamp column.
DANCERS = [
    ("dancers 1", "dance_1.png", (145, 605, 220, 700)),
    ("dancers 2", "dance_2.png", (258, 585, 332, 678), (0, 0, 0, 0.14)),
    ("dancers 3", "dance_3.png", (140, 700, 222, 785)),
    ("dancers 4", "dance_4.png", (252, 700, 330, 782)),
]


def build():
    psd = PSDImage.new(mode="RGB", size=(W, H))

    tiles = []
    for name, art, box in SCENES:
        tile, x, y = scene_tile(os.path.join(PLAYFIELD, art), box)
        tiles.append((tile, x, y))
        psd.append(PixelLayer.frompil(tile, psd, name, left=x, top=y))

    navy = Image.new("RGBA", (W, H), NAVY)
    psd.append(PixelLayer.frompil(navy, psd, "navy field"))

    ref_path = os.path.join(PLAYFIELD, "labels_reference.jpg")
    if os.path.exists(ref_path):
        ref = Image.open(ref_path).convert("RGBA").resize((W, H), Image.LANCZOS)
        guide = PixelLayer.frompil(ref, psd, "guide - reference map (hidden)")
        guide.visible = False
        psd.append(guide)

    psd.save(OUT)
    print(f"wrote {OUT}")

    # Manual composite preview over the reference map.
    preview = Image.open(ref_path).convert("RGBA").resize((W, H), Image.LANCZOS)
    under = Image.new("RGBA", (W, H), NAVY)
    preview.alpha_composite(under)
    for tile, x, y in tiles:
        preview.alpha_composite(tile, (x, y))
    preview.resize((int(MAP_W), int(MAP_H)), Image.LANCZOS).convert("RGB").save("/tmp/scenes_preview.png")
    print("preview /tmp/scenes_preview.png")


if __name__ == "__main__":
    build()
