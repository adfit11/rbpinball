"""Verify Classic Volcano rules, insert lamps, Special at the Bar, and vibration filtering."""

from pathlib import Path
from unittest.mock import patch

from mpf.tests.MpfGameTestCase import MpfGameTestCase


class TestClassicRulesAndLamps(MpfGameTestCase):
    def get_machine_path(self):
        return str(Path(__file__).resolve().parents[1])

    def get_config_file(self):
        return "config.yaml"

    def get_platform(self):
        return "smart_virtual"

    def start_classic(self, players=1, settle=2.0):
        self.hit_switch_and_run("s_trough_1_40", 1)
        self.hit_switch_and_run("s_trough_2_30", 1)
        self.hit_and_release_switch("s_flipper_left")
        self.hit_and_release_switch("s_start_47")
        for _ in range(players - 1):
            self.hit_and_release_switch("s_flipper_right")
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(.1)
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(settle)

    def _lit_lamps(self, numbers):
        return [n for n in numbers if self.machine.lights[f"l_xxx_{n:02d}"].get_color() != (0, 0, 0)]

    def test_bonus_multiplier_and_ladder_lamps(self):
        self.start_classic()
        player = self.machine.game.player
        targets = self.machine.modes["classic_targets"]

        # Start of ball: 1 unit (L33), 1x multiplier (L04-L07 off)
        self.assertEqual(self._lit_lamps(range(4, 8)), [])
        self.assertEqual(self._lit_lamps(range(33, 43)), [33])

        # Lit drops step bonus multiplier 2x -> 5x on L04..L07
        for expected_lamp in (4, 5, 6, 7):
            targets._drop_hit("top_bank", targets.drop_index)
            self.advance_time_and_run(.05)
            self.assertEqual(self._lit_lamps(range(4, 8)), [expected_lamp])

        # Bonus units ladder: 1..9 single lamp, 10 = L42, 15 = L42 + L37, 19 = L42 + L41
        for units, expected in ((9, [41]), (10, [42]), (15, [37, 42]), (19, [41, 42])):
            player.classic_bonus_units = units
            self.advance_time_and_run(.05)
            self.assertEqual(self._lit_lamps(range(33, 43)), expected)

        # End-of-ball bonus countdown waits 3s after drain then steps down the ladder
        player.classic_bonus_units = 3
        self.drain_all_balls()
        self.advance_time_and_run(.1)
        self.assertEqual(self._lit_lamps(range(33, 43)), [35])
        self.advance_time_and_run(4)

    def test_crater_vibration_ignored_after_trough_eject(self):
        self.start_classic(settle=0.2)
        player = self.machine.game.player
        score_before = player.score
        self.hit_and_release_switch("s_ramp_4_4")
        self.advance_time_and_run(.1)
        self.assertEqual(player.score, score_before)
        self.assertEqual(player.classic_playfield_multiplier, 1)
        self.assertEqual(player.classic_bonus_units, 1)
        self.assertEqual(player.classic_spinner_value, 100)

    def test_special_at_bar_awards_points_knocker_and_extra_ball(self):
        self.start_classic()
        player = self.machine.game.player
        targets = self.machine.modes["classic_targets"]

        # Hit buttons 1, 2, 3 -> Special not lit yet (wait for subway return + quiet window)
        for sw in ("s_ramp_1_34", "s_ramp_2_24", "s_ramp_3_14"):
            self.hit_and_release_switch(sw)
            self.advance_time_and_run(5.0)
        self.assertEqual(player.classic_special_ready, 0)
        self.assertLightColor("l_xxx_44", "black")

        # Hit button 4 -> Special lights at Bar (L44) and 4x Volume is active
        self.hit_and_release_switch("s_ramp_4_4")
        self.advance_time_and_run(.1)
        self.assertEqual(player.classic_special_ready, 1)
        self.assertEqual(player.classic_craters_hit, 0)
        self.assertLightColor("l_xxx_44", "white")

        # Collect Special at Bar: 3,000*4 + 50,000*4 = 212,000 + knocker + Extra Ball + L03 Shoot Again
        knocker = self.machine.coils["c_Replay_Knock"]
        score_before = player.score
        with patch.object(knocker, "pulse", wraps=knocker.pulse) as pulse:
            self.post_event("ball_hold_classic_saucer_held_ball")
            self.advance_time_and_run(.1)
            pulse.assert_called_once()
        self.assertEqual(player.score, score_before + 3000 * 4 + 50000 * 4)
        self.assertEqual(player.classic_special_ready, 0)
        self.assertLightColor("l_xxx_44", "black")
        self.assertEqual(player.extra_balls, 1)
        self.assertLightColor("l_xxx_03", "white")

    def test_volume_multiplier_flash_warning(self):
        self.start_classic()
        targets = self.machine.modes["classic_targets"]

        # 2x Volume: steady for 11s, then flashes until 28s
        targets._crater_hit(2)
        self.advance_time_and_run(5.0)
        self.assertLightColor("l_xxx_30", "white")
        self.advance_time_and_run(6.05)  # 11.05s: now flashing (first phase off)
        self.assertLightColor("l_xxx_30", "black")
        self.advance_time_and_run(0.2)
        self.assertLightColor("l_xxx_30", "white")
        self.advance_time_and_run(17.5)
        self.assertEqual(self.machine.game.player.classic_playfield_multiplier, 1)
        self.assertLightColor("l_xxx_30", "black")

        # 4x Volume: flashes immediately
        targets._crater_hit(4)
        self.assertLightColor("l_xxx_32", "white")
        self.advance_time_and_run(0.21)
        self.assertLightColor("l_xxx_32", "black")

    def test_playfield_multiplier_holds_while_the_ball_is_locked(self):
        self.start_classic()
        targets = self.machine.modes["classic_targets"]
        player = self.machine.game.player
        targets.crater_index = 4
        self.hit_and_release_switch("s_ramp_4_4")
        self.assertEqual(player.classic_playfield_multiplier, 4)

        # The ball rolls into the Back Room and locks; a replacement is served.
        # Without the hold the 4x window would have died 7s after the crater hit.
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(8.0)
        self.assertEqual(player.classic_playfield_multiplier, 4)

        # The replacement reaches the plunger and the remaining time runs out.
        self.advance_time_and_run(12.0)
        self.assertEqual(player.classic_playfield_multiplier, 1)

    def test_back_room_lock_lamps_and_jam_session_flash(self):
        self.start_classic()
        targets = self.machine.modes["classic_targets"]
        self.assertEqual(self._lit_lamps((17, 18)), [])

        # Lock 1 -> L17 on, L18 off
        targets.crater_index = 4
        self.hit_and_release_switch("s_ramp_4_4")
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(3.2)
        self.assertEqual(self._lit_lamps((17, 18)), [17])

        # Lock 2 -> L17 and L18 on
        self.advance_time_and_run(2.0)
        targets.crater_index = 4
        self.hit_and_release_switch("s_ramp_4_4")
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(3.2)
        self.assertEqual(self._lit_lamps((17, 18)), [17, 18])

        # Lock 3 -> the 8s Jam Session build-up holds the balls while the lamps chase
        self.mock_event("classic_jam_session_build_up")
        self.mock_event("classic_jam_session_go")
        self.advance_time_and_run(2.0)
        targets.crater_index = 4
        self.hit_and_release_switch("s_ramp_4_4")
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(3.2)
        self.assertEventCalled("classic_jam_session_build_up", 1)
        self.assertEventNotCalled("classic_jam_session_go")
        self.assertEqual(self.machine.game.player.classic_multiball, 0)
        chase = set()
        for _ in range(6):
            chase.add(tuple(self._lit_lamps((24, 25, 26, 27, 17, 18))))
            self.advance_time_and_run(.15)
        self.assertGreater(len(chase), 1)
        self.assertEventNotCalled("classic_jam_session_go")

        # The release posts classic_jam_session_go at the riser's peak; L17 and L18 flash together
        self.advance_time_and_run(8.0)
        self.assertEventCalled("classic_jam_session_go", 1)
        self.assertEqual(self.machine.game.player.classic_multiball, 1)
        seen = set()
        for _ in range(4):
            seen.add(tuple(self._lit_lamps((17, 18))))
            self.advance_time_and_run(.2)
        self.assertEqual(seen, {(), (17, 18)})

    def test_rules_splash_and_presentation_events(self):
        self.mock_event("classic_splash_show")
        self.mock_event("classic_splash_hide")
        self.mock_event("classic_skill_shot_hit")
        self.mock_event("classic_encore_step")
        self.mock_event("classic_special_one_left")
        self.mock_event("classic_bouncer_save")
        self.mock_event("classic_side_door_save")

        self.hit_switch_and_run("s_trough_1_40", 1)
        self.hit_switch_and_run("s_trough_2_30", 1)
        self.hit_and_release_switch("s_flipper_left")
        self.hit_and_release_switch("s_start_47")
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(.5)
        self.assertEventCalled("classic_splash_show", 1)
        self.assertEventNotCalled("classic_splash_hide")
        self.assertEqual(self.machine.variables.get_machine_var("classic_splash_active"), 1)
        self.assertModeRunning("classic_display")

        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(1.0)
        self.assertEventCalled("classic_splash_hide", 1)
        self.assertEqual(self.machine.variables.get_machine_var("classic_splash_active"), 0)

        player = self.machine.game.player
        targets = self.machine.modes["classic_targets"]
        self.assertEqual(player.classic_ball_active, 0)
        lit_switch = targets.DROP_SWITCHES["top_bank"][targets.drop_index - 1]
        self.hit_switch_and_run(lit_switch, .1)
        self.assertEventCalled("classic_skill_shot_hit", 1)
        self.assertEventCalled("classic_encore_step", 1)
        self.assertEqual(player.classic_ball_active, 1)

        # Bouncer save event on left outlane while armed
        self.hit_and_release_switch("s_outlane_left_6")
        self.assertEventCalled("classic_bouncer_save", 1)

        # Side Door save event on right outlane while gate open
        player.classic_gate_ready = 1
        self.hit_and_release_switch("s_spot_target_36")
        self.hit_and_release_switch("s_outlane_right_5")
        self.assertEventCalled("classic_side_door_save", 1)

        # 3 distinct jukebox buttons fire classic_special_one_left once
        self.advance_time_and_run(2.0)
        for sw in ("s_ramp_1_34", "s_ramp_2_24", "s_ramp_3_14"):
            self.hit_and_release_switch(sw)
            self.advance_time_and_run(5.0)
        self.assertEventCalled("classic_special_one_left", 1)

    def test_missed_skill_shot_posts_missed_event(self):
        self.start_classic()
        self.mock_event("classic_skill_shot_hit")
        self.mock_event("classic_skill_shot_missed")
        targets = self.machine.modes["classic_targets"]
        wrong = targets.DROP_SWITCHES["top_bank"][targets.drop_index % 5]
        self.hit_switch_and_run(wrong, .1)
        self.assertEventCalled("classic_skill_shot_missed", 1)
        self.assertEventNotCalled("classic_skill_shot_hit")

    def test_no_skill_miss_event_off_the_top_bank(self):
        self.start_classic()
        self.mock_event("classic_skill_shot_missed")
        targets = self.machine.modes["classic_targets"]
        wrong = targets.DROP_SWITCHES["right_bank"][targets.drop_index % 5]
        self.hit_switch_and_run(wrong, .1)
        self.assertEventNotCalled("classic_skill_shot_missed")
