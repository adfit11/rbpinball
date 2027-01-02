"""Modern craters, drop banks and Drop the Needle.

The crater cascade timings mirror Classic's ClassicTargets, but live here so Modern can be
removed without touching Classic. The drop lamps cascade only for the skill shot; once the
ball is in play they stay dark except the Booths: the whole right bank, any target of which is a visit.
"""

import random

from mpf.core.mode import Mode

from custom_code.classic_targets import ClassicTargets
from custom_code.modern import settings
from custom_code.modern.bonus import ovation
from custom_code.modern.holes import plain_virtual
from custom_code.modern.jukebox import song_mode_running
from custom_code.modern.lamps import STEADY, director
from custom_code.modern.scoring import award

SCAN_MS = 200
RESUME_MS = 1000
SKILL_SHOT_FREEZE_MS = 5000
FREEZE_MS = 2000
SKILL_IGNORED = {
    "s_flipper_left", "s_flipper_right", "s_green_button_right_56", "s_test_switch_7", "s_start_47",
    "s_tilt_46", "s_trough_1_40", "s_trough_2_30", "s_trough_3_20", "s_subway_kicker_0",
    "s_subway_one_3", "s_subway_lock_10", "s_spinner_44",
}


class ModernTargets(Mode):
    DROP_SWITCHES = ClassicTargets.DROP_SWITCHES
    CRATER_SWITCHES = ClassicTargets.CRATER_SWITCHES

    def mode_start(self, **kwargs):
        self.drop_index = 1
        self.crater_index = 4
        self.ball_active = False
        self.cascading = True
        self.can_freeze = True
        self.frozen = False
        self.down_banks = set()
        self.boosted_banks = set()
        self.completing = set()
        self.down_targets = set()
        self.skill_window = False
        for bank, switches in self.DROP_SWITCHES.items():
            for target, switch in enumerate(switches, 1):
                self.add_mode_event_handler(switch + "_active", self._drop_hit, bank=bank, target=target)
            self.add_mode_event_handler(f"drop_target_bank_{bank}_down", self._bank_down, bank=bank)
            self.add_mode_event_handler(f"drop_target_bank_{bank}_up", self._bank_up, bank=bank)
        self.add_mode_event_handler("modern_freeze", self._freeze)
        self.add_mode_event_handler("balldevice_bd_trough_ejecting_ball", self._serve)
        self.add_mode_event_handler("modern_rent_party_started", self._suspend_drops)
        self.add_mode_event_handler("modern_rent_party_ended", self._resume_drops)
        for switch in self.machine.switches.values():
            if switch.name not in SKILL_IGNORED and not switch.name.startswith(("s_top_drop", "s_right_drop")):
                self.add_mode_event_handler(switch.name + "_active", self._playfield_hit)
        self._clear_simulated_drops()
        self._schedule("drops", SCAN_MS, self._advance_drops)
        self._schedule("craters", SCAN_MS, self._advance_craters)
        self._show_booths()
        self._show_lamps()

    @property
    def lamps(self):
        return director(self.machine)

    def crater_lit(self, crater):
        return bool(self.crater_index) and crater >= self.crater_index

    def _schedule(self, name, delay, callback):
        self.delay.reset(ms=delay, name=name, callback=callback)

    def _in_multiball(self):
        party = self.machine.modes.get("modern_rent_party")
        return bool(party and party.active and (party.multiball or party.building))

    def _drops_cascading(self):
        return self.cascading and not self._in_multiball()

    def _suspend_drops(self, **kwargs):
        self.delay.remove("drops")
        self._show_lamps()

    def _resume_drops(self, **kwargs):
        if self._drops_cascading():
            self._schedule("drops", SCAN_MS, self._advance_drops)
            self._show_lamps()

    def _advance_drops(self):
        if not self._drops_cascading():
            return
        self.drop_index = self.drop_index % 5 + 1
        self._show_lamps()
        self._schedule("drops", SCAN_MS, self._advance_drops)

    def _show_booths(self):
        """The Booths lamp is the right bank's lamp plus every standing right-bank target's lamp.

        While the skill-shot cascade is running on L19-L23, Booths stays on L29 alone so the
        cascade reads cleanly.
        """
        bank = settings.BOOTHS_BANK
        if self.skill_window:
            self.lamps.alias(settings.BOOTHS_LAMP, [settings.BANK_LAMPS[bank]])
            return
        standing = [settings.DROP_LAMPS[t - 1] for t, switch in enumerate(self.DROP_SWITCHES[bank], 1)
                    if (bank, t) not in self.down_targets and not self.machine.switches[switch].state]
        self.lamps.alias(settings.BOOTHS_LAMP, [settings.BANK_LAMPS[bank], *standing])

    def _advance_craters(self):
        self.crater_index = (self.crater_index - 1) % 5
        self._show_lamps()
        self._schedule("craters", SCAN_MS, self._advance_craters)

    def _serve(self, target=None, **kwargs):
        if target is self.machine.playfield:
            if song_mode_running(self.machine) or self._in_multiball():
                self.skill_window = False
                self._show_lamps()
                return
            self.skill_window = True
            # Every normal serve gets its own skill-shot cascade.
            if not self.cascading:
                self.cascading = True
                self._schedule("drops", SCAN_MS, self._advance_drops)
                self._show_lamps()
            self._show_booths()
            self.machine.events.post("modern_skill_shot_ready")
            self.machine.events.post("modern_callout", pool="mc_skill_shot", queue=True)

    def _playfield_hit(self, **kwargs):
        self.skill_window = False
        if not self.ball_active:
            self.ball_active = True
            self.machine.events.post("modern_ball_in_play")
            if self._drops_cascading():
                self._schedule("drops", RESUME_MS, self._advance_drops)
            self._schedule("craters", RESUME_MS, self._advance_craters)
        self._show_booths()
        self.can_freeze = True
        self.machine.events.post("modern_playfield_hit")

    def _freeze(self, **kwargs):
        if not self.can_freeze:
            return
        self.can_freeze = False
        self.delay.remove("drops")
        self.delay.remove("craters")
        self.machine.events.post("modern_lamps_frozen")
        wait_ms = FREEZE_MS if self.ball_active else SKILL_SHOT_FREEZE_MS
        if self._drops_cascading():
            self._schedule("drops", wait_ms, self._advance_drops)
        self._schedule("craters", wait_ms, self._advance_craters)

    def crater_entered(self, crater):
        """Score a crater; return whether it was lit."""
        lit = self.crater_lit(crater)
        award(self.machine, settings.SCORE_CRATER_LIT if lit else settings.SCORE_CRATER, "crater")
        self._schedule("craters", RESUME_MS, self._advance_craters)
        self._playfield_hit()
        return lit

    def _drop_hit(self, bank, target, **kwargs):
        lit = self._drops_cascading() and target == self.drop_index
        self.down_targets.add((bank, target))
        self.player.modern_bonus_drops += 1
        if lit:
            drop_score = settings.SCORE_DROP_LIT
        elif bank in self.boosted_banks:
            drop_score = settings.SCORE_DROP_BANK_LIT
        else:
            drop_score = settings.SCORE_DROP
        award(self.machine, drop_score, "drop")
        if lit and self.skill_window and bank == settings.SKILL_BANK and not song_mode_running(self.machine):
            self.skill_window = False
            award(self.machine, settings.SCORE_DROP_THE_NEEDLE, "drop_the_needle")
            self.player.modern_ovation = min(settings.MAX_OVATION - 1, self.player.modern_ovation + 1)
            self.machine.events.post("modern_drop_the_needle")
            self.machine.events.post("modern_callout", pool="mc_drop_the_needle")
            self.machine.events.post("modern_ball_saver_qualified")
        elif lit:
            self.player.modern_ovation = min(settings.MAX_OVATION - 1, self.player.modern_ovation + 1)
            self.machine.events.post("modern_ball_saver_qualified")
        elif self.skill_window:
            self.machine.events.post("modern_skill_shot_missed")
        self.skill_window = False
        self._playfield_hit()
        self._show_lamps()
        self.machine.events.post("modern_drop_hit", bank=bank, lit=lit)
        if bank == settings.BOOTHS_BANK:
            self._show_booths()
            self.machine.modes["modern"].location_hit("booths")

    def _bank_down(self, bank, **kwargs):
        if bank in self.completing:
            return
        self.completing.add(bank)
        self.boosted_banks.add(bank)
        award(self.machine, settings.SCORE_BANK, "bank")
        self.machine.events.post("modern_bank_completed", bank=bank)
        # The completed bank pops straight back up; its bank lamp stays lit until both are completed.
        self.delay.reset(ms=500, name=f"reset_{bank}", callback=self._reset_bank, bank=bank)
        if song_mode_running(self.machine):
            self._show_lamps()
            return  # points only during a song
        self.down_banks.add(bank)
        if len(self.down_banks) == 2:
            self.machine.events.post("modern_light_extra_ball")
            self.down_banks.clear()
        self._show_lamps()

    def _booths_full(self):
        """A completed right bank raises Standing Ovation, the end-of-ball bonus multiplier."""
        player = self.player
        player.modern_ovation = min(settings.MAX_OVATION - 1, player.modern_ovation + 1)
        level = ovation(player)
        self.machine.events.post("modern_booths_full", ovation=level)
        self.machine.events.post("modern_overlay", title="EVERY BOOTH IS FULL!",
                                 subtitle=f"Encore ×{level}", ms=2000, style="gold")
        self.machine.events.post("modern_callout", pool="hostess_booths_full")

    def _bank_up(self, bank, **kwargs):
        self.completing.discard(bank)
        self.down_targets = {(b, t) for b, t in self.down_targets if b != bank}
        self._show_booths()
        self._show_lamps()

    def _reset_bank(self, bank):
        self.machine.drop_target_banks[bank].reset()
        self._clear_simulated_drops(bank)
        self.completing.discard(bank)
        self.down_targets = {(b, t) for b, t in self.down_targets if b != bank}
        self._show_booths()

    def _clear_simulated_drops(self, bank=None):
        """mpf -x: the reset coil can't raise simulated targets, so release their switches."""
        if not plain_virtual(self.machine):
            return
        for name, switches in self.DROP_SWITCHES.items():
            if bank and name != bank:
                continue
            for switch in switches:
                if self.machine.switches[switch].state:
                    self.machine.default_platform.virtual_set_switch(switch, 0)

    def _show_lamps(self):
        if not hasattr(self, "drop_index"):
            return
        lamps = self.lamps
        for index, light in enumerate(settings.DROP_LAMPS, 1):
            lamps.set("drops", light, STEADY if self._drops_cascading() and index == self.drop_index else 0)
        for crater, light in enumerate(settings.CRATER_LAMPS, 1):
            lamps.set("craters", light, STEADY if self.crater_lit(crater) else 0)
        for bank, light in settings.BANK_LAMPS.items():
            lamps.set("banks", light, STEADY if bank in self.boosted_banks else 0)

    def mode_stop(self, **kwargs):
        try:
            lamps = self.lamps
        except KeyError:
            return
        for key in ("drops", "craters", "banks"):
            lamps.clear(key)
