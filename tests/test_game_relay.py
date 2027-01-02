"""Exercise the game-over relay against the real MPF machine config."""
from pathlib import Path

from mpf.tests.MpfGameTestCase import MpfGameTestCase


class TestGameRelay(MpfGameTestCase):
    def get_machine_path(self):
        return str(Path(__file__).resolve().parents[1])

    def get_config_file(self):
        return 'config.yaml'

    def setUp(self):
        self.machine_config_patches['virtual_platform_start_active_switches'] = []
        super().setUp()

    def test_game_and_tilt(self):
        relay = self.machine.digital_outputs['game_over_relay'].hw_driver
        self.assertEqual(relay.current_brightness, 0)
        self.assertModeRunning('attract_lights')
        self.advance_time_and_run(.4)
        self.assertLightColor('l_xxx_24', 'on')

        self.hit_switch_and_run('s_trough_1_40', 1)
        self.hit_and_release_switch('s_start_47')
        self.start_game(start_switch='s_start_47')
        self.assertModeNotRunning('attract_lights')
        self.hit_and_release_switch('s_start_47')  # dismiss the Modern rules splash, releasing ball_starting
        self.advance_time_and_run(2)
        self.assertEqual(relay.current_brightness, 1)
        self.post_event('ball_will_end', 0.1)
        self.assertEqual(relay.current_brightness, 1)
        self.hit_switch_and_run('s_tilt_46', 0.1)
        self.assertEqual(relay.current_brightness, 0)
        self.release_switch_and_run('s_tilt_46', 0.1)
        self.post_event('ball_started', 0.1)
        self.assertEqual(relay.current_brightness, 1)
        self.post_event('game_will_end', 0.1)
        self.assertEqual(relay.current_brightness, 0)

    def test_attract_switches_the_relay_off(self):
        relay = self.machine.digital_outputs['game_over_relay']
        relay.enable()  # as LISY can leave it from an earlier run
        self.advance_time_and_run(.1)
        self.assertEqual(relay.hw_driver.current_brightness, 1)
        self.machine.modes['attract'].stop()
        self.advance_time_and_run(.1)
        self.machine.modes['attract'].start()
        self.advance_time_and_run(.1)
        self.assertEqual(relay.hw_driver.current_brightness, 0)

    def test_three_ball_game(self):
        relay = self.machine.digital_outputs['game_over_relay'].hw_driver
        self.hit_switch_and_run('s_trough_1_40', 1)
        self.hit_switch_and_run('s_trough_2_30', 1)
        self.assertEqual(self.machine.ball_devices['bd_trough'].balls, 3)
        self.hit_and_release_switch('s_start_47')
        self.start_game(start_switch='s_start_47')
        self.hit_and_release_switch('s_start_47')  # skip the Modern rules splash
        for ball in range(1, 4):
            self.release_switch_and_run('s_trough_1_40', 2)
            self.hit_and_release_switch('s_return_left_16')
            self.advance_time_and_run(1)
            self.assertBallNumber(ball)
            self.assertEqual(relay.current_brightness, 1)
            self.hit_switch_and_run('s_trough_3_20', 1)
            self.release_switch_and_run('s_trough_3_20', .1)
            self.hit_switch_and_run('s_trough_1_40', 1 if ball == 3 else .1)
            if ball != 3:
                self.release_switch_and_run('s_trough_1_40', .1)
            self.advance_time_and_run(8)
        # Bonus counting plus guest-book initials can hold game_ending for ~70 s.
        for _ in range(800):
            if self.machine.game is None:
                break
            self.advance_time_and_run(.1)
        self.assertGameIsNotRunning()
        self.assertEqual(relay.current_brightness, 0)

    def test_trough_release_is_one_lisy_timed_pulse(self):
        coil = self.machine.coils['c_trough_release']
        calls = []
        coil.pulse = lambda *a, **k: calls.append('pulse')
        coil.enable = lambda *a, **k: calls.append('on')
        self.assertEqual(coil.get_and_verify_pulse_ms(None), 255)  # LISY's maximum
        self.hit_switch_and_run('s_trough_1_40', 1)
        self.hit_switch_and_run('s_trough_2_30', 1)
        self.hit_and_release_switch('s_start_47')
        self.start_game(start_switch='s_start_47')
        self.assertEqual(type(self.machine.ball_devices['bd_trough'].ejector).__name__, 'RetryingTroughEjector')
        self.hit_and_release_switch('s_start_47')  # skip the Modern rules splash
        self.advance_time_and_run(1)
        self.assertEqual(calls[:1], ['pulse'])
        self.assertNotIn('on', calls)

    def _serve_on_cabinet(self):
        self.machine.variables.set_machine_var('lisy_hardware', 'LISY80')
        coil = self.machine.coils['c_trough_release']
        pulses = []
        coil.pulse = lambda *a, **k: pulses.append(self.machine.clock.get_time())
        self.mock_event('trough_serve_failed')
        self.hit_switch_and_run('s_trough_1_40', 1)
        self.hit_switch_and_run('s_trough_2_30', 1)
        self.hit_and_release_switch('s_start_47')
        self.start_game(start_switch='s_start_47')
        self.hit_and_release_switch('s_start_47')  # skip the Modern rules splash
        self.advance_time_and_run(.1)
        return pulses

    def test_missed_trough_serve_is_pulsed_again_up_to_three_times(self):
        pulses = self._serve_on_cabinet()
        self.advance_time_and_run(6)
        self.assertEqual(len(pulses), 3)
        self.assertAlmostEqual(pulses[1] - pulses[0], 1.5, places=1)
        self.assertEventCalled('trough_serve_failed', 1)

    def test_subway_release_is_one_lisy_timed_pulse(self):
        coil = self.machine.coils['c_subway_lock']
        self.assertEqual(coil.get_and_verify_pulse_ms(None), 255)  # LISY's maximum
        calls = []
        coil.pulse = lambda *a, **k: calls.append(('pulse', k.get('pulse_ms')))
        coil.enable = lambda *a, **k: calls.append(('on', None))
        self.machine.ball_devices['bd_classic_subway_lock'].ejector._fire_coil_for_search(True)
        self.assertEqual(calls, [('pulse', None)])

    def test_trough_serve_that_moves_a_switch_is_not_pulsed_again(self):
        pulses = self._serve_on_cabinet()
        self.release_switch_and_run('s_trough_1_40', 6)
        self.assertEqual(len(pulses), 1)
        self.assertEventNotCalled('trough_serve_failed')

    def test_second_pulse_that_serves_stops_the_retries(self):
        pulses = self._serve_on_cabinet()
        self.advance_time_and_run(1.5)
        self.assertEqual(len(pulses), 2)
        self.release_switch_and_run('s_trough_1_40', 6)
        self.assertEqual(len(pulses), 2)
        self.assertEventNotCalled('trough_serve_failed')

    def test_trough_counts_each_arrival_once(self):
        trough = self.machine.ball_devices['bd_trough']
        entrance = 's_trough_1_40'
        self.assertEqual(trough.balls, 0)

        self.hit_switch_and_run(entrance, .012)
        self.release_switch_and_run(entrance, .024)
        self.hit_switch_and_run(entrance, .104)
        self.release_switch_and_run(entrance, .012)
        self.hit_switch_and_run(entrance, .012)
        self.release_switch_and_run(entrance, 1)
        self.assertEqual(trough.balls, 1)

        self.hit_switch_and_run(entrance, .001)
        self.release_switch_and_run(entrance, .024)
        self.hit_switch_and_run(entrance, .013)
        self.release_switch_and_run(entrance, 1)
        self.assertEqual(trough.balls, 2)

        self.hit_switch_and_run(entrance, .011)
        self.release_switch_and_run(entrance, .001)
        self.hit_switch_and_run(entrance, .011)
        self.release_switch_and_run(entrance, .013)
        self.hit_switch_and_run(entrance, .4)
        self.assertEqual(trough.balls, 2)
        self.advance_time_and_run(.6)
        self.assertEqual(trough.balls, 3)

    def test_cabinet_trough_does_not_count_serve_as_a_drain(self):
        self.machine.variables.set_machine_var('lisy_hardware', 'LISY80')
        entrance = 's_trough_1_40'
        self.hit_switch_and_run(entrance, 1)
        self.hit_and_release_switch('s_start_47')
        self.hit_and_release_switch('s_start_47')
        self.advance_time_and_run(.5)
        self.mock_event('ball_drain')
        self.mock_event('balldevice_bd_trough_ejecting_ball')
        self.hit_and_release_switch('s_start_47')  # skip the Modern rules splash
        self.advance_time_and_run(.04)

        self.release_switch_and_run(entrance, .012)
        self.hit_switch_and_run(entrance, 1)
        self.release_switch_and_run(entrance, .08)
        self.hit_switch_and_run(entrance, .6)
        self.release_switch_and_run(entrance, .6)
        self.assertEventNotCalled('ball_drain')
        self.assertEventCalled('balldevice_bd_trough_ejecting_ball', 1)
        self.assertBallNumber(1)
        self.assertEqual(self.machine.ball_devices['bd_trough'].balls, 2)

        self.hit_and_release_switch('s_return_left_16')
        self.mock_event('balldevice_bd_outhole_ball_eject_success')
        # A drained ball sits on the switch until the counter counts it and the
        # coil kicks it out; during serve-settle that wait outlasts the window.
        self.hit_switch_and_run('s_trough_3_20', 4)
        self.release_switch_and_run('s_trough_3_20', .1)
        self.hit_switch_and_run(entrance, .05)
        self.release_switch_and_run(entrance, .05)
        for _ in range(200):  # the bonus count (~3 s lead-in + lines + tail) ends the ball
            if self.machine.game.player.ball == 2:
                break
            self.advance_time_and_run(.1)
        self.assertEventCalled('balldevice_bd_outhole_ball_eject_success', 1)
        self.assertBallNumber(2)

    def test_cabinet_outhole_ignores_jiggle_during_serve_settle(self):
        self.machine.variables.set_machine_var('lisy_hardware', 'LISY80')
        entrance = 's_trough_1_40'
        self.hit_switch_and_run(entrance, 1)
        self.hit_and_release_switch('s_start_47')
        self.hit_and_release_switch('s_start_47')
        self.advance_time_and_run(.5)
        self.hit_and_release_switch('s_start_47')  # skip the Modern rules splash
        self.advance_time_and_run(.04)

        # The serve rattles the pile onto s_trough_3_20 for a second — a real
        # ball would stay until the coil kicks it, so a quick release is jiggle.
        self.release_switch_and_run(entrance, .012)
        self.hit_switch_and_run(entrance, 1)
        self.release_switch_and_run(entrance, .08)
        self.hit_switch_and_run(entrance, .6)
        self.release_switch_and_run(entrance, .6)
        self.mock_event('ball_drain')
        self.hit_switch_and_run('s_trough_3_20', 1)
        self.release_switch_and_run('s_trough_3_20', .1)
        self.advance_time_and_run(6)
        self.assertEventNotCalled('ball_drain')
        self.assertBallNumber(1)

