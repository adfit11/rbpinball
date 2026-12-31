"""Modern 2-Artist -> Rent Party lock-on-song flow, Gate Crasher locks and Rent Party multiball."""

from unittest.mock import patch

from custom_code.modern import settings as S
from custom_code.modern.lamps import FLASH, OFF, STEADY, director
from tests.modern_helpers import ModernTestCase


class TestModernRentParty(ModernTestCase):

    @property
    def party(self):
        return self.machine.modes["modern_rent_party"]

    @property
    def lock(self):
        return self.machine.ball_devices["bd_classic_subway_lock"]

    def light_lock(self):
        self.give_nickel()
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_lock_lit, 1)

    def lock_ball(self, crater=2, end_song=True):
        self.shoot_crater(crater)
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(5)
        jukebox = self.machine.modes["modern_jukebox"]
        if end_song and jukebox.busy:
            if jukebox.selector_open:
                jukebox._choose()
                self.advance_time_and_run(S.SONG_START_MS / 1000 + .1)
            if jukebox.song:
                jukebox.end_song()
                self.advance_time_and_run(.1)

    def test_nickel_lights_the_lock_not_drop_banks(self):
        self.start_modern()
        self.post_event_with_params("modern_bank_completed", bank="top_bank")
        self.post_event_with_params("modern_bank_completed", bank="right_bank")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_lock_lit, 0)
        self.give_nickel()
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_lock_lit, 1)

    def test_lit_lock_goes_out_at_drain(self):
        self.start_modern()
        self.light_lock()
        self.drain_one_ball()
        self.advance_time_and_run(14)
        self.assertEqual(self.player.modern_lock_lit, 0)

    def lock_lamps(self):
        d = director(self.machine)
        return (d.state(S.LOCK_LAMPS[0]), d.state(S.LOCK_LAMPS[1]))

    def test_lock_lamps_follow_qualification_and_locks(self):
        self.start_modern()
        self.assertEqual(self.lock_lamps(), (OFF, OFF))
        self.light_lock()
        self.assertEqual(self.lock_lamps(), (FLASH, OFF))
        self.lock_ball()
        self.assertEqual(self.lock_lamps(), (STEADY, OFF))
        self.light_lock()
        self.assertEqual(self.lock_lamps(), (STEADY, FLASH))
        self.lock_ball()
        self.assertEqual(self.lock_lamps(), (STEADY, STEADY))
        self.light_lock()
        self.assertEqual(self.lock_lamps(), (FLASH, FLASH))

    def test_lock_lamp_goes_out_at_drain(self):
        self.start_modern()
        self.light_lock()
        self.assertEqual(self.lock_lamps(), (FLASH, OFF))
        self.drain_one_ball()
        self.advance_time_and_run(14)
        self.assertEqual(self.lock_lamps(), (OFF, OFF))

    def test_lock_lamps_flash_during_rent_party(self):
        self.start_modern()
        for _ in range(3):
            self.light_lock()
            self.lock_ball()
        self.advance_time_and_run(S.RENT_PARTY_BUILD_UP_MS / 1000 + 1)
        self.assertTrue(self.party.multiball)
        self.assertEqual(self.lock_lamps(), (FLASH, FLASH))

    def test_completed_top_bank_lights_l28_for_1000_drops(self):
        self.start_modern()
        self.machine.modes["modern_targets"]._bank_down("top_bank")
        self.advance_time_and_run(1)
        self.assertEqual(director(self.machine).state("l_xxx_28"), STEADY)
        self.assertEqual(self.lock_lamps(), (OFF, OFF))

    def test_unlit_crater_does_not_lock(self):
        self.start_modern()
        self.light_lock()
        self.mock_event("modern_lock_qualified")
        targets = self.machine.modes["modern_targets"]
        targets.delay.remove("craters")
        targets.crater_index = 4  # only crater 4 is lit
        self.hit_and_release_switch(targets.CRATER_SWITCHES[0])
        self.advance_time_and_run(.1)
        self.assertEventNotCalled("modern_lock_qualified")
        self.assertEqual(self.player.modern_lock_lit, 1)

    def test_ball_the_craters_missed_is_returned_from_switch_10(self):
        self.start_modern()
        self.light_lock()
        self.mock_event("modern_subway_unexplained_ball")
        self.mock_event("modern_lock_qualified")
        self.mock_event("balldevice_bd_classic_subway_lock_ball_eject_success")
        self.hit_switch_and_run("s_subway_lock_10", 1.2)
        self.assertEventCalled("modern_subway_unexplained_ball", 1)
        self.release_switch_and_run("s_subway_lock_10", 5)
        self.assertEventCalled("balldevice_bd_classic_subway_lock_ball_eject_success")
        self.assertEventNotCalled("modern_lock_qualified")
        self.assertEqual(self.lock.balls, 0)
        self.assertEqual(self.player.modern_lock_lit, 1)

    def test_crater_passage_explains_a_ball_on_switch_10(self):
        self.start_modern()
        self.mock_event("modern_subway_unexplained_ball")
        self.shoot_crater(2)
        self.hit_switch_and_run("s_subway_lock_10", 1.2)
        self.assertEventNotCalled("modern_subway_unexplained_ball")

    def test_jukebox_with_nickel_locks_first_ball(self):
        self.start_modern()
        self.give_nickel()
        self.shoot_crater(2)
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(4)
        self.assertEqual(self.lock.balls, 1)
        self.assertEqual(self.player.modern_locked_balls, 1)

    def test_second_jukebox_with_nickel_locks_second_ball(self):
        self.start_modern()
        self.light_lock()
        self.lock_ball()
        self.assertEqual(self.player.modern_locked_balls, 1)
        self.give_nickel()
        self.shoot_crater(2)
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(4)
        self.assertEqual(self.lock.balls, 2)
        self.assertEqual(self.player.modern_locked_balls, 2)

    def test_a_lock_puts_the_lock_out(self):
        self.start_modern()
        self.light_lock()
        self.mock_event("modern_ball_locked")
        self.lock_ball()
        self.assertEventCalled("modern_ball_locked")
        self.assertEqual(self.lock.balls, 1)
        self.assertEqual(self.player.modern_locked_balls, 1)
        self.assertEqual(self.machine.game.balls_in_play, 1)
        self.assertEqual(self.player.modern_lock_lit, 0)
        self.mock_event("modern_lock_qualified")
        self.shoot_crater(2)
        self.assertEventNotCalled("modern_lock_qualified")

    def test_two_artist_rounds_then_rent_party_and_jackpots(self):
        self.start_modern()
        jukebox = self.machine.modes["modern_jukebox"]
        for expected_locks in (1, 2):
            self.light_lock()
            self.lock_ball(end_song=False)
            self.assertEqual(self.lock.balls, expected_locks)
            self.assertTrue(jukebox.selector_open)
            self.assertFalse(self.machine.modes["modern_targets"].skill_window)
            jukebox._choose()
            self.advance_time_and_run(S.SONG_START_MS / 1000 + .1)
            jukebox.end_song()
            self.advance_time_and_run(1)
        self.mock_event("modern_rent_party_started")
        self.light_lock()
        self.mock_event("modern_rent_party_build_up")
        self.mock_event("modern_nickel_directed")
        self.lock_ball(end_song=False)
        self.assertFalse(jukebox.selector_open)
        self.assertEventNotCalled("modern_nickel_directed")
        self.advance_time_and_run(5)
        self.assertEventCalled("modern_rent_party_build_up")
        self.assertEventNotCalled("modern_rent_party_started")
        self.assertEqual(self.lock.balls, 3)
        self.advance_time_and_run(S.RENT_PARTY_BUILD_UP_MS / 1000)
        self.assertEventCalled("modern_rent_party_started")
        self.assertFalse(self._last_event_kwargs["modern_rent_party_started"]["gate_crasher"])
        self.assertEqual(self.player.modern_songs_played, 3)  # 2 artist rounds + Rent Party
        self.assertEqual(self.player.modern_bonus_songs, 3)
        self.assertEqual(self.machine.game.balls_in_play, 3)
        self.assertFalse(self.machine.modes["modern_targets"].skill_window)
        # Lamps direct the player: all 4 Jukebox craters flash for Jackpots, Bar is off, ambient leaves locations alone
        d = director(self.machine)
        for light in S.CRATER_LAMPS:
            self.assertEqual(d.state(light), FLASH)
        self.assertEqual(d.state(S.LOCATIONS["bar"][1]), OFF)
        free = set(d.ambient_free("multiball"))
        self.assertFalse(free & set(S.CRATER_LAMPS))
        self.assertNotIn(S.LOCATIONS["bar"][1], free)
        self.assertNotIn(S.LOCATIONS["kitchen"][1], free)
        start = self.player.score
        for _ in range(3):
            self.party._crater(crater=1, lit=True)
        self.assertEqual(self.player.score - start, S.JACKPOT_BASE + (S.JACKPOT_BASE + S.JACKPOT_INCREMENT) + (S.JACKPOT_BASE + 2 * S.JACKPOT_INCREMENT))
        self.assertTrue(self.party.super_lit)
        # Super Jackpot lit: Bar flashes, Jukebox craters stop flashing
        self.assertEqual(d.state(S.LOCATIONS["bar"][1]), FLASH)
        for light in S.CRATER_LAMPS:
            self.assertNotEqual(d.state(light), FLASH)
        start = self.player.score
        self.party._location("bar")
        self.assertEqual(self.player.score - start, S.SUPER_JACKPOT)
        # After Super Jackpot: Bar turns off and Jukebox craters flash again for the next cycle
        self.assertEqual(d.state(S.LOCATIONS["bar"][1]), OFF)
        for light in S.CRATER_LAMPS:
            self.assertEqual(d.state(light), FLASH)

    def test_rent_party_ends_cleanly_without_auto_extra_ball(self):
        self.start_modern()
        self.party.multiball = True
        self.mock_event("modern_light_extra_ball")
        self.post_event("multiball_modern_rent_party_ended", .1)
        self.assertEventNotCalled("modern_light_extra_ball")
        self.assertFalse(self.party.multiball)

    def test_gate_crasher_steals_locks(self):
        self.start_modern(players=2)
        self.light_lock()
        self.lock_ball()
        self.advance_time_and_run(3)
        self.light_lock()
        self.lock_ball()
        self.advance_time_and_run(3)
        self.assertEqual(self.lock.balls, 2)
        self.drain_one_ball()
        self.advance_time_and_run(14)
        self.assertEqual(self.machine.game.player.number, 2)
        self.assertEqual(self.player.modern_locked_balls, 2)
        self.light_lock()
        self.mock_event("modern_gate_crasher")
        self.lock_ball(end_song=False)
        self.advance_time_and_run(5 + S.RENT_PARTY_BUILD_UP_MS / 1000)
        self.assertEventCalled("modern_gate_crasher")
        self.assertEqual(self.machine.game.balls_in_play, 3)

    def test_tilt_during_build_up_releases_the_back_room(self):
        self.start_modern()
        for _ in range(3):
            self.light_lock()
            self.lock_ball()
            self.advance_time_and_run(3)
        self.assertEqual(self.lock.balls, 3)
        for _ in range(S.WARNINGS_TO_TILT + 1):
            self.hit_and_release_switch("s_tilt_46")
            self.advance_time_and_run(1.5)
        self.advance_time_and_run(5)
        self.assertEqual(self.lock.balls, 0)
        for _ in range(3):
            self.drain_one_ball()
            self.advance_time_and_run(4)
        self.advance_time_and_run(10)
        self.assertBallNumber(2)
        self.assertEqual(self.machine.playfield.balls, 1)


class TestLockHint(ModernTestCase):
    def quiet_pools(self):
        callouts = self.machine.modes["modern_callouts"]
        pools = []
        self.machine.events.add_handler("modern_voice", lambda pool=None, **kwargs: pools.append(pool))
        callouts.last_spoken = callouts.last_lock_hint = self.machine.clock.get_time() - 60
        return callouts, pools

    def test_mc_nudges_toward_multiball_when_quiet(self):
        self.start_modern()
        callouts, pools = self.quiet_pools()
        with patch("custom_code.modern.callouts.random.random", return_value=0):
            callouts._quip()
            self.advance_time_and_run(.1)
        self.assertTrue(pools[0].endswith("_multiball_hint_0"))

    def test_quips_never_call_a_round_shot(self):
        self.start_modern()
        self.player.modern_lock_lit = 1
        callouts, pools = self.quiet_pools()
        with patch("custom_code.modern.callouts.random.random", return_value=0):
            for _ in range(40):
                callouts.last_spoken -= 60
                callouts._quip()
        self.advance_time_and_run(.1)
        self.assertTrue(pools)
        self.assertFalse([p for p in pools if "_prompt_" in p])

    def test_no_nudge_once_the_lock_is_lit(self):
        self.start_modern()
        self.player.modern_lock_lit = 1
        callouts, pools = self.quiet_pools()
        with patch("custom_code.modern.callouts.random.random", return_value=0):
            callouts._quip()
            self.advance_time_and_run(.1)
        self.assertNotIn("mc_lock_hint", pools)
