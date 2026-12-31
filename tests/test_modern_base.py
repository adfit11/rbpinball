from unittest.mock import patch
"""Modern juke joint base rules against the real machine config."""

from custom_code.modern import catalogue, settings
from custom_code.modern.bonus import ovation
from custom_code.modern.callouts import load_script
from custom_code.modern.lamps import FLASH, OFF, STEADY, director
from tests.modern_helpers import ModernTestCase

CHILD_MODES = ("modern", "modern_targets", "modern_skill_shot", "modern_nickels", "modern_jukebox",
               "modern_subway", "modern_holes", "modern_ball_saver", "modern_callouts", "modern_display")


class TestModernStack(ModernTestCase):

    def test_modern_modes_run_only_in_modern(self):
        self.start_modern()
        for mode in CHILD_MODES:
            self.assertModeRunning(mode)
        self.assertModeNotRunning("classic")
        for old in ("base", "bumpers", "outlanes", "right_drops", "hurryup"):
            self.assertNotIn(old, self.machine.modes)

    def test_splash_holds_first_ball(self):
        self.mock_event("balldevice_bd_trough_ejecting_ball")
        self.start_modern(skip_splash=False)
        self.assertEventNotCalled("balldevice_bd_trough_ejecting_ball")
        self.advance_time_and_run(30)
        self.assertEventNotCalled("balldevice_bd_trough_ejecting_ball")
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(1)
        self.assertEventCalled("balldevice_bd_trough_ejecting_ball")

    def test_scores_apply_song_multiplier(self):
        self.start_modern()
        start = self.player.score
        self.hit_and_release_switch("s_top_bumpers_35")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.score - start, 1000)
        self.player.modern_song_multiplier = 3
        self.player.modern_nickel = 1  # a held nickel pauses the hunt, so no nickel points
        start = self.player.score
        self.hit_and_release_switch("s_spot_target_36")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.score - start, settings.SCORE_LOCATION * 3)

    def test_spinner_bandstand_counts_once_per_burst(self):
        self.start_modern()
        self.mock_event("modern_location_hit")
        self.advance_time_and_run(1.1)
        for _ in range(5):
            self.hit_and_release_switch("s_spinner_44")
            self.advance_time_and_run(.05)
        self.assertEventCalled("modern_location_hit", 1)

    def test_spinner_chatter_is_not_a_spin(self):
        self.start_modern()
        self.mock_event("modern_spin")
        self.mock_event("modern_location_hit")
        start = self.player.score
        for _ in range(3):  # three lone rattles, each well apart, as a coil or the ball shakes the spinner
            self.spin(turns=settings.SPIN_CONFIRM_PULSES - 1)
            self.advance_time_and_run(1)
        self.assertEventNotCalled("modern_spin")
        self.assertEventNotCalled("modern_location_hit")
        self.assertEqual(self.player.score, start)
        self.spin(turns=10)
        self.assertEventCalled("modern_spin", 10)
        self.assertEventCalled("modern_location_hit", 1)


    def test_a_spin_soon_after_the_last_is_the_same_bandstand_visit(self):
        self.start_modern()
        self.mock_event("modern_location_hit")
        self.spin()
        self.advance_time_and_run(settings.BANDSTAND_QUIET_MS / 1000 - .15)
        self.spin()  # it starts inside the quiet window, though it is confirmed after it
        self.assertEventCalled("modern_location_hit", 1)


class TestModernNickels(ModernTestCase):

    def test_skill_shot_is_called_and_hunt_waits_for_first_switch(self):
        voices = []
        self.machine.events.add_handler("modern_callout", lambda pool, **kwargs: voices.append(pool))
        self.start_modern(skip_splash=False)
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(2)
        self.assertIn("mc_skill_shot", voices)
        self.assertEqual(self.player.modern_nickel_target, "")
        self.assertFalse([p for p in voices if p.endswith("_direction") or p.startswith("mc_target_")])
        self.hit_and_release_switch("s_10_points_15")
        self.advance_time_and_run(.1)
        self.assertIn(self.player.modern_nickel_target, settings.LOCATION_NAMES)

    def test_target_is_announced_again_while_hunting(self):
        voices = []
        self.machine.events.add_handler("modern_callout", lambda pool, **kwargs: voices.append(pool))
        self.start_modern()
        target = self.player.modern_nickel_target
        staff = settings.LOCATIONS[target][2]
        expected = {f"{staff}_direction", f"mc_target_{target}"}
        voices.clear()
        self.advance_time_and_run(settings.TARGET_REMINDER_MS * 3 / 1000 + 1)
        reminders = [p for p in voices if p in expected]
        self.assertEqual(len(reminders), 3)
        self.give_nickel()
        voices.clear()
        self.advance_time_and_run(settings.TARGET_REMINDER_MS * 2 / 1000)
        self.assertFalse([p for p in voices if p.endswith("_direction") or p.startswith("mc_target_")])

    def test_kitchen_is_never_the_target_while_extra_ball_is_lit(self):
        with patch("custom_code.modern.nickels.random.choice", lambda c: "kitchen" if "kitchen" in c else c[0]):
            self.start_modern()
            self.assertEqual(self.player.modern_nickel_target, "kitchen")
            self.machine.modes["modern_holes"]._light_extra_ball()
            self.advance_time_and_run(.1)
            self.assertNotEqual(self.player.modern_nickel_target, "kitchen")
            self.machine.modes["modern_nickels"]._direct()
            self.assertNotEqual(self.player.modern_nickel_target, "kitchen")

    def test_first_nickel_target_flashes_from_ball_start(self):
        with patch("custom_code.modern.nickels.random.choice", lambda c: "bar" if "bar" in c else c[0]):
            self.start_modern()
        light = self.machine.lights["l_xxx_47"]
        seen = set()
        for _ in range(8):
            self.advance_time_and_run(.125)
            seen.add(light.get_color().rgb[0] > 0)
        self.assertEqual(seen, {True, False})

    def test_directed_location_awards_nickel_and_cost_climbs(self):
        self.start_modern()
        nickels = self.machine.modes["modern_nickels"]
        self.assertIn(self.player.modern_nickel_target, settings.LOCATION_NAMES)
        self.assertEqual(nickels.cost(), 1)
        self.mock_event("modern_nickel_awarded")
        self.hit_location(self.player.modern_nickel_target)
        self.assertEventCalled("modern_nickel_awarded")
        self.assertEqual(self.player.modern_nickel, 1)
        self.assertEqual(self.player.modern_nickel_target, "")
        self.assertEqual(nickels.cost(), 1)

    def test_wrong_location_refuses_and_keeps_target(self):
        self.start_modern()
        target = self.player.modern_nickel_target
        wrong = next(l for l in ("coat_check", "booths", "bandstand") if l != target)
        self.mock_event("modern_nickel_refused")
        self.mock_event("modern_voice")
        self.hit_location(wrong)
        self.assertEventCalled("modern_nickel_refused")
        self.assertEventCalled("modern_voice")
        self.assertEqual(self.player.modern_nickel_target, target)
        self.assertEqual(self.player.modern_nickel, 0)

    def test_cost_cycle_doubles_value(self):
        self.start_modern()
        self.player.modern_nickel_step = 4
        self.player.modern_nickel_progress = 4
        self.mock_event("modern_nickel_round")
        pools = []
        self.machine.events.add_handler("modern_voice", lambda pool, **kwargs: pools.append(pool))
        start = self.player.score
        self.hit_location(self.player.modern_nickel_target)
        self.assertEqual(self.player.modern_nickel_step, 0)
        self.assertEqual(self.player.modern_nickel_cycle, 1)
        self.assertEventCalledWith("modern_nickel_round", multiplier=2)
        lamps = director(self.machine)
        for _, light, _ in settings.LOCATIONS.values():
            self.assertEqual(lamps.state(light), FLASH)
        self.advance_time_and_run(6)
        for _, light, _ in settings.LOCATIONS.values():
            self.assertEqual(lamps.state(light), OFF)  # the player holds the nickel, so nothing is directed
        self.assertIn("mc_nickel_round", pools)
        self.assertLess(pools.index(next(p for p in pools if p.endswith("_nickel"))), pools.index("mc_nickel_round"))
        self.assertGreaterEqual(self.player.score - start, settings.SCORE_NICKEL)
        self.player.modern_nickel = 0
        self.post_event("modern_nickel_spent", .1)
        start = self.player.score
        self.hit_location(self.player.modern_nickel_target)
        self.assertGreaterEqual(self.player.score - start, settings.SCORE_NICKEL * 2)

    def test_both_banks_light_extra_ball_at_kitchen(self):
        self.start_modern()
        self.player.modern_nickel_target = "bar"
        self.mock_event("modern_light_extra_ball")
        for switch in self.machine.modes["modern_targets"].DROP_SWITCHES["top_bank"] + \
                self.machine.modes["modern_targets"].DROP_SWITCHES["right_bank"]:
            self.hit_switch_and_run(switch, .05)
        self.advance_time_and_run(.5)
        self.assertEventCalled("modern_light_extra_ball")
        self.assertEqual(self.player.modern_extra_ball_lit, 1)

    def test_completed_bank_pops_back_up_on_its_own(self):
        self.start_modern()
        targets = self.machine.modes["modern_targets"]
        top = self.machine.drop_target_banks["top_bank"]
        right = self.machine.drop_target_banks["right_bank"]
        with patch.object(top, "reset") as top_reset, patch.object(right, "reset") as right_reset:
            self.hit_switch_and_run(targets.DROP_SWITCHES["right_bank"][0], .05)
            for switch in targets.DROP_SWITCHES["top_bank"]:
                self.hit_switch_and_run(switch, .05)
            self.advance_time_and_run(.6)
            top_reset.assert_called_once()
            right_reset.assert_not_called()

    def test_nickel_resets_at_drain(self):
        self.start_modern()
        self.give_nickel()
        self.player.modern_nickel_progress = 1
        self.drain_one_ball()
        self.advance_time_and_run(8)
        self.assertBallNumber(2)
        self.assertEqual(self.player.modern_nickel, 0)
        self.assertEqual(self.player.modern_nickel_progress, 0)


class TestModernJukebox(ModernTestCase):

    def test_unlit_crater_without_nickel_kicks_back(self):
        self.start_modern()
        self.mock_event("modern_jukebox_no_nickel")
        self.mock_event("modern_selector_opened")
        self.shoot_crater(2)
        self.assertEventCalled("modern_jukebox_no_nickel")
        self.assertEventNotCalled("modern_selector_opened")

    def test_lit_crater_with_nickel_locks_opens_selector_and_auto_picks(self):
        self.start_modern()
        self.give_nickel()
        self.mock_event("modern_selector_opened")
        self.mock_event("modern_song_started")
        self.shoot_crater(3)
        self.assertEventCalled("modern_selector_opened")
        self.assertEqual(self.player.modern_nickel, 0)
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(4)
        self.assertEqual(self.machine.ball_devices["bd_classic_subway_lock"].balls, 1)
        self.assertEventNotCalled("modern_song_started")
        self.mock_event("modern_record_crackle_stop")
        self.mock_event("modern_song_clock_started")
        self.advance_time_and_run(settings.SELECTOR_TIMEOUT_MS / 1000 - 4 + .5)  # auto-picked .5 s ago
        self.assertEventNotCalled("modern_song_started")
        self.advance_time_and_run(4)  # 4.5 s: music started, instructions still showing, ball held in trough
        self.assertEventCalled("modern_song_started")
        self.assertEventNotCalled("modern_record_crackle_stop")
        self.assertTrue(self.machine.modes["modern_jukebox"].clock_waiting)
        self.assertEqual(self.machine.ball_devices["bd_trough"].balls, 2)
        self.advance_time_and_run(4)  # 8.5 s: intro done -> ball released to shooter & round clock starts
        self.assertEventCalled("modern_record_crackle_stop")
        self.assertEventCalled("modern_song_clock_started")
        self.assertEqual(self.player.modern_songs_played, 1)
        self.assertEqual(self.player.modern_artists_played, 1)
        self.assertTrue(self.machine.modes["modern_jukebox"].song)
        self.assertFalse(self.machine.modes["modern_jukebox"].clock_waiting)
        self.assertEqual(self.machine.ball_devices["bd_trough"].balls, 1)
        # If the player doesn't plunge, verbal "shoot the ball" reminders fire until they plunge
        reminders = []
        self.machine.events.add_handler("modern_callout", lambda pool="", **kwargs: reminders.append(pool))
        self.advance_time_and_run(settings.PLUNGE_REMINDER_FIRST_MS / 1000 + .5)
        self.assertTrue(any(p.endswith("_shoot_ball") for p in reminders))
        count_before = len(reminders)
        self.hit_and_release_switch("s_10_points_15")  # player plunges onto playfield
        self.advance_time_and_run(settings.PLUNGE_REMINDER_MS / 1000 + 1)
        self.assertFalse(self.machine.modes["modern_jukebox"].awaiting_plunge)
        self.assertEqual(len(reminders), count_before)

    def test_chosen_song_starts(self):
        self.start_modern()
        jukebox = self.machine.modes["modern_jukebox"]
        self.mock_event("modern_song_started")
        jukebox.chosen = jukebox.slots[0][1][0]
        jukebox._start_chosen()
        self.advance_time_and_run(.1)
        self.assertEventCalled("modern_song_started")
        self.assertIsNotNone(jukebox.song)
        self.assertIsNone(jukebox.pending_song)

    def test_multiplier_applies_as_the_song_starts_and_survives_a_drain(self):
        self.start_modern()
        jukebox = self.machine.modes["modern_jukebox"]
        self.player.modern_songs_played = settings.MULTIPLIER_EVERY - 1
        jukebox.selector_open, jukebox.highlight = True, 3
        jukebox._choose()
        self.advance_time_and_run(settings.SONG_START_MS / 1000 + .1)
        self.assertEqual(self.player.modern_song_multiplier, 2)
        self.assertTrue(jukebox.played(3))
        self.drain_one_ball()
        self.advance_time_and_run(8)
        self.assertTrue(jukebox.played(3))  # the song started, so the artist stays played
        self.assertEqual(self.player.modern_songs_played, settings.MULTIPLIER_EVERY)

    def test_tap_moves_and_hold_selects(self):
        self.start_modern()
        self.give_nickel()
        self.player.modern_artists_played = 0b10  # slot 2 already played
        self.shoot_crater(4)
        jukebox = self.machine.modes["modern_jukebox"]
        self.assertEqual(jukebox.highlight, 0)
        self.hit_and_release_switch("s_green_button_right_56")
        self.advance_time_and_run(.1)
        self.assertEqual(jukebox.highlight, 2)
        self.mock_event("modern_artist_chosen")
        self.mock_event("modern_song_intro")
        self.hit_switch_and_run("s_green_button_right_56", 2.2)
        self.release_switch_and_run("s_green_button_right_56", .1)
        self.assertEventCalled("modern_artist_chosen")
        self.assertEqual(self._last_event_kwargs["modern_artist_chosen"]["slot"], 3)
        intro = self._last_event_kwargs["modern_song_intro"]
        self.assertEqual((intro["slot"], intro["title"]), (3, "BUILD AND COLLECT"))
        self.assertIn("|", intro["how"])

    def test_green_tap_freezes_cascade_when_unowned(self):
        self.start_modern()
        targets = self.machine.modes["modern_targets"]
        targets.ball_active = False
        targets.cascading = True
        targets.can_freeze = True
        self.mock_event("modern_lamps_frozen")
        self.hit_and_release_switch("s_green_button_right_56")
        self.advance_time_and_run(.1)
        self.assertEventCalled("modern_lamps_frozen")
        frozen_drop = targets.drop_index
        frozen_crater = targets.crater_index
        self.advance_time_and_run(5.5)
        self.assertEqual(targets.drop_index, frozen_drop)
        self.assertEqual(targets.crater_index, frozen_crater)
        self.advance_time_and_run(1.0)
        self.assertNotEqual(targets.drop_index, frozen_drop)

    def test_select_switch_is_remappable(self):
        self.machine.variables.set_machine_var("modern_select_switch", "s_flipper_left")
        self.start_modern()
        self.mock_event("modern_select")
        self.hit_and_release_switch("s_flipper_left")
        self.advance_time_and_run(.1)
        self.assertEventCalled("modern_select")

    def test_round_resets_after_all_ten(self):
        self.start_modern()
        self.give_nickel()
        self.player.modern_artists_played = (1 << 10) - 1
        self.player.modern_round_songs = 10
        self.shoot_crater(1)
        self.assertEqual(self.player.modern_artists_played, 0)
        # Set progress resets when Special is collected at the Bar, not when the artist wheel wraps.
        self.assertEqual(self.player.modern_round_songs, 10)

    def test_song_progression_multiplier_extra_ball_and_special(self):
        self.start_modern()
        jukebox = self.machine.modes["modern_jukebox"]
        song = jukebox.slots[0][1][0]
        self.mock_event("modern_light_special")
        pools = []
        self.machine.events.add_handler("modern_callout", lambda pool=None, **kwargs: pools.append(pool))
        for count in range(1, 11):
            jukebox._start_song(song)
            jukebox.end_song()
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_extra_ball_lit, 0)  # Extra Ball comes from both drop banks, not songs
        self.assertEqual(self.player.modern_song_multiplier, 3)
        self.assertEqual(pools.count("mc_multiplier"), 2)  # 2x at five songs, 3x at ten
        self.assertEventCalled("modern_light_special")
        self.assertEqual(self.player.modern_special_state, 1)
        self.mock_event("modern_special_awarded")
        self.hit_location("bar")
        self.assertEventCalled("modern_special_awarded")
        # Collecting Special completes the Set: re-arms Special, resets the 10-record bar, and raises Nickel cost.
        self.assertEqual(self.player.modern_special_state, 0)
        self.assertEqual(self.player.modern_sets_completed, 1)
        self.assertEqual(self.player.modern_round_songs, 0)
        self.assertEqual(self.player.modern_nickel_cost, 2)
        self.assertIn("mc_jukebox_price_up", pools)

    def test_repeatable_sets_escalate_stakes_and_extra_ball_overflow(self):
        self.start_modern()
        jukebox = self.machine.modes["modern_jukebox"]
        nickels = self.machine.modes["modern_nickels"]
        party = self.machine.modes["modern_rent_party"]
        song = jukebox.slots[0][1][0]
        # Complete Set 1
        for _ in range(10):
            jukebox._start_song(song)
            jukebox.end_song()
        self.advance_time_and_run(.1)
        self.hit_location("bar")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_sets_completed, 1)
        self.assertEqual(nickels.cost(), 2)
        self.assertEqual(party.jackpot_value(), settings.JACKPOT_BASE + settings.JACKPOT_SET_STEP)
        self.assertEqual(party.super_jackpot_value(), settings.SUPER_JACKPOT + settings.SUPER_JACKPOT_SET_STEP)
        # Complete Set 2 -> Special lights again and pays escalated Set 2 value (750K * 4x)
        for _ in range(10):
            jukebox._start_song(song)
            jukebox.end_song()
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_special_state, 1)
        awarded = []
        self.machine.events.add_handler("modern_special_awarded", lambda points=0, **kwargs: awarded.append(points))
        self.hit_location("bar")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_sets_completed, 2)
        self.assertEqual(nickels.cost(), 3)
        expected_special = (settings.SCORE_SPECIAL + settings.SPECIAL_SET_STEP) * self.player.modern_song_multiplier
        self.assertEqual(awarded[-1], expected_special)
        # Extra Ball overflow awards points instead of silently doing nothing
        self.player.modern_extra_balls_earned = settings.MAX_EXTRA_BALLS
        before = self.player.score
        self.machine.events.post("modern_light_extra_ball")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_extra_ball_lit, 0)
        self.assertEqual(
            self.player.score - before,
            settings.SCORE_EXTRA_BALL_OVERFLOW * self.player.modern_song_multiplier,
        )

    def test_catalogue_files_exist_and_lengths_are_read(self):
        for _, songs in catalogue.load():
            for song in songs:
                path = catalogue.os.path.join(catalogue.ROOT, song.path)
                self.assertTrue(catalogue.os.path.exists(path), path)
                self.assertGreater(catalogue.mp3_length_ms(path, 0), 10000)


class TestModernBallFeatures(ModernTestCase):

    def test_drop_the_needle_scores_and_readies_saver(self):
        self.start_modern(skip_splash=False)
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(1.5)
        targets = self.machine.modes["modern_targets"]
        self.assertTrue(targets.skill_window)
        switch = targets.DROP_SWITCHES["top_bank"][targets.drop_index - 1]
        start = self.player.score
        self.mock_event("modern_drop_the_needle")
        pools = []
        self.machine.events.add_handler("modern_callout", lambda pool=None, **kwargs: pools.append(pool))
        self.hit_switch_and_run(switch, .1)
        self.assertLess(pools.index("mc_drop_the_needle"), pools.index("mc_ball_saver_lit"))
        self.assertEventCalled("modern_drop_the_needle")
        self.assertEqual(self.player.score - start, settings.SCORE_DROP_LIT + settings.SCORE_DROP_THE_NEEDLE)
        self.assertEqual(self.player.modern_ovation, 1)
        self.assertEqual(self.player.modern_ball_saver_ready, 1)
        self.mock_event("modern_ball_saved")
        self.hit_and_release_switch("s_outlane_left_6")
        self.advance_time_and_run(.1)
        self.assertEventCalled("modern_ball_saved")
        self.assertEqual(self.player.modern_ball_saver_ready, 0)

    def test_standing_ovation_caps_and_bonus_pays(self):
        self.start_modern()
        self.player.modern_songs_completed_ball = 5
        self.assertEqual(ovation(self.player), settings.MAX_OVATION)
        self.player.modern_songs_completed_ball = 1
        self.player.modern_bonus_bumpers = 10
        self.mock_event("modern_bonus_total")
        pools = []
        self.machine.events.add_handler("modern_callout", lambda pool=None, **kwargs: pools.append(pool))
        self.drain_one_ball()
        self.advance_time_and_run(8)
        self.assertEventCalled("modern_bonus_total")
        self.assertIn("mc_bonus", pools)
        kwargs = self._last_event_kwargs["modern_bonus_total"]
        self.assertEqual(kwargs["ovation"], 2)
        self.assertEqual(kwargs["points"], kwargs["subtotal"] * 2)

    def test_multiplier_lamps_show_song_and_ovation_levels(self):
        self.start_modern()
        lamps = director(self.machine)
        jukebox = self.machine.modes["modern_jukebox"]

        def lit(group):
            return [l for l in group if lamps.state(l) == STEADY]
        self.assertEqual(lit(settings.MULTIPLIER_LAMPS + settings.OVATION_LAMPS), [])
        self.player.modern_songs_played = settings.MULTIPLIER_EVERY * 10 - 1
        jukebox._count_song()
        self.assertEqual(self.player.modern_song_multiplier, 4)
        self.assertEqual(lit(settings.MULTIPLIER_LAMPS), ["l_xxx_32"])
        self.player.modern_ovation = 1
        self.advance_time_and_run(.1)
        self.assertEqual(lit(settings.OVATION_LAMPS), ["l_xxx_04"])
        self.player.modern_ovation = settings.MAX_OVATION - 1
        self.player.modern_songs_completed_ball = 2
        self.advance_time_and_run(.1)
        self.assertEqual(ovation(self.player), 5)
        self.assertEqual(lit(settings.OVATION_LAMPS), ["l_xxx_07"])
        self.assertEqual(lit(settings.MULTIPLIER_LAMPS), ["l_xxx_32"])

    def test_extra_ball_collected_at_kitchen(self):
        self.start_modern()
        self.post_event("modern_light_extra_ball", .1)
        self.assertEqual(self.player.modern_extra_ball_lit, 1)
        pools = []
        self.machine.events.add_handler("modern_callout", lambda pool=None, **kwargs: pools.append(pool))
        self.hit_location("kitchen")
        self.assertLess(pools.index("mc_extra_ball"), pools.index("cook_extra_ball"))
        self.assertEqual(self.player.extra_balls, 1)
        self.assertEqual(self.player.modern_extra_balls_earned, 1)
        self.advance_time_and_run(.1)
        self.assertLightColor("l_xxx_03", "white")  # Same Player Shoot Again
        # L0-L2 are the game-over relay, tilt relay and coin lockout, never lamps.
        self.assertFalse([l.name for l in self.machine.lights.values() if int(l.config["number"]) < 3])

    def test_bar_and_kitchen_speak_when_the_nickel_hunt_is_quiet(self):
        self.start_modern()
        self.give_nickel()
        self.mock_event("modern_voice")
        for hole, staff in (("bar", "bartender"), ("kitchen", "cook")):
            self.hit_location(hole)
            self.assertEqual(self._last_event_kwargs["modern_voice"]["pool"], f"{staff}_held")

    def test_holes_leave_the_nickel_hunt_line_alone(self):
        self.start_modern()
        pools = []
        self.machine.events.add_handler("modern_voice", lambda pool, **kwargs: pools.append(pool))
        hole = "kitchen" if self.player.modern_nickel_target == "bar" else "bar"
        self.hit_location(hole)
        staff = "bartender" if hole == "bar" else "cook"
        self.assertIn(f"{staff}_refusal", pools)
        self.assertNotIn(f"{staff}_held", pools)

    def test_task_panel_guides_the_nickel_hunt_and_jukebox(self):
        self.mock_event("modern_task")
        self.start_modern()
        task = self._last_event_kwargs["modern_task"]
        self.assertEqual(task["title"], "GET A NICKEL")
        name = settings.LOCATIONS[self.player.modern_nickel_target][0].removeprefix("the ")
        self.assertIn(f"Visit the {name.upper()} (", task["detail"])
        self.give_nickel()
        self.advance_time_and_run(.1)
        self.assertEqual(self._last_event_kwargs["modern_task"]["title"], "PLAY THE JUKEBOX")

    def test_plain_virtual_kicker_clears_the_hole_switch(self):
        self.start_modern()
        platform = self.machine.default_platform
        with patch("custom_code.modern.holes.plain_virtual", return_value=True), \
                patch.object(platform, "virtual_remove_ball_from_device") as remove:
            self.hit_location("bar", wait_release=False)
            self.advance_time_and_run(2)
        remove.assert_any_call(ball_device="bd_classic_saucer")

    def test_drop_lamps_keep_cascading_and_rearm_bouncer_in_play(self):
        self.start_modern()
        targets = self.machine.modes["modern_targets"]
        lamps = director(self.machine)
        self.assertTrue(targets.ball_active)
        self.assertTrue(targets.cascading)
        index = targets.drop_index
        self.advance_time_and_run(.6)
        self.assertNotEqual(targets.drop_index, index)
        self.assertEqual(len([l for l in settings.DROP_LAMPS if lamps.state(l)]), 1)
        self.assertEqual(self.player.modern_ball_saver_ready, 0)
        self.hit_switch_and_run(targets.DROP_SWITCHES["right_bank"][targets.drop_index - 1], .1)
        self.assertEqual(self.player.modern_ball_saver_ready, 1)

    def _hunt_booths(self, cost=1):
        self.start_modern()
        nickels = self.machine.modes["modern_nickels"]
        self.player.modern_nickel_target = "booths"
        self.player.modern_nickel_cost = cost
        nickels._show()
        return self.machine.modes["modern_targets"], director(self.machine)

    def test_booths_flash_only_the_right_bank_lamp(self):
        targets, lamps = self._hunt_booths()
        self.assertEqual(lamps.state(settings.BANK_LAMPS["right_bank"]), FLASH)
        self.assertEqual([l for l in settings.DROP_LAMPS if lamps.state(l) == FLASH], [])

    def test_booths_leave_the_skill_shot_lamp_alone(self):
        self.start_modern()
        targets = self.machine.modes["modern_targets"]
        lamps = director(self.machine)
        self.player.modern_nickel_target = "booths"
        self.machine.modes["modern_nickels"]._show()
        targets._serve(target=self.machine.playfield)
        self.advance_time_and_run(.1)
        lit = [l for l in settings.DROP_LAMPS if lamps.state(l)]
        self.assertEqual(lit, [settings.DROP_LAMPS[targets.drop_index - 1]])

    def test_right_bank_target_never_counts_as_the_skill_shot(self):
        self.start_modern()
        targets = self.machine.modes["modern_targets"]
        targets._serve(target=self.machine.playfield)
        self.advance_time_and_run(.1)
        self.mock_event("modern_drop_the_needle")
        self.hit_switch_and_run(targets.DROP_SWITCHES["right_bank"][targets.drop_index - 1], .1)
        self.assertEventNotCalled("modern_drop_the_needle")

    def test_any_right_drop_target_visits_the_booths(self):
        targets, lamps = self._hunt_booths()
        self.mock_event("modern_location_hit")
        self.hit_switch_and_run("s_right_drop_4_31", .1)
        self.assertEventCalledWith("modern_location_hit", location="booths")
        self.assertEqual(self.player.modern_nickel, 1)

    def test_a_burst_of_right_drop_hits_refuses_only_once(self):
        self.start_modern()
        nickels = self.machine.modes["modern_nickels"]
        self.player.modern_nickel_target = "bar"
        nickels._show()
        self.mock_event("modern_nickel_refused")
        for switch in ("s_right_drop_1_1", "s_right_drop_2_11", "s_right_drop_3_21"):
            self.hit_switch_and_run(switch, .2)
        self.assertEqual(self._events["modern_nickel_refused"], 1)
        self.advance_time_and_run(settings.REFUSAL_GAP_MS / 1000)
        self.hit_switch_and_run("s_right_drop_4_31", .1)
        self.assertEqual(self._events["modern_nickel_refused"], 2)

    def test_lit_drop_targets_raise_encore_like_classic(self):
        self.start_modern()
        targets = self.machine.modes["modern_targets"]
        targets.delay.remove("drops")
        targets.drop_index = 1
        self.hit_switch_and_run(targets.DROP_SWITCHES["right_bank"][0], .05)
        targets.drop_index = 2
        self.hit_switch_and_run(targets.DROP_SWITCHES["top_bank"][1], .05)
        self.assertEqual(self.player.modern_ovation, 2)

    def test_a_replacement_serve_gets_its_own_skill_shot(self):
        self.start_modern()
        targets = self.machine.modes["modern_targets"]
        self.assertFalse(targets.skill_window)
        targets._serve(target=self.machine.playfield)
        self.advance_time_and_run(.5)
        self.assertTrue(targets.skill_window)
        self.mock_event("modern_drop_the_needle")
        self.hit_switch_and_run(targets.DROP_SWITCHES["top_bank"][targets.drop_index - 1], .1)
        self.assertEventCalled("modern_drop_the_needle")
        self.assertFalse(targets.skill_window)

    def _hunt_with_progress(self, progress):
        self.start_modern()
        nickels = self.machine.modes["modern_nickels"]
        self.player.modern_sets_completed = 3  # a 4-shot nickel (Set 4)
        self.player.modern_nickel_cost = nickels.cost()
        self.player.modern_nickel_progress = progress
        nickels._show()
        self.mock_event("modern_location_hit")
        self.mock_event("modern_nickel_lost")
        self.mock_event("modern_voice")

    def test_back_door_costs_the_shots_toward_the_next_nickel(self):
        self._hunt_with_progress(2)
        target = self.player.modern_nickel_target
        start = self.player.score
        self.hit_and_release_switch(settings.BACK_DOOR_SWITCH)
        self.advance_time_and_run(.1)
        self.assertEventCalledWith("modern_nickel_lost", lost=2, cost=4)
        self.assertEventCalled("modern_voice")
        self.assertEventNotCalled("modern_location_hit")
        self.assertEqual(self.player.modern_nickel_progress, 0)
        self.assertEqual(self.player.modern_nickel_target, target)
        self.assertEqual(self.player.score, start)

    def test_back_door_with_nothing_to_lose_is_quiet(self):
        self._hunt_with_progress(0)
        self.hit_and_release_switch(settings.BACK_DOOR_SWITCH)
        self.advance_time_and_run(.1)
        self.assertEventNotCalled("modern_nickel_lost")
        self.assertEventNotCalled("modern_voice")

    def test_back_door_does_nothing_during_a_song(self):
        self._hunt_with_progress(2)
        self.machine.modes["modern_nickels"]._suspend()
        self.hit_and_release_switch(settings.BACK_DOOR_SWITCH)
        self.advance_time_and_run(.1)
        self.assertEventNotCalled("modern_nickel_lost")
        self.assertEqual(self.player.modern_nickel_progress, 2)

    def test_playfield_anchored_drop_and_spinner_scoring(self):
        self.start_modern()
        targets = self.machine.modes["modern_targets"]
        lamps = director(self.machine)
        # Unlit spinner = 250/turn, lit Bandstand (L46) spinner = 1,000/turn
        lamps.clear("nickel")
        self.machine.modes["modern"]._last_spin = self.machine.clock.get_time()
        before = self.player.score
        self.spin(turns=settings.SPIN_CONFIRM_PULSES)
        self.assertEqual(self.player.score - before, settings.SCORE_SPIN * settings.SPIN_CONFIRM_PULSES)
        lamps.set("nickel", "l_xxx_46", FLASH)
        before = self.player.score
        self.spin(turns=settings.SPIN_CONFIRM_PULSES)
        self.assertEqual(self.player.score - before, settings.SCORE_SPIN_LIT * settings.SPIN_CONFIRM_PULSES)
        # Drop target: 500 unlit, 5,000 cascade-lit, 1,000 after bank complete
        targets.delay.remove("drops")
        targets.drop_index = 1
        before = self.player.score
        self.hit_switch_and_run(targets.DROP_SWITCHES["top_bank"][1], .05)
        self.assertEqual(self.player.score - before, settings.SCORE_DROP)
        before = self.player.score
        self.hit_switch_and_run(targets.DROP_SWITCHES["top_bank"][0], .05)
        self.assertEqual(self.player.score - before, settings.SCORE_DROP_LIT)
        targets.boosted_banks.add("top_bank")
        before = self.player.score
        self.hit_switch_and_run(targets.DROP_SWITCHES["top_bank"][2], .05)
        self.assertEqual(self.player.score - before, settings.SCORE_DROP_BANK_LIT)

    def test_completing_either_bank_qualifies_side_door_and_both_light_extra_ball(self):
        self.start_modern()
        targets = self.machine.modes["modern_targets"]
        for switch in targets.DROP_SWITCHES["right_bank"]:
            self.hit_switch_and_run(switch, .05)
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_gate_ready, 1)
        self.assertEqual(self.player.modern_extra_ball_lit, 0)
        for switch in targets.DROP_SWITCHES["top_bank"]:
            self.hit_switch_and_run(switch, .05)
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_extra_ball_lit, 1)

    def test_lit_craters_stay_steady_while_holding_a_nickel(self):
        self.start_modern()
        self.give_nickel()
        lamps = director(self.machine)
        for _ in range(20):
            self.advance_time_and_run(.1)
            self.assertNotIn(FLASH, [lamps.state(l) for l in settings.CRATER_LAMPS])

    def test_simulator_monitor_shows_lit_lamps_amber(self):
        light = self.machine.lights["l_xxx_33"]
        light.color("white", priority=1000, key="test")
        self.advance_time_and_run(.1)
        self.assertEqual(light.get_monitorable_state()["color"], [255, 170, 0])
        light.remove_from_stack_by_key("test")
        light.color("black", priority=1000, key="test")
        self.advance_time_and_run(.1)
        self.assertEqual(light.get_monitorable_state()["color"], [0, 0, 0])

    def test_simulator_monitor_is_told_about_lamp_changes(self):
        light = self.machine.lights["l_xxx_46"]
        manager = type(self.machine.device_manager)
        with patch.object(manager, "notify_device_changes", autospec=True) as notify:
            light.color("white", priority=1000, key="test")
            self.advance_time_and_run(.1)
        self.assertIn((light, "color", [0, 0, 0], [255, 170, 0]), [c.args[1:] for c in notify.call_args_list])

    def test_one_warning_tilt_in_modern(self):
        self.start_modern()
        self.mock_event("tilt")
        spoken = []
        self.machine.events.add_handler("modern_voice", lambda pool=None, **kwargs: spoken.append(pool))
        self.hit_and_release_switch("s_tilt_46")
        self.advance_time_and_run(2)
        self.assertEventNotCalled("tilt")
        self.assertIn("mc_tilt_warning", spoken)
        self.hit_and_release_switch("s_tilt_46")
        self.advance_time_and_run(.5)
        self.assertEventCalled("tilt")
        self.assertIn("mc_tilt", spoken)

    def test_game_and_ball_start_callouts(self):
        spoken = []
        self.machine.events.add_handler("modern_voice", lambda pool=None, **kwargs: spoken.append(pool))
        self.start_modern()
        self.assertEqual(spoken.count("mc_game_start"), 1)
        self.assertNotIn("mc_ball_start", spoken)
        del spoken[:]
        self.drain_one_ball()
        self.advance_time_and_run(10)
        self.assertIn("mc_ball_start", spoken)
        self.assertNotIn("mc_game_start", spoken)

    def test_callouts_never_repeat_last_line(self):
        self.start_modern()
        callouts = self.machine.modes["modern_callouts"]
        seen = []
        self.machine.events.add_handler("modern_voice", lambda **kwargs: seen.append(kwargs["text"]))
        for _ in range(10):
            self.post_event("modern_callout", .01)  # missing pool is ignored
            callouts._callout("mc_jukebox_open")
            self.advance_time_and_run(.01)
        self.assertTrue(all(a != b for a, b in zip(seen, seen[1:])))

    def test_every_voice_line_has_a_file(self):
        _, pools = load_script()
        for lines in pools.values():
            for line in lines:
                self.assertTrue(catalogue.os.path.exists(catalogue.os.path.join(catalogue.ROOT, line["path"])),
                                line["path"])

    def test_coat_check_gate_qualifies_flashes_opens_and_saves(self):
        from custom_code.modern.lamps import FLASH, OFF, director

        self.start_modern()
        self.mock_event("modern_gate_ready")
        self.mock_event("modern_open_gate")
        self.mock_event("modern_side_door_save")
        self.mock_event("modern_close_gate")

        self.post_event("drop_target_bank_right_bank_down", .1)
        self.assertEqual(self.player.modern_gate_ready, 1)
        self.assertEqual(self.player.modern_gate_open, 0)
        self.assertEventCalled("modern_gate_ready", 1)
        self.assertEqual(director(self.machine).state("l_xxx_43"), FLASH)

        self.hit_and_release_switch("s_spot_target_36")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_gate_ready, 0)
        self.assertEqual(self.player.modern_gate_open, 1)
        self.assertEventCalled("modern_open_gate", 1)
        self.assertEqual(director(self.machine).requests.get(("gate", "l_xxx_43"), OFF), OFF)
        self.assertLightColor("l_side_door_monitor", "on")

        self.hit_and_release_switch("s_outlane_right_5")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_gate_open, 0)
        self.assertEventCalled("modern_side_door_save", 1)
        self.assertEventCalled("modern_close_gate", 1)
        self.assertLightColor("l_side_door_monitor", "off")
        self.assertEqual(self.player.modern_extra_ball_lit, 1)
        self.advance_time_and_run(9.5)
        self.assertEqual(self.player.modern_extra_ball_lit, 1)
        self.advance_time_and_run(1.0)
        self.assertEqual(self.player.modern_extra_ball_lit, 0)
