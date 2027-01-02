"""Ambient lamp patterns: a moving background on the lamps no feature is using, at three intensities.

base       a slow single lamp walks from the flippers to whatever is flashing, with the odd twinkle.
guide      artist modes: a two-lamp stream runs to each flashing target in turn, faster as the rule heats up.
wander     Party Time: a few lamps drift around the whole table, because every shot pays.
ripple     Dance Floor: rings spread from the bumpers on each hit; a stream leads to them in between.
multiball  Rent Party: the full-table show.
Lamp requests always win, so flashing targets and steady features read exactly as before.
"""

import math
import random

from custom_code.modern import settings as S

FLIPPERS = (0.47, 0.86)
BUMPERS = (0.38, 0.52)  # between the top and bottom bumpers
RANKS = {"base": 0, "guide": 1, "wander": 1, "ripple": 1, "party": 1, "build_up": 2, "multiball": 2}


def _lamps(*nums):
    return tuple(f"l_xxx_{n:02d}" for n in nums)


JUKEBOX_SPOT = tuple(sum(S.LAMP_XY[l][i] for l in S.CRATER_LAMPS) / len(S.CRATER_LAMPS) for i in (0, 1))
ROUTES = (
    ((S.LAMP_XY["l_xxx_45"],), _lamps(33, 34, 35, 37, 39, 41)),                    # kitchen
    ((S.LAMP_XY["l_xxx_46"],), _lamps(33, 34, 36, 17, 18, 4, 6)),                  # bandstand
    ((S.LAMP_XY["l_xxx_29"],), _lamps(33, 34, 36, 38, 40, 42)),                    # booths
    ((S.LAMP_XY["l_xxx_43"],), _lamps(33, 34, 36, 5, 7, 31)),                      # coat check
    ((JUKEBOX_SPOT, *(S.LAMP_XY[l] for l in S.CRATER_LAMPS)),
     _lamps(33, 34, 36, 38, 40, 29, 19)),                                          # jukebox
    ((S.LAMP_XY["l_xxx_47"],), _lamps(33, 34, 36, 17, 18, 4, 6, 46, 44, 47)),      # bar
)


def xy(light):
    return S.LAMP_XY[light]


def path(lamps, start, end, width=0.108):
    """Named directional route from the flippers to a club target, or lamps along start -> end."""
    if start == FLIPPERS:
        allowed = set(lamps)
        for spots, route in ROUTES:
            if any(math.dist(spot, end) <= 0.03 for spot in spots):
                return [l for l in route if l in allowed and math.dist(xy(l), end) > 0.02]
    (x0, y0), (x1, y1) = start, end
    dx, dy = x1 - x0, y1 - y0
    length2 = dx * dx + dy * dy or 1e-9
    hits = []
    for light in lamps:
        x, y = xy(light)
        if math.dist((x, y), end) <= 0.02:
            continue
        t = ((x - x0) * dx + (y - y0) * dy) / length2
        if -0.05 <= t <= 1.02 and math.hypot(x - x0 - t * dx, y - y0 - t * dy) <= width:
            hits.append((t, light))
    return [light for _, light in sorted(hits)]


class Pattern:
    step_ms = 100

    def __init__(self, source=None, rng=random):
        self.source, self.rng, self.lit, self.elapsed = source, rng, set(), 0

    def speed(self):
        return max(0.25, getattr(self.source, "ambient_speed", lambda: 1.0)())

    def origin(self):
        return getattr(self.source, "ambient_origin", lambda: FLIPPERS)()

    def advance(self, ms, free, targets, path_lamps=None):
        """Move on by ms; free is non-directional lamps, path_lamps is lamps usable in directional flows."""
        self.elapsed += ms
        step = self.step_ms / self.speed()
        pool = free if path_lamps is None else path_lamps
        while self.elapsed >= step:
            self.elapsed -= step
            self.lit = self.step(sorted(free), targets, sorted(pool))
        return self.lit & (set(free) | set(pool))

    def kick(self):
        pass

    def step(self, free, targets, path_lamps=None):
        return set()


class Stream(Pattern):
    """A short run of lamps from the origin to each target in turn, then a pause."""
    step_ms, tail, pause, twinkle = 85, 2, 3, 0.0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.run, self.pos, self.wait, self.turn, self.sparks = [], 0, 0, 0, {}
        self._last_targets = ()

    def step(self, free, targets, path_lamps=None):
        target_key = tuple(targets)
        if target_key != self._last_targets:
            self._last_targets = target_key
            self.run, self.pos, self.wait = [], 0, 0
        lit = set()
        if self.twinkle:
            self.sparks = {l: n - 1 for l, n in self.sparks.items() if n > 1}
            if free and self.rng.random() < self.twinkle:
                self.sparks[self.rng.choice(free)] = 3
            lit |= set(self.sparks)
        if self.wait:
            self.wait -= 1
            return lit
        if not self.run:
            if not targets:
                return lit | self.idle(free)
            self.turn = (self.turn + 1) % len(targets)
            pool = free if path_lamps is None else path_lamps
            self.run, self.pos = path(pool, self.origin(), targets[self.turn]), 0
            if not self.run:
                self.wait = self.pause
                return lit
        lit |= set(self.run[max(0, self.pos - self.tail + 1):self.pos + 1])
        self.pos += 1
        if self.pos >= len(self.run) + self.tail:
            self.run, self.wait = [], self.pause
        return lit

    def idle(self, free):
        return set()


class Base(Stream):
    step_ms, tail, pause, twinkle = 200, 1, 6, 0.08


class Guide(Stream):
    pass


class Wander(Pattern):
    """Three lamps drift to neighbouring lamps all over the table."""
    step_ms, dancers = 220, 3

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.at = []

    def step(self, free, targets, path_lamps=None):
        if not free:
            return set()
        self.at = [l for l in self.at if l in free]
        while len(self.at) < min(self.dancers, len(free)):
            self.at.append(self.rng.choice(free))
        moved = []
        for light in self.at:
            near = sorted((l for l in free if l != light and l not in moved),
                          key=lambda l: math.dist(xy(l), xy(light)))[:4]
            moved.append(self.rng.choice(near) if near else light)
        self.at = moved
        return set(moved)


class Ripple(Stream):
    """Each bumper hit sends a ring out from the bumpers; between hits a stream leads back to them."""
    step_ms = 60

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rings = []

    def kick(self):
        self.rings.append(0.0)

    def step(self, free, targets, path_lamps=None):
        self.rings = [r + 0.035 for r in self.rings if r < 0.5]
        if self.rings:
            return {l for l in free for r in self.rings if abs(math.dist(xy(l), BUMPERS) - r) < 0.05}
        return super().step(free, [BUMPERS], path_lamps)


class Multiball(Pattern):
    """Exciting Rent Party show on non-target lamps that also weaves directional pulses toward the active goal."""
    step_ms = 10

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.frames, self.index, self.left = [], 0, 0
        self._last_targets = None

    def build(self, free, targets, path_lamps=None):
        lamps = sorted(free, key=lambda l: -xy(l)[1])
        pool = free if path_lamps is None else path_lamps
        rows, row_y = [], None
        for light in lamps:
            if row_y is None or row_y - xy(light)[1] > 0.035:
                rows.append([])
                row_y = xy(light)[1]
            rows[-1].append(light)
        frames = []
        # Fast directional runner pulses from flippers straight to the active goal (Jukebox or Bar)
        for spot in targets or []:
            run = path(pool, FLIPPERS, spot, width=0.12)
            for _ in range(2):
                for pos in range(len(run) + 2):
                    frames.append((5, set(run[max(0, pos - 2):pos + 1])))
        # Sweeping wave up and down the playfield
        for i in list(range(len(rows))) + list(range(len(rows) - 2, 0, -1)):
            frames.append((6, {l for r in rows[max(0, i - 1):i + 2] for l in r}))
        # Alternating party flash
        for i in range(6):
            frames.append((16, set(lamps[i % 2::2])))
        # Another directional guide pulse toward the active goal
        for spot in targets or []:
            run = path(pool, FLIPPERS, spot, width=0.12)
            for pos in range(len(run) + 2):
                frames.append((5, set(run[max(0, pos - 2):pos + 1])))
        # Party sparkle + song-ladder ping-pong
        for _ in range(12):
            frames.append((9, set(self.rng.sample(lamps, max(1, len(lamps) // 3)))))
        song = [l for l in S.SONG_LAMPS if l in free]
        rest = set(lamps) - set(song)
        for i in list(range(len(song))) + list(range(len(song) - 2, 0, -1)):
            frames.append((5, rest | {song[i]}))
        return frames or [(10, set())]

    def step(self, free, targets, path_lamps=None):
        target_key = tuple(targets or ())
        if not self.frames or target_key != self._last_targets:
            self._last_targets = target_key
            self.frames = self.build(free, targets, path_lamps)
            self.index, self.left = 0, self.frames[0][0]
        self.left -= 1
        if self.left <= 0:
            self.index = (self.index + 1) % len(self.frames)
            self.left = self.frames[self.index][0]
        return self.frames[self.index][1]


class PartyShow(Pattern):
    """Big Mama Thornton's Party Time: full-table juke-joint dance show (waves, cross-table strobes, spotlight sweep, rings)."""
    step_ms = 10

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.frames, self.index, self.left = [], 0, 0

    def build(self, free):
        lamps = sorted(free, key=lambda l: -xy(l)[1])
        if not lamps:
            return [(10, set())]
        rows, row_y = [], None
        for light in lamps:
            if row_y is None or row_y - xy(light)[1] > 0.035:
                rows.append([])
                row_y = xy(light)[1]
            rows[-1].append(light)
        cx = sum(xy(l)[0] for l in lamps) / len(lamps)
        cy = sum(xy(l)[1] for l in lamps) / len(lamps)
        left_half = {l for l in lamps if xy(l)[0] < cx}
        right_half = set(lamps) - left_half
        frames = []
        # 1. Sweeping dance-floor wave up and down the playfield
        for i in list(range(len(rows))) + list(range(len(rows) - 2, 0, -1)):
            frames.append((6, {l for r in rows[max(0, i - 1):i + 2] for l in r}))
        # 2. Left <-> right juke-joint cross-table strobe
        for i in range(6):
            frames.append((14, left_half if i % 2 == 0 else right_half))
        # 3. Rotating spotlight sweep around the center of the playfield
        slices = 12
        for s in range(slices):
            ang = (s / slices) * math.tau - math.pi
            lit = set()
            for l in lamps:
                a = math.atan2(xy(l)[1] - cy, xy(l)[0] - cx)
                diff = abs((a - ang + math.pi) % math.tau - math.pi)
                if diff < 0.65:
                    lit.add(l)
            frames.append((7, lit))
        # 4. Expanding rings from center out to the edges
        for step in range(9):
            r = 0.05 + step * 0.055
            frames.append((6, {l for l in lamps if abs(math.dist(xy(l), (cx, cy)) - r) < 0.065}))
        # 5. Energetic alternating sparkle bursts
        for _ in range(10):
            frames.append((9, set(self.rng.sample(lamps, max(1, len(lamps) // 2)))))
        return frames

    def step(self, free, targets, path_lamps=None):
        if not self.frames:
            self.frames = self.build(free)
            self.index, self.left = 0, self.frames[0][0]
        self.left -= 1
        if self.left <= 0:
            self.index = (self.index + 1) % len(self.frames)
            self.left = self.frames[self.index][0]
        return self.frames[self.index][1]


class BuildUp(Pattern):
    """Accelerating 8-second Rent Party build-up show: rising sweeps -> cross-table pulses -> rapid radial bursts -> crescendo strobe."""
    step_ms = 20

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.total_ms = 0
        self.phase_tick = 0
        self.accum = 0.0

    def step(self, free, targets, path_lamps=None):
        self.total_ms += self.step_ms
        lamps = sorted(free, key=lambda l: -xy(l)[1])
        if not lamps:
            return set()
        progress = min(1.0, self.total_ms / float(S.RENT_PARTY_BUILD_UP_MS))
        # Accelerate from 1x at start up to 4x at the crescendo peak
        rate = 1.0 + 3.0 * (progress ** 1.4)
        self.accum += rate
        if self.accum < 3.0:
            return self.lit
        self.accum -= 3.0
        self.phase_tick += 1

        rows, row_y = [], None
        for light in lamps:
            if row_y is None or row_y - xy(light)[1] > 0.035:
                rows.append([])
                row_y = xy(light)[1]
            rows[-1].append(light)
        cx = sum(xy(l)[0] for l in lamps) / len(lamps)
        cy = sum(xy(l)[1] for l in lamps) / len(lamps)

        # Phase 4 (last 1.2s): full-table crescendo strobe right into the drop
        if progress >= 0.85:
            return set(lamps) if self.phase_tick % 2 == 0 else set()
        # Phase 3 (5.0s - 6.8s): rapid alternating full-table checkerboard + expanding rings
        if progress >= 0.62:
            if (self.phase_tick // 4) % 2 == 0:
                return set(lamps[self.phase_tick % 2::2])
            r = 0.04 + (self.phase_tick % 6) * 0.08
            return {l for l in lamps if abs(math.dist(xy(l), (cx, cy)) - r) < 0.09}
        # Phase 2 (2.5s - 5.0s): converging sweeps + left/right cross-table pulses
        if progress >= 0.30:
            if (self.phase_tick // 6) % 2 == 0:
                half = max(1, len(rows) // 2)
                i = self.phase_tick % half
                band = set(rows[i]) | set(rows[len(rows) - 1 - i])
                if i + 1 < len(rows):
                    band |= set(rows[i + 1])
                return band
            left = {l for l in lamps if xy(l)[0] < cx}
            return left if self.phase_tick % 2 == 0 else (set(lamps) - left)
        # Phase 1 (0 - 2.5s): rising sweeps from the flippers up toward the top of the table
        i = self.phase_tick % len(rows)
        return {l for r in rows[max(0, i - 1):i + 2] for l in r}


PATTERNS = {"base": Base, "guide": Guide, "wander": Wander, "ripple": Ripple,
            "party": PartyShow, "build_up": BuildUp, "multiball": Multiball}
