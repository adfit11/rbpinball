"""Classic announcer: one voice calls the volcano's big moments over the house band."""

import os
import random

from ruamel.yaml import YAML
from mpf.core.mode import Mode

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join("sounds", "classic_voice", "script.yaml")
# A line that waits longer than this behind another one is dropped.
MAX_QUEUE_SECS = 4
# Ball, player and end-of-game lines follow the drain line, so they may wait longer.
SEQUENCE_POOLS = {"ball_start", "last_ball", "shoot_again", "player_1", "player_2", "player_3", "player_4",
                  "game_over", "high_score"}
SEQUENCE_QUEUE_SECS = 15
# Routine shots (saucer, fire pit) only speak when the announcer has been quiet this long.
ROUTINE_GAP_SECS = 6
QUIP_CHECK_MS = 15000
QUIP_GAP_SECS = 40
QUIP_CHANCE = 0.35
DUCKING = {"bus": "music", "attenuation": 0.5, "attack": 0.1, "release": 0.4, "release_point": 0.2}


def load_script(root=ROOT):
    with open(os.path.join(root, SCRIPT), encoding="utf-8") as handle:
        data = YAML(typ="safe").load(handle)
    pools = {}
    for pool, lines in data["pools"].items():
        for number, text in enumerate(lines, 1):
            name = f"classic_{pool}_{number:02d}"
            pools.setdefault(pool, []).append(
                {"sound": name, "text": text, "path": f"sounds/classic_voice/{name}.mp3"})
    return data, pools


class ClassicCallouts(Mode):
    """Game-long mode that turns Classic events into announcer lines."""

    def mode_start(self, **kwargs):
        _, self.pools = load_script()
        self.last = {}
        self.last_spoken = self.machine.clock.get_time()
        self.in_play = False
        handlers = {
            "ball_started": self._ball_started,
            "ball_will_end": self._ball_will_end,
            "game_ending": self._game_ending,
            "high_score_enter_initials": self._high_score,
            "tilt_warning": self._say_pool("tilt_warning"),
            "tilt": self._tilt,
            "classic_ball_save_qualified": self._lit_drop,
            "player_classic_bonus_multiplier": self._bonus_multiplier,
            "classic_open_gate": self._gate_open,
            "s_outlane_right_5_active": self._right_outlane,
            "s_outlane_left_6_active": self._left_outlane,
            "player_classic_playfield_multiplier": self._lava,
            "player_classic_bonus_units": self._bonus_units,
            "ball_hold_classic_saucer_held_ball": self._saucer,
            "ball_hold_classic_firepit_held_ball": self._firepit,
            "extra_ball_classic_firepit_extra_awarded": self._say_pool("extra_ball"),
            "extra_ball_classic_outlane_extra_awarded": self._say_pool("extra_ball"),
            "classic_lock_qualified": self._lock_qualified,
            "multiball_lock_classic_subway_lock_locked_ball": self._locked,
            "multiball_classic_subway_started": self._say_pool("multiball"),
            "multiball_classic_subway_ended": self._multiball_ended,
        }
        # Above the Classic feature modes, so lines read state before they change it.
        for event, handler in handlers.items():
            self.add_mode_event_handler(event, handler)
        for bank in ("top_bank", "right_bank"):
            self.add_mode_event_handler(f"drop_target_bank_{bank}_down", self._bank_down, bank=bank)
        self.bonus_raised = False
        self.delay.reset(ms=QUIP_CHECK_MS, name="quip", callback=self._quip)

    def say(self, pool, routine=False):
        lines = self.pools.get(pool)
        if not lines:
            self.debug_log("No voice pool %s", pool)
            return
        now = self.machine.clock.get_time()
        if routine and now - self.last_spoken < ROUTINE_GAP_SECS:
            return
        line = random.choice([l for l in lines if l is not self.last.get(pool)] or lines)
        self.last[pool] = line
        self.last_spoken = now
        self.machine.events.post("classic_voice", pool=pool, file="res://" + line["path"], text=line["text"])
        wait = SEQUENCE_QUEUE_SECS if pool in SEQUENCE_POOLS else MAX_QUEUE_SECS
        client = self.machine.bcp.transport.get_named_client("local_display") if self.machine.options.get("bcp") else None
        if client:
            # The same BCP trigger a sound_player entry sends, so GMC queues it on the voice bus.
            self.machine.bcp.interface.bcp_trigger_client(
                client, name="sounds_play", context=self.name, calling_context="classic_voice", priority=self.priority,
                settings={line["sound"]: {"action": "play", "bus": "voice", "max_queue_time": wait,
                                          "ducking": DUCKING}})

    def _say_pool(self, pool):
        def handler(**kwargs):
            self.say(pool)
        return handler

    def _ball_started(self, is_extra_ball=False, **kwargs):
        self.in_play = True
        game = self.machine.game
        player, ball = game.player.number, game.player.ball
        if is_extra_ball:
            self.say("shoot_again")
            return
        if player == 1 and ball == 1:
            self.say("game_start")
            return
        if game.num_players > 1:
            self.say(f"player_{player}")
        self.say("last_ball" if ball == game.balls_per_game else "ball_start")

    def _ball_will_end(self, **kwargs):
        self.in_play = False
        if not self.machine.game.tilted:
            self.say("drain")

    def _game_ending(self, **kwargs):
        self.say("game_over")

    def _high_score(self, **kwargs):
        self.say("high_score")

    def _tilt(self, **kwargs):
        self.in_play = False
        self.say("tilt")

    def _bonus_multiplier(self, value, prev_value=1, **kwargs):
        self.bonus_raised = value > prev_value

    def _lit_drop(self, **kwargs):
        # Once the bonus multiplier is maxed, a lit drop only re-arms the saver.
        raised, self.bonus_raised = self.bonus_raised, False
        self.say(f"bonus_x{self.machine.game.player.classic_bonus_multiplier}" if raised else "ball_save_lit")

    def _bank_down(self, bank, **kwargs):
        # Runs before classic_targets records this bank, so a different stored bank means both are down.
        completed = self.machine.game.player.classic_completed_bank
        self.say("extra_ball_lit" if completed and completed != bank else "bank_complete")

    def _gate_open(self, **kwargs):
        self.say("gate_open")

    def _right_outlane(self, **kwargs):
        if self.in_play and self.machine.game.player.classic_gate_open:
            self.say("gate_save")

    def _left_outlane(self, **kwargs):
        if self.in_play and self.machine.game.player.classic_ball_save_ready:
            self.say("ball_saved")

    def _lava(self, value, prev_value=1, **kwargs):
        if not self.in_play:
            return
        if value > 1 and value != prev_value:
            self.say(f"lava_{value}x")
        elif value == 1 and prev_value > 1:
            self.say("lava_cooled", routine=True)

    def _bonus_units(self, value, prev_value=0, **kwargs):
        if self.in_play and value == 19 and prev_value < 19:
            self.say("seismic_lit")

    def _saucer(self, **kwargs):
        if self.machine.game.player.classic_bonus_units == 19:
            self.say("seismic_collect")
        else:
            self.say("saucer", routine=True)

    def _firepit(self, **kwargs):
        if not (self.machine.game.player.classic_extra_ball_ready or self.machine.game.player.classic_outlane_extra_ready):
            self.say("fire_pit", routine=True)

    def _lock_qualified(self, **kwargs):
        lock = self.machine.multiball_locks["classic_subway_lock"]
        if not lock.enabled and self.machine.game.balls_in_play == 1 and not self.machine.game.player.classic_multiball:
            self.say("lock_lit")

    def _locked(self, total_balls_locked=0, **kwargs):
        if total_balls_locked in (1, 2):
            self.say(f"lock_{total_balls_locked}")

    def _multiball_ended(self, **kwargs):
        if self.in_play:
            self.say("multiball_over")

    def _quip(self):
        self.delay.reset(ms=QUIP_CHECK_MS, name="quip", callback=self._quip)
        player = self.machine.game.player if self.machine.game else None
        if not self.in_play or not player or player.classic_counting_bonus:
            return
        if self.machine.clock.get_time() - self.last_spoken >= QUIP_GAP_SECS and random.random() < QUIP_CHANCE:
            self.say("quips")
