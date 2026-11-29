"""Render every line in sounds/classic_voice/script.yaml to an MP3.

Usage: ~/tts/bin/python tools/classic/generate_voices.py [--force] [--only POOL[,POOL...]]
Existing files are kept unless --force is given, so recorded replacements survive.
Lines render through ElevenLabs when ELEVENLABS_API_KEY is set, otherwise Piper.
"""

import argparse
import os
import sys

from ruamel.yaml import YAML

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import tts  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
VOICE_DIR = os.path.join(ROOT, "sounds", "classic_voice")


def render(text, script, out):
    if "elevenlabs" in script and os.environ.get("ELEVENLABS_API_KEY"):
        raw = tts.temp_wav(".mp3")
        tts.speak_elevenlabs(text, script["elevenlabs"], script.get("elevenlabs_model", "eleven_v4"), raw)
        tts.to_mp3(raw, out, "96k", ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100"])
        os.remove(raw)
        return
    wav = tts.temp_wav()
    tts.speak_wav(text, script["voice"], wav)
    tts.to_mp3(wav, out, "64k", ["-af", "highpass=f=120,lowpass=f=7000"])
    os.remove(wav)


def main(force=False, only=None):
    with open(os.path.join(VOICE_DIR, "script.yaml"), encoding="utf-8") as handle:
        script = YAML(typ="safe").load(handle)
    made = 0
    for pool, lines in script["pools"].items():
        if only and pool not in only:
            continue
        for number, text in enumerate(lines, 1):
            out = os.path.join(VOICE_DIR, f"classic_{pool}_{number:02d}.mp3")
            if os.path.exists(out) and not force:
                continue
            render(text, script, out)
            made += 1
    print(f"generated {made} voice files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Render the Classic voice script.")
    parser.add_argument("--force", action="store_true", help="re-render files that already exist")
    parser.add_argument("--only", help="comma-separated pools to render, e.g. multiball,tilt")
    args = parser.parse_args()
    main(args.force, args.only.split(",") if args.only else None)
