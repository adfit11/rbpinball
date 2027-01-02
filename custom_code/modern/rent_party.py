"""Top-bank lock qualification, physical subway locks (stealable: Gate Crasher), and Rent Party multiball."""

import random

from mpf.core.mode import Mode
from mpf.platforms.virtual import VirtualHardwarePlatform

from custom_code.modern import settings as S
from custom_code.modern.jukebox import song_mode_running
from custom_code.modern.lamps import FLASH, director
from custom_code.modern.scoring import award

LOCK_DEVICE = "bd_classic_subway_lock"
LOCK_1_POOLS = (
    "mc_ball_locked_1",
    "bartender_ball_locked_1",
    "bandleader_ball_locked_1",
    "hostess_ball_locked_1",
    "doorman_ball_locked_1",
)
LOCK_2_POOLS = (
    "mc_ball_locked_2",
    "bartender_ball_locked_2",
    "bandleader_ball_locked_2",
    "cook_ball_locked_2",
    "coat_check_ball_locked_2",
)
RENT_PARTY_READY_POOLS = (
    "mc_rent_party_ready",
    "bartender_rent_party_ready",
    "bandleader_rent_party_ready",
    "hostess_rent_party_ready",
)
MULTIBALL_ONE_AWAY_POOLS = (
    "mc_multiball_hint_2",
    "hostess_multiball_hint_2",
    "cook_multiball_hint_2",
)


class ModernRentParty(Mode):
    _owners = None
    _owners_game = None

    @property
    def lock_owners(self):
        """Player numbers, in lock order, of the balls locked during this game."""
        if self._owners_game is not self.machine.game:
            self._owners_game, self._owners = self.machine.game, []
        return self._owners

    def mode_start(self, **kwargs):
        self.player.modern_lock_lit = 0
        self.multiball = False
        self.jackpots = 0
        self.super_lit = False
        self.total = 0
        self.building = False
        self.launching = False
        self._debug_draining = False
        self.add_mode_event_handler("multiball_lock_modern_subway_lock_full", self._build_up)
        self.add_mode_event_handler("classic_subway_arrival_unconfirmed", self._cancel_launch)
        self.add_mode_event_handler("modern_location_hit", self._location)
        self.add_mode_event_handler("modern_crater_entered", self._crater)
        self.add_mode_event_handler("multiball_lock_modern_subway_lock_locked_ball", self._locked)
        self.add_mode_event_handler("multiball_modern_rent_party_started", self._party_started)
        self.add_mode_event_handler("multiball_modern_rent_party_ended", self._party_ended)
        self.add_mode_event_handler(f"balldevice_{LOCK_DEVICE}_ball_count_changed", self._update_locks)
        self.add_mode_event_handler("modern_nickel_awarded", self._on_nickel)
        self.add_mode_event_handler("modern_song_ended", self._on_song_ended)
        for event in ("modern_selector_opened", "modern_song_started", "modern_song_ended", "player_modern_nickel"):
            self.add_mode_event_handler(event, self._show_lock)
        if isinstance(self.machine.default_platform, VirtualHardwarePlatform):
            self.add_mode_event_handler("s_flipper_left_active", self._debug_end_multiball)
        self._update_locks()
        self._show_lock()

    @property
    def lamps(self):
        return director(self.machine)

    @property
    def locked_balls(self):
        return self.machine.ball_devices[LOCK_DEVICE].balls

    def _update_locks(self, **kwargs):
        if self.machine.game and self.machine.game.player:
            self.machine.game.player.modern_locked_balls = self.locked_balls
        self._show_lock()

    def _lock_states(self):
        """(steady, flash) lamp sets for LOCK 1 (L17) and LOCK 2 (L18):
        flash = qualified, steady = locked, both flashing = Rent Party."""
        lamps = S.LOCK_LAMPS
        if self.multiball:
            return set(), set(lamps)
        locked = min(self.locked_balls, len(lamps))
        lit = bool(self.player.modern_nickel) and not song_mode_running(self.machine)
        self.player.modern_lock_lit = 1 if lit else 0
        steady = set(lamps[:locked])
        if lit:
            flash = set(lamps) if locked >= len(lamps) else {lamps[locked]}
            return steady - flash, flash
        return steady, set()

    def _show_lock(self, **kwargs):
        """Drive the lock lamps directly like Classic does — at this mode's priority (130)
        nothing (ambient shows, shot shows) can mask a locked-ball indicator."""
        self.delay.remove("lock_lamps")
        self._lock_flash_on = True
        self._write_lock_lamps()
        if self._lock_states()[1]:
            self.delay.reset(ms=S.FLASH_MS, name="lock_lamps", callback=self._toggle_lock_lamps)

    def _toggle_lock_lamps(self):
        self._lock_flash_on = not self._lock_flash_on
        self._write_lock_lamps()
        if self._lock_states()[1]:
            self.delay.reset(ms=S.FLASH_MS, name="lock_lamps", callback=self._toggle_lock_lamps)

    def _write_lock_lamps(self):
        steady, flash = self._lock_states()
        for lamp in S.LOCK_LAMPS:
            on = lamp in steady or (lamp in flash and self._lock_flash_on)
            self.machine.lights[lamp].color(
                "white" if on else "black", priority=self.priority, key="modern_locks")

    def _show_party_lamps(self):
        """Direct the player during Rent Party: flash all Jukebox craters for Jackpots, then flash the Bar for Super."""
        self.lamps.clear("rent_party")
        if not self.multiball:
            return
        if self.super_lit:
            self.lamps.set("rent_party", S.LOCATIONS["bar"][1], FLASH)
        else:
            for light in S.CRATER_LAMPS:
                self.lamps.set("rent_party", light, FLASH)

    # Lock qualification ----------------------------------------------------
    def _location(self, location, **kwargs):
        if self.multiball and self.super_lit and location == "bar":
            self.super_lit = False
            self._show_party_lamps()
            super_val = self.super_jackpot_value()
            self.total += award(self.machine, super_val, "super_jackpot")
            self.machine.events.post("modern_super_jackpot", total=self.total, value=super_val,
                                     next_value=self.jackpot_value())
            self.machine.events.post("modern_overlay", title="SUPER JACKPOT!", subtitle="The rent is paid!",
                                     ms=2500, style="gold")
            self.machine.events.post("modern_callout", pool="mc_super_jackpot")

    def _on_nickel(self, **kwargs):
        if self.multiball or self.building or song_mode_running(self.machine):
            return
        if self.locked_balls >= S.LOCKS_FOR_MULTIBALL - 1:
            self.machine.events.post("modern_callout", pool=random.choice(RENT_PARTY_READY_POOLS), queue=True)

    def _on_song_ended(self, **kwargs):
        if self.multiball or self.building:
            return
        if self.locked_balls >= S.LOCKS_FOR_MULTIBALL - 1 and not self.player.modern_nickel:
            self.machine.events.post("modern_callout", pool=random.choice(MULTIBALL_ONE_AWAY_POOLS), queue=True)

    # Locks -----------------------------------------------------------------
    def qualify_lock(self, lit):
        """Called by the jukebox when spending a Nickel on a lit crater; locks the ball."""
        if (lit and not self.multiball and self.machine.game.balls_in_play == 1
                and self.locked_balls < S.LOCKS_FOR_MULTIBALL):
            if self.locked_balls >= S.LOCKS_FOR_MULTIBALL - 1:
                self.launching = True
            self.machine.events.post("modern_lock_qualified")
            return True
        return False

    def _cancel_launch(self, **kwargs):
        self.launching = False

    def _locked(self, total_balls_locked=0, **kwargs):
        self.lock_owners.append(self.player.number)
        self._update_locks()
        self.player.modern_lock_lit = 0
        self._show_lock()
        award(self.machine, S.SCORE_BALL_LOCKED, "ball_locked")
        count = self.locked_balls
        self.machine.events.post("modern_ball_locked", count=count)
        if song_mode_running(self.machine):
            return
        if count == 1:
            self.machine.events.post("modern_overlay", title="BALL 1 LOCKED!",
                                     subtitle="1 in the Back Room — 2 more for RENT PARTY MULTIBALL!",
                                     ms=2600, style="gold")
            self.machine.events.post("modern_callout", pool=random.choice(LOCK_1_POOLS))
        elif count == 2:
            self.machine.events.post("modern_overlay", title="BALL 2 LOCKED!",
                                     subtitle="2 in the Back Room — next Nickel starts RENT PARTY MULTIBALL!",
                                     ms=2600, style="gold")
            self.machine.events.post("modern_callout", pool=random.choice(LOCK_2_POOLS))

    # Rent Party --------------------------------------------------------------
    def _build_up(self, **kwargs):
        """The third lock holds every ball while the riser plays; the multiball starts when it peaks."""
        self.building = True
        self.lamps.set_ambient("rent_party", "build_up")
        self.machine.events.post("modern_rent_party_build_up", ms=S.RENT_PARTY_BUILD_UP_MS)
        self.machine.events.post("modern_overlay", title="THE BACK ROOM IS FULL!", subtitle="Get ready for the RENT PARTY…",
                                 ms=S.RENT_PARTY_BUILD_UP_MS, style="gold")
        self.machine.events.post("modern_callout", pool="mc_rent_party_build_up")
        self.delay.reset(ms=S.RENT_PARTY_BUILD_UP_MS, name="build_up",
                         callback=self.machine.events.post, event="modern_rent_party_go")

    def _party_started(self, **kwargs):
        owners = self.lock_owners
        crasher = any(owner != self.player.number for owner in owners)
        self._owners = []
        self.building = False
        self.launching = False
        self.multiball, self.jackpots, self.super_lit, self.total = True, 0, False, 0
        jukebox = self.machine.modes["modern_jukebox"]
        if jukebox.active:
            jukebox._count_song()
        self.lamps.set_ambient("rent_party", "multiball")
        self._show_party_lamps()
        self.player.modern_lock_lit = 0
        self._show_lock()
        if crasher:
            self.machine.events.post("modern_gate_crasher", player=self.player.number)
            self.machine.events.post("modern_overlay", title="GATE CRASHER!",
                                     subtitle=f"Player {self.player.number} crashed the party!", ms=2500, style="red")
            self.machine.events.post("modern_callout", pool="doorman_gate_crasher")
        self.machine.events.post("modern_rent_party_started", gate_crasher=crasher, jackpot=self.jackpot_value(),
                                 super_value=self.super_jackpot_value(), jackpots_for_super=S.JACKPOTS_FOR_SUPER, total=0)
        self.machine.events.post("modern_overlay", title="RENT PARTY MULTIBALL!",
                                 subtitle="Hit the Jukebox 3× for Jackpots → Shoot the Bar for Super Jackpot!",
                                 ms=3500, style="gold")
        self.machine.events.post("modern_callout", pool="mc_rent_party")

    def jackpot_value(self):
        return S.JACKPOT_BASE + S.JACKPOT_SET_STEP * self.player.modern_sets_completed + S.JACKPOT_INCREMENT * self.jackpots

    def super_jackpot_value(self):
        return S.SUPER_JACKPOT + S.SUPER_JACKPOT_SET_STEP * self.player.modern_sets_completed

    def _crater(self, crater, lit, **kwargs):
        if not self.multiball:
            return
        self.total += award(self.machine, self.jackpot_value(), "jackpot")
        self.jackpots += 1
        self.machine.events.post("modern_jackpot", count=self.jackpots, next_value=self.jackpot_value(),
                                 total=self.total, jackpots_for_super=S.JACKPOTS_FOR_SUPER)
        step = self.jackpots % S.JACKPOTS_FOR_SUPER
        if step == 0 and not self.super_lit:
            self.super_lit = True
            self._show_party_lamps()
            super_val = self.super_jackpot_value()
            self.machine.events.post("modern_super_jackpot_lit", value=super_val, total=self.total)
            self.machine.events.post("modern_overlay", title="SUPER JACKPOT LIT!",
                                     subtitle=f"Shoot the Bar for {super_val:,}!", ms=2200, style="gold")
            self.machine.events.post("modern_callout",
                                     pool=random.choice(("mc_super_jackpot_lit", "bartender_super_jackpot_lit")))
            return
        self.machine.events.post("modern_overlay", title="JACKPOT!", subtitle=f"Next {self.jackpot_value():,}", ms=1500,
                                 style="gold")
        pool = "mc_jackpot_1" if step == 1 else ("mc_jackpot_2" if step == 2 else "mc_jackpot")
        self.machine.events.post("modern_callout", pool=pool)

    def _debug_end_multiball(self, **kwargs):
        """Monitor/virtual-only testing shortcut: Left Flipper drains extra balls down to 1 ball in play."""
        if not self.multiball or self._debug_draining or self.machine.game.balls_in_play <= 1:
            return
        self._debug_draining = True
        self._debug_drain_step()

    def _debug_drain_step(self):
        if not self.multiball or self.machine.game.balls_in_play <= 1:
            self._debug_draining = False
            return
        outhole = self.machine.ball_devices.get("bd_outhole")
        trough = self.machine.ball_devices.get("bd_trough")
        outhole_sw = self.machine.switches.get("s_trough_3_20")
        if (outhole and trough and outhole_sw and self.machine.playfield.balls > 1
                and outhole.state == "idle" and trough.state == "idle"
                and not self.machine.switch_controller.is_active(outhole_sw)):
            self.machine.switch_controller.process_switch("s_trough_3_20", state=1)
        self.delay.reset(ms=300, name="debug_multiball_drain", callback=self._debug_drain_step)

    def _party_ended(self, **kwargs):
        self.multiball, self.super_lit, self.launching, self._debug_draining = False, False, False, False
        self.delay.remove("debug_multiball_drain")
        self.lamps.clear("rent_party")
        self.lamps.clear_ambient("rent_party")
        self._update_locks()
        self._show_lock()
        self.machine.events.post("modern_rent_party_ended", total=self.total, jackpots=self.jackpots)
        self.machine.events.post("modern_overlay", title="RENT PARTY TOTAL", subtitle=f"{self.total:,}", ms=2500)
        if self.player.modern_round_songs >= S.SPECIAL_AFTER_SONGS:
            self.machine.events.post("modern_light_special")

    def mode_stop(self, **kwargs):
        self._debug_draining = False
        self.delay.remove("debug_multiball_drain")
        self.delay.remove("lock_lamps")
        for lamp in S.LOCK_LAMPS:
            self.machine.lights[lamp].remove_from_stack_by_key("modern_locks")
        self.lamps.clear("rent_party")
        self.lamps.clear_ambient("rent_party")
        if self.building:  # a tilt cancelled the party; free the back room so the next ball can be served
            self.building = False
            self.lock_owners.clear()
            self.machine.ball_devices[LOCK_DEVICE].eject_all()
