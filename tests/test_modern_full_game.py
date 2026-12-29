"""Repeatable end-to-end Modern simulation: 3 full Sets covering all 10 artists, Rent Party, and Special."""

from unittest.mock import patch

from custom_code.modern import settings as S
from custom_code.modern.lamps import FLASH, director
from tests.modern_helpers import ModernTestCase


class TestModernThreeSetSimulation(ModernTestCase):
    """Simulate a full 3-Set Modern game through real switches, locks, multiballs, and Specials."""

    def _complete_nickel_hunt(self, expected_cost):
        nickels = self.machine.modes["modern_nickels"]
        self.assertEqual(nickels.cost(), expected_cost)
        self.assertEqual(self.player.modern_nickel_cost, expected_cost)
        steps = 0
        while not self.player.modern_nickel:
            target = self.player.modern_nickel_target
            self.assertIn(target, S.LOCATION_NAMES, f"Expected a directed nickel target at step {steps}")
            self.hit_location(target)
            self.advance_time_and_run(.1)
            steps += 1
            self.assertLessEqual(steps, expected_cost)
        self.assertEqual(self.player.modern_nickel, 1)

    def _play_locked_artist_round(self, artists_seen):
        """Spend a Nickel on Lock 1 or 2, pick the highlighted unplayed artist, and finish the round."""
        jukebox = self.machine.modes["modern_jukebox"]
        self.shoot_crater(2)
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(3.0)
        self.assertTrue(jukebox.selector_open, "Expected artist selector to open on Lock 1/2")
        chosen_slot = jukebox.highlight + 1
        jukebox._choose()
        artists_seen.add(chosen_slot)
        self.advance_time_and_run(S.SONG_READ_MS / 1000 + .5)
        self.assertIsNotNone(jukebox.song)
        # Complete the active rule to verify escalating Set completion bonuses, then end the song cleanly.
        songs = self.machine.modes["modern_songs"]
        if songs.rule:
            songs.rule.complete()
        if jukebox.song:
            jukebox.end_song()
        self.advance_time_and_run(.5)
        self.assertFalse(jukebox.busy)

    def _play_rent_party_multiball(self, set_index):
        """Spend the 3rd Nickel, ride the build-up into Rent Party, hit 3 Jackpots + Super, and drain to 1 ball."""
        party = self.machine.modes["modern_rent_party"]
        self.shoot_crater(2)
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(S.RENT_PARTY_BUILD_UP_MS / 1000 + 4.0)
        self.assertTrue(party.multiball, f"Rent Party failed to start in Set {set_index + 1}")
        self.assertEqual(self.machine.game.balls_in_play, 3)

        expected_jp = S.JACKPOT_BASE + S.JACKPOT_SET_STEP * set_index
        expected_super = S.SUPER_JACKPOT + S.SUPER_JACKPOT_SET_STEP * set_index
        self.assertEqual(party.jackpot_value(), expected_jp)
        self.assertEqual(party.super_jackpot_value(), expected_super)

        # 3 Jukebox crater hits -> Super Jackpot lit at Bar
        for i in range(S.JACKPOTS_FOR_SUPER):
            self.shoot_crater((i % 4) + 1)
            self.advance_time_and_run(.2)
        self.assertTrue(party.super_lit)
        self.hit_location("bar")
        self.advance_time_and_run(.2)
        self.assertFalse(party.super_lit)

        # Drain 2 balls cleanly so Rent Party ends with 1 ball still in play
        for _ in range(2):
            self.drain_one_ball()
            self.advance_time_and_run(2.5)
        self.assertFalse(party.multiball)
        self.assertEqual(self.machine.game.balls_in_play, 1)

    def test_three_full_sets_play_all_ten_artists_and_escalate(self):
        self.start_modern(skip_splash=False)
        # Dismiss rules splash and hit Drop the Needle skill shot
        self.hit_and_release_switch("s_start_47")
        self.advance_time_and_run(2.0)
        targets = self.machine.modes["modern_targets"]
        skill_sw = targets.DROP_SWITCHES["top_bank"][targets.drop_index - 1]
        self.hit_switch_and_run(skill_sw, .2)
        self.assertEqual(self.player.modern_ball_saver_ready, 1)

        artists_seen = set()
        special_payouts = []
        price_up_calls = []
        self.machine.events.add_handler(
            "modern_special_awarded", lambda points=0, **kwargs: special_payouts.append(points)
        )
        self.machine.events.add_handler(
            "modern_callout",
            lambda pool=None, **kwargs: price_up_calls.append(pool) if pool == "mc_jukebox_price_up" else None,
        )

        knocker = self.machine.coils["c_Replay_Knock"]
        with patch.object(knocker, "pulse", wraps=knocker.pulse) as knocker_pulse:
            for set_index in range(3):
                expected_cost = 1 + set_index
                # Play records (2 artists + 1 Rent Party = 3 records per lock cycle) until 10 records light Special
                while self.player.modern_special_state == 0:
                    self._complete_nickel_hunt(expected_cost)
                    party = self.machine.modes["modern_rent_party"]
                    if party.locked_balls >= S.LOCKS_FOR_MULTIBALL - 1:
                        self._play_rent_party_multiball(set_index)
                    else:
                        self._play_locked_artist_round(artists_seen)

                # Verify Special is lit at the Bar with L44 + L47 flashing
                self.assertEqual(self.player.modern_special_state, 1)
                self.assertGreaterEqual(self.player.modern_round_songs, S.SPECIAL_AFTER_SONGS)
                self.assertEqual(director(self.machine).state(S.SPECIAL_LAMP), FLASH)

                mult_at_collect = self.player.modern_song_multiplier
                expected_special = (S.SCORE_SPECIAL + S.SPECIAL_SET_STEP * set_index) * mult_at_collect
                self.hit_location("bar")
                self.advance_time_and_run(.2)

                self.assertEqual(special_payouts[-1], expected_special)
                self.assertEqual(self.player.modern_sets_completed, set_index + 1)
                self.assertEqual(self.player.modern_round_songs, 0)
                self.assertEqual(self.player.modern_special_state, 0)
                self.assertEqual(self.player.modern_nickel_cost, expected_cost + 1)

            self.assertEqual(knocker_pulse.call_count, 3)

        # Every single one of the 10 artists must have been played at least once across the 3 Sets
        self.assertEqual(artists_seen, set(range(1, 11)))
        self.assertEqual(len(special_payouts), 3)
        self.assertEqual(len(price_up_calls), 3)
        self.assertEqual(self.player.modern_sets_completed, 3)
        self.assertEqual(self.player.modern_song_multiplier, S.MAX_SONG_MULTIPLIER)
        self.assertGreaterEqual(self.player.modern_songs_played, 30)

        # Verify Extra Ball overflow awards points once MAX_EXTRA_BALLS is reached
        self.player.modern_extra_balls_earned = S.MAX_EXTRA_BALLS
        score_before = self.player.score
        self.machine.events.post("modern_light_extra_ball")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_extra_ball_lit, 0)
        self.assertEqual(
            self.player.score - score_before,
            S.SCORE_EXTRA_BALL_OVERFLOW * self.player.modern_song_multiplier,
        )

    def test_multiplayer_standings_between_balls_and_at_game_end(self):
        announces = []
        finals = []
        self.machine.events.add_handler("modern_next_ball_announce", lambda **kwargs: announces.append(kwargs))
        self.machine.events.add_handler("modern_multiplayer_final_scores", lambda **kwargs: finals.append(kwargs))

        self.start_modern(players=2)
        # Player 1 scores on Ball 1 then drains; bonus applies before Player 2's standings event fires
        self.hit_and_release_switch("s_top_bumpers_35")
        self.advance_time_and_run(.2)
        p1_pre_bonus = self.machine.game.player_list[0].score
        self.drain_all_balls()
        self.advance_time_and_run(12.0)

        self.assertEqual(self.player.number, 2)
        self.assertTrue(announces)
        last = announces[-1]
        self.assertEqual(last["player"], 2)
        self.assertEqual(last["num_players"], 2)
        scores = [int(x) for x in last["scores"].split(",")]
        self.assertEqual(len(scores), 2)
        self.assertGreater(scores[0], p1_pre_bonus)  # bonus already applied before standings show
        self.assertEqual(self.machine.game.balls_in_play, 1)  # ball already served into shooter

        # Drain remaining balls to finish the 2-player game
        for _ in range(5):
            if self.machine.game is None:
                break
            self.hit_and_release_switch("s_10_points_15")
            self.advance_time_and_run(.2)
            self.drain_all_balls()
            self.advance_time_and_run(12.0)

        self.assertEqual(len(finals), 1)
        self.assertEqual(finals[0]["num_players"], 2)
        self.assertEqual(len(finals[0]["scores"].split(",")), 2)
