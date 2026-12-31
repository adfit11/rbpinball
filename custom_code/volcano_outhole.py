"""Serve-settle guard for the outhole switch on the original Volcano trough."""

from mpf.devices.ball_device.switch_counter import SwitchCounter


class VolcanoOutholeCounter(SwitchCounter):
    """Defer outhole recounts until the trough pile settles after a kick.

    The serve release and the outhole's own kick-up both rattle the pile,
    and a resting ball can hold s_trough_3_20 closed for half a second —
    long enough to register a phantom drain and end the live ball. The
    recount is deferred, not dropped: a ball still on the switch when the
    window closes counts normally.
    """

    SETTLE_SECONDS = 1.5
    FALLBACK_SECONDS = 4.0

    def __init__(self, ball_device, config):
        self._settles_at = 0
        self._recount_queued = False
        super().__init__(ball_device, config)
        for event in ("balldevice_bd_trough_ejecting_ball",
                      "balldevice_bd_outhole_ejecting_ball"):
            self.machine.events.add_handler(event, self._pile_rattled)
        for event in ("balldevice_bd_trough_ball_eject_success",
                      "balldevice_bd_outhole_ball_eject_success"):
            self.machine.events.add_handler(event, self._pile_settled)

    def _pile_rattled(self, **kwargs):
        if self.machine.variables.get_machine_var("lisy_hardware"):
            self._settles_at = self.machine.clock.get_time() + self.FALLBACK_SECONDS

    def _pile_settled(self, **kwargs):
        if self.machine.variables.get_machine_var("lisy_hardware"):
            self._settles_at = self.machine.clock.get_time() + self.SETTLE_SECONDS

    def stop(self):
        super().stop()
        self.machine.delay.remove("outhole_settle_recount")

    def trigger_recount(self):
        """Queue a recount at the end of the serve-settle window."""
        remaining = self._settles_at - self.machine.clock.get_time()
        if remaining <= 0:
            super().trigger_recount()
        elif not self._recount_queued:
            self._recount_queued = True
            self.machine.delay.add(ms=int(remaining * 1000) + 50,
                                   callback=self._deferred_recount,
                                   name="outhole_settle_recount")

    def _deferred_recount(self):
        self._recount_queued = False
        # trigger_recount re-checks the window, so a re-armed kick defers again
        self.trigger_recount()
