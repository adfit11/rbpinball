"""The Bar (saucer) and Kitchen (fire pit): holds, extra balls and the special."""

from mpf.core.mode import Mode
from mpf.platforms.virtual import VirtualHardwarePlatform

from custom_code.modern import settings
from custom_code.modern.jukebox import song_mode_running
from custom_code.modern.lamps import FLASH, SOLID, director
from custom_code.modern.scoring import award

HOLES = {"bar": "ball_hold_modern_saucer_held_ball", "kitchen": "ball_hold_modern_firepit_held_ball"}
DEVICES = ("bd_classic_saucer", "bd_classic_firepit")
BALL_HOLDS = {"bar": ("modern_saucer", "bd_classic_saucer"), "kitchen": ("modern_firepit", "bd_classic_firepit")}


def plain_virtual(machine):
    """mpf -x: nothing moves the simulated ball out when a kicker fires (mpf -X does)."""
    return type(machine.default_platform) is VirtualHardwarePlatform


class ModernHoles(Mode):

    def mode_start(self, **kwargs):
        self.hold_ms = {}
        self._timed_extra_ball = False
        for hole, event in HOLES.items():
            self.add_mode_event_handler(event, self._captured, hole=hole)
        for device in DEVICES:
            self.add_mode_event_handler(f"balldevice_{device}_ejecting_ball", self._ejecting, device=device)
        for hole, (_, device) in BALL_HOLDS.items():
            self.add_mode_event_handler(f"balldevice_{device}_ball_eject_success", self._resync, hole=hole)
        self.add_mode_event_handler("modern_light_extra_ball", self._light_extra_ball)
        self.add_mode_event_handler("modern_side_door_save", self._light_side_door_extra_ball)
        self.add_mode_event_handler("modern_light_special", self._light_special)
        self._show()

    @property
    def lamps(self):
        return director(self.machine)

    def extend(self, hole, ms):
        """Hold the captured ball longer; call from a modern_hole_held handler."""
        self.hold_ms[hole] = max(self.hold_ms.get(hole, 0), ms)
        if self.delay.check(hole):
            self.delay.reset(ms=self.hold_ms[hole], name=hole, callback=self._release, hole=hole)

    def _captured(self, hole, **kwargs):
        self.hold_ms[hole] = settings.HOLE_HOLD_MS
        self.machine.events.post("modern_ball_held", hole=hole)
        spoke = self._nickel_hunt_spoke()
        self.machine.modes["modern"].location_hit(hole)
        song = song_mode_running(self.machine)  # a lit special waits for the song to end; an extra ball never waits
        if hole == "kitchen" and self.player.modern_extra_ball_lit:
            self.player.modern_extra_ball_lit = 0
            self._timed_extra_ball = False
            self.delay.remove("side_door_extra_ball")
            self.player.modern_extra_balls_earned += 1
            self.machine.events.post("modern_award_extra_ball")
            self.machine.events.post("modern_callout", pool="mc_extra_ball")
            self.machine.events.post("modern_callout", pool="cook_extra_ball", queue=True)
            spoke = True
        if hole == "bar" and self.player.modern_special_state == 1 and not song:
            sets = self.player.modern_sets_completed
            base_special = settings.SCORE_SPECIAL + settings.SPECIAL_SET_STEP * sets
            self.machine.coils["c_Replay_Knock"].pulse()
            points = award(self.machine, base_special, "special")
            self.player.modern_sets_completed += 1
            self.player.modern_round_songs = 0
            self.player.modern_special_state = 0
            next_set = self.player.modern_sets_completed + 1
            jukebox = self.machine.modes.get("modern_jukebox")
            if jukebox and jukebox.active:
                jukebox._show()
            nickels = self.machine.modes.get("modern_nickels")
            next_cost = nickels.cost() if (nickels and nickels.active) else (1 + self.player.modern_sets_completed)
            self.machine.events.post("modern_set_completed", set_num=next_set, nickel_cost=next_cost)
            self.machine.events.post("modern_special_awarded", points=points, set_num=next_set,
                                     nickel_cost=next_cost)
            self.machine.events.post("modern_callout", pool="bartender_special")
            self.machine.events.post("modern_callout", pool="mc_jukebox_price_up", queue=True)
            spoke = True
        if not spoke:
            self.machine.events.post("modern_callout", pool=settings.LOCATIONS[hole][2] + "_held", queue=True)
        self.machine.events.post("modern_hole_held", hole=hole)
        self._show()
        self.delay.reset(ms=self.hold_ms[hole], name=hole, callback=self._release, hole=hole)

    def _nickel_hunt_spoke(self):
        """The nickel hunt already answers every location hit while it is hunting."""
        nickels = self.machine.modes["modern_nickels"]
        return nickels.active and nickels.hunting()

    def _ejecting(self, device, **kwargs):
        if plain_virtual(self.machine):
            self.delay.add(ms=100, callback=self.machine.default_platform.virtual_remove_ball_from_device,
                           ball_device=device)

    def _release(self, hole):
        self.machine.events.post("modern_ball_released", hole=hole)
        self.machine.events.post(f"modern_release_{hole}")
        self._resync(hole)

    def _resync(self, hole, **kwargs):
        """A hole that kicked its ball out on a stale eject would otherwise stay "full" and ignore every later ball."""
        hold_name, device_name = BALL_HOLDS[hole]
        hold, device = self.machine.ball_holds[hold_name], self.machine.ball_devices[device_name]
        if hold.balls_held > device.balls:
            self.info_log("%s holds %s balls but %s has %s; resyncing", hold_name, hold.balls_held,
                          device_name, device.balls)
            hold.balls_held = device.balls
            if not device.balls:
                hold.hold_queue.clear()

    def _light_extra_ball(self, **kwargs):
        player = self.player
        if player.modern_extra_ball_lit:
            if self._timed_extra_ball:
                self._timed_extra_ball = False
                self.delay.remove("side_door_extra_ball")
            return
        if player.modern_extra_balls_earned >= settings.MAX_EXTRA_BALLS:
            points = award(self.machine, settings.SCORE_EXTRA_BALL_OVERFLOW, "extra_ball_overflow")
            self.machine.events.post("modern_extra_ball_overflow", points=points)
            self.machine.events.post("modern_overlay", title="EXTRA BALL BONUS!",
                                     subtitle=f"Max Extra Balls reached  •  +{points:,}", ms=2200, style="gold")
            return
        player.modern_extra_ball_lit = 1
        self._timed_extra_ball = False
        self.machine.events.post("modern_extra_ball_lit")
        self.machine.events.post("modern_callout", pool="mc_extra_ball_lit")
        self._show()

    def _light_side_door_extra_ball(self, **kwargs):
        player = self.player
        if player.modern_extra_ball_lit:
            if self._timed_extra_ball:
                self.delay.reset(ms=settings.SIDE_DOOR_EXTRA_BALL_MS, name="side_door_extra_ball",
                                 callback=self._expire_side_door_extra_ball)
            return
        if player.modern_extra_balls_earned >= settings.MAX_EXTRA_BALLS:
            return
        player.modern_extra_ball_lit = 1
        self._timed_extra_ball = True
        self.delay.reset(ms=settings.SIDE_DOOR_EXTRA_BALL_MS, name="side_door_extra_ball",
                         callback=self._expire_side_door_extra_ball)
        self._show()

    def _expire_side_door_extra_ball(self, **kwargs):
        if not self._timed_extra_ball:
            return
        self._timed_extra_ball = False
        self.player.modern_extra_ball_lit = 0
        self._show()

    def _light_special(self, **kwargs):
        if self.player.modern_special_state == 0:
            self.player.modern_special_state = 1
            self.machine.events.post("modern_special_lit")
            self.machine.events.post("modern_callout", pool="mc_special_lit")
        self._show()

    def _show(self):
        lamps = self.lamps
        # The Kitchen shares this lamp: it flashes as a target, but stays solid while extra ball is lit.
        lamps.set("extra_ball", settings.EXTRA_BALL_LAMP, SOLID if self.player.modern_extra_ball_lit else 0)
        special = self.player.modern_special_state == 1
        lamps.set("special", settings.SPECIAL_LAMP, FLASH if special else 0)
        lamps.set("special", settings.LOCATIONS["bar"][1], FLASH if special else 0)

    def mode_stop(self, **kwargs):
        self._timed_extra_ball = False
        self.delay.remove("side_door_extra_ball")
        self.player.modern_extra_ball_lit = 0
        try:
            self.lamps.clear("extra_ball")
            self.lamps.clear("special")
        except KeyError:
            pass
