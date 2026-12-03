"""Phase 8: Core Defender.

A glowing core sits in the centre. Your paddle orbits close around it and
rings of blocks surround it. Knock the ball outward to break the blocks;
the screen edge bounces it back. If the ball gets past the paddle and hits
the core you lose a life. Clear every block to reach the next level and
win back a life (up to 3).

Rotate = move paddle (also aims before launch)
Click = start / launch / pause / resume / play again
Long press = back to the Games ring (game pauses)

Rendering uses partial updates: each frame pushes only the ball, the
paddle, the core, blocks that were hit and anything the ball's erase
rectangle touched (neighbouring blocks, wall, HUD).
"""

import math
import random
import time
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons
from core.ui import D2R as _D2R, ang_diff as _diff, clamp as _clamp

CX = ui.CX
CY = ui.CY

CORE_R = 14
PAD_R_OUT = 34
PAD_THICK = 6
PAD_HW = 25                   # paddle half width, degrees
PAD_STEP = 16                 # degrees per knob click
BALL_R = 3
R_PAD_HIT = PAD_R_OUT + BALL_R
R_PAD_IN_HIT = PAD_R_OUT - PAD_THICK - BALL_R
R_CORE_HIT = CORE_R + BALL_R
WALL_R = 119                  # wall ring outer radius (2 px thick)
R_WALL_HIT = WALL_R - 2 - BALL_R - 1
BOUNCE_SPREAD = 35            # max deviation from straight out (degrees)
SUBSTEPS = 4

# block rings: (inner radius, outer radius, blocks)
RINGS = ((58, 68, 12), (72, 82, 16), (86, 96, 20))

SPEED_BASE = 115.0            # px/s on level 1
SPEED_PER_LEVEL = 10.0
SPEED_LOOP = 1.1              # x per pass through all patterns
SPEED_MAX = 260.0
LIVES = 3                     # also the most you can have
POINTS_PER_HIT = 10
LAUNCH_SPREAD = 6             # random launch deviation, degrees

COLOR = ui.ORANGE
PAD_C = ui.CYAN
WALL_C = ui.rgb(60, 60, 60)
TOUGH_C = ui.rgb(255, 80, 200)
RING_TINT = (ui.rgb(60, 140, 255), ui.rgb(40, 200, 170), ui.rgb(140, 110, 255))

READY, SERVE, PLAY, PAUSED, LOST, CLEAR, OVER = range(7)
LOST_MS = 900
CLEAR_MS = 1500

SCORE_Y = 12
SCORE_RECT = (CX - 30, SCORE_Y - 5, 60, 10)
LIVES_Y = 226
LIVES_RECT = (CX - 16, LIVES_Y - 4, 32, 9)
CORE_RECT = (CX - CORE_R - 2, CY - CORE_R - 2, 2 * CORE_R + 5, 2 * CORE_R + 5)


def _overlap(a, b):
    return (a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and
            a[1] < b[1] + b[3] and b[1] < a[1] + a[3])


def _pattern(level):
    """Blocks for a level: list (per ring) of bytearrays, 0 / 1 / 2 hits."""
    p = (level - 1) % 5
    rows = []
    for ri, (_, _, n) in enumerate(RINGS):
        b = bytearray(n)
        for s in range(n):
            if p == 0:
                v = 1 if ri == 1 else 0
            elif p == 1:
                v = 1 if ri < 2 else 0
            elif p == 2:
                v = 0 if s % 3 == 0 else 1
            elif p == 3:
                v = 2 if ri == 2 else 1
            else:
                v = 2 if (s + ri) % 2 == 0 else 1
            b[s] = v
        rows.append(b)
    return rows


class DefenderApp(App):
    """Core Defender: keep the ball off the core with a paddle on the ring."""

    name = "Defender"
    color = COLOR
    icon = staticmethod(icons.defender)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._full = True
        self.state = READY
        self.score = 0
        self.lives = LIVES
        self.level = 1
        self.pad = 90.0
        self.blocks = _pattern(1)
        self._reset_ball()
        self.new_best = False
        self._prev_ball = None
        self._prev_pad = None
        self._hits = []        # (ring, seg) changed this frame
        self._hud_dirty = False
        self._timer = 0

    # ---------- game state ----------
    def _best(self):
        return self.ctx.settings.get("defender_best")

    def _new_game(self):
        self.score = 0
        self.lives = LIVES
        self.level = 1
        self.new_best = False
        self._start_level()

    def _start_level(self):
        self.blocks = _pattern(self.level)
        self._serve()

    def _serve(self):
        self._reset_ball()
        self.state = SERVE
        self._full = True

    def _reset_ball(self):
        self.bx = self.by = 0.0
        self.vx = self.vy = 0.0
        self._stick_ball()

    def _stick_ball(self):
        r = R_PAD_HIT + 1
        self.bx = math.cos(self.pad * _D2R) * r
        self.by = math.sin(self.pad * _D2R) * r

    def _speed(self):
        loop, idx = divmod(self.level - 1, 5)
        s = (SPEED_BASE + SPEED_PER_LEVEL * idx) * (SPEED_LOOP ** loop)
        return min(SPEED_MAX, s)

    def _launch(self):
        a = (self.pad + (random.random() * 2 - 1) * LAUNCH_SPREAD) * _D2R
        sp = self._speed()
        self.vx = math.cos(a) * sp
        self.vy = math.sin(a) * sp
        self.state = PLAY

    # ---------- input ----------
    def enter(self):
        if self.state == PLAY or self.state == SERVE:
            self._resume_state = self.state
            self.state = PAUSED
        self._full = True

    def on_event(self, evt, val):
        st = self.state
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if st == SERVE or st == PLAY:
                self.pad = (self.pad + val * PAD_STEP) % 360
                if st == SERVE:
                    self._stick_ball()
        elif evt == CLICK:
            if st == READY:
                self._new_game()
            elif st == SERVE:
                self._launch()
            elif st == PLAY:
                self._resume_state = PLAY
                self.state = PAUSED
                self._full = True
            elif st == PAUSED:
                self.state = getattr(self, "_resume_state", PLAY)
                self._full = True
            elif st == OVER:
                self._new_game()

    # ---------- simulation ----------
    def update(self, dt):
        if dt > 50:
            dt = 50
        st = self.state
        if st == LOST or st == CLEAR:
            self._timer -= dt
            if self._timer <= 0:
                if st == CLEAR:
                    self.level += 1
                    self.lives = min(LIVES, self.lives + 1)
                    self._start_level()
                elif self.lives <= 0:
                    self._game_over()
                else:
                    self._serve()
            return
        if st != PLAY:
            return
        h = dt / 1000 / SUBSTEPS
        for _ in range(SUBSTEPS):
            if not self._step(h):
                return

    def _step(self, h):
        px, py = self.bx, self.by
        self.bx += self.vx * h
        self.by += self.vy * h
        x, y = self.bx, self.by
        r = math.sqrt(x * x + y * y)
        if r < 0.001:
            r = 0.001
        nx, ny = x / r, y / r
        vr = self.vx * nx + self.vy * ny          # radial speed (+ = outward)

        # core
        if r <= R_CORE_HIT:
            self._lose_life()
            return False

        # paddle: a solid band - any overlap while the ball moves inward
        # bounces it, so swinging the paddle onto a passing ball works too
        if vr < 0 and R_PAD_IN_HIT <= r <= R_PAD_HIT:
            ang = math.atan2(y, x) / _D2R
            d = _diff(ang, self.pad)
            if abs(d) <= PAD_HW + BALL_R / r / _D2R:
                off = _clamp(d / PAD_HW, -1.0, 1.0)
                out = (ang + off * BOUNCE_SPREAD) * _D2R
                sp = math.sqrt(self.vx * self.vx + self.vy * self.vy)
                self.vx = math.cos(out) * sp
                self.vy = math.sin(out) * sp
                k = (R_PAD_HIT + 0.5) / r
                self.bx *= k
                self.by *= k
                return True

        # wall
        if vr > 0 and r >= R_WALL_HIT:
            self.vx -= 2 * vr * nx
            self.vy -= 2 * vr * ny
            return True

        # blocks
        ang = (math.atan2(y, x) / _D2R) % 360
        pr = math.sqrt(px * px + py * py)
        for ri, (r_in, r_out, n) in enumerate(RINGS):
            lo, hi = r_in - BALL_R, r_out + BALL_R
            if r < lo or r > hi:
                continue
            seg = int(ang * n / 360) % n
            row = self.blocks[ri]
            if not row[seg]:
                continue
            # hit: bounce off the inner/outer face, or off the side
            if pr < lo or pr > hi:
                self.vx -= 2 * vr * nx
                self.vy -= 2 * vr * ny
            else:
                vt_x = self.vx - vr * nx
                vt_y = self.vy - vr * ny
                self.vx -= 2 * vt_x
                self.vy -= 2 * vt_y
            self.bx, self.by = px, py
            row[seg] -= 1
            self._hits.append((ri, seg))
            self.score += POINTS_PER_HIT   # tough blocks take 2 hits = 20
            self._hud_dirty = True
            if not any(any(b) for b in self.blocks):
                self.state = CLEAR
                self._timer = CLEAR_MS
                self._full = True
                return False
            return True
        return True

    def _lose_life(self):
        self.lives -= 1
        self.state = LOST
        self._timer = LOST_MS
        self._hud_dirty = True

    def _game_over(self):
        self.state = OVER
        if self.score > self._best():
            self.new_best = True
            self.ctx.settings.set("defender_best", self.score)
            self.ctx.settings.save()
        self._full = True

    # ---------- drawing helpers ----------
    def _ball_rect(self):
        x = int(CX + self.bx)
        y = int(CY + self.by)
        return (x - BALL_R - 2, y - BALL_R - 2, BALL_R * 2 + 5, BALL_R * 2 + 5)

    def _ball_visible(self):
        return self.state in (SERVE, PLAY, PAUSED)

    def _pad_rect(self, a):
        return ui.arc_bbox(CX, CY, PAD_R_OUT, PAD_THICK, a - PAD_HW,
                           a + PAD_HW)

    def _seg_angles(self, ri, seg):
        n = RINGS[ri][2]
        w = 360 / n
        return seg * w + 1, (seg + 1) * w - 1

    def _draw_block(self, fb, ri, seg, color=None):
        r_in, r_out, n = RINGS[ri]
        a0, a1 = self._seg_angles(ri, seg)
        if color is None:
            v = self.blocks[ri][seg]
            if not v:
                return
            color = RING_TINT[ri] if v == 1 else TOUGH_C
        ui.arc(fb, CX, CY, r_out, r_out - r_in, a0, a1, color, 4)

    def _block_rect(self, ri, seg):
        r_in, r_out, n = RINGS[ri]
        a0, a1 = self._seg_angles(ri, seg)
        return ui.arc_bbox(CX, CY, r_out, r_out - r_in, a0, a1)

    def _core_color(self):
        if self.state == LOST:
            return ui.RED if (time.ticks_ms() // 150) & 1 else ui.WHITE
        t = time.ticks_ms() / 400
        g = int(130 + 60 * math.sin(t))
        return ui.rgb(255, g, 20)

    def _draw_core(self, fb):
        x, y, w, h = CORE_RECT
        fb.fill_rect(x, y, w, h, 0)
        fb.ellipse(CX, CY, CORE_R, CORE_R, self._core_color(), True)
        fb.ellipse(CX, CY, CORE_R - 6, CORE_R - 6, ui.rgb(255, 230, 160), True)

    def _draw_paddle(self, fb, a, color):
        ui.arc(fb, CX, CY, PAD_R_OUT, PAD_THICK, a - PAD_HW, a + PAD_HW, color)

    def _draw_hud(self, fb):
        x, y, w, h = SCORE_RECT
        fb.fill_rect(x, y, w, h, 0)
        ui.text(fb, "%d" % self.score, CX, SCORE_Y, ui.WHITE)
        x, y, w, h = LIVES_RECT
        fb.fill_rect(x, y, w, h, 0)
        for i in range(LIVES):
            c = PAD_C if i < self.lives else ui.DARK
            fb.ellipse(CX - 10 + i * 10, LIVES_Y, 3, 3, c, True)

    def _repair(self, fb, rect, bx, by):
        """Redraw static things the erase rectangle `rect` may have hit."""
        r = math.sqrt(bx * bx + by * by)
        ang = (math.atan2(by, bx) / _D2R) % 360
        reach = 8
        for ri, (r_in, r_out, n) in enumerate(RINGS):
            if r + reach < r_in or r - reach > r_out:
                continue
            span = reach / max(r, 1) / _D2R + 1
            w = 360 / n
            s0 = int((ang - span) // w)
            s1 = int((ang + span) // w)
            row = self.blocks[ri]
            for s in range(s0, s1 + 1):
                s %= n
                if row[s]:
                    self._draw_block(fb, ri, s)
        if r + reach > WALL_R - 4:
            span = reach / max(r, 1) / _D2R + 2
            ui.arc(fb, CX, CY, WALL_R, 2, ang - span, ang + span, WALL_C, 2)
        if _overlap(rect, SCORE_RECT) or _overlap(rect, LIVES_RECT):
            self._draw_hud(fb)

    # ---------- drawing ----------
    def _draw_all(self, fb):
        fb.fill(0)
        st = self.state
        if st == READY:
            self._draw_title(fb)
            return
        ui.arc(fb, CX, CY, WALL_R, 2, 0, 360, WALL_C, 4)
        for ri in range(len(RINGS)):
            for s in range(RINGS[ri][2]):
                self._draw_block(fb, ri, s)
        self._draw_core(fb)
        self._draw_paddle(fb, self.pad, PAD_C)
        if self._ball_visible():
            fb.ellipse(int(CX + self.bx), int(CY + self.by), BALL_R, BALL_R,
                       ui.WHITE, True)
        self._draw_hud(fb)
        self._draw_overlay(fb)

    def _band(self, fb, h):
        fb.fill_rect(20, CY - h // 2, 200, h, 0)

    def _draw_title(self, fb):
        ui.arc(fb, CX, CY, WALL_R, 2, 0, 360, WALL_C, 4)
        for ri in range(len(RINGS)):
            n = RINGS[ri][2]
            for s in range(0, n, 2):
                self._draw_block(fb, ri, s, RING_TINT[ri])
        self._band(fb, 70)
        ui.text(fb, "CORE", CX, CY - 22, COLOR, 3)
        ui.text(fb, "DEFENDER", CX, CY + 2, COLOR, 2)
        ui.text(fb, "best %d   click: start" % self._best(), CX, CY + 24,
                ui.GREY)

    def _draw_overlay(self, fb):
        st = self.state
        if st == PAUSED:
            self._band(fb, 24)
            ui.text(fb, "PAUSED", CX, CY, ui.WHITE, 2)
        elif st == CLEAR:
            self._band(fb, 40)
            ui.text(fb, "LEVEL %d" % self.level, CX, CY - 8, ui.GREEN, 2)
            ui.text(fb, "CLEAR!", CX, CY + 10, ui.GREEN, 2)
        elif st == OVER:
            self._band(fb, 60)
            ui.text(fb, "GAME OVER", CX, CY - 18, ui.RED, 2)
            ui.text(fb, "score %d  level %d" % (self.score, self.level),
                    CX, CY + 2, ui.WHITE)
            if self.new_best:
                ui.text(fb, "NEW BEST!", CX, CY + 18, ui.YELLOW)
            else:
                ui.text(fb, "best %d   click: again" % self._best(),
                        CX, CY + 18, ui.GREY)

    def render(self, display):
        fb = display.fb
        if self._full:
            self._full = False
            self._hits = []
            self._hud_dirty = False
            self._draw_all(fb)
            display.show()
            self._prev_ball = (self._ball_rect() if self._ball_visible()
                               else None)
            self._prev_ball_pos = (self.bx, self.by)
            self._prev_pad = self.pad
            return
        st = self.state
        if st in (READY, PAUSED, CLEAR, OVER):
            return

        pushes = []
        # 1. erase the old ball
        if self._prev_ball is not None:
            x, y, w, h = self._prev_ball
            fb.fill_rect(x, y, w, h, 0)
            pushes.append(self._prev_ball)
        # 2. blocks hit this frame (erase, or redraw with fewer hits)
        for ri, seg in self._hits:
            if self.blocks[ri][seg]:
                self._draw_block(fb, ri, seg)
            else:
                self._draw_block(fb, ri, seg, 0)
            pushes.append(self._block_rect(ri, seg))
        self._hits = []
        # 3. paddle moved: erase the old one
        if self.pad != self._prev_pad:
            self._draw_paddle(fb, self._prev_pad, 0)
            pushes.append(self._pad_rect(self._prev_pad))
            pushes.append(self._pad_rect(self.pad))
            self._prev_pad = self.pad
        # 4. repair what the ball erase touched, then core, paddle, ball
        if self._prev_ball is not None:
            px, py = self._prev_ball_pos
            self._repair(fb, self._prev_ball, px, py)
        if self._hud_dirty:
            self._hud_dirty = False
            self._draw_hud(fb)
            pushes.append(SCORE_RECT)
            pushes.append(LIVES_RECT)
        self._draw_core(fb)
        pushes.append(CORE_RECT)
        self._draw_paddle(fb, self.pad, PAD_C)
        if self._ball_visible():
            fb.ellipse(int(CX + self.bx), int(CY + self.by), BALL_R, BALL_R,
                       ui.WHITE, True)
            self._prev_ball = self._ball_rect()
            self._prev_ball_pos = (self.bx, self.by)
            pushes.append(self._prev_ball)
        else:
            self._prev_ball = None
        for r in pushes:
            display.show_rect(r[0], r[1], r[2], r[3])
