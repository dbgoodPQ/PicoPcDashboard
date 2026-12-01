# Phase 2: Ring Pong vs computer.
#
# The arena is the round screen. You defend the bottom half of the ring with
# the cyan paddle, the CPU defends the top half with the red one. If the ball
# reaches the ring in your half and your paddle isn't there, the CPU scores.
# Where the ball hits your paddle decides where it lands on the CPU's side.
#
# Rotate = move paddle, click = start / pause / resume / play again,
# long press = back to menu (game pauses).
#
# Rendering uses partial updates: only the rectangles that changed (ball,
# paddles) are pushed to the display each frame.

import math
import random
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons

_D2R = 0.017453292519943
CX = ui.CX
CY = ui.CY

R_PAD_OUT = 118
PAD_THICK = 8
R_PAD_IN = R_PAD_OUT - PAD_THICK
BALL_R = 4
R_HIT = R_PAD_IN - BALL_R      # ball centre radius where it meets a paddle
R_GONE = 130                   # ball fully off-screen
PAD_HW = 20                    # paddle half width (degrees)
PAD_STEP = 9                   # degrees per encoder click
WIN_SCORE = 5

BALL_START = 110.0             # px/s
BALL_MAX = 270.0
BALL_GAIN = 1.07               # speed-up per hit
AIM_SPREAD = 70                # max deviation of the landing point (degrees)

# (paddle speed deg/s, aim error deg, reaction ms)
# The paddle covers +-22 deg, so an aim error above that can miss outright.
LEVELS = ((80, 34, 280), (120, 26, 170), (200, 16, 90))
LEVEL_NAMES = ("Easy", "Normal", "Hard")

PLAYER_C = ui.CYAN
CPU_C = ui.RED
PLAYER_DIM = ui.rgb(0, 55, 80)
CPU_DIM = ui.rgb(85, 15, 15)
NET_C = ui.rgb(55, 55, 55)

READY, PLAY, POINT, PAUSED, OVER = range(5)
YOU, CPU = 0, 1


def _diff(a, b):
    """Signed smallest angle a - b in degrees, -180..180."""
    return (a - b + 180) % 360 - 180


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class PongApp(App):
    name = "Pong"
    color = ui.GREEN
    icon = staticmethod(icons.pong)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._prev = {}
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
        self._full = True

    def _reset_ball(self):
        self.bx = self.by = 0.0
        self.vx = self.vy = 0.0
        self.speed = BALL_START
        self.missed = False
        self.loser = YOU

    def _level(self):
        return LEVELS[_clamp(int(self.ctx.settings.get("pong_level")), 0, 2)]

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
        self.ai_target = 270.0

    def _predict_exit(self):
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
        return (math.atan2(ey, ex) / _D2R) % 360

    def _ai_compute(self):
        err = self._level()[1]
        ex = self._predict_exit()
        if ex is not None and ex >= 180:
            t = ex + (random.random() * 2 - 1) * err
        else:
            t = 270.0  # ball heading to the player: go home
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
            if self.state != PAUSED and self.state != OVER:
                self.player = _clamp(self.player + val * PAD_STEP,
                                     PAD_HW, 180 - PAD_HW)
        elif evt == CLICK:
            if self.state == READY:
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
            elif r2 >= R_HIT * R_HIT and self.bx * self.vx + self.by * self.vy > 0:
                self._at_ring(r2)

    def _at_ring(self, r2):
        ang = (math.atan2(self.by, self.bx) / _D2R) % 360
        mine = ang < 180  # bottom half = player
        pad = self.player if mine else self.cpu
        d = _diff(ang, pad)
        if abs(d) > PAD_HW + 2:
            self.missed = True
            self.loser = YOU if mine else CPU
            return
        # Hit: aim the ball at a landing point on the opponent's half.
        off = _clamp(d / PAD_HW, -1.0, 1.0)
        land = (270 if mine else 90) + off * AIM_SPREAD
        # chord from angle `ang` landing at `land` leaves at ang+180+delta
        delta = _clamp(_diff(land, ang + 180) / 2, -70, 70)
        direction = (ang + 180 + delta) * _D2R
        self.speed = min(BALL_MAX, self.speed * BALL_GAIN)
        self.vx = math.cos(direction) * self.speed
        self.vy = math.sin(direction) * self.speed
        k = (R_HIT - 0.5) / math.sqrt(r2)
        self.bx *= k
        self.by *= k
        if mine:
            self._ai_plan()
        else:
            self.ai_wait = 0
            self.ai_target = 270.0

    # ---------- drawing ----------
    def _ball_visible(self):
        return self.state == PLAY or self.state == PAUSED

    def _objects(self):
        objs = {
            "you": ui.arc_bbox(CX, CY, R_PAD_OUT, PAD_THICK,
                               self.player - PAD_HW, self.player + PAD_HW),
            "cpu": ui.arc_bbox(CX, CY, R_PAD_OUT, PAD_THICK,
                               self.cpu - PAD_HW, self.cpu + PAD_HW),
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

    def _draw_objects(self, fb):
        ui.arc(fb, CX, CY, R_PAD_OUT, PAD_THICK,
               self.cpu - PAD_HW, self.cpu + PAD_HW, CPU_C)
        ui.arc(fb, CX, CY, R_PAD_OUT, PAD_THICK,
               self.player - PAD_HW, self.player + PAD_HW, PLAYER_C)
        if self._ball_visible():
            fb.ellipse(int(CX + self.bx), int(CY + self.by),
                       BALL_R, BALL_R, ui.WHITE, True)

    def _band(self, fb, h):
        fb.fill_rect(24, CY - h // 2, 192, h, 0)

    def _draw_overlay(self, fb):
        st = self.state
        if st == READY:
            self._band(fb, 30)
            ui.text(fb, "click to start", CX, CY - 6, ui.WHITE)
            ui.text(fb, LEVEL_NAMES[self.ctx.settings.get("pong_level")],
                    CX, CY + 7, ui.GREY)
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
