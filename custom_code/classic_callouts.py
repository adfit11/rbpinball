"""Classic callouts: the juke joint's staff and patrons call the Volcano rules over the house band."""

import os
import random

from ruamel.yaml import YAML
from mpf.core.mode import Mode

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join("sounds", "classic_voice", "script.yaml")
SELECTION_SCRIPT = os.path.join("sounds", "selection_voice", "script.yaml")
# A line that waits longer than this behind another one is dropped.
MAX_QUEUE_SECS = 4
# Ball, player and end-of-game lines follow the drain line, so they may wait longer.
SEQUENCE_POOLS = {"ball_start", "last_ball", "shoot_again", "player_1", "player_2", "player_3", "player_4",
                  "game_over", "high_score", "extra_ball_lit", "extra_ball", "outlane_extra_lit",
                  "special_lit", "special_collect", "lock_1", "lock_2", "jam_session", "bouncer_lit"}
PREEMPT_POOLS = {"jam_session", "special_lit", "special_collect", "extra_ball_lit", "extra_ball"}
SEQUENCE_QUEUE_SECS = 15
# Routine shots (Bar, Kitchen) only speak when the announcer has been quiet this long.
ROUTINE_GAP_SECS = 6
QUIP_CHECK_MS = 15000
QUIP_GAP_SECS = 40
QUIP_CHANCE = 0.35
# The centre card rotates through every direction that is currently relevant.
DIRECTION_TICK_MS = 6000
# A rotated-in direction only gets a voice reminder when nobody has spoken for this long.
DIRECTION_SPEAK_GAP_SECS = 25
NEXT_BALL_WAIT_MS = 2500
MULTIPLAYER_SERVE_MS = 300
FINAL_SCORES_WAIT_MS = 8000
DUCKING = {"bus": "music", "attenuation": 0.5, "attack": 0.1, "release": 0.4, "release_point": 0.2}


def load_script(root=ROOT, script=SCRIPT):
    folder = os.path.basename(os.path.dirname(script))
    prefix = folder.removesuffix("_voice")
    with open(os.path.join(root, script), encoding="utf-8") as handle:
        data = YAML(typ="safe").load(handle)
    pools = {}
    for pool, entry in data["pools"].items():
        for number, line in enumerate(entry["lines"], 1):
            line = line if isinstance(line, dict) else {"text": line}
            name = f"{prefix}_{pool}_{number:02d}"
            pools.setdefault(pool, []).append(
                {"sound": name, "text": line["text"], "speaker": line.get("speaker", entry["speaker"]),
                 "path": f"sounds/{folder}/{name}.mp3"})
    return data, pools


def pick(lines, last=None):
    return random.choice([line for line in lines if line is not last] or lines)


def play_line(mode, line, wait=MAX_QUEUE_SECS, calling_context="classic_voice", action="play"):
    """Queue a line on GMC's voice bus, ducking the music, with the same BCP trigger a sound_player sends."""
    machine = mode.machine
    client = machine.bcp.transport.get_named_client("local_display") if machine.options.get("bcp") else None
    if client:
        machine.bcp.interface.bcp_trigger_client(
            client, name="sounds_play", context=mode.name, calling_context=calling_context, priority=mode.priority,
            settings={line["sound"]: {"action": action, "bus": "voice", "max_queue_time": wait, "ducking": DUCKING}})


class ClassicCallouts(Mode):
    """Game-long mode that turns Classic events into announcer lines."""

    def mode_start(self, **kwargs):
        _, self.pools = load_script()
        self.last = {}
        self.last_spoken = self.machine.clock.get_time()
        self.in_play = False
        self.splash_queue = None
        self.splash_shown = False
        self.next_ball_queue = None
        self.final_scores_queue = None
        self._announced_ball = None
        self.add_mode_event_handler("ball_starting", self._ball_starting, priority=10000)
        self.add_mode_event_handler("s_start_47_active", self._on_start)
        self.add_mode_event_handler("game_will_end", self._clear_ball_queues)
        self.add_mode_event_handler("game_ending", self._show_final_scores, priority=2000)
        handlers = {
            "ball_started": self._ball_started,
            "ball_will_end": self._ball_will_end,
            "game_ending": self._game_ending,
            "high_score_enter_initials": self._high_score,
            "tilt_warning": self._say_pool("tilt_warning"),
            "tilt": self._tilt,
            "classic_skill_shot_ready": self._say_pool("skill_ready"),
            "classic_skill_shot_hit": self._say_pool("skill_shot"),
            "classic_ball_save_qualified": self._lit_drop,
            "player_classic_bonus_multiplier": self._bonus_multiplier,
            "classic_open_gate": self._gate_open,
            "s_outlane_right_5_active": self._right_outlane,
            "s_outlane_left_6_active": self._left_outlane,
            "player_classic_playfield_multiplier": self._volume,
            "player_classic_bonus_units": self._bonus_units,
            "ball_hold_classic_saucer_held_ball": self._saucer,
            "ball_hold_classic_firepit_held_ball": self._firepit,
            "extra_ball_classic_firepit_extra_awarded": self._say_pool("extra_ball"),
            "extra_ball_classic_outlane_extra_awarded": self._say_pool("extra_ball"),
            "classic_outlane_extra_lit": self._say_pool("outlane_extra_lit"),
            "classic_special_one_left": self._say_pool("special_one_left"),
            "classic_special_lit": self._say_pool("special_lit"),
            "classic_award_special": self._say_pool("special_collect"),
            "classic_spinner_1000_lit": self._say_pool("bandstand_hot"),
            "classic_freeze": self._freeze,
            "classic_lock_qualified": self._lock_qualified,
            "multiball_lock_classic_subway_lock_locked_ball": self._locked,
            "multiball_classic_subway_started": self._say_pool("jam_session"),
            "multiball_classic_subway_ended": self._multiball_ended,
        }
        # Above the Classic feature modes, so lines read state before they change it.
        for event, handler in handlers.items():
            self.add_mode_event_handler(event, handler)
        for bank in ("top_bank", "right_bank"):
            self.add_mode_event_handler(f"drop_target_bank_{bank}_down", self._bank_down, bank=bank)
        self.bonus_raised = False
        self.direction_keys = []
        self.direction_idx = 0
        self.direction_posted = None
        self.delay.reset(ms=QUIP_CHECK_MS, name="quip", callback=self._quip)
        self.delay.reset(ms=DIRECTION_TICK_MS, name="direction", callback=self._direction_tick)

    def say(self, pool, routine=False):
        lines = self.pools.get(pool)
        if not lines:
            self.debug_log("No voice pool %s", pool)
            return
        now = self.machine.clock.get_time()
        if routine and now - self.last_spoken < ROUTINE_GAP_SECS:
            return
        line = pick(lines, self.last.get(pool))
        self.last[pool] = line
        self.last_spoken = now
        self.machine.events.post("classic_voice", pool=pool, speaker=line["speaker"], file="res://" + line["path"],
                                 text=line["text"])
        play_line(
            self,
            line,
            SEQUENCE_QUEUE_SECS if pool in SEQUENCE_POOLS else MAX_QUEUE_SECS,
            action="replace" if pool in PREEMPT_POOLS else "play",
        )

    def _say_pool(self, pool):
        def handler(**kwargs):
            self.say(pool)
        return handler

    def _scores_csv(self):
        game = self.machine.game
        return ",".join(str(int(p.score)) for p in game.player_list) if game else ""

    def _ball_starting(self, queue=None, is_extra_ball=False, **kwargs):
        if queue is None:
            return
        if not self.splash_shown:
            self.splash_shown = True
            self.delay.add(ms=500, name="welcome", callback=self.say, pool="game_start")
            queue.wait()
            self.splash_queue = queue
            self.machine.variables.set_machine_var("classic_splash_active", 1)
            self.machine.events.post("classic_splash_show")
            return
        game = self.machine.game
        player, ball = game.player.number, game.player.ball
        if player == 1 and ball == 1 and not is_extra_ball:
            return
        queue.wait()
        self.next_ball_queue = queue
        self._announced_ball = (player, ball, bool(is_extra_ball))
        self._announce_ball(is_extra_ball)
        self.machine.events.post(
            "classic_next_ball_announce",
            player=player,
            ball=ball,
            num_players=game.num_players,
            is_extra_ball=bool(is_extra_ball),
            is_last_ball=(ball == game.balls_per_game),
            scores=self._scores_csv(),
        )
        wait_ms = MULTIPLAYER_SERVE_MS if game.num_players > 1 else NEXT_BALL_WAIT_MS
        self.delay.reset(ms=wait_ms, name="next_ball_wait", callback=self._release_next_ball)

    def _show_final_scores(self, queue=None, **kwargs):
        self._clear_ball_queues()
        game = self.machine.game
        if queue is None or game is None or game.num_players <= 1:
            return
        queue.wait()
        self.final_scores_queue = queue
        self.machine.events.post(
            "classic_multiplayer_final_scores",
            num_players=game.num_players,
            scores=self._scores_csv(),
        )
        self.delay.reset(ms=FINAL_SCORES_WAIT_MS, name="final_scores_wait", callback=self._release_final_scores)

    def _on_start(self, **kwargs):
        if self.splash_queue is not None:
            self._end_splash()
        elif self.final_scores_queue is not None:
            self._release_final_scores()

    def _end_splash(self, **kwargs):
        if self.splash_queue is None:
            return
        queue, self.splash_queue = self.splash_queue, None
        self.machine.variables.set_machine_var("classic_splash_active", 0)
        self.machine.events.post("classic_splash_hide")
        if self.machine.game is not None:
            queue.clear()

    def _release_next_ball(self, **kwargs):
        self.delay.remove("next_ball_wait")
        if self.next_ball_queue is None:
            return
        queue, self.next_ball_queue = self.next_ball_queue, None
        if self.machine.game is not None:
            queue.clear()

    def _release_final_scores(self, **kwargs):
        self.delay.remove("final_scores_wait")
        if self.final_scores_queue is None:
            return
        queue, self.final_scores_queue = self.final_scores_queue, None
        queue.clear()

    def _clear_ball_queues(self, **kwargs):
        self._end_splash()
        self._release_next_ball()

    def _clear_queues(self, **kwargs):
        self._clear_ball_queues()
        self._release_final_scores()

    def mode_stop(self, **kwargs):
        self._clear_queues()

    def _announce_ball(self, is_extra_ball=False):
        game = self.machine.game
        player, ball = game.player.number, game.player.ball
        if is_extra_ball:
            self.say("shoot_again")
            return
        if game.num_players > 1:
            self.say(f"player_{player}")
        self.say("last_ball" if ball == game.balls_per_game else "ball_start")

    def _ball_started(self, is_extra_ball=False, **kwargs):
        self.in_play = True
        game = self.machine.game
        player, ball = game.player.number, game.player.ball
        key = (player, ball, bool(is_extra_ball))
        if self._announced_ball == key:
            self._announced_ball = None
            return
        self._announced_ball = None
        if is_extra_ball:
            self.say("shoot_again")
            return
        if player == 1 and ball == 1:
            if not self.splash_shown:
                self.say("game_start")
            return
        self._announce_ball(is_extra_ball)

    def _ball_will_end(self, **kwargs):
        self.in_play = False
        self.direction_posted = None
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

    def _lit_drop(self, newly_armed=True, **kwargs):
        # The Encore step speaks on a raise, then the Bouncer whenever it actually (re-)arms.
        raised, self.bonus_raised = self.bonus_raised, False
        if raised:
            self.say(f"encore_x{self.machine.game.player.classic_bonus_multiplier}")
        if newly_armed:
            self.say("bouncer_lit")

    def _bank_down(self, bank, **kwargs):
        # Runs before classic_targets records this bank, so a different stored bank means both are down.
        completed = self.machine.game.player.classic_completed_bank
        if completed and completed != bank:
            self.say("extra_ball_lit")
        else:
            self.say("booths_full" if bank == "right_bank" else "top_bank_down")

    def _gate_open(self, **kwargs):
        self.say("side_door_open")

    def _right_outlane(self, **kwargs):
        if self.in_play and self.machine.game.player.classic_gate_open:
            self.say("side_door_save")

    def _left_outlane(self, **kwargs):
        if self.in_play and self.machine.game.player.classic_ball_save_ready:
            self.say("bouncer_save")

    def _volume(self, value, prev_value=1, **kwargs):
        if not self.in_play:
            return
        if value > 1 and value != prev_value:
            self.say(f"volume_{value}x")
        elif value == 1 and prev_value > 1:
            self.say("volume_down", routine=True)

    def _bonus_units(self, value, prev_value=0, **kwargs):
        if self.in_play and value == 19 and prev_value < 19:
            self.machine.events.post("classic_bar_tab_lit")
            self.say("bar_tab_lit")

    def _saucer(self, **kwargs):
        player = self.machine.game.player
        if player.classic_special_ready:
            return
        if player.classic_bonus_units == 19:
            self.say("bar_tab_collect")
        else:
            self.say("bar", routine=True)

    def _freeze(self, **kwargs):
        if self.in_play:
            self.say("freeze", routine=True)

    def _firepit(self, **kwargs):
        if not (self.machine.game.player.classic_extra_ball_ready or self.machine.game.player.classic_outlane_extra_ready):
            self.say("kitchen", routine=True)

    def _lock_qualified(self, **kwargs):
        lock = self.machine.multiball_locks["classic_subway_lock"]
        if not lock.enabled and self.machine.game.balls_in_play == 1 and not self.machine.game.player.classic_multiball:
            self.say("lock_lit")

    def _locked(self, total_balls_locked=0, **kwargs):
        if total_balls_locked in (1, 2):
            self.say(f"lock_{total_balls_locked}")

    def _multiball_ended(self, **kwargs):
        if self.in_play:
            self.say("jam_session_over")

    def _quip(self):
        self.delay.reset(ms=QUIP_CHECK_MS, name="quip", callback=self._quip)
        player = self.machine.game.player if self.machine.game else None
        if not self.in_play or not player or player.classic_counting_bonus:
            return
        if self.machine.clock.get_time() - self.last_spoken >= QUIP_GAP_SECS and random.random() < QUIP_CHANCE:
            self.say("quips")

    def _directions(self, player):
        """Every direction relevant right now, most urgent first, as
        (key, card label, card title, card detail, voice pool) tuples.
        Actionable states rotate; general coaching fills the card when nothing is urgent."""
        urgent = []
        if player.classic_special_ready:
            urgent.append(("special", "SPECIAL LIT", "SHOOT THE BAR",
                           "Collect 50,000 × Volume + Extra Ball at the top saucer", "special_lit"))
        if player.classic_bonus_units >= 19:
            urgent.append(("bar_tab", "RECORD BONUS FULL", "SHOOT THE BAR",
                           "Collect the full Record Bonus × %d Encore now" % player.classic_bonus_multiplier,
                           "bar_tab_lit"))
        if player.classic_outlane_extra_ready:
            urgent.append(("outlane_eb", "RIGHT OUTLANE BONUS", "SHOOT THE KITCHEN!",
                           "Direct to the Kitchen for an Extra Ball — any other switch cancels it",
                           "outlane_extra_lit"))
        if player.classic_extra_ball_ready:
            urgent.append(("extra_ball", "EXTRA BALL LIT", "SHOOT THE KITCHEN",
                           "Both drop banks cleared — collect Extra Ball at the left fire pit",
                           "extra_ball_lit"))
        if player.classic_gate_ready:
            # The reminder line names the bank that actually opened the Side Door.
            pool = "booths_full" if player.classic_completed_bank == "right_bank" else "top_bank_down"
            urgent.append(("side_door", "SIDE DOOR READY", "SHOOT COAT CHECK",
                           "Hit the centre spot target to cover the right outlane", pool))
        mult = player.classic_playfield_multiplier
        if mult > 1:
            urgent.append(("volume", "%d× VOLUME LIVE" % mult, "POUR IT ON!",
                           "All scoring multiplied — rip the Bandstand or hit lit drops",
                           "volume_%dx" % mult))
        if player.classic_locks >= 2:
            urgent.append(("lock_2", "ONE LOCK AWAY", "SHOOT A LIT BUTTON",
                           "Lock ball 3 in the Back Room to start 3-ball Jam Session", "lock_2"))
        elif player.classic_locks == 1:
            urgent.append(("lock_1", "ONE IN THE BACK ROOM", "HIT A LIT BUTTON",
                           "Lock ball 2 in the Back Room — one more for the Jam Session", "lock_1"))
        if player.classic_ball_save_ready:
            urgent.append(("bouncer", "BOUNCER ARMED", "LEFT LANE'S COVERED",
                           "The Bouncer kicks a left-outlane drain back onto the floor", "bouncer_lit"))
        if urgent:
            return urgent
        return [
            ("drops", "", "HIT LIT DROPS & BUTTONS",
             "Lit drops raise Encore & arm the Bouncer  •  Right green freezes the lights", None),
            ("jukebox", "", "WORK THE JUKEBOX",
             "All four jukebox buttons light the Special at the Bar", None),
            ("song_bonus", "", "BUILD THE RECORD BONUS",
             "Every lit drop adds 1,000 — collect a full bonus at the Bar", None),
            ("banks", "", "CLEAR A DROP BANK",
             "Finish either bank, then the Coat Check opens the Side Door", None),
            ("backroom", "", "LOCK BALLS IN THE BACK ROOM",
             "Three locked balls start the 3-ball Jam Session", None),
            ("freeze", "", "FREEZE THE LIGHTS",
             "Tap the right green button to freeze the drop lights for 2 s", None),
        ]

    def _direction_tick(self, **kwargs):
        self.delay.reset(ms=DIRECTION_TICK_MS, name="direction", callback=self._direction_tick)
        player = self.machine.game.player if self.machine.game else None
        if not (self.in_play and player and player.classic_ball_active
                and not player.classic_multiball and not player.classic_counting_bonus):
            return
        entries = self._directions(player)
        keys = [entry[0] for entry in entries]
        if keys != self.direction_keys:
            self.direction_keys = keys
            self.direction_idx = 0
        else:
            self.direction_idx = (self.direction_idx + 1) % len(entries)
        entry = entries[self.direction_idx]
        if entry[0] == self.direction_posted:
            return
        self.direction_posted = entry[0]
        self.machine.events.post("classic_direction", key=entry[0], label=entry[1], title=entry[2], detail=entry[3])
        if entry[4] and self.machine.clock.get_time() - self.last_spoken >= DIRECTION_SPEAK_GAP_SECS:
            self.say(entry[4])
