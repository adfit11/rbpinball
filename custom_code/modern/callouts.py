"""Voice callouts over the music: event pools, no repeats, and occasional quips."""

import os
import random
import re

from ruamel.yaml import YAML
from mpf.core.mode import Mode

from custom_code.modern import settings
from custom_code.modern.catalogue import ROOT

SCRIPT = os.path.join("sounds", "modern_voice", "script.yaml")
MENTIONS = {
    "bar": r"\bbar\b|\bbartender",
    "kitchen": r"\bkitchen|\bcook\b",
    "bandstand": r"\bbandstand|\bband\b",
    "coat_check": r"\bcoat check",
    "booths": r"\bbooths?\b|\bhostess",
}


def names_only(text, allow):
    """Whether a line names no club location outside `allow`."""
    return not any(re.search(pattern, text, re.IGNORECASE)
                   for location, pattern in MENTIONS.items() if location not in allow)


def load_script(root=ROOT):
    with open(os.path.join(root, SCRIPT), encoding="utf-8") as handle:
        data = YAML(typ="safe").load(handle)
    pools = {}
    for character, info in data["characters"].items():
        for pool, lines in info["pools"].items():
            for number, text in enumerate(lines, 1):
                name = f"{character}_{pool}_{number:02d}"
                path = f"sounds/modern_voice/{character}/{name}.mp3"
                pools.setdefault(f"{character}_{pool}", []).append(
                    {"character": character, "speaker": info["name"], "text": text, "path": path})
    return data, pools


class ModernCallouts(Mode):
    """Game-long mode; features post modern_callout{pool=...}."""

    def mode_start(self, **kwargs):
        _, self.pools = load_script()
        self.last = {}
        self.last_spoken = self.machine.clock.get_time()
        self.last_lock_hint = self.last_spoken
        self.add_mode_event_handler("modern_callout", self._callout)
        self.add_mode_event_handler("modern_round_prompt", self._round_prompt)
        self.add_mode_event_handler("tilt_warning", self._callout, pool="mc_tilt_warning")
        self.add_mode_event_handler("tilt", self._callout, pool="mc_tilt")
        self.delay.reset(ms=settings.QUIP_CHECK_MS, name="quip", callback=self._quip)

    def _callout(self, pool=None, queue=False, allow=None, fallback=None, **kwargs):
        lines = self.pools.get(pool)
        if lines and allow is not None:
            lines = [l for l in lines if names_only(l["text"], allow)]
            if not lines and fallback:
                return self._callout(fallback, queue)
        if not lines:
            self.debug_log("No voice pool %s", pool)
            return
        choices = [l for l in lines if l is not self.last.get(pool)] or lines
        line = random.choice(choices)
        self.last[pool] = line
        self.last_spoken = self.machine.clock.get_time()
        self.machine.events.post("modern_voice", pool=pool, file="res://" + line["path"],
                                 speaker=line["speaker"], text=line["text"], queue=queue)

    def _round_prompt(self, key="", **kwargs):
        """One shot prompt for the chosen round, from whichever character has something to say about it."""
        pools = [p for p in self.pools if p == f"mc_mode_{key}" or p.endswith(f"_prompt_{key}")]
        if not pools:
            return
        last = self.last.get(f"round_prompt_{key}")
        pool = random.choice([p for p in pools if p != last] or pools)
        self.last[f"round_prompt_{key}"] = pool
        self._callout(pool, queue=True)

    def _quip(self):
        self.delay.reset(ms=settings.QUIP_CHECK_MS, name="quip", callback=self._quip)
        game = self.machine.game
        if not game or not game.player or game.player.modern_counting_bonus:
            return
        quiet = (self.machine.clock.get_time() - self.last_spoken) * 1000
        if quiet >= settings.QUIP_GAP_MS and random.random() < settings.QUIP_CHANCE:
            party = self.machine.modes.get("modern_rent_party")
            jukebox = self.machine.modes.get("modern_jukebox")
            in_base = (party and party.active and not party.multiball and not party.building
                       and not (jukebox and jukebox.active and jukebox.busy))
            if in_base and random.random() < 0.5:
                locked = min(2, int(game.player.modern_locked_balls))
                if locked >= 2 and game.player.modern_nickel:
                    suffix = "_rent_party_ready"
                else:
                    suffix = f"_multiball_hint_{locked}"
                hint_pools = [p for p in self.pools if p.endswith(suffix)]
                if hint_pools:
                    self._callout(random.choice(hint_pools))
                    return
            pool = random.choice([p for p in self.pools if p.startswith("regulars_") and "_prompt_" not in p] or [None])
            if pool:
                self._callout(pool)

    def _lock_hint_due(self):
        """The lock is still to be lit, and nothing else (a song or Rent Party) owns the playfield."""
        from custom_code.modern.jukebox import song_mode_running
        player = self.machine.game.player
        party = self.machine.modes["modern_rent_party"] if "modern_rent_party" in self.machine.modes else None
        if not party or not party.active or party.multiball or party.building:
            return False
        if player.modern_lock_lit or party.locked_balls >= settings.LOCKS_FOR_MULTIBALL or song_mode_running(self.machine):
            return False
        return (self.machine.clock.get_time() - self.last_lock_hint) * 1000 >= settings.LOCK_HINT_GAP_MS
