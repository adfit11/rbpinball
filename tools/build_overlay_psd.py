"""Build docs/art/playfield/overlay_noir.psd — the combined playfield overlay:
zone scene vignettes (docs/art/playfield/zone_*.png, the painted-noir style of
final/backglass.png) feathered into the deep navy field, with every label layer
on top. Zone-name labels are nudged clear of their scenes; scoring annotations
keep their mapped positions.

Canvas is the composite space: 4x the 749x1468 field mask space.
Run: ~/tools/psd-venv/bin/python tools/build_overlay_psd.py
"""

import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_labels_psd import LABELS, render  # noqa: E402
from build_scenes_psd import scene_tile, sign_tile, SCENES, DANCERS, SIGNS, EXTRA_DANCERS, ARROWS, PROPS  # noqa: E402

PLAYFIELD = os.path.join(ROOT, "docs", "art", "playfield")
OUT = os.path.join(PLAYFIELD, "overlay_noir.psd")

W, H = 2996, 5872
SX, SY = W / 518.0, H / 1024.0
NAVY = "#0d1424"

# Zone-name labels moved to sit clear of their scene vignettes (map px centres).
LABEL_MOVES = {
    "BAR": (252, 140),        # over the counter inside the bar scene
    "COAT CHECK": (283, 224), # just above the coat-check vignette
    "BANSTAND": (60, 228),    # up the left lane, above the bandstand vignette
    "KITCHEN": (98, 370),     # between the bandstand and kitchen vignettes
    "BOOTHS": (488, 342),     # higher up the right lane, above the vignette
    "SIDE DOOR": (452, 725),  # below the side-door vignette
}

from psd_tools import PSDImage  # noqa: E402
from psd_tools.api.layers import PixelLayer  # noqa: E402


def build():
    psd = PSDImage.new(mode="RGB", size=(W, H))

    # Topmost first: labels, then scenes, then the navy field.
    for name, text, fpath, size, color, angle, mx, my, weight in LABELS:
        mx, my = LABEL_MOVES.get(name, (mx, my))
        tile = render(text, fpath, size, color, angle, weight)
        psd.append(PixelLayer.frompil(tile, psd, name,
                                      left=int(mx * SX - tile.width / 2),
                                      top=int(my * SY - tile.height / 2)))

    # Signage sits above the vignettes, below the text labels.
    signs = []
    for spec in SIGNS + EXTRA_DANCERS + ARROWS + PROPS:
        name, art, mw, cx, cy = spec[0], spec[1], spec[2], spec[3], spec[4]
        pre = spec[5] if len(spec) > 5 else (0, 0, 0, 0)
        angle = spec[6] if len(spec) > 6 else 0
        tile = sign_tile(os.path.join(PLAYFIELD, art), mw, pre, angle)
        x, y = int(cx * SX - tile.width / 2), int(cy * SY - tile.height / 2)
        signs.append((tile, x, y))
        psd.append(PixelLayer.frompil(tile, psd, name, left=x, top=y))

    scenes = []
    for spec in SCENES + DANCERS:
        name, art, box = spec[0], spec[1], spec[2]
        pre = spec[3] if len(spec) > 3 else (0, 0, 0, 0)
        tile, x, y = scene_tile(os.path.join(PLAYFIELD, art), box, pre)
        scenes.append((tile, x, y))
        psd.append(PixelLayer.frompil(tile, psd, name, left=x, top=y))

    psd.append(PixelLayer.frompil(Image.new("RGBA", (W, H), NAVY), psd, "navy field"))

    ref_path = os.path.join(PLAYFIELD, "labels_reference.jpg")
    ref = Image.open(ref_path).convert("RGBA").resize((W, H), Image.LANCZOS)
    guide = PixelLayer.frompil(ref, psd, "guide - reference map (hidden)")
    guide.visible = False
    psd.append(guide)

    psd.save(OUT)
    print(f"wrote {OUT}")

    # Manual composite preview: navy -> scenes -> signs -> labels -> ghosted map.
    preview = Image.new("RGBA", (W, H), NAVY)
    for tile, x, y in scenes:
        preview.alpha_composite(tile, (x, y))
    for tile, x, y in signs:
        preview.alpha_composite(tile, (x, y))
    for name, text, fpath, size, color, angle, mx, my, weight in LABELS:
        mx, my = LABEL_MOVES.get(name, (mx, my))
        tile = render(text, fpath, size, color, angle, weight)
        preview.alpha_composite(tile, (int(mx * SX - tile.width / 2),
                                       int(my * SY - tile.height / 2)))
    ghost = ref.copy()
    ghost.putalpha(110)
    preview.alpha_composite(ghost)
    preview.resize((518, 1024), Image.LANCZOS).convert("RGB").save("/tmp/overlay_preview.png")
    print("preview /tmp/overlay_preview.png")


if __name__ == "__main__":
    build()
