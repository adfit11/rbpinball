"""Simulator only: make the MPF monitor show lamp changes, with lit lamps in bright amber.

MPF 0.80 never notifies the monitor when a light changes (its monitored ``_color``
attribute is never set), so the monitor only ever shows the colours from when it
connected. On a virtual platform this reports every change and recolours lit white
lamps amber; real lamp output is untouched.
"""

from mpf.core.custom_code import CustomCode
from mpf.devices.light import Light
from mpf.platforms.virtual import VirtualHardwarePlatform

LIT = (255, 170, 0)


def monitor_color(color):
    """Recolour a lit white lamp amber, keeping its brightness."""
    r, g, b = color
    if r == g == b and r:
        return [round(c * r / 255) for c in LIT]
    return [r, g, b]


def _shown_color(light):
    return monitor_color(list(light.get_color().rgb))


class SimMonitorColors(CustomCode):

    def on_load(self):
        if not isinstance(self.machine.default_platform, VirtualHardwarePlatform):
            return
        if type(self.machine.default_platform) is VirtualHardwarePlatform:
            self._hook_drop_bank_resets()
            self._hook_virtual_ball_devices()
        if getattr(Light, "_sim_monitor", False):
            return
        shown = {}
        original_update = Light._schedule_update

        def get_monitorable_state(light):
            return {"color": _shown_color(light)}

        def _schedule_update(light):
            original_update(light)
            new = _shown_color(light)
            old = shown.get(id(light), [0, 0, 0])
            if new != old:
                shown[id(light)] = new
                light.machine.device_manager.notify_device_changes(light, "color", old, new)

        Light._sim_monitor = True
        Light.get_monitorable_state = get_monitorable_state
        Light._schedule_update = _schedule_update

    def _hook_drop_bank_resets(self, **kwargs):
        for bank in self.machine.drop_target_banks.values():
            coil = bank.config.get("reset_coil")
            if not coil:
                continue
            switches = [dt.config["switch"] for dt in bank.drop_targets]
            orig_pulse = coil.pulse

            def _pulse_and_reset(*args, _orig=orig_pulse, _switches=switches, **kw):
                result = _orig(*args, **kw)
                for sw in _switches:
                    if self.machine.switch_controller.is_active(sw):
                        self.machine.switch_controller.process_switch(sw.name, state=0)
                return result

            coil.pulse = _pulse_and_reset

    def _hook_virtual_ball_devices(self):
        self._hook_clear_switch("c_trough_release", "s_trough_1_40")
        self._hook_clear_switch("c_hole_kicker_top", "s_hole_kicker_top_23", latch_until_eject=True)
        self._hook_clear_switch("c_side_kicker_left", "s_side_kicker_left_43", latch_until_eject=True)
        self._hook_clear_switch("c_subway_kicker", "s_subway_kicker_0", delay_s=0.05)

        subway_lock = self.machine.coils.get("c_subway_lock")
        kicker_sw = self.machine.switches.get("s_subway_kicker_0")
        if subway_lock and kicker_sw:
            orig_lock = subway_lock.pulse

            def _pulse_subway_lock(*args, _orig=orig_lock, _sw=kicker_sw, **kw):
                result = _orig(*args, **kw)
                self.machine.clock.loop.call_later(
                    0.15, lambda: self.machine.switch_controller.process_switch(_sw.name, state=1)
                    if not self.machine.switch_controller.is_active(_sw) else None
                )
                return result

            subway_lock.pulse = _pulse_subway_lock

        outhole = self.machine.coils.get("c_outhole")
        outhole_sw = self.machine.switches.get("s_trough_3_20")
        trough_sw = self.machine.switches.get("s_trough_1_40")
        trough = self.machine.ball_devices.get("bd_trough")
        if outhole and outhole_sw and trough_sw and trough:
            orig_outhole = outhole.pulse

            def _pulse_outhole(*args, _orig=orig_outhole, _out=outhole_sw, _tr=trough_sw, _bd=trough, **kw):
                result = _orig(*args, **kw)
                if self.machine.switch_controller.is_active(_out):
                    self.machine.switch_controller.process_switch(_out.name, state=0)
                if not self.machine.switch_controller.is_active(_tr):
                    will_fill = _bd.balls >= 2
                    self.machine.clock.loop.call_later(
                        0.10, lambda: self.machine.switch_controller.process_switch(_tr.name, state=1)
                    )
                    if not will_fill:
                        self.machine.clock.loop.call_later(
                            0.20, lambda: self.machine.switch_controller.process_switch(_tr.name, state=0)
                            if self.machine.switch_controller.is_active(_tr) else None
                        )
                return result

            outhole.pulse = _pulse_outhole

    def _hook_clear_switch(self, coil_name, switch_name, delay_s=0.0, latch_until_eject=False):
        coil = self.machine.coils.get(coil_name)
        sw = self.machine.switches.get(switch_name)
        if not coil or not sw:
            return
        latched = [False]
        if latch_until_eject:
            self.machine.switch_controller.add_switch_handler(
                switch_name, lambda: latched.__setitem__(0, True), state=1
            )
            self.machine.switch_controller.add_switch_handler(
                switch_name,
                lambda _sw=sw: self.machine.clock.loop.call_soon(
                    lambda: self.machine.switch_controller.process_switch(_sw.name, state=1)
                    if latched[0] and not self.machine.switch_controller.is_active(_sw) else None
                ),
                state=0,
            )
        orig_pulse = coil.pulse

        def _clear(_sw=sw):
            latched[0] = False
            if self.machine.switch_controller.is_active(_sw):
                self.machine.switch_controller.process_switch(_sw.name, state=0)

        def _pulse_and_clear(*args, _orig=orig_pulse, _delay=delay_s, **kw):
            latched[0] = False
            result = _orig(*args, **kw)
            if _delay:
                self.machine.clock.loop.call_later(_delay, _clear)
            else:
                _clear()
            return result

        coil.pulse = _pulse_and_clear
