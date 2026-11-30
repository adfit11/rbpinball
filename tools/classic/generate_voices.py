"""Render every line in sounds/classic_voice/script.yaml and sounds/selection_voice/script.yaml to MP3s.

Usage: ~/tts/bin/python tools/classic/generate_voices.py [--force] [--only POOL[,POOL...]]
Existing files are kept unless --force is given, so recorded replacements survive.
Each line uses its speaker's voice from the Modern cast; lines render through ElevenLabs when
ELEVENLABS_API_KEY is set, otherwise Piper.
"""

import argparse
import os
import sys

from ruamel.yaml import YAML

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import tts  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
VOICE_DIRS = {"classic": "classic_voice", "selection": "selection_voice"}


def load(path):
    with open(path, encoding="utf-8") as handle:
        return YAML(typ="safe").load(handle)


def render(text, info, model, out, number):
    if "elevenlabs" in info and os.environ.get("ELEVENLABS_API_KEY"):
        voices = info["elevenlabs"] if isinstance(info["elevenlabs"], list) else [info["elevenlabs"]]
        raw = tts.temp_wav(".mp3")
        tts.speak_elevenlabs(text, voices[(number - 1) % len(voices)], model, raw)
        tts.to_mp3(raw, out, "96k", ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100"])
        os.remove(raw)
        return
    wav = tts.temp_wav()
    tts.speak_wav(text, info["voice"], wav)
    tts.to_mp3(wav, out, "64k", ["-af", "highpass=f=120,lowpass=f=7000"])
    os.remove(wav)


def main(force=False, only=None):
    made = 0
    for prefix, folder in VOICE_DIRS.items():
        voice_dir = os.path.join(ROOT, "sounds", folder)
        script = load(os.path.join(voice_dir, "script.yaml"))
        cast = load(os.path.join(ROOT, script["characters"]))
        model = cast.get("elevenlabs_model", "eleven_v4")
        for pool, entry in script["pools"].items():
            if only and pool not in only:
                continue
            for number, line in enumerate(entry["lines"], 1):
                line = line if isinstance(line, dict) else {"text": line}
                out = os.path.join(voice_dir, f"{prefix}_{pool}_{number:02d}.mp3")
                if os.path.exists(out) and not force:
                    continue
                render(line["text"], cast["characters"][line.get("speaker", entry["speaker"])], model, out, number)
                made += 1
    print(f"generated {made} voice files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Render the Classic and game-selection voice scripts.")
    parser.add_argument("--force", action="store_true", help="re-render files that already exist")
    parser.add_argument("--only", help="comma-separated pools to render, e.g. jam_session,tilt")
    args = parser.parse_args()
    main(args.force, args.only.split(",") if args.only else None)
