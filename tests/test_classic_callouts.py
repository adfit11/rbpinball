"""Verify the Classic announcer's script, audio files and event callouts."""

import os
import unittest
from unittest import mock
from pathlib import Path

from mpf.tests.MpfGameTestCase import MpfGameTestCase

from ruamel.yaml import YAML

from custom_code.classic_callouts import ROOT, SELECTION_SCRIPT, load_script


class TestClassicVoiceScript(unittest.TestCase):
    def test_every_line_has_audio_and_every_pool_is_used(self):
        _, pools = load_script()
        code = Path(ROOT, "custom_code", "classic_callouts.py").read_text()
        for pool, lines in pools.items():
            self.assertTrue(pool in code or pool.rstrip("0123456789x") in code, pool)
            for line in lines:
                self.assertTrue(os.path.exists(os.path.join(ROOT, line["path"])), line["path"])
        for pool in ["encore_x2", "encore_x5", "volume_2x", "volume_4x", "player_4", "lock_1", "lock_2"]:
            self.assertIn(pool, pools)

    def test_selection_lines_have_audio_and_three_per_game(self):
        _, pools = load_script(script=SELECTION_SCRIPT)
        self.assertEqual({game: len(lines) for game, lines in pools.items()}, {"classic": 3, "modern": 3})
        for lines in pools.values():
            self.assertEqual(len({line["speaker"] for line in lines}), 3)
            for line in lines:
                self.assertTrue(os.path.exists(os.path.join(ROOT, line["path"])), line["path"])

    def test_every_speaker_is_in_the_modern_cast(self):
        data, pools = load_script()
        cast = YAML(typ="safe").load(Path(ROOT, data["characters"]).read_text())["characters"]
        speakers = {line["speaker"] for lines in pools.values() for line in lines}
        self.assertLessEqual(speakers, set(cast))
        self.assertGreaterEqual(len(speakers), 7)

    def test_lines_use_the_club_names_not_the_volcano(self):
        _, pools = load_script()
        for lines in pools.values():
            for line in lines:
                self.assertNotRegex(line["text"].lower(), r"volcano|lava|crater|mountain|erupt|seismic|saucer|fire pit",
                                    line["sound"])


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
        self.advance_time_and_run(.6)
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
        # game_start welcome, then the skill-shot window announces itself.
        self.assertEqual(self.spoken, ["game_start", "skill_ready"])
        self.drain()
        self.assertEqual(self.spoken[:2], ["drain", "ball_start"])
        self.drain()
        self.assertEqual(self.spoken[:2], ["drain", "last_ball"])
        self.machine.game.player.score = 0
        self.machine.game.player.classic_bonus_units = 0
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
        # The first lit drop raises the bonus AND arms the Bouncer — both are announced.
        targets._drop_hit("top_bank", targets.drop_index)
        self.advance_time_and_run(.1)
        self.assertEqual(self.spoken[-2:], ["encore_x2", "bouncer_lit"])
        for expected in ["encore_x3", "encore_x4", "encore_x5"]:
            targets._drop_hit("top_bank", targets.drop_index)
            self.advance_time_and_run(.1)
            self.assertEqual(self.spoken[-1], expected)
        # Bouncer is already armed — another lit drop at 5x should not re-announce it.
        count = len(self.spoken)
        targets._drop_hit("top_bank", targets.drop_index)
        self.advance_time_and_run(.1)
        self.assertEqual(len(self.spoken), count)
        # After Bouncer saves a ball, the next lit drop re-arms and announces it.
        self.hit_and_release_switch("s_outlane_left_6")
        self.advance_time_and_run(.1)
        targets._drop_hit("top_bank", targets.drop_index)
        self.advance_time_and_run(.1)
        self.assertEqual(self.spoken[-1], "bouncer_lit")

    def test_banks_light_gate_then_extra_ball(self):
        self.start_classic()
        self.spoken.clear()
        self.post_event("drop_target_bank_top_bank_down")
        self.advance_time_and_run(1)
        self.post_event("drop_target_bank_right_bank_down")
        self.advance_time_and_run(1)
        self.assertEqual(self.spoken, ["top_bank_down", "extra_ball_lit"])
        self.assertEqual(self.machine.game.player.classic_extra_ball_ready, 1)

    def test_right_bank_fills_the_booths(self):
        self.start_classic()
        self.spoken.clear()
        self.post_event("drop_target_bank_right_bank_down")
        self.advance_time_and_run(1)
        self.assertEqual(self.spoken, ["booths_full"])

    def test_buttons_call_volume_and_bar_tab(self):
        self.start_classic()
        targets = self.machine.modes["classic_targets"]
        self.spoken.clear()
        for _ in range(5):
            targets._crater_hit(4)
            self.advance_time_and_run(.1)
        self.assertEqual(self.spoken, ["volume_4x", "bandstand_hot", "bar_tab_lit"])
        self.advance_time_and_run(8)
        self.assertEqual(self.spoken[-1], "volume_down")

    def test_special_freeze_and_outlane_extra_callouts(self):
        self.start_classic()
        targets = self.machine.modes["classic_targets"]
        self.advance_time_and_run(10)
        self.spoken.clear()
        self.hit_and_release_switch("s_green_button_right_56")
        self.advance_time_and_run(.1)
        self.assertEqual(self.spoken, ["freeze"])

        self.spoken.clear()
        for crater in (1, 2, 3, 4):
            targets._crater_hit(crater)
            self.advance_time_and_run(.1)
        self.assertIn("special_lit", self.spoken)
        self.spoken.clear()
        self.post_event("ball_hold_classic_saucer_held_ball")
        self.advance_time_and_run(.1)
        self.assertEqual(self.spoken, ["special_collect"])

        self.spoken.clear()
        self.machine.game.player.classic_gate_open = 1
        self.hit_and_release_switch("s_outlane_right_5")
        self.advance_time_and_run(.1)
        self.assertEqual(self.spoken, ["side_door_save", "outlane_extra_lit"])

    def test_bar_tab_collect_and_quiet_bar(self):
        self.start_classic()
        player = self.machine.game.player
        self.spoken.clear()
        self.post_event("ball_hold_classic_saucer_held_ball")
        self.assertEqual(self.spoken, [])
        self.advance_time_and_run(10)
        self.post_event("ball_hold_classic_saucer_held_ball")
        self.assertEqual(self.spoken, ["bar"])
        player.classic_bonus_units = 19
        self.post_event("ball_hold_classic_saucer_held_ball")
        self.assertEqual(self.spoken[-1], "bar_tab_collect")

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
        self.assertEqual(self.spoken, ["side_door_open", "side_door_save", "outlane_extra_lit", "bouncer_save"])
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
            self.machine.modes["classic_callouts"].say("jam_session")
        transport.get_named_client.assert_called_once_with("local_display")
        trigger = interface.bcp_trigger_client
        trigger.assert_called_once()
        self.assertEqual(trigger.call_args.kwargs["name"], "sounds_play")
        (sound, settings), = trigger.call_args.kwargs["settings"].items()
        self.assertRegex(sound, r"^classic_jam_session_0\d$")
        self.assertEqual(settings["bus"], "voice")
        self.assertEqual(settings["action"], "replace")
        self.assertEqual(settings["ducking"]["bus"], "music")
        self.assertEqual(settings["max_queue_time"], 15)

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
