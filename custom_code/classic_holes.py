"""Classic's captured-ball awards and release timing."""

from mpf.core.mode import Mode

from custom_code.classic_bonus import count_bonus_unit

OUTLANE_EXTRA_MS = 7000


class ClassicHoles(Mode):

    def mode_start(self, **kwargs):
        self.player.classic_extra_ball_ready = 0
        self.player.classic_outlane_extra_ready = 0
        self.player.classic_special_ready = 0
        self.add_mode_event_handler("ball_hold_classic_saucer_held_ball", self._saucer_captured)
        self.add_mode_event_handler("ball_hold_classic_firepit_held_ball", self._firepit_captured)
        self.add_mode_event_handler("s_outlane_right_5_active", self._right_outlane)

    def _saucer_captured(self, **kwargs):
        self.player.score += 3000 * self.player.classic_playfield_multiplier
        if self.player.classic_special_ready:
            self.player.classic_special_ready = 0
            points = 50000 * self.player.classic_playfield_multiplier
            self.player.score += points
            self.machine.coils["c_Replay_Knock"].pulse()
            self.machine.events.post("classic_award_special", points=points)
        if self.player.classic_bonus_units == 19:
            self.player.classic_counting_bonus = 1
            self.machine.events.post(
                "classic_bar_tab_collect",
                total=19000 * self.player.classic_bonus_multiplier,
                multiplier=self.player.classic_bonus_multiplier,
            )
            self.delay.add(ms=150, callback=self._seismic_tick)
        else:
            self.delay.add(ms=1000, callback=self._release, hole="saucer")

    def _seismic_tick(self):
        if count_bonus_unit(self.player):
            self.delay.add(ms=150, callback=self._seismic_tick)
        else:
            self.player.classic_counting_bonus = 0
            self.player.classic_bonus_units = 1
            self._release("saucer")

    def _firepit_captured(self, **kwargs):
        self.player.score += 5000 * self.player.classic_playfield_multiplier
        if self.player.classic_extra_ball_ready:
            self.player.classic_extra_ball_ready = 0
            self.machine.events.post("classic_award_firepit_extra")
        if self.player.classic_outlane_extra_ready:
            self._cancel_outlane_extra()
            self.machine.events.post("classic_award_outlane_extra")
        self.delay.add(ms=1000, callback=self._release, hole="firepit")

    def _right_outlane(self, **kwargs):
        self.machine.playfield.mark_playfield_active_from_device_action(self.name)
        if self.player.classic_gate_open:
            self.player.score += 1000 * self.player.classic_playfield_multiplier
            self.machine.events.post("classic_side_door_save")
            self.machine.events.post("classic_close_gate")
            if not (self.player.classic_extra_ball_ready or self.player.classic_outlane_extra_ready):
                self.player.classic_outlane_extra_ready = 1
                self.machine.events.post("classic_outlane_extra_lit")
                self.delay.reset(ms=OUTLANE_EXTRA_MS, name="outlane_extra",
                                 callback=self._outlane_extra_expire)
        else:
            self.player.score += 5000 * self.player.classic_playfield_multiplier

    def _outlane_extra_expire(self):
        self.player.classic_outlane_extra_ready = 0

    def _cancel_outlane_extra(self, **kwargs):
        self.player.classic_outlane_extra_ready = 0
        self.delay.remove("outlane_extra")

    def _release(self, hole):
        self.machine.events.post(f"classic_release_{hole}")

    def mode_stop(self, **kwargs):
        self.player.classic_counting_bonus = 0
