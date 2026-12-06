"""Phase 12b: Asteroid Ring - your ship sits in the centre, rocks drift in
from the edge of the round screen.

Rotate = aim the ship (AIM_STEP degrees per click, clockwise = clockwise)
Click = start / fire (up to MAX_SHOTS shots on screen) / resume / again
Long press = back to the Games ring (the game pauses)

Rocks come in from the edge aimed roughly at the ship. A big rock hit
splits into 2 medium ones, a medium into 2 small, a small one is gone
(more points for smaller rocks). Rocks that drift off the screen are gone
too. A wave ends when the screen is clear; each wave has one more big rock
(up to MAX_BIG) and is a little faster. A rock hitting the ship costs a
life: a shockwave clears the rocks close by and the ship is safe for a
moment. An extra life every LIFE_EVERY waves. Best score is saved.

Rendering: each frame erases every moving thing's old rectangle, draws
them all again and pushes only those rectangles (plus the HUD when it was
touched or changed).
"""

import math
import random
from array import array
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons

CX = ui.CX
CY = ui.CY
D2R = ui.D2R

NAME = "Asteroid Ring"
COLOR = ui.rgb(170, 140, 255)

AIM_STEP = 10                 # degrees per knob click
SHIP_R = 10                   # tip distance from the centre
SHIP_HIT = 6                  # ship radius for collisions
SHOT_SPEED = 180.0            # px/s
MAX_SHOTS = 4
SHOT_MAX_R = 121                    # shots vanish past this radius
SPAWN_R = 128                 # rocks appear just off the screen...
GONE_R = 136                  # ...and are gone past this, moving out
AIM_SPREAD = 30               # px: rocks aim this close to the ship

# rock sizes: radius, speed x, points
SIZES = ((12, 1.0, 20), (8, 1.3, 50), (5, 1.6, 100))
ROCK_SPEED = 22.0             # px/s, big rock on wave 1
WAVE_SPEEDUP = 1.08           # x per wave...
SPEED_MAX = 2.5               # ...up to this x
SPLIT_DEG = 35                # pieces fly off this far either side
FIRST_BIG, MAX_BIG = 2, 6
SPAWN_GAP_MS = 1500           # between the big rocks of a wave
WAVE_PAUSE_MS = 2000          # banner before the next wave
LIVES = 3
MAX_LIVES = 5
LIFE_EVERY = 5                # waves cleared for an extra life
SAFE_MS = 2000                # after a hit: the ship can't be hit
SHOCK_R = 50                  # after a hit: rocks this close are cleared
SUBSTEPS = 2

SHIP_COLOR = ui.CYAN
SHOT_COLOR = ui.YELLOW
ROCK_COLORS = (ui.rgb(200, 170, 130), ui.rgb(220, 150, 100),
               ui.rgb(240, 120, 80))
SHOCK_COLOR = ui.rgb(80, 160, 255)

SCORE_Y = 16
LIVES_Y = 224
SCORE_RECT = (CX - 40, SCORE_Y - 5, 80, 10)
LIVES_RECT = (CX - 30, LIVES_Y - 6, 60, 12)
BANNER_Y = CY - 40
BANNER_RECT = (CX - 64, BANNER_Y - 8, 128, 16)
SHIP_RECT = (CX - SHIP_R - 2, CY - SHIP_R - 2, SHIP_R * 2 + 5,
             SHIP_R * 2 + 5)

READY, PLAY, PAUSED, OVER = range(4)


def _overlap(a, b):
    return (a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and
            a[1] < b[1] + b[3] and b[1] < a[1] + a[3])


def _rock_outline(radius):
    """A lumpy 8-corner outline of radius ~r (x, y pairs)."""
    points = array("h", [0] * 16)
    for corner in range(8):
        angle = (corner * 45 + random.randint(-12, 12)) * D2R
        dist = radius * (0.75 + random.random() * 0.3)
        points[2 * corner] = int(math.cos(angle) * dist + 0.5)
        points[2 * corner + 1] = int(math.sin(angle) * dist + 0.5)
    return points


class Rock:
    """One rock: position (from the centre), velocity, size 0-2."""

    def __init__(self, x, y, vel_x, vel_y, size):
        self.x, self.y, self.vel_x, self.vel_y = x, y, vel_x, vel_y
        self.size = size
        self.radius = SIZES[size][0]
        self.outline = _rock_outline(self.radius)

    def rect(self):
        half = self.radius + 1
        return (int(CX + self.x) - half, int(CY + self.y) - half,
                2 * half + 2, 2 * half + 2)


class AsteroidsApp(App):
    """Asteroid Ring: aim with the knob, click to fire."""

    name = NAME
    color = COLOR
    icon = staticmethod(icons.rock)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._ship_poly = array("h", [0] * 6)
        self.aim = 270                # degrees: up
        self._reset()
        self.state = READY

    def _reset(self):
        self.score = 0
        self.lives = LIVES
        self.wave = 0
        self.rocks = []
        self.shots = []               # [x, y, vel_x, vel_y]
        self.to_spawn = 0
        self.spawn_ms = 0
        self.wave_ms = 0              # banner time left (0 = none)
        self.safe_ms = 0
        self.shock_ms = 0
        self.new_best = False
        self._prev_rects = []               # rectangles drawn last frame
        self._hud_key = None
        self._needs_full_redraw = True

    # ---------- game state ----------
    def _best_score(self):
        return self.ctx.settings.get("asteroid_best") or 0

    def _new_game(self):
        self._reset()
        self.state = PLAY
        self._next_wave()

    def _next_wave(self):
        self.wave += 1
        self.to_spawn = min(MAX_BIG, FIRST_BIG + self.wave - 1)
        self.spawn_ms = 0
        self.wave_ms = WAVE_PAUSE_MS
        self._needs_full_redraw = True

    def _rock_speed(self):
        return ROCK_SPEED * min(SPEED_MAX, WAVE_SPEEDUP ** (self.wave - 1))

    def _spawn(self):
        """A big rock from the edge, aimed close to the ship."""
        angle = random.random() * 360 * D2R
        x, y = math.cos(angle) * SPAWN_R, math.sin(angle) * SPAWN_R
        target_x = (random.random() * 2 - 1) * AIM_SPREAD
        target_y = (random.random() * 2 - 1) * AIM_SPREAD
        dx, dy = target_x - x, target_y - y
        dist = math.sqrt(dx * dx + dy * dy)
        speed = self._rock_speed()
        self.rocks.append(Rock(x, y, dx / dist * speed, dy / dist * speed, 0))

    def _fire(self):
        if len(self.shots) >= MAX_SHOTS:
            return
        angle = self.aim * D2R
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        self.shots.append([cos_a * SHIP_R, sin_a * SHIP_R,
                           cos_a * SHOT_SPEED, sin_a * SHOT_SPEED])

    def _rock_hit(self, rock):
        """A shot hit `rock`: points, and it splits (or is gone)."""
        self.rocks.remove(rock)
        self.score += SIZES[rock.size][2]
        if rock.size < 2:
            speed = math.sqrt(rock.vel_x ** 2 + rock.vel_y ** 2)
            speed *= SIZES[rock.size + 1][1] / SIZES[rock.size][1]
            base = math.atan2(rock.vel_y, rock.vel_x)
            for side in (-1, 1):
                angle = base + side * SPLIT_DEG * D2R
                self.rocks.append(Rock(rock.x, rock.y, math.cos(angle) * speed,
                                       math.sin(angle) * speed, rock.size + 1))

    def _ship_hit(self, rock):
        self.lives -= 1
        self.safe_ms = SAFE_MS
        self.shock_ms = 300
        self.rocks = [other for other in self.rocks
                      if other.x * other.x + other.y * other.y >
                      SHOCK_R * SHOCK_R]
        self._needs_full_redraw = True
        if self.lives <= 0:
            self._game_over()

    def _game_over(self):
        self.state = OVER
        if self.score > self._best_score():
            self.new_best = True
            self.ctx.settings.set("asteroid_best", self.score)
            self.ctx.settings.save()
        self._needs_full_redraw = True

    # ---------- input ----------
    def enter(self):
        if self.state == PLAY:
            self.state = PAUSED
        self._needs_full_redraw = True

    def on_event(self, evt, val):
        state = self.state
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if state == PLAY:
                self.aim = (self.aim + val * AIM_STEP) % 360
        elif evt == CLICK:
            if state == READY or state == OVER:
                self._new_game()
            elif state == PLAY:
                self._fire()
            elif state == PAUSED:
                self.state = PLAY
                self._needs_full_redraw = True

    # ---------- simulation ----------
    def update(self, dt):
        if self.state != PLAY:
            return
        if dt > 50:
            dt = 50
        if self.wave_ms > 0:
            self.wave_ms -= dt
            if self.wave_ms <= 0:
                self._needs_full_redraw = True         # the banner goes
        elif self.to_spawn:
            self.spawn_ms -= dt
            if self.spawn_ms <= 0:
                self._spawn()
                self.to_spawn -= 1
                self.spawn_ms = SPAWN_GAP_MS
        if self.safe_ms > 0:
            self.safe_ms -= dt
        if self.shock_ms > 0:
            self.shock_ms -= dt
            if self.shock_ms <= 0:
                self._needs_full_redraw = True
        step_s = dt / 1000 / SUBSTEPS
        for _ in range(SUBSTEPS):
            self._step(step_s)
            if self.state != PLAY:
                return
        if (not self.rocks and not self.to_spawn and self.wave_ms <= 0):
            if self.wave % LIFE_EVERY == 0:
                self.lives = min(MAX_LIVES, self.lives + 1)
            self._next_wave()

    def _step(self, step_s):
        for shot in self.shots:
            shot[0] += shot[2] * step_s
            shot[1] += shot[3] * step_s
        self.shots = [shot for shot in self.shots
                      if shot[0] * shot[0] + shot[1] * shot[1] <
                      SHOT_MAX_R * SHOT_MAX_R]
        for rock in self.rocks:
            rock.x += rock.vel_x * step_s
            rock.y += rock.vel_y * step_s
        self.rocks = [rock for rock in self.rocks
                      if rock.x * rock.x + rock.y * rock.y < GONE_R * GONE_R or
                      rock.x * rock.vel_x + rock.y * rock.vel_y < 0]
        for shot in self.shots[:]:
            for rock in self.rocks:
                dx, dy = shot[0] - rock.x, shot[1] - rock.y
                if dx * dx + dy * dy <= (rock.radius + 1) ** 2:
                    self.shots.remove(shot)
                    self._rock_hit(rock)
                    break
        if self.safe_ms <= 0:
            for rock in self.rocks:
                reach = rock.radius + SHIP_HIT
                if rock.x * rock.x + rock.y * rock.y <= reach * reach:
                    self._ship_hit(rock)
                    return

    # ---------- drawing ----------
    def _draw_ship(self, fb):
        if self.safe_ms > 0 and (self.safe_ms // 120) % 2:
            return                       # blinking while safe
        angle = self.aim * D2R
        poly = self._ship_poly
        corners = ((SHIP_R, 0), (8, 140), (8, -140))   # (distance, degrees)
        for i, (dist, offset) in enumerate(corners):
            corner_angle = angle + offset * D2R
            poly[2 * i] = int(CX + math.cos(corner_angle) * dist + 0.5)
            poly[2 * i + 1] = int(CY + math.sin(corner_angle) * dist + 0.5)
        fb.poly(0, 0, poly, SHIP_COLOR, True)

    def _draw_rock(self, fb, rock):
        fb.poly(int(CX + rock.x), int(CY + rock.y), rock.outline,
                ROCK_COLORS[rock.size], False)

    def _shot_rect(self, shot):
        return (int(CX + shot[0]) - 2, int(CY + shot[1]) - 2, 5, 5)

    def _draw_shot(self, fb, shot):
        fb.fill_rect(int(CX + shot[0]) - 1, int(CY + shot[1]) - 1, 3, 3,
                     SHOT_COLOR)

    def _hud_values(self):
        return (self.score, self.lives)

    def _draw_hud(self, fb):
        x, y, w, h = SCORE_RECT
        fb.fill_rect(x, y, w, h, 0)
        ui.text(fb, "%d" % self.score, CX, SCORE_Y, ui.WHITE)
        x, y, w, h = LIVES_RECT
        fb.fill_rect(x, y, w, h, 0)
        lives = self.lives
        for life in range(lives):
            life_x = CX - (lives - 1) * 6 + life * 12
            fb.fill_rect(life_x - 1, LIVES_Y - 4, 3, 8, SHIP_COLOR)
            fb.fill_rect(life_x - 4, LIVES_Y + 1, 9, 3, SHIP_COLOR)

    def _draw_band(self, fb, height):
        fb.fill_rect(20, CY - height // 2, 200, height, 0)

    def _draw_all(self, fb):
        fb.fill(0)
        state = self.state
        for rock in self.rocks:
            self._draw_rock(fb, rock)
        if state == READY:
            self._draw_band(fb, 70)
            ui.text(fb, "ASTEROID", CX, CY - 22, COLOR, 2)
            ui.text(fb, "RING", CX, CY - 2, COLOR, 2)
            ui.text(fb, "best %d" % self._best_score(), CX, CY + 16, ui.GREY)
            ui.text(fb, "turn: aim  click: fire", CX, CY + 40, ui.GREY)
            ui.text(fb, "click: start", CX, CY + 54, ui.GREY)
            return
        self._hud_key = self._hud_values()
        self._draw_hud(fb)
        if self.shock_ms > 0:
            ui.circle(fb, CX, CY, SHOCK_R, SHOCK_COLOR, False)
        if state == OVER:
            self._draw_band(fb, 60)
            ui.text(fb, "GAME OVER", CX, CY - 18, ui.RED, 2)
            ui.text(fb, "score %d  wave %d" % (self.score, self.wave),
                    CX, CY + 2, ui.WHITE)
            if self.new_best:
                ui.text(fb, "NEW BEST!", CX, CY + 18, ui.YELLOW)
            else:
                ui.text(fb, "best %d   click: again" % self._best_score(),
                        CX, CY + 18, ui.GREY)
            return
        for shot in self.shots:
            self._draw_shot(fb, shot)
        self._draw_ship(fb)
        if state == PAUSED:
            self._draw_band(fb, 40)
            ui.text(fb, "PAUSED", CX, CY - 6, ui.WHITE, 2)
            ui.text(fb, "click: resume", CX, CY + 12, ui.GREY)
        elif self.wave_ms > 0:
            self._draw_banner(fb)

    def _draw_banner(self, fb):
        ui.text(fb, "WAVE %d" % self.wave, CX, BANNER_Y, ui.WHITE, 2)

    def _current_rects(self):
        rects = [rock.rect() for rock in self.rocks]
        rects += [self._shot_rect(shot) for shot in self.shots]
        rects.append(SHIP_RECT)
        return rects

    def render(self, display):
        fb = display.fb
        if self._needs_full_redraw:
            self._needs_full_redraw = False
            self._draw_all(fb)
            display.show()
            self._prev_rects = self._current_rects()
            return
        if self.state != PLAY:
            return
        old_rects = self._prev_rects
        for x, y, w, h in old_rects:          # 1. erase everything that moves
            fb.fill_rect(x, y, w, h, 0)
        key = self._hud_values()
        hud_changed = key != self._hud_key or any(
            _overlap(rect, SCORE_RECT) or _overlap(rect, LIVES_RECT)
            for rect in old_rects)
        if hud_changed:                 # 2. the HUD, if touched / changed
            self._hud_key = key
            self._draw_hud(fb)
        if self.wave_ms > 0:            # (under the rocks, like the HUD)
            self._draw_banner(fb)
        for rock in self.rocks:            # 3. draw it all again
            self._draw_rock(fb, rock)
        for shot in self.shots:
            self._draw_shot(fb, shot)
        self._draw_ship(fb)
        new_rects = self._current_rects()
        for x, y, w, h in old_rects + new_rects:   # 4. push only those
            display.show_rect(x, y, w, h)
        if hud_changed:
            for rect in (SCORE_RECT, LIVES_RECT):
                display.show_rect(rect[0], rect[1], rect[2], rect[3])
        if self.wave_ms > 0:
            display.show_rect(*BANNER_RECT)
        self._prev_rects = new_rects
