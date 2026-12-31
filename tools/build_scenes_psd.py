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
