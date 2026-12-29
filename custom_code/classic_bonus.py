"""Count Classic's end-of-ball bonus while MPF waits to end the turn."""

from mpf.core.mode import Mode


BONUS_MULT_LAMPS = (4, 5, 6, 7)
BONUS_UNIT_LAMPS = tuple(range(33, 43))
BONUS_LAMPS = (*BONUS_MULT_LAMPS, *BONUS_UNIT_LAMPS)


def count_bonus_unit(player):
    """Credit one unit and return the units still to count."""
    player.classic_bonus_units -= 1
    player.score += 1000 * player.classic_bonus_multiplier
    return player.classic_bonus_units


def show_bonus_lamps(machine, units, multiplier, priority, key):
    """Light L04-L07 for bonus multiplier (2x-5x) and L33-L42 for bonus units (1-19)."""
    lit = set()
    if 2 <= multiplier <= 5:
        lit.add(2 + multiplier)
    if units >= 10:
        lit.add(42)
        if units > 10:
            lit.add(32 + (units - 10))
    elif units >= 1:
        lit.add(32 + units)
    for number in BONUS_LAMPS:
        machine.lights[f"l_xxx_{number:02d}"].color(
            "white" if number in lit else "black", priority=priority, key=key
        )


def clear_bonus_lamps(machine, key):
    """Remove this mode's stack entries from the bonus lamps."""
    for number in BONUS_LAMPS:
        machine.lights[f"l_xxx_{number:02d}"].remove_from_stack_by_key(key)


class ClassicBonus(Mode):
    """Award each bonus unit to the player whose ball just drained."""

    START_DELAY_MS = 3000
    STEP_MS = 150
    ENCORE_GAP_MS = 500
    FINISH_DELAY_MS = 2000

    def mode_start(self, **kwargs):
        if self.machine.game.tilted or not self.player.classic_bonus_units:
            self.player.classic_bonus_units = 0
            self.stop()
            return

        self.player.classic_counting_bonus = 1
        self._initial_units = self.player.classic_bonus_units
        self._base_points = self._initial_units * 1000
        self._multiplier = self.player.classic_bonus_multiplier
        self._update_lamps()
        self.delay.add(ms=self.START_DELAY_MS, callback=self._start_base)

    def _update_lamps(self):
        show_bonus_lamps(
            self.machine,
            self.player.classic_bonus_units,
            self.player.classic_bonus_multiplier,
            self.priority,
            self.name,
        )

    def _start_base(self):
        self.machine.events.post(
            "classic_bonus_line",
            stage="base",
            units=self._initial_units,
            base=self._base_points,
            multiplier=self._multiplier,
            total=self._base_points,
        )
        self.machine.events.post("classic_bonus_ring")
        self._count_unit()

    def _count_unit(self):
        self.player.classic_bonus_units -= 1
        self.player.score += 1000
        remaining = self.player.classic_bonus_units
        self.machine.events.post("classic_bonus_step", remaining=remaining)
        self._update_lamps()
        if remaining:
            self.delay.add(ms=self.STEP_MS, callback=self._count_unit)
        elif self._multiplier > 1:
            self.delay.add(ms=self.ENCORE_GAP_MS, callback=self._apply_encore)
        else:
            self.delay.add(ms=self.FINISH_DELAY_MS, callback=self.stop)

    def _apply_encore(self):
        total = self._base_points * self._multiplier
        self.player.score += total - self._base_points
        self.machine.events.post(
            "classic_bonus_line",
            stage="encore",
            units=self._initial_units,
            base=self._base_points,
            multiplier=self._multiplier,
            total=total,
        )
        self.machine.events.post("classic_bonus_ring")
        self.delay.add(ms=self.FINISH_DELAY_MS, callback=self.stop)

    def mode_stop(self, **kwargs):
        self.player.classic_counting_bonus = 0
        clear_bonus_lamps(self.machine, self.name)
