"""Song modes: one rule per jukebox slot, run while that slot's song plays."""

import random

from mpf.core.mode import Mode
from mpf.platforms.virtual import VirtualHardwarePlatform

from custom_code.modern import ambient
from custom_code.modern import settings as S
from custom_code.modern.lamps import FLASH, director
from custom_code.modern.scoring import award

LOC = S.LOCATION_NAMES
TARGET_SHOOT_POOLS = {
    "bar": ("mc_shoot_bar", "bartender_shoot_bar", "cook_shoot_bar", "bandleader_shoot_bar",
            "doorman_shoot_bar", "hostess_shoot_bar"),
    "kitchen": ("mc_shoot_kitchen", "cook_shoot_kitchen", "bartender_shoot_kitchen",
                "bandleader_shoot_kitchen", "coat_check_shoot_kitchen"),
    "bandstand": ("mc_shoot_bandstand", "bandleader_shoot_bandstand", "bartender_shoot_bandstand",
                  "doorman_shoot_bandstand", "hostess_shoot_bandstand"),
    "coat_check": ("mc_shoot_coat_check", "coat_check_shoot_coat_check", "bartender_shoot_coat_check",
                   "doorman_shoot_coat_check", "hostess_shoot_coat_check"),
    "booths": ("mc_shoot_booths", "hostess_shoot_booths", "bartender_shoot_booths",
               "cook_shoot_booths", "coat_check_shoot_booths"),
    "jukebox": ("mc_shoot_jukebox", "bartender_shoot_jukebox", "bandleader_shoot_jukebox",
                "doorman_shoot_jukebox"),
    "bumpers": ("mc_shoot_bumpers", "bartender_shoot_bumpers", "bandleader_shoot_bumpers",
                "hostess_shoot_bumpers"),
}


def drain_value(start, end, total_ms, elapsed_ms):
    return int(max(end, start - (start - end) * min(1.0, elapsed_ms / total_ms)))


class SongRule:
    key = ""
    title = ""
    goal = ""
    ends_on_complete = False
    round_ms = S.ROUND_MS  # the song fades out here if it is longer
    ambient = "guide"  # the background lamp pattern while this rule runs (custom_code/modern/ambient.py)
    intro_pool = None  # a character's line after the MC introduces the mode
    how = ()  # the steps on the stage's instruction card while the ball is held

    def __init__(self, songs):
        self.songs, self.machine, self.mode = songs, songs.machine, songs
        self.completed = False

    @property
    def lamps(self):
        return director(self.machine)

    def now_ms(self):
        return self.songs.song_ms()

    def pay(self, value, source):
        return award(self.machine, value, source)

    def flash(self, locations):
        self.lamps.clear("song")
        for loc in locations:
            self.lamps.set("song", S.LOCATIONS[loc][1], FLASH)
        self.machine.events.post("modern_song_targets", locations=",".join(locations))

    def announce_target(self, target, queue=False):
        pools = TARGET_SHOOT_POOLS.get(target)
        if not pools:
            return
        last = getattr(self.songs, "_last_shoot_pool", None)
        choices = [p for p in pools if p != last] or list(pools)
        pool = random.choice(choices)
        self.songs._last_shoot_pool = pool
        self.machine.events.post("modern_callout", pool=pool, queue=queue)

    def shot(self, title=None, subtitle="", pool=None):
        """A mode shot: every playfield lamp bursts bottom to top, the screen flashes, and an optional overlay and callout."""
        self.machine.events.post("modern_song_shot", mode=self.key)
        if title:
            self.machine.events.post("modern_overlay", title=title, subtitle=subtitle, ms=1500, style="gold")
        if pool:
            self.machine.events.post("modern_callout", pool=pool)

    def complete(self):
        if not self.completed:
            self.completed = True
            self.songs.completed(self)

    def status(self):
        return ""

    def progress(self):
        """(done, goal) for the HUD's progress dots; (0, 0) when the mode has no count."""
        return 0, 0

    def ambient_speed(self):
        return 1.0

    def start(self): pass

    def stop(self):
        self.lamps.clear("song")
        self.lamps.clear_ambient("song")

    def tick(self): pass
    def on_location(self, location): pass
    def on_crater(self, crater, lit): pass
    def on_spin(self): pass
    def on_bumper(self): pass
    def on_hole_held(self, hole): pass
    def on_tap(self): pass
    def on_ball_saved(self): pass
    def on_song_end(self): pass


class HurryUp(SongRule):
    key = "hurry_up"
    title, goal, ends_on_complete = "HURRY-UP", "Shoot the flashing location before it drains!", True
    how = ('A club location flashes and its value drains from 150K to 25K', 'Shoot it before time runs out for +50K & a record played')
    round_ms = S.HURRY_MS

    def start(self):
        self._ended = False
        self.target = random.choice(LOC)
        self.started = self.now_ms()
        self.flash([self.target])
        self.announce_target(self.target, queue=True)
        self.machine.events.post("modern_hurry_up_started", ms=S.HURRY_MS, start=S.HURRY_START, end=S.HURRY_END,
                                 target=S.LOCATIONS[self.target][0])

    def value(self):
        return drain_value(S.HURRY_START, S.HURRY_END, S.HURRY_MS, self.now_ms() - self.started)

    def ambient_speed(self):
        return 1 + 1.5 * min(1.0, (self.now_ms() - self.started) / S.HURRY_MS)

    def tick(self):
        if not self._ended and self.now_ms() - self.started >= S.HURRY_MS:
            self._ended = True
            self.machine.events.post("modern_hurry_up_ended", collected=False, value=0)
            self.songs.failed(self, end_song=True)

    def on_location(self, location):
        if location == self.target and not self._ended:
            self._ended = True
            self.machine.events.post("modern_hurry_up_ended", collected=True, value=self.value())
            self.pay(self.value(), "hurry_up")
            self.shot()
            self.complete()

    def on_song_end(self):
        if not self._ended and self.now_ms() - self.started >= S.HURRY_MS - TICK_MS:
            self._ended = True
            self.machine.events.post("modern_hurry_up_ended", collected=False, value=0)
            self.songs.failed(self, end_song=False)

    def status(self):
        return f"SHOOT {S.LOCATIONS[self.target][0].upper()}  •  {self.value():,}"


class Ladder(SongRule):
    key = "ladder"
    title, goal, ends_on_complete = "LADDER", "Climb four rungs at the Kitchen", True
    how = ('Shoot the Kitchen (left saucer) to climb each rung', 'Pays 15K → 30K → 45K → 60K, plus +50K & a record played')

    def start(self):
        self.rung = 0
        self.flash(["kitchen"])
        self.announce_target("kitchen", queue=True)

    def next_value(self):
        return S.LADDER_RUNGS[self.rung] if self.rung < len(S.LADDER_RUNGS) else None

    def ambient_speed(self):
        return 1 + 0.3 * self.rung

    def on_hole_held(self, hole):
        if hole == "kitchen" and self.rung < len(S.LADDER_RUNGS):
            self.machine.modes["modern_holes"].extend("kitchen", S.LADDER_HOLD_MS)
            value = self.next_value()
            self.pay(value, "ladder")
            self.rung += 1
            after = self.next_value()
            remaining = len(S.LADDER_RUNGS) - self.rung
            pool = None if remaining == 0 else ("mc_song_rung_last" if remaining == 1 else "mc_song_rung")
            self.shot(f"RUNG {self.rung}!", f"{value:,}  •  " + (f"Next {after:,}" if after else "Top of the ladder!"),
                      pool)
            if after is None:
                self.lamps.clear("song")
                self.complete()

    def status(self):
        after = self.next_value()
        where = f"NEXT {after // 1000}K AT THE KITCHEN" if after else "TOP RUNG"
        return where

    def progress(self):
        return self.rung, len(S.LADDER_RUNGS)


class BuildAndCollect(SongRule):
    key = "build_and_collect"
    title, goal = "BUILD AND COLLECT", "Spin the Bandstand to build the pot, collect at the Bar"
    how = ('Spin the Bandstand (left spinner) to build the pot', 'Shoot the Bar (top saucer) 2 times to collect +50K & a record played')

    def start(self):
        self.pot, self.per_spin, self.collects = 0, S.POT_START, 0
        self.flash(["bandstand", "bar"])
        self.announce_target("bandstand", queue=True)

    def on_spin(self):
        self.pot += self.per_spin
        self.machine.events.post("modern_pot_spin", pot=self.pot, gain=self.per_spin)
        self.per_spin += S.POT_STEP

    def on_location(self, location):
        if location == "bar" and self.pot:
            points = self.pay(self.pot + S.POT_COLLECT_BONUS, "pot")
            self.pot, self.per_spin = 0, S.POT_START
            self.collects += 1
            sub = (f"BAR COLLECT ({self.collects}/{S.POT_COLLECTS})"
                   if self.collects <= S.POT_COLLECTS else "BAR COLLECT!")
            self.shot(f"+{points:,}", sub)
            if self.collects >= S.POT_COLLECTS:
                self.complete()
            else:
                self.announce_target("bandstand", queue=True)

    def status(self):
        return f"POT {self.pot:,}  •  collect at the Bar"

    def progress(self):
        return self.collects, S.POT_COLLECTS


class RovingShot(SongRule):
    key = "roving_shot"
    title, goal, ends_on_complete = "ROVING SHOT", "Chase the moving shot. Tap green once to freeze it", True
    how = ('The lit shot moves every 6 s — tap Right Green to freeze it', 'Hit it 3 times (45K each) for +50K & a record played')

    def start(self):
        self.hits, self.frozen_until, self.freeze_used = 0, 0, False
        self.target = random.choice(LOC)
        self.moved = self.now_ms()
        self.mode.machine.modes["modern"].take_green("song")
        self.flash([self.target])
        self.announce_target(self.target, queue=True)

    def tick(self):
        now = self.now_ms()
        if now >= self.frozen_until and now - self.moved >= S.ROVE_MS:
            self.target = random.choice([l for l in LOC if l != self.target])
            self.moved = now
            self.flash([self.target])
            self.announce_target(self.target)

    def on_tap(self):
        if not self.freeze_used:
            self.freeze_used = True
            self.frozen_until = self.now_ms() + S.ROVE_FREEZE_MS
            self.moved = self.frozen_until - S.ROVE_MS

    def on_location(self, location):
        if location == self.target and self.hits < S.ROVE_HITS:
            self.pay(S.ROVE_VALUE, "roving")
            self.shot()
            self.hits += 1
            if self.hits >= S.ROVE_HITS:
                self.lamps.clear("song")
                self.complete()

    def stop(self):
        super().stop()
        self.machine.modes["modern"].release_green("song")

    def status(self):
        return f"SHOOT {S.LOCATIONS[self.target][0].upper()}"

    def progress(self):
        return self.hits, S.ROVE_HITS


class JukeboxJackpot(SongRule):
    key = "jukebox_jackpot"
    title, goal, ends_on_complete = "JUKEBOX JACKPOT", "Shoot the buttons on the jukebox!", True
    how = ('The jukebox buttons (top-right) pay a growing jackpot', 'Hit 3 jackpots to complete for +50K & a record played')
    round_ms = S.JACKPOT_ROUND_MS

    def start(self):
        self.jackpots = 0
        for light in S.CRATER_LAMPS:
            self.lamps.set("song", light, FLASH)
        self.announce_target("jukebox", queue=True)

    def value(self, crater):
        return S.JACKPOT_VALUES[crater - 1] + S.JACKPOT_STEP * self.jackpots

    def ambient_speed(self):
        return 1 + 0.3 * self.jackpots

    def on_crater(self, crater, lit):
        if self.completed:
            return
        value = self.value(crater)
        self.pay(value, "jukebox_jackpot")
        self.jackpots += 1
        self.machine.events.post("modern_song_jackpot", crater=crater, value=value, count=self.jackpots)
        self.shot("JACKPOT!", f"{value:,}  •  Button {crater}", "mc_song_jackpot")
        if self.jackpots >= S.JACKPOTS_TO_COMPLETE:
            self.complete()

    def status(self):
        values = "  ".join(f"{n}: {self.value(n) // 1000}K" for n in range(1, len(S.JACKPOT_VALUES) + 1))
        return f"JUKEBOX {values}"

    def progress(self):
        return self.jackpots, S.JACKPOTS_TO_COMPLETE


class PartyTime(SongRule):
    key = "party_time"
    title, goal = "PARTY TIME", "Double scoring and the Bouncer is ready. Survive the record!"
    how = ('Every score is doubled and the Bouncer is armed', 'Survive the record for 100K + 50K & a record played')
    ambient = "party"  # full-table Party Time dance light show (keeps Bouncer visible)

    def start(self):
        self.machine.game.player.modern_score_factor = S.PARTY_FACTOR
        self.machine.modes["modern_ball_saver"].ready(silent=True)

    def on_ball_saved(self):
        self.machine.modes["modern_ball_saver"].ready(silent=True)

    def on_song_end(self):
        self.pay(S.LAST_DANCE_AWARD, "last_dance")
        self.complete()

    def stop(self):
        super().stop()
        self.machine.game.player.modern_score_factor = 1

    def status(self):
        return "Everything scores double  •  play anywhere"


class OrderUp(SongRule):
    key = "order_up"
    title, goal, ends_on_complete = "ORDER UP", "Pick up at the Kitchen, deliver before it gets cold", True
    how = ('Pick up the order at the Kitchen (left saucer)', 'Deliver it to the flashing spot before it cools (+50K & a record played)')
    intro_pool = "cook_order_up"

    def start(self):
        self.destination, self.started = None, 0
        self.flash(["kitchen"])
        self.announce_target("kitchen", queue=True)

    def on_hole_held(self, hole):
        if hole == "kitchen" and self.destination is None and not self.completed:
            self.machine.modes["modern_holes"].extend("kitchen", 1000 + S.HOLE_HOLD_MS)
            self.pay(S.ORDER_PICKUP, "order_pickup")
            self.shot()
            self.destination = random.choice([l for l in LOC if l != "kitchen"])
            self.started = self.now_ms()
            self.machine.events.post("modern_callout", pool=f"cook_order_up_{self.destination}")
            self.machine.events.post("modern_overlay", title="ORDER UP!",
                                     subtitle=f"Deliver to {S.LOCATIONS[self.destination][0]}", ms=2000, style="gold")
            self.flash([self.destination])

    def value(self):
        return drain_value(S.ORDER_START, S.ORDER_END, S.ORDER_MS, self.now_ms() - self.started)

    def ambient_speed(self):
        return 1 + 1.5 * min(1.0, (self.now_ms() - self.started) / S.ORDER_MS) if self.destination else 1.0

    def ambient_origin(self):
        """A delivery runs from the Kitchen to the table."""
        return S.LAMP_XY[S.LOCATIONS["kitchen"][1]] if self.destination else ambient.FLIPPERS

    def tick(self):
        if self.destination and self.now_ms() - self.started >= S.ORDER_MS:
            self.destination = None
            self.songs.failed(self, end_song=True)

    def on_location(self, location):
        if self.destination and location == self.destination:
            self.pay(self.value(), "delivery")
            self.shot()
            self.destination = None
            self.lamps.clear("song")
            self.complete()

    def status(self):
        if self.completed:
            return "ORDER DELIVERED"
        if self.destination:
            return f"DELIVER TO {S.LOCATIONS[self.destination][0]}  {self.value():,}"
        return "ORDER UP  •  pick up at the Kitchen"


class RequestNight(SongRule):
    key = "request_night"
    title, goal, ends_on_complete = "REQUEST NIGHT", "Take a request at any 4 locations", True
    how = ('Hit any 4 of the 5 spots: Bar, Kitchen, Booths, Bandstand & Coat Check', 'Complete 4 requests for +50K & a record played')

    def start(self):
        self.remaining = list(LOC)
        self.done = 0
        self.flash(self.remaining)

    def on_location(self, location):
        if location in self.remaining and not self.completed:
            self.remaining.remove(location)
            self.done += 1
            self.pay(S.REQUEST_VALUES[self.done - 1], "request")
            self.shot()
            if self.done >= S.REQUESTS_TO_COMPLETE:
                self.lamps.clear("song")
                self.pay(S.FINAL_REQUEST_AWARD, "final_request")
                self.complete()
            else:
                self.flash(self.remaining)

    def ambient_speed(self):
        return 1 + 0.2 * self.done

    def status(self):
        return "OPEN SPOTS: " + ", ".join(S.LOCATIONS[loc][0].removeprefix("the ").upper() for loc in self.remaining)

    def progress(self):
        return self.done, S.REQUESTS_TO_COMPLETE


class DanceFloor(SongRule):
    key = "dance_floor"
    title, goal = "DANCE FLOOR", "Bumpers score 3×. Pack the floor with 20 hits"
    how = ('Bumpers score 3× (3,000 each)', 'Reach 20 bumper hits for 75K + 50K & a record played')
    ambient = "ripple"  # rings spread out from the bumpers on every hit

    def start(self):
        self.hits = 0
        self.machine.game.player.modern_bumper_factor = S.DANCE_FACTOR
        self.announce_target("bumpers", queue=True)

    def on_bumper(self):
        self.hits += 1
        self.lamps.ambient_kick()
        if self.hits == S.DANCE_HITS:
            self.pay(S.PACKED_FLOOR_AWARD, "packed_floor")
            self.complete()

    def stop(self):
        super().stop()
        self.machine.game.player.modern_bumper_factor = 1

    def status(self):
        return f"DANCERS {self.hits} / {S.DANCE_HITS}"

    def progress(self):
        return self.hits, S.DANCE_HITS


class HitMe(SongRule):
    key = "hit_me"
    title, goal, ends_on_complete = "HIT ME!", "Tap green to stop the dial, then hit the lit location", True
    how = ('Tap Right Green to stop the dial, then shoot where it lands', 'Hit 2 targets (60K each) for +50K & a record played')

    def start(self):
        self.hits = 0
        self.mode.machine.modes["modern"].take_green("song")
        self.spin_dial()

    def spin_dial(self):
        self.spinning, self.index, self.target = True, 0, None
        self.spun_at = self.stepped = self.now_ms()
        self._show_dial()

    def _show_dial(self, index=None):
        """The on-screen dial turns with the lamps and stops where they do; index -1 hides it."""
        self.machine.events.post("modern_hit_me_dial", index=self.index if index is None else index,
                                 spinning=self.spinning, names="|".join(S.LOCATIONS[loc][0].removeprefix("the ") for loc in LOC))

    def tick(self):
        if not self.spinning:
            return
        now = self.now_ms()
        if now - self.stepped >= S.DIAL_STEP_MS:
            self.stepped = now
            self.index = (self.index + 1) % len(LOC)
            self.flash([LOC[self.index]])
            self._show_dial()
        if now - self.spun_at >= S.DIAL_AUTO_STOP_MS:
            self.stop_dial()

    def stop_dial(self):
        self.spinning = False
        self.target = LOC[self.index]
        self.flash([self.target])
        self._show_dial()
        self.announce_target(self.target)
        self.machine.events.post("modern_overlay", title="HIT ME!", subtitle=S.LOCATIONS[self.target][0], ms=1200)

    def on_tap(self):
        if self.spinning:
            self.stop_dial()

    def on_location(self, location):
        if self.target and location == self.target:
            self.pay(S.HIT_ME_VALUE, "hit_me")
            self.shot()
            self.hits += 1
            if self.hits >= S.HIT_ME_HITS:
                self.complete()
            else:
                self.spin_dial()

    def stop(self):
        super().stop()
        self.machine.modes["modern"].release_green("song")
        self._show_dial(-1)

    def status(self):
        return "THE DIAL IS SPINNING..." if self.spinning else f"SHOOT {S.LOCATIONS[self.target][0].upper()}"

    def progress(self):
        return self.hits, S.HIT_ME_HITS


SLOT_RULES = {1: HurryUp, 2: Ladder, 3: BuildAndCollect, 4: RovingShot, 5: JukeboxJackpot,
              6: PartyTime, 7: OrderUp, 8: RequestNight, 9: DanceFloor, 10: HitMe}
TICK_MS = 100


class ModernSongs(Mode):

    def mode_start(self, **kwargs):
        self.rule = None
        self.add_mode_event_handler("modern_song_started", self._song_started)
        self.add_mode_event_handler("modern_song_clock_started", self._clock_started)
        self.add_mode_event_handler("modern_song_ended", self._song_ended)
        self.add_mode_event_handler("modern_location_hit", self._forward, method="on_location", arg="location")
        self.add_mode_event_handler("modern_crater_entered", self._crater)
        self.add_mode_event_handler("modern_spin", self._forward, method="on_spin")
        self.add_mode_event_handler("modern_bumper_hit", self._forward, method="on_bumper")
        self.add_mode_event_handler("modern_hole_held", self._forward, method="on_hole_held", arg="hole")
        self.add_mode_event_handler("modern_tap", self._tap)
        self.add_mode_event_handler("modern_ball_saved", self._forward, method="on_ball_saved")
        self.add_mode_event_handler("tilt", self._tilt)
        self.add_mode_event_handler("modern_song_paused", self._paused)
        self.add_mode_event_handler("modern_song_resumed", self._resumed)
        if isinstance(self.machine.default_platform, VirtualHardwarePlatform):
            self.add_mode_event_handler("s_flipper_left_active", self._debug_end_round)
        self.paused_total, self.paused_at = 0, None

    def _debug_end_round(self, **kwargs):
        """Monitor/virtual-only testing shortcut: Left Flipper scores a bit and ends the active artist round."""
        jukebox = self.machine.modes["modern_jukebox"]
        if not jukebox.song:
            return
        if self.rule:
            self.rule.pay(25_000, "debug_test")
        else:
            award(self.machine, 25_000, "debug_test")
        jukebox.end_song()

    def _wall_ms(self):
        return self.machine.clock.get_time() * 1000

    def song_ms(self):
        """Song-clock time: wall time minus time the ball spent held, so challenges pause with the song."""
        held = self.paused_total + (self._wall_ms() - self.paused_at if self.paused_at is not None else 0)
        return self._wall_ms() - held

    def _paused(self, **kwargs):
        if self.paused_at is None:
            self.paused_at = self._wall_ms()

    def _resumed(self, **kwargs):
        if self.paused_at is not None:
            self.paused_total += self._wall_ms() - self.paused_at
            self.paused_at = None

    def _song_started(self, slot, **kwargs):
        """The music and the mode's introduction; the rule itself starts with the round clock."""
        rule = SLOT_RULES[slot]
        self.machine.events.post("modern_song_mode_started", slot=slot, title=rule.title, goal=rule.goal)
        self.machine.events.post("modern_callout", pool="mc_song_start", queue=True)
        self.machine.events.post("modern_callout", pool=f"mc_mode_{rule.key}", queue=True)
        if rule.intro_pool:
            self.machine.events.post("modern_callout", pool=rule.intro_pool, queue=True)

    def _clock_started(self, slot, **kwargs):
        """The ball is back in play: targets, timers and drains begin."""
        self.paused_total, self.paused_at = 0, None  # a hold left over from the previous song
        self.rule = SLOT_RULES[slot](self)
        self.rule.start()
        self.rule.lamps.set_ambient("song", self.rule.ambient, self.rule)
        self._tick()

    def _tick(self):
        if not self.rule:
            return
        if self.paused_at is None:
            self.rule.tick()
        if self.rule:
            done, goal = self.rule.progress()
            self.machine.events.post("modern_mode_status", text=self.rule.status(), done=done, goal=goal)
            self.delay.reset(ms=TICK_MS, name="tick", callback=self._tick)

    def _forward(self, method, arg=None, **kwargs):
        if self.rule:
            getattr(self.rule, method)(*([kwargs[arg]] if arg else []))

    def _crater(self, crater, lit, **kwargs):
        if self.rule:
            self.rule.on_crater(crater, lit)

    def _tap(self, owner="", **kwargs):
        if self.rule and owner == "song":
            self.rule.on_tap()

    def completed(self, rule):
        player = self.machine.game.player
        base = S.SONG_COMPLETION_AWARD + S.SONG_COMPLETION_SET_STEP * player.modern_sets_completed
        points = award(self.machine, base, "song_complete")
        self.machine.events.post("modern_song_completed", title=rule.title, points=points)
        self.machine.events.post("modern_overlay", title="SONG COMPLETE!", subtitle=f"{rule.title}  +{points:,}",
                                 ms=2000)
        self.machine.events.post("modern_callout", pool="mc_song_complete")
        if rule.ends_on_complete:
            self.machine.modes["modern_jukebox"].end_song(reason="completed")

    def failed(self, rule, end_song=False):
        self.machine.events.post("modern_song_failed", title=rule.title)
        self.machine.events.post("modern_overlay", title="THE RECORD SKIPPED", subtitle=rule.title, ms=1800)
        self.machine.events.post("modern_callout", pool="mc_song_failed")
        if end_song:
            self.machine.modes["modern_jukebox"].end_song(reason="failed")

    def _song_ended(self, reason="ended", **kwargs):
        rule, self.rule = self.rule, None
        self.delay.remove("tick")
        if rule is None:
            return
        if reason == "ended":
            rule.on_song_end()
            if not rule.completed:
                self.machine.events.post("modern_song_failed", title=rule.title)
                self.machine.events.post("modern_overlay", title="SONG OVER", subtitle=rule.title, ms=1500)
        rule.stop()
        self.machine.events.post("modern_mode_status", text="", done=0, goal=0)

    def _tilt(self, **kwargs):
        self.machine.modes["modern_jukebox"].end_song(reason="tilt")

    def mode_stop(self, **kwargs):
        if self.rule:
            self.rule.stop()
            self.rule = None
