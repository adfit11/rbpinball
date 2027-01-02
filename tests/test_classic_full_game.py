"""Repeatable end-to-end Classic simulation: every feature plus qualifying and collecting Special."""

from pathlib import Path
from unittest.mock import patch

from mpf.tests.MpfGameTestCase import MpfGameTestCase


class TestClassicFullGameSimulation(MpfGameTestCase):
    """Simulate a full Classic game hitting every feature and completing Special at the Bar."""

    def get_machine_path(self):
        return str(Path(__file__).resolve().parents[1])

    def get_config_file(self):
        return "config.yaml"

    def get_platform(self):
        return "smart_virtual"

    def _lit_lamps(self, numbers):
        return [n for n in numbers if self.machine.lights[f"l_xxx_{n:02d}"].get_color() != (0, 0, 0)]

    def test_all_classic_features_and_completed_special(self):
        # Track key presentation & gameplay events across the full game
        events = (
            "classic_splash_show",
            "classic_splash_hide",
            "classic_skill_shot_hit",
            "classic_encore_step",
            "classic_bouncer_save",
            "classic_side_door_save",
            "classic_special_one_left",
        )
        for name in events:
            self.mock_event(name)

        # 1. Start Classic and verify rules splash holds the ball until Start is pressed
        self.hit_switch_and_run("s_trough_1_40", 1)
        self.hit_switch_and_run("s_trough_2_30", 1)
        self.hit_and_release_switch("s_flipper_left")
        self.hit_and_release_switch("s_start_47")
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(1.0)
        self.assertEventCalled("classic_splash_show", 1)
        self.assertEventNotCalled("classic_splash_hide")

        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(2.0)
        self.assertEventCalled("classic_splash_hide", 1)
        self.assertModeRunning("classic")

        player = self.machine.game.player
        targets = self.machine.modes["classic_targets"]

        # 2. Skill Shot on lit top drop target -> Encore 2x + Bouncer armed
        skill_sw = targets.DROP_SWITCHES["top_bank"][targets.drop_index - 1]
        self.hit_switch_and_run(skill_sw, .2)
        self.assertEventCalled("classic_skill_shot_hit", 1)
        self.assertEventCalled("classic_encore_step", 1)
        self.assertEqual(player.classic_ball_active, 1)

        # 3. Bouncer save on left outlane
        self.hit_and_release_switch("s_outlane_left_6")
        self.advance_time_and_run(.2)
        self.assertEventCalled("classic_bouncer_save", 1)

        # 4. Base playfield switches: Bandstand spinner, bumpers, Bonus X up to 5x, Bonus ladder
        score_before_base = player.score
        for _ in range(3):
            self.hit_and_release_switch("s_spinner_44")
            self.advance_time_and_run(.05)
        self.hit_and_release_switch("s_top_bumpers_35")
        self.hit_and_release_switch("s_bottom_bumpers_13")
        self.advance_time_and_run(.2)
        self.assertGreater(player.score, score_before_base)

        while player.classic_bonus_multiplier < 5:
            targets._drop_hit("top_bank", targets.drop_index)
            self.advance_time_and_run(.05)
        self.assertEqual(self._lit_lamps(range(4, 8)), [7])

        # 5. Side Door gate: qualify, open at Coat Check (s_spot_target_36), and save on right outlane
        player.classic_gate_ready = 1
        self.hit_and_release_switch("s_spot_target_36")
        self.advance_time_and_run(.2)
        self.hit_and_release_switch("s_outlane_right_5")
        self.advance_time_and_run(.2)
        self.assertEventCalled("classic_side_door_save", 1)

        # 6. Complete both drop banks -> lights Extra Ball at Kitchen, then collect it
        for bank in ("top_bank", "right_bank"):
            for sw in targets.DROP_SWITCHES[bank]:
                if not self.machine.switches[sw].state:
                    self.hit_switch_and_run(sw, .05)
            self.advance_time_and_run(.8)
        self.assertEqual(player.classic_extra_ball_ready, 1)
        self.post_event("ball_hold_classic_firepit_held_ball")
        self.advance_time_and_run(.2)
        self.assertEqual(player.classic_extra_ball_ready, 0)
        self.assertGreaterEqual(player.extra_balls, 1)

        # 7. 3-ball Jam Session multiball: Lock 1 (L17) -> Lock 2 (L17+L18) -> Lock 3 -> Jam Session
        self.advance_time_and_run(2.0)
        for expected_locks in ((17,), (17, 18)):
            targets.crater_index = 4
            self.hit_and_release_switch("s_ramp_4_4")
            self.hit_and_release_switch("s_subway_lock_10")
            self.advance_time_and_run(4.5)
            self.assertEqual(self._lit_lamps((17, 18)), list(expected_locks))

        targets.crater_index = 4
        self.hit_and_release_switch("s_ramp_4_4")
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(4.5)
        self.assertEqual(player.classic_multiball, 0)  # the 8s Jam Session build-up holds the balls
        self.advance_time_and_run(8.0)
        self.assertEqual(player.classic_multiball, 1)
        self.assertEqual(self.machine.game.balls_in_play, 3)

        # Score during multiball, then drain 2 balls back to 1 ball in play
        mb_score = player.score
        self.hit_and_release_switch("s_top_bumpers_35")
        self.advance_time_and_run(.2)
        self.assertGreater(player.score, mb_score)
        for _ in range(2):
            self.drain_one_ball()
            self.advance_time_and_run(2.5)
        self.assertEqual(self.machine.game.balls_in_play, 1)
        self.assertEqual(player.classic_multiball, 0)

        # 8. Qualify Special: hit all 4 distinct Jukebox buttons (1, 2, 3 -> one left; 4 -> Special lit at Bar)
        player.classic_craters_hit = 0
        player.classic_special_ready = 0
        self.advance_time_and_run(2.0)
        for sw in ("s_ramp_1_34", "s_ramp_2_24", "s_ramp_3_14"):
            self.hit_and_release_switch(sw)
            self.advance_time_and_run(5.0)
        self.assertEventCalled("classic_special_one_left", 1)
        self.assertEqual(player.classic_special_ready, 0)

        self.hit_and_release_switch("s_ramp_4_4")
        self.advance_time_and_run(.2)
        self.assertEqual(player.classic_special_ready, 1)
        self.assertLightColor("l_xxx_44", "white")

        # 9. Collect Special at the Bar -> knocker pulse, 50K*4 Special + Bar Tab collect (at 19 units), Extra Ball + L03
        self.mock_event("classic_award_special")
        self.mock_event("classic_bar_tab_collect")
        knocker = self.machine.coils["c_Replay_Knock"]
        score_before_special = player.score
        eb_before = player.extra_balls
        with patch.object(knocker, "pulse", wraps=knocker.pulse) as knocker_pulse:
            self.post_event("ball_hold_classic_saucer_held_ball")
            self.advance_time_and_run(4.0)
            knocker_pulse.assert_called_once()
        self.assertEventCalledWith("classic_award_special", points=50000 * 4)
        self.assertEventCalled("classic_bar_tab_collect", 1)
        self.assertGreaterEqual(player.score, score_before_special + 3000 * 4 + 50000 * 4)
        self.assertEqual(player.classic_special_ready, 0)
        self.assertLightColor("l_xxx_44", "black")
        self.assertEqual(player.extra_balls, eb_before + 1)
        self.assertLightColor("l_xxx_03", "white")

        # 10. Drain ball -> end-of-ball bonus counts down cleanly and Extra Ball serves (stays on Ball 1)
        ball_before_drain = player.ball
        score_before_bonus = player.score
        self.drain_all_balls()
        self.advance_time_and_run(12.0)
        self.assertGreater(player.score, score_before_bonus)
        self.assertEqual(player.ball, ball_before_drain)
        self.assertEqual(self.machine.game.balls_in_play, 1)

    def test_multiplayer_standings_between_balls_and_at_game_end(self):
        announces = []
        finals = []
        self.machine.events.add_handler("classic_next_ball_announce", lambda **kwargs: announces.append(kwargs))
        self.machine.events.add_handler("classic_multiplayer_final_scores", lambda **kwargs: finals.append(kwargs))

        # Start 2-player Classic and dismiss rules splash
        self.hit_switch_and_run("s_trough_1_40", 1)
        self.hit_switch_and_run("s_trough_2_30", 1)
        self.hit_and_release_switch("s_flipper_left")
        self.hit_and_release_switch("s_start_47")
        self.hit_and_release_switch("s_flipper_right")
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(.2)
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(2.0)

        self.hit_and_release_switch("s_top_bumpers_35")
        self.advance_time_and_run(.2)
        p1_pre_bonus = self.machine.game.player_list[0].score
        self.drain_all_balls()
        self.advance_time_and_run(8.0)

        self.assertEqual(self.machine.game.player.number, 2)
        self.assertTrue(announces)
        last = announces[-1]
        self.assertEqual(last["player"], 2)
        self.assertEqual(last["num_players"], 2)
        scores = [int(x) for x in last["scores"].split(",")]
        self.assertEqual(len(scores), 2)
        self.assertGreater(scores[0], p1_pre_bonus)
        self.assertEqual(self.machine.game.balls_in_play, 1)

        # Drain remaining balls to finish the 2-player game
        for _ in range(5):
            if self.machine.game is None:
                break
            self.hit_and_release_switch("s_top_bumpers_35")
            self.advance_time_and_run(.2)
            self.drain_all_balls()
            self.advance_time_and_run(8.0)

        self.assertEqual(len(finals), 1)
        self.assertEqual(finals[0]["num_players"], 2)
        self.assertEqual(len(finals[0]["scores"].split(",")), 2)
