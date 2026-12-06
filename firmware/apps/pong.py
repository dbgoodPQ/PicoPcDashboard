"""Phase 2: Ring Pong vs computer.

The arena is the round screen. You defend the bottom half of the ring with
the cyan paddle, the CPU defends the top half with the red one. If the ball
reaches the ring in your half and your paddle isn't there, the CPU scores.
Where the ball hits your paddle decides where it lands on the CPU's side.

Before a game, rotate = pick the level (saved), click = start. In a game,
rotate = move paddle, click = pause / resume; after it, click = back to the
start screen. Long press = back to menu (game pauses).

Rendering uses partial updates: only the rectangles that changed (ball,
paddles) are pushed to the display each frame.
"""

import math
import random
from array import array
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons
from core.ui import D2R, ang_diff, clamp

CX = ui.CX
CY = ui.CY

R_PAD_OUT = 118
PAD_THICK = 8
R_PAD_IN = R_PAD_OUT - PAD_THICK
BALL_R = 4
R_HIT = R_PAD_IN - BALL_R      # ball centre radius where it meets a paddle
R_GONE = 130                   # ball fully off-screen
PADDLE_HALF_DEG = 15           # paddle half width (degrees)
PAD_STEP = 9                   # degrees per encoder click
WIN_SCORE = 5

BALL_GAIN = 1.07               # speed-up per hit
AIM_SPREAD = 70                # max deviation of the landing point (degrees)

# One tuple per level; these name its fields:
CPU_SPEED = 0          # CPU paddle speed, deg/s
CPU_MISJUDGE = 1       # max error of its first guess, deg (at top speed)
CPU_REACTION_MS = 2    # ms before the CPU reads the ball
BALL_START_SPEED = 3   # px/s
BALL_MAX_SPEED = 4     # px/s
CPU_ANTICIPATION = 5   # 0..1, see below
# The CPU first heads for a misjudged spot (off by up to CPU_MISJUDGE,
# scaled by ball speed / top speed: fast balls are misread more),
# sees the real one READ_S before the ball arrives and rushes there; it
# misses when that rush is too far for its paddle speed.
# Anticipation: while the player is about to hit, the CPU waits this far
# toward the side opposite them instead of at the top of the ring, so a
# short shot from the end of the player's half can't beat it every time.
# Tuned on recorded games (tests/sim/test_pong.py): the CPU misses ~4 %
# of its shots on Easy, ~5 % on Normal (an even match) and ~3 % on Hard.
LEVELS = ((120, 62, 220, 100, 240, 0.5), (130, 84, 150, 130, 320, 0.5),
          (200, 95, 90, 140, 340, 0.5))
READ_S = 0.3          # s before the ball arrives: the CPU sees the real spot
LEVEL_NAMES = ("Easy", "Normal", "Hard")
LEVEL_COLORS = (ui.GREEN, ui.YELLOW, ui.RED)

# Ring points for every whole degree, outer and inner edge of the paddles:
# a paddle is one polygon from this table (no trig while playing).
_OUTER_X = array("h", (int(CX + R_PAD_OUT * math.cos(a * D2R) + 0.5)
                       for a in range(360)))
_OUTER_Y = array("h", (int(CY + R_PAD_OUT * math.sin(a * D2R) + 0.5)
                       for a in range(360)))
_INNER_X = array("h", (int(CX + R_PAD_IN * math.cos(a * D2R) + 0.5)
                       for a in range(360)))
_INNER_Y = array("h", (int(CY + R_PAD_IN * math.sin(a * D2R) + 0.5)
                       for a in range(360)))
_PADDLE_STEPS = tuple(range(-PADDLE_HALF_DEG, PADDLE_HALF_DEG + 1, 3))
_paddle_poly = array("h", [0] * (4 * len(_PADDLE_STEPS)))

PLAYER_COLOR = ui.CYAN
CPU_COLOR = ui.RED
PLAYER_DIM = ui.rgb(0, 55, 80)
CPU_DIM = ui.rgb(85, 15, 15)
NET_COLOR = ui.rgb(55, 55, 55)

READY, PLAY, POINT, PAUSED, OVER = range(5)
YOU, CPU = 0, 1


class PongApp(App):
    """Ring Pong against the computer."""

    name = "Pong"
    color = ui.GREEN
    icon = staticmethod(icons.pong)
    fps = 60        # at 30 a fast ball jumps more than its size: looks double

    def __init__(self, ctx):
        super().__init__(ctx)
        self._prev_rects = {}
        self._level_changed = False   # level changed since the last save
        self._new_game()

    # ---------- game state ----------
    def _new_game(self):
        self.score = [0, 0]
        self.player_angle = 90.0
        self.cpu_angle = 270.0
        self.serve_to = YOU
        self.state = READY
        self._reset_ball()
        self.cpu_target_angle = 270.0
        self.cpu_reaction_left = 0      # ms until the CPU reads the ball
        self.cpu_flight_time = 0        # s: the ball's flight to the CPU
        self.cpu_misjudge = 0.0         # deg: how far off its first guess is
        self._needs_full_redraw = True

    def _reset_ball(self):
        self.ball_x = self.ball_y = 0.0
        self.ball_vel_x = self.ball_vel_y = 0.0
        self.ball_speed = self._level_params()[BALL_START_SPEED]
        self.ball_missed = False
        self.point_loser = YOU

    def _level_index(self):
        return clamp(int(self.ctx.settings.get("pong_level")), 0, 2)

    def _level_params(self):
        return LEVELS[self._level_index()]

    def _serve(self):
        self._reset_ball()
        centre = 90 if self.serve_to == YOU else 270
        angle = (centre + (random.random() * 2 - 1) * 45) * D2R
        self.ball_vel_x = math.cos(angle) * self.ball_speed
        self.ball_vel_y = math.sin(angle) * self.ball_speed
        self.state = PLAY
        self._cpu_new_rally()
        self._needs_full_redraw = True

    def _award_point(self):
        winner = CPU if self.point_loser == YOU else YOU
        self.score[winner] += 1
        self.serve_to = self.point_loser
        self.state = POINT
        self.point_timer = 1100
        self._needs_full_redraw = True

    # ---------- CPU player ----------
    def _cpu_new_rally(self):
        self.cpu_reaction_left = self._level_params()[CPU_REACTION_MS]
        self.cpu_flight_time = 0
        if self.ball_vel_y > 0:       # serve to the player: wait at home
            self.cpu_target_angle = self._cpu_home_angle()

    def _cpu_home_angle(self):
        """Where the CPU waits while the ball goes to the player: the top
        of the ring, moved toward the side opposite where the player will
        hit from (by the level's anticipation)."""
        arrival = self._predict_arrival_angle()
        if arrival is None or arrival >= 180:
            return 270.0
        target = (270 + self._level_params()[CPU_ANTICIPATION] *
                  (90 - arrival))
        return clamp(target, 180 + PADDLE_HALF_DEG, 360 - PADDLE_HALF_DEG)

    def _predict_arrival_angle(self):
        arrival = self._ball_ring_arrival()
        return None if arrival is None else arrival[0]

    def _ball_ring_arrival(self):
        """(angle where the ball will reach the ring, seconds until then),
        or None."""
        a = (self.ball_vel_x * self.ball_vel_x +
             self.ball_vel_y * self.ball_vel_y)
        if a == 0:
            return None
        b = self.ball_x * self.ball_vel_x + self.ball_y * self.ball_vel_y
        c = (self.ball_x * self.ball_x + self.ball_y * self.ball_y -
             R_HIT * R_HIT)
        disc = b * b - a * c
        if disc < 0:
            return None
        t = (-b + math.sqrt(disc)) / a
        hit_x = self.ball_x + self.ball_vel_x * t
        hit_y = self.ball_y + self.ball_vel_y * t
        return (math.atan2(hit_y, hit_x) / D2R) % 360, t

    def _cpu_read_ball(self):
        """After its reaction time the CPU reads the ball: it misjudges
        where it will arrive by up to the level's error, and only sees the
        real spot READ_S before the ball gets there (see
        _cpu_update_target). It also picks which part of its paddle to hit
        with, which decides where its return goes."""
        arrival = self._ball_ring_arrival()
        if arrival is None or arrival[0] < 180:
            self.cpu_flight_time = 0
            self.cpu_target_angle = self._cpu_home_angle()  # to the player
            return
        self.cpu_exit_angle, self.cpu_flight_time = arrival
        self.cpu_time_left = self.cpu_flight_time
        # (a faster ball is harder to read: misjudged more)
        level = self._level_params()
        self.cpu_misjudge = ((random.random() * 2 - 1) *
                             level[CPU_MISJUDGE] *
                             self.ball_speed / level[BALL_MAX_SPEED])
        self.cpu_hit_offset = ((random.random() * 2 - 1) *
                               PADDLE_HALF_DEG * 0.8)
        self._cpu_update_target()

    def _cpu_update_target(self):
        # it heads for its misjudged spot and sees the real one late
        sees_real = self.cpu_time_left <= READ_S
        target = self.cpu_exit_angle + self.cpu_hit_offset
        if not sees_real:
            target += self.cpu_misjudge
        self.cpu_target_angle = clamp(target, 180 + PADDLE_HALF_DEG,
                                      360 - PADDLE_HALF_DEG)

    # ---------- input ----------
    def enter(self):
        if self.state == PLAY:
            self.state = PAUSED
        self._needs_full_redraw = True

    def on_event(self, evt, val):
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if self.state == READY:          # the knob picks the level
                level = clamp(self._level_index() + val, 0, 2)
                if level != self._level_index():
                    self.ctx.settings.set("pong_level", level)
                    self._level_changed = True
                    self._needs_full_redraw = True
            elif self.state != PAUSED and self.state != OVER:
                self.player_angle = clamp(
                    self.player_angle + val * PAD_STEP,
                    PADDLE_HALF_DEG, 180 - PADDLE_HALF_DEG)
        elif evt == CLICK:
            if self.state == READY:
                if self._level_changed:      # one flash write per game
                    self._level_changed = False
                    self.ctx.settings.save()
                self._serve()
            elif self.state == PLAY:
                self.state = PAUSED
                self._needs_full_redraw = True
            elif self.state == PAUSED:
                self.state = PLAY
                self._needs_full_redraw = True
            elif self.state == OVER:
                self._new_game()

    # ---------- simulation ----------
    def update(self, dt):
        if dt > 50:
            dt = 50
        if self.state == POINT:
            self.point_timer -= dt
            if self.point_timer <= 0:
                if max(self.score) >= WIN_SCORE:
                    self.state = OVER
                    self._needs_full_redraw = True
                else:
                    self._serve()
            return
        if self.state != PLAY:
            return

        dt_s = dt / 1000

        # CPU paddle
        if self.cpu_reaction_left > 0:
            self.cpu_reaction_left -= dt
            if self.cpu_reaction_left <= 0:
                self._cpu_read_ball()
        elif self.cpu_flight_time > 0:
            self.cpu_time_left = max(0.0, self.cpu_time_left - dt_s)
            self._cpu_update_target()
        step = self._level_params()[CPU_SPEED] * dt_s
        to_target = ang_diff(self.cpu_target_angle, self.cpu_angle)
        if abs(to_target) <= step:
            self.cpu_angle = self.cpu_target_angle
        else:
            self.cpu_angle += step if to_target > 0 else -step

        # ball (2 sub-steps)
        sub_dt = dt_s / 2
        for _ in range(2):
            self.ball_x += self.ball_vel_x * sub_dt
            self.ball_y += self.ball_vel_y * sub_dt
            dist_sq = self.ball_x * self.ball_x + self.ball_y * self.ball_y
            if self.ball_missed:
                if dist_sq >= R_GONE * R_GONE:
                    self._award_point()
                    return
            elif (dist_sq >= R_HIT * R_HIT and
                  self.ball_x * self.ball_vel_x +
                  self.ball_y * self.ball_vel_y > 0):    # moving outward
                self._ball_at_ring(dist_sq)

    def _ball_at_ring(self, dist_sq):
        angle = (math.atan2(self.ball_y, self.ball_x) / D2R) % 360
        player_side = angle < 180  # bottom half = player
        paddle = self.player_angle if player_side else self.cpu_angle
        from_centre = ang_diff(angle, paddle)
        if abs(from_centre) > PADDLE_HALF_DEG + 2:
            self.ball_missed = True
            self.point_loser = YOU if player_side else CPU
            return
        # Hit: aim the ball at a landing point on the opponent's half.
        hit_pos = clamp(from_centre / PADDLE_HALF_DEG, -1.0, 1.0)
        land_angle = (270 if player_side else 90) + hit_pos * AIM_SPREAD
        # chord from `angle` landing at `land_angle` leaves at
        # angle + 180 + turn
        turn = clamp(ang_diff(land_angle, angle + 180) / 2, -70, 70)
        direction = (angle + 180 + turn) * D2R
        self.ball_speed = min(self._level_params()[BALL_MAX_SPEED],
                              self.ball_speed * BALL_GAIN)
        self.ball_vel_x = math.cos(direction) * self.ball_speed
        self.ball_vel_y = math.sin(direction) * self.ball_speed
        scale = (R_HIT - 0.5) / math.sqrt(dist_sq)  # back inside the ring
        self.ball_x *= scale
        self.ball_y *= scale
        if player_side:
            self._cpu_new_rally()
        else:
            self.cpu_reaction_left = 0
            self.cpu_flight_time = 0
            self.cpu_target_angle = self._cpu_home_angle()

    # ---------- drawing ----------
    def _ball_visible(self):
        return self.state == PLAY or self.state == PAUSED

    def _object_rects(self):
        rects = {
            "you": self._paddle_rect(self.player_angle),
            "cpu": self._paddle_rect(self.cpu_angle),
        }
        if self._ball_visible():
            x = int(CX + self.ball_x)
            y = int(CY + self.ball_y)
            rects["ball"] = (x - BALL_R - 1, y - BALL_R - 1,
                             BALL_R * 2 + 3, BALL_R * 2 + 3)
        return rects

    def _draw_background(self, fb):
        fb.ellipse(CX, CY, 119, 119, CPU_DIM, False, 0b0011)     # top half
        fb.ellipse(CX, CY, 119, 119, PLAYER_DIM, False, 0b1100)  # bottom half
        if self.state != OVER:
            for x in range(8, 232, 12):
                fb.hline(x, CY, 6, NET_COLOR)
        ui.text(fb, "%d" % self.score[CPU], CX, CY - 40, CPU_DIM, 4)
        ui.text(fb, "%d" % self.score[YOU], CX, CY + 40, PLAYER_DIM, 4)

    @staticmethod
    def _paddle_rect(angle):
        angle = int(angle + 0.5)    # (paddles are drawn at whole degrees)
        return ui.arc_bbox(CX, CY, R_PAD_OUT, PAD_THICK,
                           angle - PADDLE_HALF_DEG, angle + PADDLE_HALF_DEG)

    @staticmethod
    def _draw_paddle(fb, angle, color):
        """A paddle centred on ring angle `angle`, as one polygon."""
        angle = int(angle + 0.5)
        poly = _paddle_poly
        n = len(_PADDLE_STEPS)
        for i in range(n):
            outer = (angle + _PADDLE_STEPS[i]) % 360          # forward
            poly[2 * i] = _OUTER_X[outer]
            poly[2 * i + 1] = _OUTER_Y[outer]
            inner = (angle + _PADDLE_STEPS[n - 1 - i]) % 360  # back
            poly[2 * (n + i)] = _INNER_X[inner]
            poly[2 * (n + i) + 1] = _INNER_Y[inner]
        fb.poly(0, 0, poly, color, True)

    def _draw_objects(self, fb):
        self._draw_paddle(fb, self.cpu_angle, CPU_COLOR)
        self._draw_paddle(fb, self.player_angle, PLAYER_COLOR)
        if self._ball_visible():
            fb.ellipse(int(CX + self.ball_x), int(CY + self.ball_y),
                       BALL_R, BALL_R, ui.WHITE, True)

    def _draw_band(self, fb, height):
        fb.fill_rect(24, CY - height // 2, 192, height, 0)

    def _draw_overlay(self, fb):
        state = self.state
        if state == READY:
            self._draw_band(fb, 40)
            ui.text(fb, "click to start", CX, CY - 10, ui.WHITE)
            level = self._level_index()
            name = LEVEL_NAMES[level].upper()
            ui.text(fb, name, CX, CY + 8, LEVEL_COLORS[level], 2)
            arrow_gap = len(name) * 8 + 12   # arrows where it can still go
            if level > 0:
                ui.text(fb, "<", CX - arrow_gap, CY + 8, ui.GREY, 2)
            if level < 2:
                ui.text(fb, ">", CX + arrow_gap, CY + 8, ui.GREY, 2)
        elif state == PAUSED:
            self._draw_band(fb, 22)
            ui.text(fb, "PAUSED", CX, CY, ui.WHITE, 2)
        elif state == POINT:
            self._draw_band(fb, 22)
            if self.point_loser == CPU:
                ui.text(fb, "YOU +1", CX, CY, PLAYER_COLOR, 2)
            else:
                ui.text(fb, "CPU +1", CX, CY, CPU_COLOR, 2)
        elif state == OVER:
            self._draw_band(fb, 40)
            if self.score[YOU] > self.score[CPU]:
                ui.text(fb, "YOU WIN!", CX, CY - 7, PLAYER_COLOR, 2)
            else:
                ui.text(fb, "CPU WINS", CX, CY - 7, CPU_COLOR, 2)
            ui.text(fb, "click: again", CX, CY + 12, ui.GREY)

    def render(self, display):
        fb = display.fb
        rects = self._object_rects()
        if self._needs_full_redraw:
            self._needs_full_redraw = False
            fb.fill(0)
            self._draw_background(fb)
            self._draw_objects(fb)
            self._draw_overlay(fb)
            display.show()
            self._prev_rects = rects
            return

        # erase last frame's moving objects, repaint, push only what changed
        for r in self._prev_rects.values():
            fb.fill_rect(r[0], r[1], r[2], r[3], 0)
        self._draw_background(fb)
        self._draw_objects(fb)
        self._draw_overlay(fb)
        for key, r in rects.items():
            prev = self._prev_rects.get(key)
            if prev != r:
                u = ui.union(prev, r)
                display.show_rect(u[0], u[1], u[2], u[3])
        for key, prev in self._prev_rects.items():
            if key not in rects:
                display.show_rect(prev[0], prev[1], prev[2], prev[3])
        self._prev_rects = rects
