#!/usr/bin/env python3
"""Generate game artwork with Gemini image models.

Usage:
  ~/art/bin/python tools/generate_art.py --prompt "..." --out images/modern/stage/musician_L_bass.jpg \
      [--ref docs/art/cast_sheet.png ...] [--model gemini-3-pro-image] [--aspect 4:3] [--size 2K]

Reads GEMINI_API_KEY from the environment (falls back to the export in ~/.zshrc).
--ref images keep the cast and style consistent across assets.
"""

import argparse
import os
import re
import sys

from google import genai
from google.genai import types
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def api_key():
    key = os.environ.get("GEMINI_API_KEY")
    if key:
        return key
    zshrc = os.path.expanduser("~/.zshrc")
    if os.path.exists(zshrc):
        m = re.search(r'GEMINI_API_KEY="?([^"\n]+)"?', open(zshrc).read())
        if m:
            return m.group(1)
    sys.exit("GEMINI_API_KEY not set (env or ~/.zshrc)")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--prompt", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--ref", nargs="*", default=[])
    p.add_argument("--model", default="gemini-3-pro-image")
    p.add_argument("--aspect", default="16:9")
    p.add_argument("--size", default="2K")
    args = p.parse_args()

    contents = [args.prompt]
    for ref in args.ref:
        contents.append(Image.open(ref))

    client = genai.Client(api_key=api_key())
    resp = client.models.generate_content(
        model=args.model,
        contents=contents,
        config=types.GenerateContentConfig(
            response_modalities=["IMAGE"],
            image_config=types.ImageConfig(aspect_ratio=args.aspect, image_size=args.size),
        ),
    )

    out = os.path.join(ROOT, args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    saved = False
    for part in resp.candidates[0].content.parts:
        if part.inline_data is not None:
            with open(out, "wb") as f:
                f.write(part.inline_data.data)
            saved = True
    if not saved:
        text = "".join(p.text or "" for p in resp.candidates[0].content.parts)
        sys.exit(f"no image returned. model said: {text[:500]}")
    print(out)


if __name__ == "__main__":
    main()
