"""Game-long Modern presentation: the rules splash and the HUD slide."""

from mpf.core.mode import Mode

from custom_code.modern import settings


NEXT_BALL_WAIT_MS = 2500
MULTIPLAYER_SERVE_MS = 300
FINAL_SCORES_WAIT_MS = 8000


class ModernDisplay(Mode):

    def mode_start(self, **kwargs):
        self.splash_queue = None
        self.next_ball_queue = None
        self.final_scores_queue = None
        self.add_mode_event_handler("ball_starting", self._ball_starting, priority=10000)
        self.add_mode_event_handler("s_start_47_active", self._on_start)
        self.add_mode_event_handler("game_will_end", self._clear_ball_queues)
        self.add_mode_event_handler("game_ending", self._show_final_scores, priority=2000)
        self.splash_shown = False

    def _scores_csv(self):
        game = self.machine.game
        return ",".join(str(int(p.score)) for p in game.player_list) if game else ""

    def _ball_starting(self, queue=None, is_extra_ball=False, **kwargs):
        if queue is None:
            return
        if not self.splash_shown:
            self.splash_shown = True
            # The HUD slide is created as the game starts and subscribes to voice lines over BCP a moment later.
            self.delay.add(ms=settings.GAME_START_CALLOUT_MS, name="welcome",
                           callback=self.machine.events.post, event="modern_callout", pool="mc_game_start")
            queue.wait()
            self.splash_queue = queue
            self.machine.events.post("modern_splash_show")
            return
        game = self.machine.game
        player, ball = game.player.number, game.player.ball
        if player == 1 and ball == 1 and not is_extra_ball:
            return
        queue.wait()
        self.next_ball_queue = queue
        self.machine.events.post("modern_callout", pool="mc_ball_start")
        self.machine.events.post(
            "modern_next_ball_announce",
            player=player,
            ball=ball,
            num_players=game.num_players,
            is_extra_ball=bool(is_extra_ball),
            is_last_ball=(ball == game.balls_per_game),
            scores=self._scores_csv(),
        )
        # In multiplayer, serve right into the shooter so the standings screen stays up while the ball waits to plunge.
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
            "modern_multiplayer_final_scores",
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
        self.machine.events.post("modern_splash_hide")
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
