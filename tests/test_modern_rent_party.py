"""Modern top-bank lock, Gate Crasher locks and Rent Party multiball."""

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
        self.post_event_with_params("modern_bank_completed", bank="top_bank")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_lock_lit, 1)

    def lock_ball(self, crater=2):
        self.shoot_crater(crater)
        self.hit_and_release_switch("s_subway_lock_10")
        self.advance_time_and_run(5)

    def test_only_the_top_bank_lights_the_lock(self):
        self.start_modern()
        for location in S.LOCATION_NAMES:
            self.hit_location(location)
        self.post_event_with_params("modern_bank_completed", bank="right_bank")
        self.advance_time_and_run(.1)
        self.assertEqual(self.player.modern_lock_lit, 0)
        self.mock_event("modern_lock_lit")
        for switch in self.machine.drop_target_banks["top_bank"].drop_targets:
            self.hit_switch_and_run(switch.config["switch"].name, .1)
        self.advance_time_and_run(1)
        self.assertEventCalled("modern_lock_lit")
        self.assertEqual(self.player.modern_lock_lit, 1)

    def test_top_bank_during_a_song_lights_the_lock_for_after_it(self):
        self.start_modern()
        self.player.modern_nickel = 1
        self.shoot_crater(2)
        self.advance_time_and_run(1)
        jukebox = self.machine.modes["modern_jukebox"]
        self.assertTrue(jukebox.selector_open)
        self.light_lock()
        self.assertEqual(self.player.modern_lock_lit, 1)

    def test_top_bank_during_rent_party_lights_the_lock(self):
        self.start_modern()
        for _ in range(3):
            self.light_lock()
            self.lock_ball()
        self.advance_time_and_run(S.RENT_PARTY_BUILD_UP_MS / 1000 + 1)
        self.assertTrue(self.party.multiball)
        self.light_lock()
        self.assertEqual(self.player.modern_lock_lit, 1)
        self.mock_event("modern_lock_qualified")
        self.shoot_crater(2)
        self.assertEventNotCalled("modern_lock_qualified")  # no lock during the multiball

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

    def test_completed_top_bank_lights_l28_for_1000_drops_and_flashes_lock_1(self):
        self.start_modern()
        self.machine.modes["modern_targets"]._bank_down("top_bank")
        self.advance_time_and_run(1)
        self.assertEqual(self.lock_lamps(), (FLASH, OFF))
        self.assertEqual(director(self.machine).state("l_xxx_28"), STEADY)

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
        targets = self.machine.modes["modern_targets"]
        self.hit_and_release_switch(targets.CRATER_SWITCHES[0])
        self.advance_time_and_run(.5)
        self.hit_switch_and_run("s_subway_lock_10", 1.2)
        self.release_switch_and_run("s_subway_lock_10", 5)
        self.assertEventNotCalled("modern_subway_unexplained_ball")

    def test_a_lock_puts_the_lock_out(self):
        self.start_modern()
        self.light_lock()
        self.mock_event("modern_ball_locked")
        pools = []
        self.machine.events.add_handler("modern_callout", lambda pool=None, **kwargs: pools.append(pool))
        self.lock_ball()
        self.assertEventCalled("modern_ball_locked")
        from custom_code.modern.rent_party import LOCK_1_POOLS
        self.assertTrue(any(p in LOCK_1_POOLS for p in pools), pools)
        self.assertEqual(self.lock.balls, 1)
        self.assertEqual(self.player.modern_locked_balls, 1)
        self.assertEqual(self.machine.game.balls_in_play, 1)
        self.assertEqual(self.player.modern_lock_lit, 0)
        self.mock_event("modern_lock_qualified")
        self.shoot_crater(2)
        self.assertEventNotCalled("modern_lock_qualified")

    def test_three_locks_start_rent_party_and_jackpots(self):
        self.start_modern()
        for _ in range(2):
            self.light_lock()
            self.lock_ball()
            self.advance_time_and_run(3)
        self.mock_event("modern_rent_party_started")
        self.light_lock()
        self.mock_event("modern_rent_party_build_up")
        self.lock_ball()
        self.advance_time_and_run(5)
        self.assertEventCalled("modern_rent_party_build_up")
        self.assertEventNotCalled("modern_rent_party_started")
        self.assertEqual(self.lock.balls, 3)  # every ball waits in the back room during the build-up
        self.advance_time_and_run(S.RENT_PARTY_BUILD_UP_MS / 1000)
        self.assertEventCalled("modern_rent_party_started")
        self.assertFalse(self._last_event_kwargs["modern_rent_party_started"]["gate_crasher"])
        self.assertEqual(self.machine.game.balls_in_play, 3)
        start = self.player.score
        for _ in range(3):
            self.party._crater(crater=1, lit=True)
        self.assertEqual(self.player.score - start, S.JACKPOT_BASE + (S.JACKPOT_BASE + S.JACKPOT_INCREMENT) + (S.JACKPOT_BASE + 2 * S.JACKPOT_INCREMENT))
        self.assertTrue(self.party.super_lit)
        start = self.player.score
        self.party._location("bar")
        self.assertEqual(self.player.score - start, S.SUPER_JACKPOT)

    def test_jukebox_closed_during_rent_party_and_end_lights_extra_ball(self):
        self.start_modern()
        self.party.multiball = True
        self.mock_event("modern_light_extra_ball")
        self.post_event("multiball_modern_rent_party_ended", .1)
        self.assertEventCalled("modern_light_extra_ball")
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
        self.lock_ball()
        self.advance_time_and_run(5 + S.RENT_PARTY_BUILD_UP_MS / 1000)
        self.assertEventCalled("modern_gate_crasher")
        self.assertEqual(self.machine.game.balls_in_play, 3)

    def test_lock_and_nickel_together(self):
        self.start_modern()
        self.light_lock()
        self.give_nickel()
        jukebox = self.machine.modes["modern_jukebox"]
        self.mock_event("modern_nickel_spent")
        self.lock_ball()
        self.assertEqual(self.lock.balls, 1)
        self.assertEqual(self.machine.ball_holds["modern_jukebox"].balls_held, 0)
        self.assertFalse(jukebox.selector_open)
        self.assertEventNotCalled("modern_nickel_spent")
        self.assertEqual(self.player.modern_nickel, 1)
        self.hit_and_release_switch("s_10_points_15")
        self.shoot_crater(2)
        self.advance_time_and_run(1)
        self.assertTrue(jukebox.selector_open)
        self.assertEventCalled("modern_nickel_spent")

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
