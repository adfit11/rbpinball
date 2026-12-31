"""Modern song modes: each jukebox slot's rule."""

from custom_code.modern import settings as S
from tests.modern_helpers import ModernTestCase


class TestModernSongs(ModernTestCase):

    def start_slot(self, slot):
        if not self.machine.game:
            self.start_modern()
        self.player.modern_nickel = 1  # keep the nickel hunt quiet
        jukebox = self.machine.modes["modern_jukebox"]
        jukebox._start_song(jukebox.slots[slot - 1][1][0])
        self.advance_time_and_run(.2)
        return self.machine.modes["modern_songs"].rule

    def test_round_and_mode_counters_wait_for_the_kickback(self):
        self.start_modern()
        self.player.modern_nickel = 1
        jukebox, songs = self.machine.modes["modern_jukebox"], self.machine.modes["modern_songs"]
        self.mock_event("modern_hurry_up_started")
        jukebox.awaiting_kickback = True  # the jukebox is holding the ball in the subway
        jukebox._start_song(jukebox.slots[0][1][0])
        self.advance_time_and_run(5)
        self.assertIsNotNone(jukebox.song)
        self.assertIsNone(songs.rule)
        self.assertEventNotCalled("modern_hurry_up_started")
        self.assertEqual(jukebox.song_remaining(), jukebox.song_remaining_ms)
        jukebox._start_pending()  # balldevice_bd_classic_subway_kicker_ball_eject_success
        self.advance_time_and_run(1)
        self.assertIsNotNone(songs.rule)
        self.assertEventCalled("modern_hurry_up_started")
        self.assertLess(jukebox.song_remaining(), jukebox.song_remaining_ms)

    def test_the_first_bumper_after_the_kickback_counts_for_dance_floor(self):
        from custom_code.modern.guide import current_task
        self.start_modern()
        self.player.modern_nickel = 1
        jukebox, songs = self.machine.modes["modern_jukebox"], self.machine.modes["modern_songs"]
        jukebox.awaiting_kickback = True
        jukebox._start_song(jukebox.slots[8][1][0])
        self.advance_time_and_run(.5)
        self.assertEqual(current_task(self.machine)[0], "SONG MODE: DANCE FLOOR")
        jukebox._kicking()  # balldevice_bd_classic_subway_kicker_ejecting_ball
        self.advance_time_and_run(.1)
        self.assertIsNone(songs.rule)
        self.hit_switch_and_run("s_subway_kicker_0", .1)
        self.release_switch_and_run("s_subway_kicker_0", .1)  # the ball leaves the kicker
        self.hit_and_release_switch("s_top_bumpers_35")  # and confirms the eject on a bumper
        self.advance_time_and_run(.1)
        self.assertEqual(songs.rule.hits, 1)
        self.assertEqual(current_task(self.machine)[0], "SONG MODE: DANCE FLOOR")

    def test_round_clock_starts_anyway_if_the_kicker_never_reports(self):
        self.start_modern()
        self.player.modern_nickel = 1
        jukebox, songs = self.machine.modes["modern_jukebox"], self.machine.modes["modern_songs"]
        jukebox.awaiting_kickback = True
        jukebox._start_song(jukebox.slots[1][1][0])
        self.advance_time_and_run(S.KICKBACK_TIMEOUT_MS / 1000 + .5)
        self.assertIsNotNone(songs.rule)
        self.assertFalse(jukebox.clock_waiting)

    def test_songs_are_not_introduced_but_a_round_prompt_plays(self):
        self.start_modern()
        self.player.modern_nickel = 1
        voices = []
        self.machine.events.add_handler("modern_voice", lambda **kwargs: voices.append(kwargs))
        jukebox = self.machine.modes["modern_jukebox"]
        jukebox.selector_open, jukebox.highlight = True, 0
        jukebox._choose()  # the record is picked and its instructions go up
        self.advance_time_and_run(.1)
        self.assertTrue(voices[-1]["pool"] == "mc_mode_hurry_up" or voices[-1]["pool"].endswith("_prompt_hurry_up"))
        self.advance_time_and_run(S.SONG_START_MS / 1000)
        self.assertNotIn("mc_song_intro", [v["pool"] for v in voices])

    def test_round_prompts_vary_between_characters(self):
        from custom_code.modern.songs import SLOT_RULES
        self.start_modern()
        callouts = self.machine.modes["modern_callouts"]
        for rule in SLOT_RULES.values():
            prompts = [p for p in callouts.pools if p.endswith(f"_prompt_{rule.key}")]
            self.assertGreaterEqual(len({p.split("_prompt_")[0] for p in prompts}), 2, rule.key)
            heard = []
            handler = self.machine.events.add_handler("modern_voice", lambda pool=None, **kwargs: heard.append(pool))
            for _ in range(6):
                self.post_event_with_params("modern_round_prompt", key=rule.key)
                self.advance_time_and_run(.1)
            self.machine.events.remove_handler_by_key(handler)
            self.assertEqual(len(heard), 6)
            self.assertTrue(all(a != b for a, b in zip(heard, heard[1:])), heard)

    def test_every_slot_starts_its_rule(self):
        self.start_modern()
        jukebox = self.machine.modes["modern_jukebox"]
        songs = self.machine.modes["modern_songs"]
        for slot in range(1, 11):
            jukebox._start_song(jukebox.slots[slot - 1][1][0])
            self.advance_time_and_run(.2)
            self.assertIsNotNone(songs.rule, slot)
            jukebox.end_song()
            self.advance_time_and_run(.1)
            self.assertIsNone(songs.rule)

    def test_hurry_up_collect_completes_and_ends(self):
        rule = self.start_slot(1)
        self.mock_event("modern_song_completed")
        self.hit_location(rule.target)
        self.assertEventCalled("modern_song_completed")
        self.assertIsNone(self.machine.modes["modern_jukebox"].song)
        self.assertEqual(self.player.modern_songs_completed_ball, 1)

    def test_hurry_up_bottoms_out(self):
        self.start_slot(1)
        self.mock_event("modern_song_failed")
        self.advance_time_and_run(S.HURRY_MS / 1000 + 1)
        self.assertEventCalled("modern_song_failed")
        self.assertIsNone(self.machine.modes["modern_jukebox"].song)

    def test_hurry_up_clock_starts_and_ends(self):
        self.mock_event("modern_hurry_up_started")
        self.mock_event("modern_hurry_up_ended")
        rule = self.start_slot(1)
        self.assertEventCalledWith("modern_hurry_up_started", ms=S.HURRY_MS, start=S.HURRY_START, end=S.HURRY_END,
                                   target=S.LOCATIONS[rule.target][0])
        self.advance_time_and_run(S.HURRY_MS / 1000 + 1)
        self.assertEventCalledWith("modern_hurry_up_ended", collected=False, value=0)

    def test_ladder_four_rungs(self):
        rule = self.start_slot(2)
        for _ in range(4):
            self.hit_location("kitchen")
        self.assertEqual(rule.rung, 4)
        self.assertTrue(rule.completed)

    def test_ladder_rung_shows_the_next_value(self):
        rule = self.start_slot(2)
        overlays = []
        self.machine.events.add_handler("modern_overlay", lambda **kwargs: overlays.append(kwargs))
        self.mock_event("modern_song_shot")
        self.hit_location("kitchen")
        self.assertEventCalled("modern_song_shot")
        self.assertIn(("RUNG 1!", "15,000  •  Next 30,000"), [(o["title"], o["subtitle"]) for o in overlays])
        self.assertEqual(rule.status(), "NEXT 30K AT THE KITCHEN")
        self.assertEqual(rule.progress(), (1, 4))

    def test_full_length_songs_are_capped_at_45_seconds(self):
        from unittest.mock import patch
        with patch("custom_code.modern.catalogue.mp3_length_ms", return_value=180_000):
            self.start_slot(2)
        jukebox = self.machine.modes["modern_jukebox"]
        self.assertLessEqual(jukebox.song_remaining(), S.ROUND_MS)
        self.assertGreater(jukebox.song_remaining(), S.HURRY_MS)
        self.advance_time_and_run(S.ROUND_MS / 1000 + 1)
        self.assertIsNone(jukebox.song)

    def test_mode_shot_bursts_lamps_one_to_ten(self):
        rule = self.start_slot(5)
        rule.on_crater(1, False)
        self.advance_time_and_run(.3)
        self.assertLightColor("l_xxx_38", "white")
        self.assertLightColor("l_xxx_42", "black")
        self.advance_time_and_run(.3)
        self.assertLightColor("l_xxx_42", "white")
        self.advance_time_and_run(1)
        self.assertLightColor("l_xxx_42", "black")
        self.assertLightColor("l_xxx_33", "white")  # the song count shows again

    def test_build_and_collect_pot(self):
        rule = self.start_slot(3)
        self.mock_event("modern_pot_spin")
        self.spin()
        self.assertEqual(rule.pot, S.POT_START * 4 + S.POT_STEP * 6)
        self.assertEventCalledWith("modern_pot_spin", pot=rule.pot, gain=S.POT_START + 3 * S.POT_STEP)
        self.mock_event("modern_song_shot")
        self.mock_event("modern_overlay")
        expected = (rule.pot + S.POT_COLLECT_BONUS) * max(1, self.player.modern_song_multiplier)
        rule.on_location("bar")
        self.advance_time_and_run(.05)
        self.assertEventCalledWith("modern_song_shot", mode="build_and_collect")
        self.assertEventCalledWith("modern_overlay", title=f"+{expected:,}", subtitle=f"BAR COLLECT (1/{S.POT_COLLECTS})",
                                   ms=1500, style="gold")
        self.assertEqual(rule.pot, 0)
        self.assertEqual(rule.collects, 1)

    def test_roving_shot_moves_and_freezes(self):
        rule = self.start_slot(4)
        first = rule.target
        self.hit_and_release_switch("s_green_button_right_56")
        self.advance_time_and_run(S.ROVE_FREEZE_MS / 1000 - .5)
        self.assertEqual(rule.target, first)
        self.advance_time_and_run(1)
        self.assertNotEqual(rule.target, first)
        for _ in range(3):
            rule.on_location(rule.target)
        self.assertTrue(rule.completed)

    def test_jukebox_jackpot_values(self):
        rule = self.start_slot(5)
        start = self.player.score
        self.shoot_crater(2)
        self.assertGreaterEqual(self.player.score - start, S.JACKPOT_VALUES[1])
        self.assertEqual(rule.jackpots, 1)
        self.assertEqual(self.player.modern_nickel, 1)  # no selector during a song

    def test_jukebox_jackpot_celebrates_each_hit(self):
        self.start_slot(5)
        self.mock_event("modern_song_jackpot")
        callouts = []
        self.machine.events.add_handler("modern_callout", lambda pool, **kwargs: callouts.append(pool))
        self.shoot_crater(3)
        self.assertEventCalledWith("modern_song_jackpot", crater=3, value=S.JACKPOT_VALUES[2], count=1)
        self.assertIn("mc_song_jackpot", callouts)

    def test_jukebox_jackpot_round_lasts_45_seconds(self):
        self.start_slot(5)
        jukebox = self.machine.modes["modern_jukebox"]
        self.mock_event("modern_song_started")
        self.assertLessEqual(jukebox.song_remaining(), S.JACKPOT_ROUND_MS)
        self.mock_event("modern_song_failed")
        self.advance_time_and_run(S.JACKPOT_ROUND_MS / 1000 - 1)
        self.assertIsNotNone(jukebox.song)
        self.advance_time_and_run(1.5)
        self.assertIsNone(jukebox.song)
        self.assertEventCalled("modern_song_failed")

    def test_jukebox_jackpot_ends_on_the_third_jackpot(self):
        rule = self.start_slot(5)
        for crater in (1, 2, 3):
            rule.on_crater(crater, False)
            self.advance_time_and_run(.1)
        self.assertTrue(rule.completed)
        self.assertIsNone(self.machine.modes["modern_jukebox"].song)
        self.assertIsNone(self.machine.modes["modern_songs"].rule)

    def test_jukebox_jackpot_status_shows_each_crater_value(self):
        rule = self.start_slot(5)
        rule.on_crater(4, False)
        self.assertIn("1: 35K", rule.status())
        self.assertIn("4: 65K", rule.status())

    def test_party_time_doubles_and_pays_last_dance(self):
        rule = self.start_slot(6)
        self.assertEqual(self.player.modern_ball_saver_ready, 1)
        start = self.player.score
        self.hit_and_release_switch("s_top_bumpers_35")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.score - start, 2000)
        self.machine.modes["modern_jukebox"].end_song()
        self.advance_time_and_run(.1)
        self.assertTrue(rule.completed)
        self.assertEqual(self.player.modern_score_factor, 1)

    def test_order_up_delivery(self):
        rule = self.start_slot(7)
        pools = []
        self.machine.events.add_handler("modern_callout", lambda pool=None, **kwargs: pools.append(pool))
        self.hit_location("kitchen")
        self.assertIsNotNone(rule.destination)
        self.assertIn(f"cook_order_up_{rule.destination}", pools)
        self.assertIn(f"cook_order_up_{rule.destination}", self.machine.modes["modern_callouts"].pools)
        rule.on_location(rule.destination)
        self.assertTrue(rule.completed)

    def test_request_night_any_four(self):
        rule = self.start_slot(8)
        for loc in S.LOCATION_NAMES[:S.REQUESTS_TO_COMPLETE]:
            rule.on_location(loc)
        self.assertTrue(rule.completed)

    def test_dance_floor_bumpers(self):
        rule = self.start_slot(9)
        start = self.player.score
        self.hit_and_release_switch("s_bottom_bumpers_13")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.score - start, S.SCORE_SWITCH_HIGH * S.DANCE_FACTOR)
        for _ in range(S.DANCE_HITS - 1):
            rule.on_bumper()
        self.assertTrue(rule.completed)

    def test_hit_me_dial_green_stops_without_freezing(self):
        self.mock_event("modern_hit_me_dial")
        rule = self.start_slot(10)
        self.mock_event("modern_lamps_frozen")
        self.advance_time_and_run(.6)
        self.assertTrue(self._last_event_kwargs["modern_hit_me_dial"]["spinning"])
        self.hit_and_release_switch("s_green_button_right_56")
        self.advance_time_and_run(.1)
        self.assertFalse(rule.spinning)
        dial = self._last_event_kwargs["modern_hit_me_dial"]
        self.assertEqual((dial["index"], dial["spinning"]), (rule.index, False))
        self.assertEqual(dial["names"].split("|")[rule.index], S.LOCATIONS[rule.target][0].removeprefix("the "))
        self.assertEventNotCalled("modern_lamps_frozen")
        for _ in range(3):
            rule.stop_dial()
            rule.on_location(rule.target)
        self.assertTrue(rule.completed)

    def test_hit_me_auto_stops(self):
        rule = self.start_slot(10)
        self.advance_time_and_run(S.DIAL_AUTO_STOP_MS / 1000 + .3)
        self.assertFalse(rule.spinning)

    def test_drain_ends_song_and_keeps_nickel_progress_rules(self):
        self.start_slot(3)
        self.drain_one_ball()
        self.advance_time_and_run(8)
        self.assertEqual(self.player.modern_song_active, 0)

    def test_each_mode_posts_its_callout_and_has_voice_lines(self):
        from custom_code.modern.songs import SLOT_RULES
        self.start_modern()
        pools = self.machine.modes["modern_callouts"].pools
        jukebox = self.machine.modes["modern_jukebox"]
        posted = []
        self.machine.events.add_handler("modern_callout", lambda pool=None, **kwargs: posted.append(pool))
        for slot, rule in SLOT_RULES.items():
            self.assertIn(f"mc_mode_{rule.key}", pools)
            self.assertTrue(any(p.endswith(f"_prompt_{rule.key}") for p in pools))
            del posted[:]
            jukebox._start_song(jukebox.slots[slot - 1][1][0])
            self.advance_time_and_run(.2)
            intro = ["mc_song_start"] + ([rule.intro_pool] if rule.intro_pool else [])
            self.assertEqual([p for p in posted if p in intro], intro)
            self.assertTrue(all(p in pools for p in intro))
            jukebox.end_song()
            self.advance_time_and_run(.1)

    def test_completing_ladder_ends_the_song(self):
        self.start_slot(2)
        for _ in range(4):
            self.hit_location("kitchen")
        self.assertIsNone(self.machine.modes["modern_jukebox"].song)

    def test_cold_order_fails_and_ends_the_song(self):
        rule = self.start_slot(7)
        self.mock_event("modern_song_failed")
        self.hit_location("kitchen")
        self.assertIsNotNone(rule.destination)
        self.advance_time_and_run(S.ORDER_MS / 1000 + 1)
        self.assertEventCalled("modern_song_failed")
        self.assertIsNone(self.machine.modes["modern_jukebox"].song)

    def test_ball_hold_pauses_the_hurry_up(self):
        rule = self.start_slot(1)
        self.machine.events.post("modern_ball_held", hole="bar")
        self.advance_time_and_run(.1)
        value = rule.value()
        self.advance_time_and_run(S.HURRY_MS / 1000 + 2)
        self.assertEqual(rule.value(), value)
        self.assertFalse(rule.completed)
        self.assertIsNotNone(self.machine.modes["modern_songs"].rule)
        self.machine.events.post("modern_ball_released", hole="bar")
        self.advance_time_and_run(.1)
        self.advance_time_and_run(S.HURRY_MS / 1000 + 1)
        self.assertIsNone(self.machine.modes["modern_songs"].rule)

    def test_jukebox_jackpot_flashes_all_craters(self):
        from custom_code.modern.lamps import FLASH, director
        self.start_slot(5)
        for light in S.CRATER_LAMPS:
            self.assertEqual(director(self.machine).state(light), FLASH)

    def test_kitchen_lamp_flashes_as_a_target_but_is_solid_while_extra_ball_is_lit(self):
        from custom_code.modern.lamps import FLASH, SOLID, director
        self.start_slot(2)
        lamps = director(self.machine)
        self.assertEqual(lamps.state(S.EXTRA_BALL_LAMP), FLASH)
        self.post_event("modern_light_extra_ball", .1)
        self.assertEqual(lamps.state(S.EXTRA_BALL_LAMP), SOLID)
        for _ in range(4):
            self.advance_time_and_run(S.FLASH_MS / 1000)
            self.assertTrue(lamps.shown[S.EXTRA_BALL_LAMP])

    def test_next_song_is_not_frozen_by_a_hold_left_from_the_last(self):
        self.start_slot(2)
        self.post_event("modern_song_paused", .1)
        self.machine.modes["modern_jukebox"].end_song(reason="completed")
        self.advance_time_and_run(.1)
        self.start_slot(1)
        self.assertIsNone(self.machine.modes["modern_songs"].paused_at)
        self.advance_time_and_run(S.HURRY_MS / 1000 + 2)
        self.assertIsNone(self.machine.modes["modern_songs"].rule)
