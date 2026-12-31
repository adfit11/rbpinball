"""Startup clearing adapter for the cabinet subway."""

import asyncio

from mpf.core.utility_functions import Util
from mpf.platforms.virtual import VirtualHardwarePlatform

from custom_code.subway_ejector import MISSED_KICKER
from custom_code.subway_recovery import SubwayRecoveryRunner


class SubwayStartupClear:
    """Poll the two physical switches and dispatch through guarded ejectors.

    Completion requires the subway to be clear and MPF to agree that all
    three balls are home.
    """

    INTERVAL = .05
    RETURN_TIMEOUT = 60.0
    RELEASE_RETRIES = 5  # extra release pulses per stuck ball before giving up

    def __init__(self, machine):
        self.machine = machine
        self.runner = None
        self._timer = None
        self.status = "idle"
        self.reason = None
        self._reconciled = False
        self.awaiting_return = False
        self._return_deadline = None
        self._return_handler = None
        self._missed_handoffs = 0
        self._sim_opened = set()
        self._sim_last_pulse = 0.0
        self._sim_held = set()
        self._sim_filling = False

    def start(self):
        if self.status in ("running", "reconciling"):
            return False
        release = self.machine.ball_devices["bd_classic_subway_lock"].ejector
        kicker = self.machine.ball_devices["bd_classic_subway_kicker"].ejector
        if not hasattr(release, "request_recovery_release") or not hasattr(kicker, "request_recovery_kick"):
            self.status = "failed"
            self.reason = "Guarded subway ejectors are not installed"
            return False
        self.runner = SubwayRecoveryRunner(self, retries=self.RELEASE_RETRIES)
        self._missed_handoffs = 0
        self._sim_opened.clear()
        self._sim_last_pulse = 0.0
        self._sim_held.clear()
        self._reconciled = False
        self.awaiting_return = False
        self._return_deadline = None
        self._return_handler = self.machine.events.add_handler(
            "balldevice_bd_outhole_ball_eject_success", self._ball_returned)
        self.status = "running"
        self._tick()
        return True

    def request_release(self):
        ejector = self.machine.ball_devices["bd_classic_subway_lock"].ejector
        if ejector.guard.state == "waiting_for_arrival":
            # MPF already released this ball; track the existing handoff.
            self._wait_for_return()
            return True
        accepted = ejector.request_recovery_release()
        if accepted:
            self._wait_for_return()
        return accepted

    def _wait_for_return(self):
        if not self.awaiting_return:
            self.awaiting_return = True
            self._return_deadline = self.machine.clock.get_time() + self.RETURN_TIMEOUT

    def _ball_returned(self, **kwargs):
        del kwargs
        if self.awaiting_return:
            self.awaiting_return = False
            self._return_deadline = None
            self.machine.events.post("subway_startup_ball_home")

    def _finish(self, status, reason=None):
        self.status = status
        self.reason = reason
        if self._return_handler is not None:
            self.machine.events.remove_handler_by_key(self._return_handler)
            self._return_handler = None
        self.machine.events.post("subway_startup_clear_" + status, reason=reason)

    def request_kick(self):
        kicker = self.machine.ball_devices["bd_classic_subway_kicker"].ejector
        if kicker.state == "waiting_for_clear":
            # MPF has already reserved and fired this kicker, so do not add
            # a second pulse. The runner still waits for the switch to clear.
            return True
        return kicker.request_recovery_kick()

    def _trough_full(self):
        trough = self.machine.ball_devices["bd_trough"]
        return (trough.balls == 3 and trough.available_balls == 3
                and self.machine.switch_controller.is_active(self.machine.switches["s_trough_1_40"], ms=1000))

    def _rearm_failed_release(self, release):
        """With all three balls in the trough, nothing is left in the subway."""
        if self.machine.game or release.guard.state != "failed" or not self._trough_full():
            return
        reason = release.guard.reason
        release.rearm()
        self.machine.events.post("subway_release_interlock_rearmed", reason=reason)

    def _outhole_physically_empty(self):
        """The outhole's own switch held open beats a stale count or a doomed eject."""
        return self.machine.switch_controller.is_inactive(
            self.machine.switches["s_trough_3_20"], ms=1500)

    def _release_dead_ejects(self, device):
        """Retire ejects that can never fire.

        An eject queued in waiting_for_ball/waiting_for_target_ready with no
        counted ball and nothing inbound is dead: its ball already left
        uncounted (jumped to the trough, or force-settled by the monitor sim).
        MPF has no cancel path for a pending eject, so it waits forever while
        its reservation holds target.available_balls +1 — which keeps
        _trough_full() and num_balls_known from ever settling. Release the
        reservations, restart the outgoing handler, and return the device to
        idle. In-flight ejects (ejecting/ball_left) are left alone: their
        confirm window is still open and MPF's eject timeout owns them.
        """
        if (self.machine.game or device.is_playfield() or device.balls > 0
                or device.state not in ("idle", "waiting_for_ball", "waiting_for_target_ready",
                                        "failed_confirm", "eject_broken")
                or device.incoming_balls_handler.get_num_incoming_balls()):
            return
        outgoing = device.outgoing_balls_handler
        released = 0
        targets = set()
        if outgoing._current_target is not None:
            targets.add(outgoing._current_target)
            outgoing._current_target.available_balls -= 1
            outgoing._current_target = None
            released += 1
            if outgoing._task is not None:
                outgoing._task.cancel()
            asyncio.ensure_future(outgoing.initialize())
        while not outgoing._eject_queue.empty():
            request = outgoing._eject_queue.get_nowait()
            targets.add(request.target)
            request.target.available_balls -= 1
            released += 1
        if not released:
            return
        # A failed/retired eject leaves its IncomingBall registered at the
        # target, which still counts as occupied space and would wedge the
        # next eject behind a full trough all over again.
        for target in targets:
            handler = getattr(target, "incoming_balls_handler", None)  # the playfield has none
            if handler is None:
                continue
            for incoming in list(handler._incoming_balls):
                if incoming.source is device:
                    incoming.did_not_arrive()
        if device.state != "idle":
            device.set_eject_state("idle")
        self.machine.events.post("subway_startup_dead_eject_released",
                                 device=device.name, released=released)

    def _reconcile_stuck_outhole(self):
        """A drain at game end can leave the outhole holding an eject to an
        already-full trough while its ball rolls on uncounted. Switch 20 open
        proves the ball made the trough: drop the phantom count."""
        if self.machine.game or not self._outhole_physically_empty():
            return
        outhole = self.machine.ball_devices["bd_outhole"]
        # In ball_left/failed_confirm states balls() reports counted_balls - 1.
        if outhole.balls <= 0:
            return
        dropped = outhole.balls
        handler = outhole.ball_count_handler
        handler.counter._last_count = 0
        handler.counter.mark_count_as_stable_and_trigger_activity()
        # _handle_missing_balls ignores drops while the eject is non-idle, so the
        # handler's own count must be set directly or the phantom comes straight back.
        handler._set_ball_count(0)
        self.machine.events.post("subway_startup_outhole_reconciled", dropped=dropped)

    def _simulate_balls_home(self):
        """Monitor-only fail safe (mpf -x): coils fire but nothing moves, so
        simulate the game-end audit — open each captured ball's switches once so
        pending ejects confirm, complete a pending lock handoff by landing the
        ball on the kicker switch, pulse the trough entrance once per drained
        ball, and settle a device whose count outlives its open switches (an
        eject that can never confirm holds its count against a recount, exactly
        like the outhole phantom). Smart virtual (-X) and real hardware take the
        real paths instead."""
        if self.machine.game or type(self.machine.default_platform) is not VirtualHardwarePlatform:
            return
        platform = self.machine.default_platform
        controller = self.machine.switch_controller
        switches = self.machine.switches
        trough = self.machine.ball_devices["bd_trough"]
        arrived = 0
        for device in self.machine.ball_devices.values():
            if device is trough or device.is_playfield():
                continue
            if device.balls <= 0:
                self._sim_opened.discard(device.name)
                continue
            if device.name in self._sim_opened:
                handler = device.ball_count_handler
                counter = getattr(handler, "counter", None)
                if counter is not None:
                    counter._last_count = 0
                    counter.mark_count_as_stable_and_trigger_activity()
                handler._set_ball_count(0)
                continue
            self._sim_opened.add(device.name)
            ball_switches = Util.string_to_list(device.config.get("ball_switches") or "")
            ball_switches += Util.string_to_list(
                (device.config.get("counter") or {}).get("entrance_switch") or "")
            for name in ball_switches:
                if controller.is_active(switches[name]):
                    platform.virtual_set_switch(name, 0)
            arrived += device.balls
        release = self.machine.ball_devices["bd_classic_subway_lock"].ejector
        if release.guard.state == "waiting_for_arrival":
            # The released ball is in the chute: land it on the kicker.
            if not controller.is_active(switches["s_subway_kicker_0"]):
                platform.virtual_set_switch("s_subway_kicker_0", 1)
                self._sim_held.add("s_subway_kicker_0")
        elif ("s_subway_kicker_0" in self._sim_held
                and self.machine.ball_devices["bd_classic_subway_kicker"].balls <= 0):
            self._sim_release(platform, "s_subway_kicker_0")
        if self.machine.playfield.balls > 0:
            # A stranded playfield ball drains to the outhole.
            if not controller.is_active(switches["s_trough_3_20"]):
                platform.virtual_set_switch("s_trough_3_20", 1)
                self._sim_held.add("s_trough_3_20")
        elif ("s_trough_3_20" in self._sim_held
                and self.machine.ball_devices["bd_outhole"].balls <= 0):
            self._sim_release(platform, "s_trough_3_20")
        # The trough counter ignores a repeat within 200 ms — pace arrivals one
        # per 250 ms. Pulse for (a) each known ball missing from every count
        # (a ball that moved to the trough but was never booked — phantom
        # ejects, dead confirms, sim-settled counts) and (b) each pending
        # incoming ball, which is a live eject awaiting this arrival to
        # confirm. Never pulse into a full trough: arrivals are already
        # counted there. num_balls_known is the anchor — on monitor a ball
        # only exists once a switch created it, so an unfilled trough alone
        # must never conjure phantom arrivals.
        now = self.machine.clock.get_time()
        pending = trough.incoming_balls_handler.get_num_incoming_balls()
        loose = (sum(d.balls for d in self.machine.ball_devices.values()
                     if d is not trough and not d.is_playfield())
                 + self.machine.playfield.balls)
        missing = max(0, self.machine.ball_controller.num_balls_known - trough.balls - pending) if loose <= 0 else 0
        if not (missing or pending):
            self._sim_filling = False
        if (missing or pending) and trough.balls < 3:
            counter = trough.ball_count_handler.counter
            if counter is not None and counter._last_count == counter.capacity - 1:
                # The final ball parks on the entrance switch: the counter
                # books it only via the full-timeout, never via a pulse.
                if not controller.is_active(switches["s_trough_1_40"]):
                    platform.virtual_set_switch("s_trough_1_40", 1)
                    self._sim_held.add("s_trough_1_40")
                self._sim_filling = True
            elif now - self._sim_last_pulse >= .25:
                self._sim_last_pulse = now
                if controller.is_active(switches["s_trough_1_40"]):
                    platform.virtual_set_switch("s_trough_1_40", 0)
                platform.virtual_set_switch("s_trough_1_40", 1)
                self._sim_held.add("s_trough_1_40")
        # A full trough holds its ball switches closed physically — but only
        # switches the sim itself closed may be opened again, so test- or
        # monitor-driven switch truth is never overridden.
        for name, needed in (("s_trough_1_40", 3), ("s_trough_2_30", 2)):
            if trough.balls >= needed or (name == "s_trough_1_40" and self._sim_filling):
                if not controller.is_active(switches[name]):
                    platform.virtual_set_switch(name, 1)
                    self._sim_held.add(name)
            elif name in self._sim_held:
                self._sim_release(platform, name)
        if arrived:
            self.machine.events.post("subway_startup_virtual_balls_home", arrived=arrived)

    def _sim_release(self, platform, name):
        if self.machine.switch_controller.is_active(self.machine.switches[name]):
            platform.virtual_set_switch(name, 0)
        self._sim_held.discard(name)

    def _reconcile_home_counts(self):
        """Discard phantom playfield balls only when all three are home."""
        if self.machine.game or not self._trough_full():
            return
        trough = self.machine.ball_devices["bd_trough"]
        for device in self.machine.ball_devices.values():
            if device.is_playfield() or device is trough:
                continue
            if device.name == "bd_outhole" and self._outhole_physically_empty():
                continue
            if device.balls or device.state != "idle":
                return
        ball_controller = self.machine.ball_controller
        if not ball_controller._captured_balls.empty():
            return
        playfield = self.machine.playfield
        if (ball_controller.num_balls_known != 3 or playfield.balls != 0
                or playfield.available_balls != 0):
            old_known = ball_controller.num_balls_known
            old_playfield = playfield.balls
            ball_controller.num_balls_known = 3
            playfield.balls = 0
            playfield.available_balls = 0
            self.machine.events.post("subway_startup_home_counts_reconciled",
                                     old_known=old_known, old_playfield=old_playfield)

    def _tick(self):
        if self.status not in ("running", "reconciling"):
            return
        self._simulate_balls_home()
        for device in self.machine.ball_devices.values():
            self._release_dead_ejects(device)
        switches = self.machine.switches
        controller = self.machine.switch_controller
        trough_counter = self.machine.ball_devices["bd_trough"].ball_count_handler.counter
        if hasattr(trough_counter, "reconcile_empty_at_start"):
            trough_counter.reconcile_empty_at_start()
            trough_counter.reconcile_partial_at_start()
        lock = controller.is_active(switches["s_subway_lock_10"])
        kicker = controller.is_active(switches["s_subway_kicker_0"])
        release = self.machine.ball_devices["bd_classic_subway_lock"].ejector
        outhole = controller.is_active(switches["s_trough_3_20"])
        if (self.status == "running" and not self.machine.game and lock and not kicker
                and release.guard.state == "failed"
                and release.guard.reason == MISSED_KICKER):
            # A release (often MPF's own boot eject) left the ball on the lock switch: rearm and release again.
            self._missed_handoffs += 1
            if self._missed_handoffs > self.RELEASE_RETRIES:
                self._finish("failed", MISSED_KICKER)
                return
            release.rearm()
            self.awaiting_return = False
            self._return_deadline = None
            self.machine.events.post("subway_startup_release_retry", misses=self._missed_handoffs)
        if kicker or outhole or release.guard.state == "waiting_for_arrival":
            self._wait_for_return()
        elif self.awaiting_return and self._trough_full():
            hole = self.machine.ball_devices["bd_outhole"]
            if hole.balls <= 0 and hole.state in ("idle", "waiting_for_ball", "waiting_for_target_ready",
                                                 "failed_confirm", "eject_broken"):
                # Every ball is already booked home: the eject success fired
                # before the wait armed, or the pending eject is a phantom
                # queued behind the full trough with no ball to send.
                self.awaiting_return = False
                self._return_deadline = None
        if self.awaiting_return and self.machine.clock.get_time() >= self._return_deadline:
            self._finish("failed", "Ball did not return to the trough within 60 seconds")
            return
        if self.status == "reconciling":
            if lock or kicker:
                self._finish("failed", "A subway switch became active while reconciling")
                return
            counter = self.machine.ball_devices["bd_classic_subway_lock"].ball_count_handler.counter
            if not self._reconciled and hasattr(counter, "reconcile_empty_after_recovery"):
                counter.reconcile_empty_after_recovery()
                self._reconciled = True
            self._reconcile_stuck_outhole()
            self._reconcile_home_counts()
            self._rearm_failed_release(release)
            kicker_ejector = self.machine.ball_devices["bd_classic_subway_kicker"].ejector
            if release._allow_start() and kicker_ejector.state == "ready":
                if not self.awaiting_return:
                    self._finish("done")
                    return
            self._timer = self.machine.clock.loop.call_later(self.INTERVAL, self._tick)
            return
        if (self.runner.sequence.state == "settling" and not kicker
                and (self.awaiting_return or release.guard.state == "waiting_for_clear")):
            # Do not begin a new release until the previous handoff is fully
            # clear, even if switch 10 already shows another waiting ball.
            self._timer = self.machine.clock.loop.call_later(self.INTERVAL, self._tick)
            return
        action = self.runner.update(self.machine.clock.get_time(), lock, kicker)
        if action == "failed":
            self._finish("failed", self.runner.sequence.reason)
            return
        if action == "missed":
            # A ball that left the lock but never closed the kicker switch is resting on the kicker.
            kicked = (not lock and not kicker
                      and self.machine.ball_devices["bd_classic_subway_kicker"].ejector.blind_kick())
            # Clear the failed handoff so the next release can pulse.
            if not kicker and release.guard.state in ("failed", "waiting_for_arrival"):
                release.rearm()
            self.awaiting_return = False
            self._return_deadline = None
            if kicked:
                self._wait_for_return()  # the kicked ball must reach the trough before the next release
            self.machine.events.post("subway_startup_release_retry", misses=self.runner.sequence.misses)
        if action == "done":
            self.status = "reconciling"
            self.machine.events.post("subway_startup_cleared_waiting_for_balls")
        self._timer = self.machine.clock.loop.call_later(self.INTERVAL, self._tick)

    def stop(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self.status in ("running", "reconciling"):
            self.status = "stopped"
        if self._return_handler is not None:
            self.machine.events.remove_handler_by_key(self._return_handler)
            self._return_handler = None
