"""Top-bank lock qualification, physical subway locks (stealable: Gate Crasher), and Rent Party multiball."""

import random

from mpf.core.mode import Mode

from custom_code.modern import settings as S
from custom_code.modern.jukebox import song_mode_running
from custom_code.modern.lamps import FLASH, OFF, STEADY, director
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
        self.add_mode_event_handler("multiball_lock_modern_subway_lock_full", self._build_up)
        self.add_mode_event_handler("modern_location_hit", self._location)
        self.add_mode_event_handler("modern_bank_completed", self._bank)
        self.add_mode_event_handler("modern_crater_entered", self._crater)
        self.add_mode_event_handler("multiball_lock_modern_subway_lock_locked_ball", self._locked)
        self.add_mode_event_handler("multiball_modern_rent_party_started", self._party_started)
        self.add_mode_event_handler("multiball_modern_rent_party_ended", self._party_ended)
        self.add_mode_event_handler(f"balldevice_{LOCK_DEVICE}_ball_count_changed", self._update_locks)
        for event in ("modern_selector_opened", "modern_song_started", "modern_song_ended"):
            self.add_mode_event_handler(event, self._show_lock)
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

    def _show_lock(self, **kwargs):
        """Drive LOCK 1 (L17) and LOCK 2 (L18): flash = qualified, steady = locked, both flashing = Rent Party."""
        l1, l2 = S.LOCK_LAMPS
        if self.multiball:
            s1, s2 = FLASH, FLASH
        else:
            locked = self.locked_balls
            lit = bool(self.player.modern_lock_lit)
            if locked == 0:
                s1, s2 = (FLASH if lit else OFF), OFF
            elif locked == 1:
                s1, s2 = STEADY, (FLASH if lit else OFF)
            else:
                s1 = FLASH if lit else STEADY
                s2 = FLASH if lit else STEADY
        self.lamps.set("lock", l1, s1)
        self.lamps.set("lock", l2, s2)

    # Lock qualification ----------------------------------------------------
    def _location(self, location, **kwargs):
        if self.multiball and self.super_lit and location == "bar":
            self.super_lit = False
            self.lamps.clear("rent_party")
            self.total += award(self.machine, S.SUPER_JACKPOT, "super_jackpot")
            self.machine.events.post("modern_super_jackpot")
            self.machine.events.post("modern_overlay", title="SUPER JACKPOT!", subtitle="The rent is paid!",
                                     ms=2500, style="gold")
            self.machine.events.post("modern_callout", pool="mc_super_jackpot")

    def _bank(self, bank, **kwargs):
        """Completing the top bank lights the lock for one ball, at any time; the ball can lock once a crater may lock again."""
        player = self.player
        if bank != S.LOCK_BANK or player.modern_lock_lit:
            return
        if self.locked_balls >= S.LOCKS_FOR_MULTIBALL:
            return
        player.modern_lock_lit = 1
        self._show_lock()
        award(self.machine, S.SCORE_LOCK_LIT, "lock_lit")
        self.machine.events.post("modern_lock_lit")
        locked = self.locked_balls
        if locked == 0:
            title, sub = "LOCK 1 IS LIT!", "Shoot a lit Jukebox button to lock Ball 1"
        elif locked == 1:
            title, sub = "LOCK 2 IS LIT!", "Shoot a lit Jukebox button to lock Ball 2"
        else:
            title, sub = "RENT PARTY LOCK LIT!", "One more lit button starts 3-BALL MULTIBALL!"
        self.machine.events.post("modern_overlay", title=title, subtitle=sub, ms=2500, style="gold")
        self.machine.events.post("modern_callout", pool="mc_lock_lit")

    # Locks -----------------------------------------------------------------
    def qualify_lock(self, lit):
        """Called by the jukebox on any crater entry; returns whether this ball will be locked."""
        if (lit and self.player.modern_lock_lit and not self.multiball
                and self.machine.game.balls_in_play == 1 and self.locked_balls < S.LOCKS_FOR_MULTIBALL):
            self.machine.events.post("modern_lock_qualified")
            return True
        return False

    def _locked(self, total_balls_locked=0, **kwargs):
        self.lock_owners.append(self.player.number)
        self._update_locks()
        # One lock per completed top bank: the next lock needs the bank again.
        self.player.modern_lock_lit = 0
        self._show_lock()
        award(self.machine, S.SCORE_BALL_LOCKED, "ball_locked")
        count = self.locked_balls
        self.machine.events.post("modern_ball_locked", count=count)
        if count == 1:
            self.machine.events.post("modern_overlay", title="BALL 1 LOCKED!",
                                     subtitle="1 in the Back Room — complete Top Bank to light Lock 2",
                                     ms=2600, style="gold")
            self.machine.events.post("modern_callout", pool=random.choice(LOCK_1_POOLS))
        elif count == 2:
            self.machine.events.post("modern_overlay", title="BALL 2 LOCKED!",
                                     subtitle="2 in the Back Room — complete Top Bank for RENT PARTY MULTIBALL!",
                                     ms=2600, style="gold")
            self.machine.events.post("modern_callout", pool=random.choice(LOCK_2_POOLS))

    # Rent Party --------------------------------------------------------------
    def _build_up(self, **kwargs):
        """The third lock holds every ball while the riser plays; the multiball starts when it peaks."""
        self.building = True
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
        self.multiball, self.jackpots, self.super_lit, self.total = True, 0, False, 0
        self.lamps.set_ambient("rent_party", "multiball")
        self.player.modern_lock_lit = 0
        self._show_lock()
        if crasher:
            self.machine.events.post("modern_gate_crasher", player=self.player.number)
            self.machine.events.post("modern_overlay", title="GATE CRASHER!",
                                     subtitle=f"Player {self.player.number} crashed the party!", ms=2500, style="red")
            self.machine.events.post("modern_callout", pool="doorman_gate_crasher")
        self.machine.events.post("modern_rent_party_started", gate_crasher=crasher, jackpot=self.jackpot_value())
        self.machine.events.post("modern_overlay", title="RENT PARTY MULTIBALL!",
                                 subtitle="3 balls in play! Every lit button is a JACKPOT",
                                 ms=3500, style="gold")
        self.machine.events.post("modern_callout", pool="mc_rent_party")

    def jackpot_value(self):
        return S.JACKPOT_BASE + S.JACKPOT_INCREMENT * self.jackpots

    def _crater(self, crater, lit, **kwargs):
        if not self.multiball or not lit:
            return
        self.total += award(self.machine, self.jackpot_value(), "jackpot")
        self.jackpots += 1
        self.machine.events.post("modern_jackpot", count=self.jackpots, next_value=self.jackpot_value())
        self.machine.events.post("modern_overlay", title="JACKPOT!", subtitle=f"Next {self.jackpot_value():,}", ms=1500,
                                 style="gold")
        self.machine.events.post("modern_callout", pool="mc_jackpot")
        if self.jackpots == S.JACKPOTS_FOR_SUPER:
            self.super_lit = True
            self.lamps.set("rent_party", S.LOCATIONS["bar"][1], FLASH)
            self.machine.events.post("modern_super_jackpot_lit")
            self.machine.events.post("modern_overlay", title="SUPER JACKPOT LIT", subtitle="Shoot the Bar!", ms=2000)

    def _party_ended(self, **kwargs):
        self.multiball, self.super_lit = False, False
        self.lamps.clear("rent_party")
        self.lamps.clear_ambient("rent_party")
        self._update_locks()
        self._show_lock()
        self.machine.events.post("modern_rent_party_ended", total=self.total, jackpots=self.jackpots)
        self.machine.events.post("modern_overlay", title="RENT PARTY TOTAL", subtitle=f"{self.total:,}", ms=2500)
        self.machine.events.post("modern_light_extra_ball")

    def mode_stop(self, **kwargs):
        self.lamps.clear("rent_party")
        self.lamps.clear("lock")
        self.lamps.clear_ambient("rent_party")
        if self.building:  # a tilt cancelled the party; free the back room so the next ball can be served
            self.building = False
            self.lock_owners.clear()
            self.machine.ball_devices[LOCK_DEVICE].eject_all()
