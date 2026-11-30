"""Verify the Classic announcer's script, audio files and event callouts."""

import os
import unittest
from unittest import mock
from pathlib import Path

from mpf.tests.MpfGameTestCase import MpfGameTestCase

from custom_code.classic_callouts import ROOT, load_script


class TestClassicVoiceScript(unittest.TestCase):
    def test_every_line_has_audio_and_every_pool_is_used(self):
        _, pools = load_script()
        code = Path(ROOT, "custom_code", "classic_callouts.py").read_text()
        for pool, lines in pools.items():
            self.assertTrue(pool in code or pool.rstrip("0123456789x") in code, pool)
            for line in lines:
                self.assertTrue(os.path.exists(os.path.join(ROOT, line["path"])), line["path"])
        for pool in ["bonus_x2", "bonus_x5", "lava_2x", "lava_4x", "player_4", "lock_1", "lock_2"]:
            self.assertIn(pool, pools)


class TestClassicCallouts(MpfGameTestCase):
    def get_machine_path(self):
        return str(Path(__file__).resolve().parents[1])

    def get_config_file(self):
        return "config.yaml"

    def get_platform(self):
        return "smart_virtual"

    def setUp(self):
        super().setUp()
        self.spoken = []
        self.machine.events.add_handler("classic_voice", lambda pool, **kwargs: self.spoken.append(pool))

    def start_classic(self, players=1):
        self.hit_switch_and_run("s_trough_1_40", 1)
        self.hit_switch_and_run("s_trough_2_30", 1)
        self.hit_and_release_switch("s_flipper_left")
        self.hit_and_release_switch("s_start_47")
        for _ in range(players - 1):
            self.hit_and_release_switch("s_flipper_right")
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(1)
        self.hit_and_release_switch("s_10_points_15")
        self.advance_time_and_run(1.5)

    def drain(self):
        self.spoken.clear()
        self.drain_all_balls()
        self.advance_time_and_run(10)

    def test_game_flow_lines(self):
        self.start_classic()
        self.assertModeRunning("classic_callouts")
        self.assertEqual(self.spoken, ["game_start"])
        self.drain()
        self.assertEqual(self.spoken[:2], ["drain", "ball_start"])
        self.drain()
        self.assertEqual(self.spoken[:2], ["drain", "last_ball"])
        self.drain()
        self.assertIn("game_over", self.spoken)

    def test_multiplayer_announces_player_up(self):
        self.start_classic(players=2)
        self.drain()
        self.assertEqual(self.spoken[:3], ["drain", "player_2", "ball_start"])

    def test_lit_drop_raises_bonus_then_rearms_saver(self):
        self.start_classic()
        targets = self.machine.modes["classic_targets"]
        self.spoken.clear()
        for expected in ["bonus_x2", "bonus_x3", "bonus_x4", "bonus_x5", "ball_save_lit"]:
            targets._drop_hit("top_bank", targets.drop_index)
            self.advance_time_and_run(.1)
            self.assertEqual(self.spoken[-1], expected)

    def test_banks_light_gate_then_extra_ball(self):
        self.start_classic()
        self.spoken.clear()
        self.post_event("drop_target_bank_top_bank_down")
        self.advance_time_and_run(1)
        self.post_event("drop_target_bank_right_bank_down")
        self.advance_time_and_run(1)
        self.assertEqual(self.spoken, ["bank_complete", "extra_ball_lit"])
        self.assertEqual(self.machine.game.player.classic_extra_ball_ready, 1)

    def test_craters_call_lava_and_seismic(self):
        self.start_classic()
        targets = self.machine.modes["classic_targets"]
        self.spoken.clear()
        for _ in range(5):
            targets._crater_hit(4)
            self.advance_time_and_run(.1)
        self.assertEqual(self.spoken, ["lava_4x", "seismic_lit"])
        self.advance_time_and_run(8)
        self.assertEqual(self.spoken[-1], "lava_cooled")

    def test_seismic_collect_and_quiet_saucer(self):
        self.start_classic()
        player = self.machine.game.player
        self.spoken.clear()
        self.post_event("ball_hold_classic_saucer_held_ball")
        self.assertEqual(self.spoken, [])
        self.advance_time_and_run(10)
        self.post_event("ball_hold_classic_saucer_held_ball")
        self.assertEqual(self.spoken, ["saucer"])
        player.classic_bonus_units = 19
        self.post_event("ball_hold_classic_saucer_held_ball")
        self.assertEqual(self.spoken[-1], "seismic_collect")

    def test_firepit_extra_ball_says_extra_ball_only(self):
        self.start_classic()
        self.machine.game.player.classic_extra_ball_ready = 1
        self.advance_time_and_run(10)
        self.spoken.clear()
        self.post_event("ball_hold_classic_firepit_held_ball")
        self.advance_time_and_run(.1)
        self.assertEqual(self.spoken, ["extra_ball"])
        # MPF allows one fire pit extra ball per game, so a second collection isn't announced.
        self.machine.game.player.classic_extra_ball_ready = 1
        self.advance_time_and_run(10)
        self.spoken.clear()
        self.post_event("ball_hold_classic_firepit_held_ball")
        self.advance_time_and_run(.1)
        self.assertEqual(self.spoken, [])

    def test_gate_and_saver(self):
        self.start_classic()
        self.spoken.clear()
        self.machine.game.player.classic_gate_ready = 1
        self.hit_and_release_switch("s_spot_target_36")
        self.advance_time_and_run(.1)
        self.hit_and_release_switch("s_outlane_right_5")
        self.advance_time_and_run(.1)
        self.machine.game.player.classic_ball_save_ready = 1
        self.hit_and_release_switch("s_outlane_left_6")
        self.advance_time_and_run(.1)
        self.assertEqual(self.spoken, ["gate_open", "gate_save", "ball_saved"])
        self.assertEqual(self.machine.game.player.classic_ball_save_ready, 0)

    def test_tilt(self):
        self.start_classic()
        self.spoken.clear()
        self.hit_and_release_switch("s_tilt_46")
        self.advance_time_and_run(.1)
        self.assertEqual(self.spoken, ["tilt"])
        self.drain()
        self.assertNotIn("drain", self.spoken)

    def test_lines_play_on_the_gmc_voice_bus(self):
        self.start_classic()
        with mock.patch.dict(self.machine.options, {"bcp": True}), \
                mock.patch.object(self.machine.bcp, "transport") as transport, \
                mock.patch.object(self.machine.bcp, "interface") as interface:
            self.machine.modes["classic_callouts"].say("multiball")
        transport.get_named_client.assert_called_once_with("local_display")
        trigger = interface.bcp_trigger_client
        trigger.assert_called_once()
        self.assertEqual(trigger.call_args.kwargs["name"], "sounds_play")
        (sound, settings), = trigger.call_args.kwargs["settings"].items()
        self.assertRegex(sound, r"^classic_multiball_0\d$")
        self.assertEqual(settings["bus"], "voice")
        self.assertEqual(settings["ducking"]["bus"], "music")
        self.assertEqual(settings["max_queue_time"], 4)

    def test_next_ball_and_game_end_lines_wait_behind_the_drain(self):
        self.start_classic()
        with mock.patch.dict(self.machine.options, {"bcp": True}), \
                mock.patch.object(self.machine.bcp, "transport"), \
                mock.patch.object(self.machine.bcp, "interface") as interface:
            for pool in ("drain", "player_2", "ball_start", "game_over", "high_score"):
                self.machine.modes["classic_callouts"].say(pool)
        waits = [next(iter(c.kwargs["settings"].values()))["max_queue_time"]
                 for c in interface.bcp_trigger_client.call_args_list]
        self.assertEqual(waits, [4, 15, 15, 15, 15])
