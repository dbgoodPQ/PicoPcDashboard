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
EDGE = 121                    # shots vanish past this radius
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

SHIP_C = ui.CYAN
SHOT_C = ui.YELLOW
ROCK_C = (ui.rgb(200, 170, 130), ui.rgb(220, 150, 100), ui.rgb(240, 120, 80))
SHOCK_C = ui.rgb(80, 160, 255)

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


def _shape(r):
    """A lumpy 8-corner outline of radius ~r (x, y pairs)."""
    pts = array("h", [0] * 16)
    for k in range(8):
        a = (k * 45 + random.randint(-12, 12)) * D2R
        d = r * (0.75 + random.random() * 0.3)
        pts[2 * k] = int(math.cos(a) * d + 0.5)
        pts[2 * k + 1] = int(math.sin(a) * d + 0.5)
    return pts


class Rock:
    """One rock: position (from the centre), velocity, size 0-2."""

    def __init__(self, x, y, vx, vy, size):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.size = size
        self.r = SIZES[size][0]
        self.pts = _shape(self.r)

    def rect(self):
        r = self.r + 1
        return (int(CX + self.x) - r, int(CY + self.y) - r,
                2 * r + 2, 2 * r + 2)


class AsteroidsApp(App):
    """Asteroid Ring: aim with the knob, click to fire."""

    name = NAME
    color = COLOR
    icon = staticmethod(icons.rock)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._ship = array("h", [0] * 6)
        self.aim = 270                # degrees: up
        self._clear()
        self.state = READY

    def _clear(self):
        self.score = 0
        self.lives = LIVES
        self.wave = 0
        self.rocks = []
        self.shots = []               # [x, y, vx, vy]
        self.to_spawn = 0
        self.spawn_ms = 0
        self.wave_ms = 0              # banner time left (0 = none)
        self.safe_ms = 0
        self.shock_ms = 0
        self.new_best = False
        self._prev = []               # rectangles drawn last frame
        self._hud_key = None
        self._full = True

    # ---------- game state ----------
    def _best(self):
        return self.ctx.settings.get("asteroid_best") or 0

    def _new_game(self):
        self._clear()
        self.state = PLAY
        self._next_wave()

    def _next_wave(self):
        self.wave += 1
        self.to_spawn = min(MAX_BIG, FIRST_BIG + self.wave - 1)
        self.spawn_ms = 0
        self.wave_ms = WAVE_PAUSE_MS
        self._full = True

    def _speed(self):
        return ROCK_SPEED * min(SPEED_MAX, WAVE_SPEEDUP ** (self.wave - 1))

    def _spawn(self):
        """A big rock from the edge, aimed close to the ship."""
        a = random.random() * 360 * D2R
        x, y = math.cos(a) * SPAWN_R, math.sin(a) * SPAWN_R
        tx = (random.random() * 2 - 1) * AIM_SPREAD
        ty = (random.random() * 2 - 1) * AIM_SPREAD
        dx, dy = tx - x, ty - y
        d = math.sqrt(dx * dx + dy * dy)
        sp = self._speed()
        self.rocks.append(Rock(x, y, dx / d * sp, dy / d * sp, 0))

    def _fire(self):
        if len(self.shots) >= MAX_SHOTS:
            return
        a = self.aim * D2R
        c, s = math.cos(a), math.sin(a)
        self.shots.append([c * SHIP_R, s * SHIP_R,
                           c * SHOT_SPEED, s * SHOT_SPEED])

    def _hit(self, rock):
        """A shot hit `rock`: points, and it splits (or is gone)."""
        self.rocks.remove(rock)
        self.score += SIZES[rock.size][2]
        if rock.size < 2:
            sp = math.sqrt(rock.vx ** 2 + rock.vy ** 2)
            sp *= SIZES[rock.size + 1][1] / SIZES[rock.size][1]
            base = math.atan2(rock.vy, rock.vx)
            for side in (-1, 1):
                a = base + side * SPLIT_DEG * D2R
                self.rocks.append(Rock(rock.x, rock.y, math.cos(a) * sp,
                                       math.sin(a) * sp, rock.size + 1))

    def _ship_hit(self, rock):
        self.lives -= 1
        self.safe_ms = SAFE_MS
        self.shock_ms = 300
        self.rocks = [r for r in self.rocks
                      if r.x * r.x + r.y * r.y > SHOCK_R * SHOCK_R]
        self._full = True
        if self.lives <= 0:
            self._game_over()

    def _game_over(self):
        self.state = OVER
        if self.score > self._best():
            self.new_best = True
            self.ctx.settings.set("asteroid_best", self.score)
            self.ctx.settings.save()
        self._full = True

    # ---------- input ----------
    def enter(self):
        if self.state == PLAY:
            self.state = PAUSED
        self._full = True

    def on_event(self, evt, val):
        st = self.state
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if st == PLAY:
                self.aim = (self.aim + val * AIM_STEP) % 360
        elif evt == CLICK:
            if st == READY or st == OVER:
                self._new_game()
            elif st == PLAY:
                self._fire()
            elif st == PAUSED:
                self.state = PLAY
                self._full = True

    # ---------- simulation ----------
    def update(self, dt):
        if self.state != PLAY:
            return
        if dt > 50:
            dt = 50
        if self.wave_ms > 0:
            self.wave_ms -= dt
            if self.wave_ms <= 0:
                self._full = True         # the banner goes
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
                self._full = True
        h = dt / 1000 / SUBSTEPS
        for _ in range(SUBSTEPS):
            self._step(h)
            if self.state != PLAY:
                return
        if (not self.rocks and not self.to_spawn and self.wave_ms <= 0):
            if self.wave % LIFE_EVERY == 0:
                self.lives = min(MAX_LIVES, self.lives + 1)
            self._next_wave()

    def _step(self, h):
        for s in self.shots:
            s[0] += s[2] * h
            s[1] += s[3] * h
        self.shots = [s for s in self.shots
                      if s[0] * s[0] + s[1] * s[1] < EDGE * EDGE]
        for r in self.rocks:
            r.x += r.vx * h
            r.y += r.vy * h
        self.rocks = [r for r in self.rocks
                      if r.x * r.x + r.y * r.y < GONE_R * GONE_R or
                      r.x * r.vx + r.y * r.vy < 0]
        for s in self.shots[:]:
            for r in self.rocks:
                dx, dy = s[0] - r.x, s[1] - r.y
                if dx * dx + dy * dy <= (r.r + 1) ** 2:
                    self.shots.remove(s)
                    self._hit(r)
                    break
        if self.safe_ms <= 0:
            for r in self.rocks:
                d = r.r + SHIP_HIT
                if r.x * r.x + r.y * r.y <= d * d:
                    self._ship_hit(r)
                    return

    # ---------- drawing ----------
    def _draw_ship(self, fb):
        if self.safe_ms > 0 and (self.safe_ms // 120) % 2:
            return                       # blinking while safe
        a = self.aim * D2R
        q = self._ship
        for k, (d, da) in enumerate(((SHIP_R, 0), (8, 140), (8, -140))):
            b = a + da * D2R
            q[2 * k] = int(CX + math.cos(b) * d + 0.5)
            q[2 * k + 1] = int(CY + math.sin(b) * d + 0.5)
        fb.poly(0, 0, q, SHIP_C, True)

    def _draw_rock(self, fb, r):
        fb.poly(int(CX + r.x), int(CY + r.y), r.pts, ROCK_C[r.size], False)

    def _shot_rect(self, s):
        return (int(CX + s[0]) - 2, int(CY + s[1]) - 2, 5, 5)

    def _draw_shot(self, fb, s):
        fb.fill_rect(int(CX + s[0]) - 1, int(CY + s[1]) - 1, 3, 3, SHOT_C)

    def _hud(self):
        return (self.score, self.lives)

    def _draw_hud(self, fb):
        x, y, w, h = SCORE_RECT
        fb.fill_rect(x, y, w, h, 0)
        ui.text(fb, "%d" % self.score, CX, SCORE_Y, ui.WHITE)
        x, y, w, h = LIVES_RECT
        fb.fill_rect(x, y, w, h, 0)
        n = self.lives
        for k in range(n):
            lx = CX - (n - 1) * 6 + k * 12
            fb.fill_rect(lx - 1, LIVES_Y - 4, 3, 8, SHIP_C)
            fb.fill_rect(lx - 4, LIVES_Y + 1, 9, 3, SHIP_C)

    def _band(self, fb, h):
        fb.fill_rect(20, CY - h // 2, 200, h, 0)

    def _draw_all(self, fb):
        fb.fill(0)
        st = self.state
        for r in self.rocks:
            self._draw_rock(fb, r)
        if st == READY:
            self._band(fb, 70)
            ui.text(fb, "ASTEROID", CX, CY - 22, COLOR, 2)
            ui.text(fb, "RING", CX, CY - 2, COLOR, 2)
            ui.text(fb, "best %d" % self._best(), CX, CY + 16, ui.GREY)
            ui.text(fb, "turn: aim  click: fire", CX, CY + 40, ui.GREY)
            ui.text(fb, "click: start", CX, CY + 54, ui.GREY)
            return
        self._hud_key = self._hud()
        self._draw_hud(fb)
        if self.shock_ms > 0:
            ui.circle(fb, CX, CY, SHOCK_R, SHOCK_C, False)
        if st == OVER:
            self._band(fb, 60)
            ui.text(fb, "GAME OVER", CX, CY - 18, ui.RED, 2)
            ui.text(fb, "score %d  wave %d" % (self.score, self.wave),
                    CX, CY + 2, ui.WHITE)
            if self.new_best:
                ui.text(fb, "NEW BEST!", CX, CY + 18, ui.YELLOW)
            else:
                ui.text(fb, "best %d   click: again" % self._best(),
                        CX, CY + 18, ui.GREY)
            return
        for s in self.shots:
            self._draw_shot(fb, s)
        self._draw_ship(fb)
        if st == PAUSED:
            self._band(fb, 40)
            ui.text(fb, "PAUSED", CX, CY - 6, ui.WHITE, 2)
            ui.text(fb, "click: resume", CX, CY + 12, ui.GREY)
        elif self.wave_ms > 0:
            self._draw_banner(fb)

    def _draw_banner(self, fb):
        ui.text(fb, "WAVE %d" % self.wave, CX, BANNER_Y, ui.WHITE, 2)

    def _now_rects(self):
        out = [r.rect() for r in self.rocks]
        out += [self._shot_rect(s) for s in self.shots]
        out.append(SHIP_RECT)
        return out

    def render(self, display):
        fb = display.fb
        if self._full:
            self._full = False
            self._draw_all(fb)
            display.show()
            self._prev = self._now_rects()
            return
        if self.state != PLAY:
            return
        old = self._prev
        for x, y, w, h in old:          # 1. erase everything that moves
            fb.fill_rect(x, y, w, h, 0)
        key = self._hud()
        hud = key != self._hud_key or any(
            _overlap(r, SCORE_RECT) or _overlap(r, LIVES_RECT)
            for r in old)
        if hud:                         # 2. the HUD, if touched / changed
            self._hud_key = key
            self._draw_hud(fb)
        if self.wave_ms > 0:            # (under the rocks, like the HUD)
            self._draw_banner(fb)
        for r in self.rocks:            # 3. draw it all again
            self._draw_rock(fb, r)
        for s in self.shots:
            self._draw_shot(fb, s)
        self._draw_ship(fb)
        new = self._now_rects()
        for x, y, w, h in old + new:    # 4. push only those rectangles
            display.show_rect(x, y, w, h)
        if hud:
            for r in (SCORE_RECT, LIVES_RECT):
                display.show_rect(r[0], r[1], r[2], r[3])
        if self.wave_ms > 0:
            display.show_rect(*BANNER_RECT)
        self._prev = new
