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
from core.ui import D2R as _D2R, ang_diff as _diff, clamp as _clamp

CX = ui.CX
CY = ui.CY

R_PAD_OUT = 118
PAD_THICK = 8
R_PAD_IN = R_PAD_OUT - PAD_THICK
BALL_R = 4
R_HIT = R_PAD_IN - BALL_R      # ball centre radius where it meets a paddle
R_GONE = 130                   # ball fully off-screen
PAD_HW = 15                    # paddle half width (degrees)
PAD_STEP = 9                   # degrees per encoder click
WIN_SCORE = 5

BALL_GAIN = 1.07               # speed-up per hit
AIM_SPREAD = 70                # max deviation of the landing point (degrees)

# (CPU paddle speed deg/s, CPU misjudge deg at top speed, CPU reaction ms,
#  ball start speed px/s, ball top speed px/s, CPU anticipation 0..1)
# The CPU first heads for a misjudged spot (off by up to the misjudge,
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
LEVEL_C = (ui.GREEN, ui.YELLOW, ui.RED)

# Ring points for every whole degree, outer and inner edge of the paddles:
# a paddle is one polygon from this table (no trig while playing).
_RX_OUT = array("h", (int(CX + R_PAD_OUT * math.cos(a * _D2R) + 0.5)
                      for a in range(360)))
_RY_OUT = array("h", (int(CY + R_PAD_OUT * math.sin(a * _D2R) + 0.5)
                      for a in range(360)))
_RX_IN = array("h", (int(CX + R_PAD_IN * math.cos(a * _D2R) + 0.5)
                     for a in range(360)))
_RY_IN = array("h", (int(CY + R_PAD_IN * math.sin(a * _D2R) + 0.5)
                     for a in range(360)))
_PAD_STEPS = tuple(range(-PAD_HW, PAD_HW + 1, 3))
_pad_poly = array("h", [0] * (4 * len(_PAD_STEPS)))

PLAYER_C = ui.CYAN
CPU_C = ui.RED
PLAYER_DIM = ui.rgb(0, 55, 80)
CPU_DIM = ui.rgb(85, 15, 15)
NET_C = ui.rgb(55, 55, 55)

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
        self._prev = {}
        self._level_moved = False   # level changed since the last save
        self._new_game()

    # ---------- game state ----------
    def _new_game(self):
        self.score = [0, 0]
        self.player = 90.0
        self.cpu = 270.0
        self.serve_to = YOU
        self.state = READY
        self._reset_ball()
        self.ai_target = 270.0
        self.ai_wait = 0
        self.ai_flight = 0          # s: the ball's flight to the CPU
        self.ai_err = 0.0           # deg: how far off its first guess is
        self._full = True

    def _reset_ball(self):
        self.bx = self.by = 0.0
        self.vx = self.vy = 0.0
        self.speed = self._level()[3]
        self.missed = False
        self.loser = YOU

    def _level_i(self):
        return _clamp(int(self.ctx.settings.get("pong_level")), 0, 2)

    def _level(self):
        return LEVELS[self._level_i()]

    def _serve(self):
        self._reset_ball()
        centre = 90 if self.serve_to == YOU else 270
        a = (centre + (random.random() * 2 - 1) * 45) * _D2R
        self.vx = math.cos(a) * self.speed
        self.vy = math.sin(a) * self.speed
        self.state = PLAY
        self._ai_plan()
        self._full = True

    def _point(self):
        winner = CPU if self.loser == YOU else YOU
        self.score[winner] += 1
        self.serve_to = self.loser
        self.state = POINT
        self.timer = 1100
        self._full = True

    # ---------- CPU player ----------
    def _ai_plan(self):
        self.ai_wait = self._level()[2]
        self.ai_flight = 0
        if self.vy > 0:               # serve to the player: wait at home
            self.ai_target = self._home()

    def _home(self):
        """Where the CPU waits while the ball goes to the player: the top
        of the ring, moved toward the side opposite where the player will
        hit from (by the level's anticipation)."""
        ex = self._predict_exit()
        if ex is None or ex >= 180:
            return 270.0
        t = 270 + self._level()[5] * (90 - ex)
        return _clamp(t, 180 + PAD_HW, 360 - PAD_HW)

    def _predict_exit(self):
        e = self._exit()
        return None if e is None else e[0]

    def _exit(self):
        """(angle where the ball will reach the ring, seconds until then),
        or None."""
        a = self.vx * self.vx + self.vy * self.vy
        if a == 0:
            return None
        b = self.bx * self.vx + self.by * self.vy
        c = self.bx * self.bx + self.by * self.by - R_HIT * R_HIT
        disc = b * b - a * c
        if disc < 0:
            return None
        t = (-b + math.sqrt(disc)) / a
        ex = self.bx + self.vx * t
        ey = self.by + self.vy * t
        return (math.atan2(ey, ex) / _D2R) % 360, t

    def _ai_compute(self):
        """After its reaction time the CPU reads the ball: it misjudges
        where it will arrive by up to the level's error, and only sees the
        real spot READ_S before the ball gets there (see _ai_track). It also
        picks which part of its paddle to hit with, which decides where
        its return goes."""
        e = self._exit()
        if e is None or e[0] < 180:
            self.ai_flight = 0
            self.ai_target = self._home()   # ball heading to the player
            return
        self.ai_exit, self.ai_flight = e
        self.ai_left = self.ai_flight
        # (a faster ball is harder to read: misjudged more)
        lvl = self._level()
        self.ai_err = ((random.random() * 2 - 1) * lvl[1] *
                       self.speed / lvl[4])
        self.ai_hit = (random.random() * 2 - 1) * PAD_HW * 0.8
        self._ai_track()

    def _ai_track(self):
        # it heads for its misjudged spot and sees the real one late
        f = 1 if self.ai_left > READ_S else 0
        t = self.ai_exit + self.ai_hit + self.ai_err * f
        self.ai_target = _clamp(t, 180 + PAD_HW, 360 - PAD_HW)

    # ---------- input ----------
    def enter(self):
        if self.state == PLAY:
            self.state = PAUSED
        self._full = True

    def on_event(self, evt, val):
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if self.state == READY:          # the knob picks the level
                lv = _clamp(self._level_i() + val, 0, 2)
                if lv != self._level_i():
                    self.ctx.settings.set("pong_level", lv)
                    self._level_moved = True
                    self._full = True
            elif self.state != PAUSED and self.state != OVER:
                self.player = _clamp(self.player + val * PAD_STEP,
                                     PAD_HW, 180 - PAD_HW)
        elif evt == CLICK:
            if self.state == READY:
                if self._level_moved:        # one flash write per game
                    self._level_moved = False
                    self.ctx.settings.save()
                self._serve()
            elif self.state == PLAY:
                self.state = PAUSED
                self._full = True
            elif self.state == PAUSED:
                self.state = PLAY
                self._full = True
            elif self.state == OVER:
                self._new_game()

    # ---------- simulation ----------
    def update(self, dt):
        if dt > 50:
            dt = 50
        if self.state == POINT:
            self.timer -= dt
            if self.timer <= 0:
                if max(self.score) >= WIN_SCORE:
                    self.state = OVER
                    self._full = True
                else:
                    self._serve()
            return
        if self.state != PLAY:
            return

        s = dt / 1000

        # CPU paddle
        if self.ai_wait > 0:
            self.ai_wait -= dt
            if self.ai_wait <= 0:
                self._ai_compute()
        elif self.ai_flight > 0:
            self.ai_left = max(0.0, self.ai_left - s)
            self._ai_track()
        step = self._level()[0] * s
        d = _diff(self.ai_target, self.cpu)
        if abs(d) <= step:
            self.cpu = self.ai_target
        else:
            self.cpu += step if d > 0 else -step

        # ball (2 sub-steps)
        hs = s / 2
        for _ in range(2):
            self.bx += self.vx * hs
            self.by += self.vy * hs
            r2 = self.bx * self.bx + self.by * self.by
            if self.missed:
                if r2 >= R_GONE * R_GONE:
                    self._point()
                    return
            elif (r2 >= R_HIT * R_HIT and
                  self.bx * self.vx + self.by * self.vy > 0):
                self._at_ring(r2)

    def _at_ring(self, r2):
        ang = (math.atan2(self.by, self.bx) / _D2R) % 360
        mine = ang < 180  # bottom half = player
        pad = self.player if mine else self.cpu
        d = _diff(ang, pad)
        hit = abs(d) <= PAD_HW + 2
        if not hit:
            self.missed = True
            self.loser = YOU if mine else CPU
            return
        # Hit: aim the ball at a landing point on the opponent's half.
        off = _clamp(d / PAD_HW, -1.0, 1.0)
        land = (270 if mine else 90) + off * AIM_SPREAD
        # chord from angle `ang` landing at `land` leaves at ang+180+delta
        delta = _clamp(_diff(land, ang + 180) / 2, -70, 70)
        direction = (ang + 180 + delta) * _D2R
        self.speed = min(self._level()[4], self.speed * BALL_GAIN)
        self.vx = math.cos(direction) * self.speed
        self.vy = math.sin(direction) * self.speed
        k = (R_HIT - 0.5) / math.sqrt(r2)
        self.bx *= k
        self.by *= k
        if mine:
            self._ai_plan()
        else:
            self.ai_wait = 0
            self.ai_flight = 0
            self.ai_target = self._home()

    # ---------- drawing ----------
    def _ball_visible(self):
        return self.state == PLAY or self.state == PAUSED

    def _objects(self):
        objs = {
            "you": self._pad_rect(self.player),
            "cpu": self._pad_rect(self.cpu),
        }
        if self._ball_visible():
            x = int(CX + self.bx)
            y = int(CY + self.by)
            objs["ball"] = (x - BALL_R - 1, y - BALL_R - 1,
                            BALL_R * 2 + 3, BALL_R * 2 + 3)
        return objs

    def _draw_background(self, fb):
        fb.ellipse(CX, CY, 119, 119, CPU_DIM, False, 0b0011)     # top half
        fb.ellipse(CX, CY, 119, 119, PLAYER_DIM, False, 0b1100)  # bottom half
        if self.state != OVER:
            for x in range(8, 232, 12):
                fb.hline(x, CY, 6, NET_C)
        ui.text(fb, "%d" % self.score[CPU], CX, CY - 40, CPU_DIM, 4)
        ui.text(fb, "%d" % self.score[YOU], CX, CY + 40, PLAYER_DIM, 4)

    @staticmethod
    def _pad_rect(a):
        a = int(a + 0.5)        # (paddles are drawn at whole degrees)
        return ui.arc_bbox(CX, CY, R_PAD_OUT, PAD_THICK, a - PAD_HW,
                           a + PAD_HW)

    @staticmethod
    def _draw_pad(fb, a, color):
        """A paddle centred on ring angle a, as one polygon."""
        a = int(a + 0.5)
        q = _pad_poly
        n = len(_PAD_STEPS)
        for i in range(n):
            o = (a + _PAD_STEPS[i]) % 360       # outer edge, forward
            q[2 * i] = _RX_OUT[o]
            q[2 * i + 1] = _RY_OUT[o]
            k = (a + _PAD_STEPS[n - 1 - i]) % 360   # inner edge, back
            q[2 * (n + i)] = _RX_IN[k]
            q[2 * (n + i) + 1] = _RY_IN[k]
        fb.poly(0, 0, q, color, True)

    def _draw_objects(self, fb):
        self._draw_pad(fb, self.cpu, CPU_C)
        self._draw_pad(fb, self.player, PLAYER_C)
        if self._ball_visible():
            fb.ellipse(int(CX + self.bx), int(CY + self.by),
                       BALL_R, BALL_R, ui.WHITE, True)

    def _band(self, fb, h):
        fb.fill_rect(24, CY - h // 2, 192, h, 0)

    def _draw_overlay(self, fb):
        st = self.state
        if st == READY:
            self._band(fb, 40)
            ui.text(fb, "click to start", CX, CY - 10, ui.WHITE)
            lv = self._level_i()
            name = LEVEL_NAMES[lv].upper()
            ui.text(fb, name, CX, CY + 8, LEVEL_C[lv], 2)
            w = len(name) * 8 + 12           # arrows where it can still go
            if lv > 0:
                ui.text(fb, "<", CX - w, CY + 8, ui.GREY, 2)
            if lv < 2:
                ui.text(fb, ">", CX + w, CY + 8, ui.GREY, 2)
        elif st == PAUSED:
            self._band(fb, 22)
            ui.text(fb, "PAUSED", CX, CY, ui.WHITE, 2)
        elif st == POINT:
            self._band(fb, 22)
            if self.loser == CPU:
                ui.text(fb, "YOU +1", CX, CY, PLAYER_C, 2)
            else:
                ui.text(fb, "CPU +1", CX, CY, CPU_C, 2)
        elif st == OVER:
            self._band(fb, 40)
            if self.score[YOU] > self.score[CPU]:
                ui.text(fb, "YOU WIN!", CX, CY - 7, PLAYER_C, 2)
            else:
                ui.text(fb, "CPU WINS", CX, CY - 7, CPU_C, 2)
            ui.text(fb, "click: again", CX, CY + 12, ui.GREY)

    def render(self, display):
        fb = display.fb
        objs = self._objects()
        if self._full:
            self._full = False
            fb.fill(0)
            self._draw_background(fb)
            self._draw_objects(fb)
            self._draw_overlay(fb)
            display.show()
            self._prev = objs
            return

        # erase last frame's moving objects, repaint, push only what changed
        for r in self._prev.values():
            fb.fill_rect(r[0], r[1], r[2], r[3], 0)
        self._draw_background(fb)
        self._draw_objects(fb)
        self._draw_overlay(fb)
        for k, r in objs.items():
            p = self._prev.get(k)
            if p != r:
                u = ui.union(p, r)
                display.show_rect(u[0], u[1], u[2], u[3])
        for k, p in self._prev.items():
            if k not in objs:
                display.show_rect(p[0], p[1], p[2], p[3])
        self._prev = objs
