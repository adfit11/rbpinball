"""Modern ball savers: left-outlane Bouncer (Drop the Needle) and right-outlane Side Door gate (Coat Check)."""

from mpf.core.mode import Mode

from custom_code.modern import settings
from custom_code.modern.lamps import FLASH, director

GATE_LAMP = "l_xxx_43"
OUTLANE_EXTRA_MS = 7000


class ModernBallSaver(Mode):

    def mode_start(self, **kwargs):
        self.player.modern_ball_saver_ready = 0
        self.player.modern_gate_ready = 0
        self.player.modern_gate_open = 0
        self.add_mode_event_handler("modern_ball_saver_qualified", self.ready)
        self.add_mode_event_handler("s_outlane_left_6_active", self._used)
        self.add_mode_event_handler("drop_target_bank_top_bank_down", self._qualify_gate)
        self.add_mode_event_handler("drop_target_bank_right_bank_down", self._qualify_gate)
        self.add_mode_event_handler("s_spot_target_36_active", self._spot_hit)
        self.add_mode_event_handler("s_outlane_right_5_active", self._right_outlane)
        for event in ("tilt", "slam_tilt"):
            self.add_mode_event_handler(event, self.clear)

    @property
    def lamps(self):
        return director(self.machine)

    def ready(self, silent=False, **kwargs):
        if not self.player.modern_ball_saver_ready:
            self.player.modern_ball_saver_ready = 1
            self.machine.coils["c_classic_ball_saver"].pulse()
            if not silent:
                self.machine.events.post("modern_ball_saver_ready")
                self.machine.events.post("modern_callout", pool="mc_ball_saver_lit", queue=True)

    def _used(self, **kwargs):
        if self.player.modern_ball_saver_ready:
            self.player.modern_ball_saver_ready = 0
            self.machine.events.post("modern_ball_saved")
            self.machine.events.post("modern_callout", pool="doorman_ball_saved")

    def _qualify_gate(self, **kwargs):
        if self.player.modern_gate_ready or self.player.modern_gate_open:
            return
        self.player.modern_gate_ready = 1
        self.lamps.set("gate", GATE_LAMP, FLASH)
        self.machine.events.post("modern_gate_ready")
        self.machine.events.post("modern_callout", pool="coat_check_gate_ready", queue=True)

    def _spot_hit(self, **kwargs):
        if not self.player.modern_gate_ready:
            return
        self.player.modern_gate_ready = 0
        self.player.modern_gate_open = 1
        self.lamps.clear("gate")
        self.machine.events.post("modern_open_gate")
        self.machine.events.post("modern_callout", pool="coat_check_gate_open")

    def _right_outlane(self, **kwargs):
        if not self.player.modern_gate_open:
            return
        self.player.modern_gate_open = 0
        self.machine.events.post("modern_side_door_save")
        self.machine.events.post("modern_close_gate")
        self.machine.events.post("modern_callout", pool="doorman_side_door_save")
        player = self.player
        if player.modern_extra_ball_lit or player.modern_outlane_extra_ready:
            return
        if player.modern_extra_balls_earned >= settings.MAX_EXTRA_BALLS:
            return
        player.modern_outlane_extra_ready = 1
        self.machine.events.post("modern_outlane_extra_lit")
        self.machine.events.post("modern_callout", pool="mc_extra_ball_lit", queue=True)
        self.machine.events.post("modern_overlay", title="EXTRA BALL LIT!",
                                 subtitle="Shoot the Kitchen — a few seconds!", ms=2200, style="gold")
        self.delay.reset(ms=OUTLANE_EXTRA_MS, name="outlane_extra", callback=self._outlane_extra_expire)

    def _outlane_extra_expire(self):
        self.player.modern_outlane_extra_ready = 0
        self.machine.events.post("modern_outlane_extra_expired")

    def clear(self, **kwargs):
        self.player.modern_ball_saver_ready = 0
        self.player.modern_gate_ready = 0
        self.player.modern_gate_open = 0
        self.player.modern_outlane_extra_ready = 0
        try:
            self.lamps.clear("gate")
        except KeyError:
            pass
        self.machine.events.post("modern_close_gate")

    def mode_stop(self, **kwargs):
        self.clear()
