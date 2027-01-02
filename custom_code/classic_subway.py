"""Count crater passages that travel to the subway."""

from mpf.core.mode import Mode


class ClassicSubway(Mode):
    """Infer subway arrival after each debounced crater passage."""

    TRAVEL_MS = 2500
    FIRST_BALL_TIMEOUT_MS = 6000
    BOUNCE_SECONDS = .75
    # Ejects shake crater 4, and a contact held closed can blip open.
    QUIET_SECONDS = 1.5
    MIN_OPEN_SECONDS = .05
    EJECTORS = ("bd_trough", "bd_classic_subway_lock", "bd_classic_subway_kicker")
    CRATERS = ("s_ramp_1_34", "s_ramp_2_24", "s_ramp_3_14", "s_ramp_4_4")
    LOCK_LAMPS = (17, 18)
    BUILD_UP_MS = 8000  # the riser and announcement before the locked balls are released
    BUILD_CHASE_MS = 140
    # A two-lamp chase runs the jukebox crater lamps (24-27) into the Back Room locks (17, 18).
    BUILD_CHASE = (24, 25, 26, 27, 17, 18)

    def mode_start(self, **kwargs):
        self._last_hits = {}
        self._opened = {}
        self._quiet_until = -100
        self._pending_arrivals = 0
        self._flash_on = True
        self._building = False
        self._chase_step = 0
        for crater, switch in enumerate(self.CRATERS, 1):
            self.add_mode_event_handler(switch + "_active", self._crater_hit, switch=switch, crater=crater)
            self.add_mode_event_handler(switch + "_inactive", self._crater_open, switch=switch)
        for device in self.EJECTORS:
            self.add_mode_event_handler("balldevice_{}_ejecting_ball".format(device), self._eject)
        self.add_mode_event_handler("multiball_lock_classic_subway_lock_full", self._build_up)
        self.add_mode_event_handler("tilt", self._cancel_build_up)
        self.add_mode_event_handler("slam_tilt", self._cancel_build_up)
        self.add_mode_event_handler("player_classic_locks", self._refresh_lock_lamps)
        self.add_mode_event_handler("player_classic_multiball", self._refresh_lock_lamps)
        self._refresh_lock_lamps()

    def _build_up(self, **kwargs):
        """The third lock holds every ball while the riser plays; the multiball starts when it peaks."""
        self._building = True
        self._chase_step = 0
        self.machine.events.post("classic_jam_session_build_up", ms=self.BUILD_UP_MS)
        self._write_chase()
        self.delay.reset(ms=self.BUILD_CHASE_MS, name="jam_chase", callback=self._jam_chase)
        self.delay.reset(ms=self.BUILD_UP_MS, name="build_up", callback=self._release)

    def _jam_chase(self):
        if not self._building:
            return
        self._chase_step += 1
        self._write_chase()
        self.delay.reset(ms=self.BUILD_CHASE_MS, name="jam_chase", callback=self._jam_chase)

    def _write_chase(self):
        lit = {self.BUILD_CHASE[self._chase_step % 6], self.BUILD_CHASE[(self._chase_step + 1) % 6]}
        for number in self.BUILD_CHASE:
            self.machine.lights["l_xxx_{:02d}".format(number)].color(
                "white" if number in lit else "black", priority=self.priority, key="jam_build")

    def _clear_chase(self):
        for number in self.BUILD_CHASE:
            self.machine.lights["l_xxx_{:02d}".format(number)].remove_from_stack_by_key("jam_build")

    def _release(self):
        self._building = False
        self.delay.remove("jam_chase")
        self._clear_chase()
        self.machine.events.post("classic_jam_session_go")

    def _cancel_build_up(self, **kwargs):
        """A tilt or mode stop cancels the party; free the back room so the next ball can be served."""
        if not self._building:
            return
        self._building = False
        self.delay.remove("build_up")
        self.delay.remove("jam_chase")
        self._clear_chase()
        self.machine.ball_devices["bd_classic_subway_lock"].eject_all()

    def _refresh_lock_lamps(self, **kwargs):
        if self._building:
            return  # the chase owns the lock lamps until the release
        self.delay.remove("lock_flash")
        if self.player.classic_multiball:
            self._flash_on = True
            self._show_lock_lamps()
            self.delay.reset(ms=200, name="lock_flash", callback=self._toggle_lock_flash)
        else:
            self._show_lock_lamps()

    def _toggle_lock_flash(self):
        if not self.player.classic_multiball or self._building:
            return
        self._flash_on = not self._flash_on
        self._show_lock_lamps()
        self.delay.reset(ms=200, name="lock_flash", callback=self._toggle_lock_flash)

    def _show_lock_lamps(self):
        if self.player.classic_multiball:
            lit = set(self.LOCK_LAMPS) if self._flash_on else set()
        else:
            locks = self.player.classic_locks
            lit = {lamp for index, lamp in enumerate(self.LOCK_LAMPS, 1) if locks >= index}
        for number in self.LOCK_LAMPS:
            self.machine.lights[f"l_xxx_{number:02d}"].color(
                "white" if number in lit else "black", priority=self.priority, key=self.name
            )

    def _crater_open(self, switch, **kwargs):
        self._opened[switch] = self.machine.clock.get_time()

    def _eject(self, **kwargs):
        self._quiet_until = self.machine.clock.get_time() + self.QUIET_SECONDS

    def _crater_hit(self, switch, crater, **kwargs):
        now = self.machine.clock.get_time()
        if (crater == 4 and now < self._quiet_until) or now - self._opened.get(switch, -100) < self.MIN_OPEN_SECONDS:
            self.info_log("Ignored %s: eject vibration or brief contact opening", switch)
            return
        if now - self._last_hits.get(switch, -100) < self.BOUNCE_SECONDS:
            return
        self._last_hits[switch] = now
        self._crater_passed(crater)
        in_play = max(1, self.machine.game.balls_in_play) if self.machine.game else 1
        if self._pending_arrivals < in_play:
            self._pending_arrivals += 1
            self.delay.add(ms=self.TRAVEL_MS, callback=self._arrived, elapsed_ms=self.TRAVEL_MS)
        else:
            self.info_log("Skipped duplicate subway arrival for %s (%d already in transit for %d ball(s) in play)",
                          switch, self._pending_arrivals, in_play)

    def _crater_passed(self, crater):
        targets = self.machine.modes["classic_targets"]
        lit = bool(targets.crater_index and crater >= targets.crater_index)
        if lit:
            self.machine.events.post("classic_lock_qualified")
        self.machine.events.post("classic_crater_passed", crater=crater, lit=lit)

    def mode_stop(self, **kwargs):
        self._cancel_build_up()
        self.delay.remove("lock_flash")
        for number in self.LOCK_LAMPS:
            self.machine.lights[f"l_xxx_{number:02d}"].remove_from_stack_by_key(self.name)

    def _arrived(self, elapsed_ms):
        device = self.machine.ball_devices["bd_classic_subway_lock"]
        counter = device.ball_count_handler.counter
        if (self.machine.variables.get_machine_var("lisy_hardware") and counter._last_count == 0
                and not self.machine.switch_controller.is_active(self.machine.switches["s_subway_lock_10"])):
            if elapsed_ms >= self.FIRST_BALL_TIMEOUT_MS:
                self._pending_arrivals = max(0, self._pending_arrivals - 1)
                device.log.error("Crater ball did not reach subway switch 10")
                self.machine.events.post("classic_subway_arrival_unconfirmed")
                return
            self.delay.add(ms=100, callback=self._arrived, elapsed_ms=elapsed_ms + 100)
            return
        self._pending_arrivals = max(0, self._pending_arrivals - 1)
        counter.crater_ball_arrived()
