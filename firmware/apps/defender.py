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
from core.ui import D2R, ang_diff, clamp

CX = ui.CX
CY = ui.CY

CORE_R = 14
PAD_R_OUT = 34
PAD_THICK = 6
PADDLE_HALF_DEG = 25                   # paddle half width, degrees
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
PADDLE_COLOR = ui.CYAN
WALL_COLOR = ui.rgb(60, 60, 60)
TOUGH_COLOR = ui.rgb(255, 80, 200)
RING_COLORS = (ui.rgb(60, 140, 255), ui.rgb(40, 200, 170),
               ui.rgb(140, 110, 255))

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
    pattern = (level - 1) % 5
    rows = []
    for ring, (_, _, count) in enumerate(RINGS):
        row = bytearray(count)
        for seg in range(count):
            if pattern == 0:
                hits = 1 if ring == 1 else 0
            elif pattern == 1:
                hits = 1 if ring < 2 else 0
            elif pattern == 2:
                hits = 0 if seg % 3 == 0 else 1
            elif pattern == 3:
                hits = 2 if ring == 2 else 1
            else:
                hits = 2 if (seg + ring) % 2 == 0 else 1
            row[seg] = hits
        rows.append(row)
    return rows


class DefenderApp(App):
    """Core Defender: keep the ball off the core with a paddle on the ring."""

    name = "Defender"
    color = COLOR
    icon = staticmethod(icons.defender)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._needs_full_redraw = True
        self.state = READY
        self.score = 0
        self.lives = LIVES
        self.level = 1
        self.paddle_angle = 90.0
        self.blocks = _pattern(1)
        self._reset_ball()
        self.new_best = False
        self._prev_ball_rect = None
        self._prev_paddle_angle = None
        self._hits = []        # (ring, seg) changed this frame
        self._hud_dirty = False
        self._state_timer = 0

    # ---------- game state ----------
    def _best_score(self):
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
        self._needs_full_redraw = True

    def _reset_ball(self):
        self.ball_x = self.ball_y = 0.0
        self.ball_vel_x = self.ball_vel_y = 0.0
        self._stick_ball()

    def _stick_ball(self):
        radius = R_PAD_HIT + 1
        self.ball_x = math.cos(self.paddle_angle * D2R) * radius
        self.ball_y = math.sin(self.paddle_angle * D2R) * radius

    def _ball_speed(self):
        loop, pattern = divmod(self.level - 1, 5)
        speed = (SPEED_BASE + SPEED_PER_LEVEL * pattern) * (SPEED_LOOP ** loop)
        return min(SPEED_MAX, speed)

    def _launch(self):
        spread = (random.random() * 2 - 1) * LAUNCH_SPREAD
        angle = (self.paddle_angle + spread) * D2R
        speed = self._ball_speed()
        self.ball_vel_x = math.cos(angle) * speed
        self.ball_vel_y = math.sin(angle) * speed
        self.state = PLAY

    # ---------- input ----------
    def enter(self):
        if self.state == PLAY or self.state == SERVE:
            self._resume_state = self.state
            self.state = PAUSED
        self._needs_full_redraw = True

    def on_event(self, evt, val):
        state = self.state
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if state == SERVE or state == PLAY:
                self.paddle_angle = (self.paddle_angle + val * PAD_STEP) % 360
                if state == SERVE:
                    self._stick_ball()
        elif evt == CLICK:
            if state == READY:
                self._new_game()
            elif state == SERVE:
                self._launch()
            elif state == PLAY:
                self._resume_state = PLAY
                self.state = PAUSED
                self._needs_full_redraw = True
            elif state == PAUSED:
                self.state = getattr(self, "_resume_state", PLAY)
                self._needs_full_redraw = True
            elif state == OVER:
                self._new_game()

    # ---------- simulation ----------
    def update(self, dt):
        if dt > 50:
            dt = 50
        state = self.state
        if state == LOST or state == CLEAR:
            self._state_timer -= dt
            if self._state_timer <= 0:
                if state == CLEAR:
                    self.level += 1
                    self.lives = min(LIVES, self.lives + 1)
                    self._start_level()
                elif self.lives <= 0:
                    self._game_over()
                else:
                    self._serve()
            return
        if state != PLAY:
            return
        step_s = dt / 1000 / SUBSTEPS
        for _ in range(SUBSTEPS):
            if not self._step(step_s):
                return

    def _step(self, step_s):
        prev_x, prev_y = self.ball_x, self.ball_y
        self.ball_x += self.ball_vel_x * step_s
        self.ball_y += self.ball_vel_y * step_s
        x, y = self.ball_x, self.ball_y
        radius = math.sqrt(x * x + y * y)
        if radius < 0.001:
            radius = 0.001
        norm_x, norm_y = x / radius, y / radius
        # radial speed (+ = outward)
        vel_radial = self.ball_vel_x * norm_x + self.ball_vel_y * norm_y

        # core
        if radius <= R_CORE_HIT:
            self._lose_life()
            return False

        # paddle: a solid band - any overlap while the ball moves inward
        # bounces it, so swinging the paddle onto a passing ball works too
        if vel_radial < 0 and R_PAD_IN_HIT <= radius <= R_PAD_HIT:
            angle = math.atan2(y, x) / D2R
            from_centre = ang_diff(angle, self.paddle_angle)
            if abs(from_centre) <= PADDLE_HALF_DEG + BALL_R / radius / D2R:
                hit_pos = clamp(from_centre / PADDLE_HALF_DEG, -1.0, 1.0)
                bounce = (angle + hit_pos * BOUNCE_SPREAD) * D2R
                speed = math.sqrt(self.ball_vel_x * self.ball_vel_x +
                                  self.ball_vel_y * self.ball_vel_y)
                self.ball_vel_x = math.cos(bounce) * speed
                self.ball_vel_y = math.sin(bounce) * speed
                scale = (R_PAD_HIT + 0.5) / radius
                self.ball_x *= scale
                self.ball_y *= scale
                return True

        # wall
        if vel_radial > 0 and radius >= R_WALL_HIT:
            self.ball_vel_x -= 2 * vel_radial * norm_x
            self.ball_vel_y -= 2 * vel_radial * norm_y
            return True

        # blocks
        angle = (math.atan2(y, x) / D2R) % 360
        prev_radius = math.sqrt(prev_x * prev_x + prev_y * prev_y)
        for ring, (r_in, r_out, count) in enumerate(RINGS):
            band_in, band_out = r_in - BALL_R, r_out + BALL_R
            if radius < band_in or radius > band_out:
                continue
            seg = int(angle * count / 360) % count
            row = self.blocks[ring]
            if not row[seg]:
                continue
            # hit: bounce off the inner/outer face, or off the side
            if prev_radius < band_in or prev_radius > band_out:
                self.ball_vel_x -= 2 * vel_radial * norm_x
                self.ball_vel_y -= 2 * vel_radial * norm_y
            else:
                vel_tangent_x = self.ball_vel_x - vel_radial * norm_x
                vel_tangent_y = self.ball_vel_y - vel_radial * norm_y
                self.ball_vel_x -= 2 * vel_tangent_x
                self.ball_vel_y -= 2 * vel_tangent_y
            self.ball_x, self.ball_y = prev_x, prev_y
            row[seg] -= 1
            self._hits.append((ring, seg))
            self.score += POINTS_PER_HIT   # tough blocks take 2 hits = 20
            self._hud_dirty = True
            if not any(any(ring_blocks) for ring_blocks in self.blocks):
                self.state = CLEAR
                self._state_timer = CLEAR_MS
                self._needs_full_redraw = True
                return False
            return True
        return True

    def _lose_life(self):
        self.lives -= 1
        self.state = LOST
        self._state_timer = LOST_MS
        self._hud_dirty = True

    def _game_over(self):
        self.state = OVER
        if self.score > self._best_score():
            self.new_best = True
            self.ctx.settings.set("defender_best", self.score)
            self.ctx.settings.save()
        self._needs_full_redraw = True

    # ---------- drawing helpers ----------
    def _ball_rect(self):
        x = int(CX + self.ball_x)
        y = int(CY + self.ball_y)
        return (x - BALL_R - 2, y - BALL_R - 2, BALL_R * 2 + 5, BALL_R * 2 + 5)

    def _draw_ball(self, fb):
        fb.ellipse(int(CX + self.ball_x), int(CY + self.ball_y), BALL_R,
                   BALL_R, ui.WHITE, True)

    def _ball_visible(self):
        return self.state in (SERVE, PLAY, PAUSED)

    def _paddle_rect(self, angle):
        return ui.arc_bbox(CX, CY, PAD_R_OUT, PAD_THICK,
                           angle - PADDLE_HALF_DEG, angle + PADDLE_HALF_DEG)

    def _seg_angles(self, ring, seg):
        count = RINGS[ring][2]
        width = 360 / count
        return seg * width + 1, (seg + 1) * width - 1

    def _draw_block(self, fb, ring, seg, color=None):
        r_in, r_out, count = RINGS[ring]
        a0, a1 = self._seg_angles(ring, seg)
        if color is None:
            hits = self.blocks[ring][seg]
            if not hits:
                return
            color = RING_COLORS[ring] if hits == 1 else TOUGH_COLOR
        ui.arc(fb, CX, CY, r_out, r_out - r_in, a0, a1, color, 4)

    def _block_rect(self, ring, seg):
        r_in, r_out, count = RINGS[ring]
        a0, a1 = self._seg_angles(ring, seg)
        return ui.arc_bbox(CX, CY, r_out, r_out - r_in, a0, a1)

    def _core_color(self):
        if self.state == LOST:
            return ui.RED if (time.ticks_ms() // 150) & 1 else ui.WHITE
        phase = time.ticks_ms() / 400
        green = int(130 + 60 * math.sin(phase))
        return ui.rgb(255, green, 20)

    def _draw_core(self, fb):
        x, y, w, h = CORE_RECT
        fb.fill_rect(x, y, w, h, 0)
        fb.ellipse(CX, CY, CORE_R, CORE_R, self._core_color(), True)
        fb.ellipse(CX, CY, CORE_R - 6, CORE_R - 6, ui.rgb(255, 230, 160), True)

    def _draw_paddle(self, fb, angle, color):
        ui.arc(fb, CX, CY, PAD_R_OUT, PAD_THICK, angle - PADDLE_HALF_DEG,
               angle + PADDLE_HALF_DEG, color)

    def _draw_hud(self, fb):
        x, y, w, h = SCORE_RECT
        fb.fill_rect(x, y, w, h, 0)
        ui.text(fb, "%d" % self.score, CX, SCORE_Y, ui.WHITE)
        x, y, w, h = LIVES_RECT
        fb.fill_rect(x, y, w, h, 0)
        for i in range(LIVES):
            color = PADDLE_COLOR if i < self.lives else ui.DARK
            fb.ellipse(CX - 10 + i * 10, LIVES_Y, 3, 3, color, True)

    def _repair(self, fb, rect, ball_x, ball_y):
        """Redraw static things the erase rectangle `rect` may have hit."""
        radius = math.sqrt(ball_x * ball_x + ball_y * ball_y)
        angle = (math.atan2(ball_y, ball_x) / D2R) % 360
        reach = 8
        for ring, (r_in, r_out, count) in enumerate(RINGS):
            if radius + reach < r_in or radius - reach > r_out:
                continue
            span = reach / max(radius, 1) / D2R + 1
            width = 360 / count
            first_seg = int((angle - span) // width)
            last_seg = int((angle + span) // width)
            row = self.blocks[ring]
            for seg in range(first_seg, last_seg + 1):
                seg %= count
                if row[seg]:
                    self._draw_block(fb, ring, seg)
        if radius + reach > WALL_R - 4:
            span = reach / max(radius, 1) / D2R + 2
            ui.arc(fb, CX, CY, WALL_R, 2, angle - span, angle + span,
                   WALL_COLOR, 2)
        if _overlap(rect, SCORE_RECT) or _overlap(rect, LIVES_RECT):
            self._draw_hud(fb)

    # ---------- drawing ----------
    def _draw_all(self, fb):
        fb.fill(0)
        state = self.state
        if state == READY:
            self._draw_title(fb)
            return
        ui.arc(fb, CX, CY, WALL_R, 2, 0, 360, WALL_COLOR, 4)
        for ring in range(len(RINGS)):
            for seg in range(RINGS[ring][2]):
                self._draw_block(fb, ring, seg)
        self._draw_core(fb)
        self._draw_paddle(fb, self.paddle_angle, PADDLE_COLOR)
        if self._ball_visible():
            self._draw_ball(fb)
        self._draw_hud(fb)
        self._draw_overlay(fb)

    def _draw_band(self, fb, height):
        fb.fill_rect(20, CY - height // 2, 200, height, 0)

    def _draw_title(self, fb):
        ui.arc(fb, CX, CY, WALL_R, 2, 0, 360, WALL_COLOR, 4)
        for ring in range(len(RINGS)):
            count = RINGS[ring][2]
            for seg in range(0, count, 2):
                self._draw_block(fb, ring, seg, RING_COLORS[ring])
        self._draw_band(fb, 70)
        ui.text(fb, "CORE", CX, CY - 22, COLOR, 3)
        ui.text(fb, "DEFENDER", CX, CY + 2, COLOR, 2)
        ui.text(fb, "best %d   click: start" % self._best_score(), CX, CY + 24,
                ui.GREY)

    def _draw_overlay(self, fb):
        state = self.state
        if state == PAUSED:
            self._draw_band(fb, 24)
            ui.text(fb, "PAUSED", CX, CY, ui.WHITE, 2)
        elif state == CLEAR:
            self._draw_band(fb, 40)
            ui.text(fb, "LEVEL %d" % self.level, CX, CY - 8, ui.GREEN, 2)
            ui.text(fb, "CLEAR!", CX, CY + 10, ui.GREEN, 2)
        elif state == OVER:
            self._draw_band(fb, 60)
            ui.text(fb, "GAME OVER", CX, CY - 18, ui.RED, 2)
            ui.text(fb, "score %d  level %d" % (self.score, self.level),
                    CX, CY + 2, ui.WHITE)
            if self.new_best:
                ui.text(fb, "NEW BEST!", CX, CY + 18, ui.YELLOW)
            else:
                ui.text(fb, "best %d   click: again" % self._best_score(),
                        CX, CY + 18, ui.GREY)

    def render(self, display):
        fb = display.fb
        if self._needs_full_redraw:
            self._needs_full_redraw = False
            self._hits = []
            self._hud_dirty = False
            self._draw_all(fb)
            display.show()
            self._prev_ball_rect = (self._ball_rect()
                                    if self._ball_visible() else None)
            self._prev_ball_pos = (self.ball_x, self.ball_y)
            self._prev_paddle_angle = self.paddle_angle
            return
        state = self.state
        if state in (READY, PAUSED, CLEAR, OVER):
            return

        pushes = []
        # 1. erase the old ball
        if self._prev_ball_rect is not None:
            x, y, w, h = self._prev_ball_rect
            fb.fill_rect(x, y, w, h, 0)
            pushes.append(self._prev_ball_rect)
        # 2. blocks hit this frame (erase, or redraw with fewer hits)
        for ring, seg in self._hits:
            if self.blocks[ring][seg]:
                self._draw_block(fb, ring, seg)
            else:
                self._draw_block(fb, ring, seg, 0)
            pushes.append(self._block_rect(ring, seg))
        self._hits = []
        # 3. paddle moved: erase the old one
        if self.paddle_angle != self._prev_paddle_angle:
            self._draw_paddle(fb, self._prev_paddle_angle, 0)
            pushes.append(self._paddle_rect(self._prev_paddle_angle))
            pushes.append(self._paddle_rect(self.paddle_angle))
            self._prev_paddle_angle = self.paddle_angle
        # 4. repair what the ball erase touched, then core, paddle, ball
        if self._prev_ball_rect is not None:
            prev_x, prev_y = self._prev_ball_pos
            self._repair(fb, self._prev_ball_rect, prev_x, prev_y)
        if self._hud_dirty:
            self._hud_dirty = False
            self._draw_hud(fb)
            pushes.append(SCORE_RECT)
            pushes.append(LIVES_RECT)
        self._draw_core(fb)
        pushes.append(CORE_RECT)
        self._draw_paddle(fb, self.paddle_angle, PADDLE_COLOR)
        if self._ball_visible():
            self._draw_ball(fb)
            self._prev_ball_rect = self._ball_rect()
            self._prev_ball_pos = (self.ball_x, self.ball_y)
            pushes.append(self._prev_ball_rect)
        else:
            self._prev_ball_rect = None
        for rect in pushes:
            display.show_rect(rect[0], rect[1], rect[2], rect[3])
