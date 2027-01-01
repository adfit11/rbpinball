"""Classic's rotating targets, crater awards and timed lava multipliers."""

from mpf.core.mode import Mode

from custom_code.classic_bonus import clear_bonus_lamps, show_bonus_lamps


class ClassicTargets(Mode):
    DROP_SWITCHES = {
        "top_bank": ("s_top_drop_1_2", "s_top_drop_2_12", "s_top_drop_3_22",
                     "s_top_drop_4_32", "s_top_drop_5_42"),
        "right_bank": ("s_right_drop_1_1", "s_right_drop_2_11", "s_right_drop_3_21",
                       "s_right_drop_4_31", "s_right_drop_5_41"),
    }
    CRATER_SWITCHES = ("s_ramp_1_34", "s_ramp_2_24", "s_ramp_3_14", "s_ramp_4_4")
    SCORING_EVENTS = (
        "classic_top_bumper_hit", "classic_bottom_bumper_hit", "classic_standing_hit",
        "classic_rollunder_hit", "classic_kicking_target_hit", "classic_left_return_hit",
        "classic_left_outlane_hit", "classic_spot_hit", "s_outlane_right_5_active",
        "ball_hold_classic_saucer_held_ball", "ball_hold_classic_firepit_held_ball",
    )
    LAMPS = (*range(19, 33), 46)
    MULT_DURATIONS_MS = {2: 28000, 3: 11000, 4: 7000}
    MULT_2X_STEADY_MS = 11000
    MULT_FLASH_MS = 200
    MULT_TICK_MS = 250
    SKILL_SHOT_FREEZE_MS = 5000
    ACTIVE_FREEZE_MS = 2000

    def mode_start(self, **kwargs):
        self.drop_index = 1
        self.crater_index = 4
        self.ball_active = False
        self.can_freeze = True
        self.completed_banks = set()
        self._mult_flashing = False
        self._mult_flash_on = True
        self._mult_remaining = 0
        self._mult_held = False
        self.player.classic_spinner_value = 100
        self.player.classic_ball_save_ready = 0
        self.player.classic_ball_active = 0

        for bank, switches in self.DROP_SWITCHES.items():
            for target, switch in enumerate(switches, 1):
                self.add_mode_event_handler(switch + "_active", self._drop_hit, bank=bank, target=target)
            self.add_mode_event_handler(f"drop_target_bank_{bank}_down", self._bank_down, bank=bank)
        self.add_mode_event_handler("classic_crater_passed", self._crater_hit)
        self.add_mode_event_handler("s_green_button_right_56_active", self._freeze)
        self.add_mode_event_handler("playfield_active", self._playfield_active)
        for event in self.SCORING_EVENTS:
            self.add_mode_event_handler(event, self._playfield_active)
        self.add_mode_event_handler("s_spinner_44_active", self._spinner_hit)
        self.add_mode_event_handler("player_classic_bonus_units", self._show_lamps)
        self.add_mode_event_handler("player_classic_bonus_multiplier", self._show_lamps)
        self._show_lamps()
        self._schedule_scan("drops", 200, self._advance_drops)
        self._schedule_scan("craters", 200, self._advance_craters)

    def _schedule_scan(self, name, delay, callback):
        self.delay.reset(ms=delay, name=name, callback=callback)

    def _advance_drops(self):
        self.drop_index = self.drop_index % 5 + 1
        self._show_lamps()
        self._schedule_scan("drops", 200, self._advance_drops)

    def _advance_craters(self):
        self.crater_index = (self.crater_index - 1) % 5
        self._show_lamps()
        self._schedule_scan("craters", 200, self._advance_craters)

    def _playfield_active(self, **kwargs):
        if not self.ball_active:
            self.ball_active = True
            self.player.classic_ball_active = 1
            self._schedule_scan("drops", 1000, self._advance_drops)
            self._schedule_scan("craters", 1000, self._advance_craters)
        self.can_freeze = True

    def _freeze(self, **kwargs):
        if not self.can_freeze:
            return
        self.can_freeze = False
        self.delay.remove("drops")
        self.delay.remove("craters")
        self.machine.events.post("classic_freeze")
        duration = self.ACTIVE_FREEZE_MS if self.ball_active else self.SKILL_SHOT_FREEZE_MS
        self._schedule_scan("drops", duration, self._advance_drops)
        self._schedule_scan("craters", duration, self._advance_craters)

    def _drop_hit(self, bank, target, **kwargs):
        lit = target == self.drop_index
        plunge_bank = not self.ball_active and bank == "top_bank"
        was_skill_shot = plunge_bank and lit
        value = 5000 if lit else (1000 if bank in self.completed_banks else 100)
        self._score(value)
        if lit:
            newly_armed = not self.player.classic_ball_save_ready
            prev_mult = self.player.classic_bonus_multiplier
            new_mult = min(5, prev_mult + 1)
            self.player.classic_bonus_multiplier = new_mult
            if was_skill_shot:
                self.machine.events.post("classic_skill_shot_hit")
            if new_mult > prev_mult:
                self.machine.events.post("classic_encore_step", multiplier=new_mult)
            self.machine.events.post("classic_ball_save_qualified", newly_armed=newly_armed)
            self._schedule_scan("drops", 1000, self._advance_drops)
        elif plunge_bank:
            self.machine.events.post("classic_skill_shot_missed")
        self.machine.events.post("classic_drop_hit", bank=bank, lit=lit)

    def _bank_down(self, bank, **kwargs):
        self.completed_banks.add(bank)
        self.machine.events.post("classic_bank_down", bank=bank)
        other_bank = self.player.classic_completed_bank
        if other_bank and other_bank != bank:
            self.player.classic_completed_bank = ""
            self.player.classic_extra_ball_ready = 1
            self.machine.events.post("classic_extra_ball_lit")
        else:
            self.player.classic_completed_bank = bank
        self.delay.reset(ms=500, name=bank, callback=self.machine.drop_target_banks[bank].reset)
        self._show_lamps()

    def _crater_hit(self, crater, **kwargs):
        self._score(1000 * crater * crater)
        self.player.classic_bonus_units = min(19, self.player.classic_bonus_units + crater)
        self._schedule_scan("craters", 1000, self._advance_craters)
        prev_mask = self.player.classic_craters_hit
        mask = prev_mask | (1 << (crater - 1))
        if mask == 0b1111:
            self.player.classic_craters_hit = 0
            if not self.player.classic_special_ready:
                self.player.classic_special_ready = 1
                self.machine.events.post("classic_special_lit")
        else:
            self.player.classic_craters_hit = mask
            if mask != prev_mask and bin(mask).count("1") == 3 and not self.player.classic_special_ready:
                remaining = next(i for i in range(1, 5) if not (mask & (1 << (i - 1))))
                self.machine.events.post("classic_special_one_left", remaining=remaining)
        if crater > 1:
            duration = self.MULT_DURATIONS_MS[crater]
            self.player.classic_playfield_multiplier = crater
            self.delay.remove("mult_flash")
            self.delay.remove("mult_flash_start")
            self._mult_flash_on = True
            if crater == 2:
                self._mult_flashing = False
                self.delay.reset(ms=self.MULT_2X_STEADY_MS, name="mult_flash_start",
                                 callback=self._start_mult_flash)
            else:
                self._mult_flashing = True
                self.delay.reset(ms=self.MULT_FLASH_MS, name="mult_flash",
                                 callback=self._toggle_mult_flash)
            self._mult_remaining = duration
            self._mult_held = False
            self.delay.reset(ms=self.MULT_TICK_MS, name="multiplier", callback=self._mult_tick)
            self.machine.events.post("classic_volume_started", multiplier=crater, duration_ms=duration)
        if crater >= 3 and self.player.classic_spinner_value < 1000:
            self.player.classic_spinner_value = 1000
            self.machine.events.post("classic_spinner_1000_lit")
        self._show_lamps()

    def _start_mult_flash(self):
        if self.player.classic_playfield_multiplier <= 1:
            return
        self._mult_flashing = True
        self._mult_flash_on = False
        self._show_lamps()
        self.delay.reset(ms=self.MULT_FLASH_MS, name="mult_flash", callback=self._toggle_mult_flash)

    def _toggle_mult_flash(self):
        if self.player.classic_playfield_multiplier <= 1 or not self._mult_flashing:
            return
        self._mult_flash_on = not self._mult_flash_on
        self._show_lamps()
        self.delay.reset(ms=self.MULT_FLASH_MS, name="mult_flash", callback=self._toggle_mult_flash)

    def _mult_tick(self):
        # The clock only runs while a ball can score: a ball sitting in the subway lock
        # or riding back to the plunger can't work a 4x window.
        if self.machine.playfield.balls <= 0:
            if not self._mult_held:
                self._mult_held = True
                self.machine.events.post("classic_volume_held", remaining_ms=self._mult_remaining)
        else:
            if self._mult_held:
                self._mult_held = False
                self.machine.events.post("classic_volume_started",
                                         multiplier=self.player.classic_playfield_multiplier,
                                         duration_ms=self._mult_remaining)
            self._mult_remaining -= self.MULT_TICK_MS
            if self._mult_remaining <= 0:
                self._clear_multiplier()
                return
        self.delay.reset(ms=self.MULT_TICK_MS, name="multiplier", callback=self._mult_tick)

    def _clear_multiplier(self):
        self.delay.remove("mult_flash")
        self.delay.remove("mult_flash_start")
        self._mult_flashing = False
        self._mult_flash_on = True
        self.player.classic_playfield_multiplier = 1
        self.machine.events.post("classic_volume_ended")
        self._show_lamps()

    def _spinner_hit(self, **kwargs):
        self._score(self.player.classic_spinner_value)

    def _score(self, value):
        self.machine.playfield.mark_playfield_active_from_device_action(self.name)
        self.player.score += value * self.player.classic_playfield_multiplier
        self._playfield_active()

    def _show_lamps(self, **kwargs):
        lit = {18 + self.drop_index}
        if self.crater_index:
            lit.update(28 - crater for crater in range(self.crater_index, 5))
        if "top_bank" in self.completed_banks:
            lit.add(28)
        if "right_bank" in self.completed_banks:
            lit.add(29)
        mult = self.player.classic_playfield_multiplier
        if mult > 1 and (not self._mult_flashing or self._mult_flash_on):
            lit.add(28 + mult)
        if self.player.classic_spinner_value == 1000:
            lit.add(46)
        for number in self.LAMPS:
            self.machine.lights[f"l_xxx_{number:02d}"].color(
                "white" if number in lit else "black", priority=self.priority, key=self.name
            )
        show_bonus_lamps(
            self.machine,
            self.player.classic_bonus_units,
            self.player.classic_bonus_multiplier,
            self.priority,
            self.name,
        )

    def mode_stop(self, **kwargs):
        self.delay.remove("mult_flash")
        self.delay.remove("mult_flash_start")
        for number in self.LAMPS:
            self.machine.lights[f"l_xxx_{number:02d}"].remove_from_stack_by_key(self.name)
        clear_bonus_lamps(self.machine, self.name)
