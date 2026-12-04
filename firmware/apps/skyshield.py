"""Phase 12c: Sky Shield - defend 4 domed cities from falling missiles.

Rotate = move the crosshair: it runs along ARCS arcs around the launcher
         (big = high, small = just above the cities): clockwise = right,
         counter-clockwise = left along the arc. Past either end the
         crosshair steps down to the middle of the next arc (past an end
         of the lowest arc: back up to the top arc). Faint dots show the
         arc you are on; each wave starts in the middle of the top arc.
Click  = start / fire an interceptor at the crosshair / resume / again
Long press = back to the Games ring (the game pauses)

Missiles fall from the top edge toward a city or your launcher (in the
middle of the ground), leaving a trail. An interceptor flies from the
launcher to the crosshair and bursts there; a missile head inside a burst
is destroyed and bursts too (smaller), which can catch others: each link
of a chain scores more (25, 50, 75...). AMMO interceptors per wave, at
most MAX_LIVE flying or bursting at once. From wave SPLIT_WAVE some
missiles split in the air. Each city and the launcher start with a
shield (once per game) that takes the first hit; the next hit damages a
city (it still stands), the one after destroys it. A damaged launcher
still fires; every hit after that puts it out for LAUNCHER_DOWN_MS (it
keeps its ammo). Every BONUS_CITY points (at the end of a wave) a
destroyed city is rebuilt (with a shield), else a damaged one repaired,
else a shield given back. At most 3 + wave missiles (up to MAX_AIR) fall
at once; the rest wait. End of wave bonus: unused interceptors, intact
and damaged cities. All cities destroyed = game over. Best score is
saved.

Rendering: the frame is drawn whole into the framebuffer (cheap), but only
the rectangles that changed are pushed to the screen.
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

NAME = "Sky Shield"
COLOR = ui.rgb(80, 200, 255)

GROUND_Y = 196                # top of the ground strip
CITY_X = (52, 84, 156, 188)
CITY_RX, CITY_RY = 9, 7       # dome
SHIELD_RX, SHIELD_RY = 13, 11  # a city's shield dome
LSHIELD_RX, LSHIELD_RY = 13, 17  # the launcher's
LAUNCH_X = CX
LAUNCH_TOP = GROUND_Y - 9     # interceptors leave from here

ARCS = (140, 105, 70, 35)     # crosshair arcs: radius around the launcher
ARC_GAP = 10                  # px between crosshair spots (one knob click)
SKY_R = 112                   # spots stay this close to the screen centre
ARC_LOW = GROUND_Y - 8        # ...and above this
GUIDE_C = ui.rgb(40, 70, 40)

SHOT_SPEED = 200.0            # px/s
AMMO = 15
MAX_LIVE = 3                  # interceptors flying or bursting at once
# burst: radius, grow / hold / shrink (s); chain bursts are smaller
BURST = (20, 0.4, 0.2, 0.4)
CHAIN_BURST = (12, 0.2, 0.1, 0.2)
GROUND_BURST = (12, 0.15, 0.1, 0.35)    # a missile hitting the ground
POINTS = 25                   # x (link in the chain)
LAUNCHER_P = 0.125            # chance a missile goes for the launcher
LAUNCHER_DOWN_MS = 5000       # a hit launcher can't fire for this long

MISSILE_SPEED = 16.0          # px/s on wave 1
WAVE_SPEEDUP = 1.08
SPEED_MAX = 3.0
FIRST_MISSILES, MORE_MISSILES, MAX_MISSILES = 8, 2, 20
SPAWN_MS = 1600               # average gap between missiles (wave 1)
MAX_AIR = 8                   # missiles falling at once: 3 + wave, at most
SPLIT_WAVE = 4
SPLIT_P = 0.25                # chance a missile splits
SPLIT_Y0, SPLIT_Y1 = 60, 95   # ...somewhere in this height band
WAVE_END_MS = 2500            # bonus banner
OVER_DELAY_MS = 1500
AMMO_BONUS, CITY_BONUS, DAMAGED_BONUS = 5, 100, 50
INTACT, DAMAGED, GONE = 2, 1, 0   # a city's state
BONUS_CITY = 8000

SKY_TRAIL_C = ui.rgb(255, 90, 60)
HEAD_C = ui.WHITE
SHOT_TRAIL_C = ui.rgb(60, 120, 255)
BURST_C = (ui.WHITE, ui.YELLOW, ui.ORANGE)
GROUND_C = ui.rgb(90, 70, 40)
CITY_C = ui.rgb(80, 200, 255)
CITY_DMG_C = ui.rgb(40, 100, 130)
SHIELD_C = ui.rgb(170, 230, 255)
RUBBLE_C = ui.rgb(70, 60, 55)
LAUNCH_C = ui.rgb(230, 190, 60)   # amber: not a city
LAUNCH_DMG_C = ui.rgb(140, 110, 40)
CROSS_C = ui.GREEN

SCORE_Y = 18
SCORE_RECT = (CX - 40, SCORE_Y - 5, 80, 10)
AMMO_Y = GROUND_Y + 9
AMMO_RECT = (CX - 23, AMMO_Y - 1, 46, 7)
BANNER_RECT = (30, CY - 30, 180, 44)
PUSH_FULL = 30000             # px: pushing more than this = whole screen

READY, PLAY, PAUSED, WAVE_END, OVER = range(5)


class Missile:
    def __init__(self, sx, sy, tx, ty, speed, target):
        self.sx, self.sy = int(sx), int(sy)      # the trail starts here
        self.x, self.y = float(sx), float(sy)
        d = math.sqrt((tx - sx) ** 2 + (ty - sy) ** 2)
        self.vx, self.vy = (tx - sx) / d * speed, (ty - sy) / d * speed
        self.ty = ty
        self.target = target          # city 0-3, or -1 = the launcher
        self.split_y = None
        self.px, self.py = self.x, self.y   # drawn last frame


class Shot:
    def __init__(self, tx, ty):
        self.x, self.y = float(LAUNCH_X), float(LAUNCH_TOP)
        self.tx, self.ty = tx, ty
        d = math.sqrt((tx - self.x) ** 2 + (ty - self.y) ** 2)
        self.left = d / SHOT_SPEED            # s of flight left
        self.vx = (tx - self.x) / d * SHOT_SPEED
        self.vy = (ty - self.y) / d * SHOT_SPEED
        self.px, self.py = self.x, self.y


class Burst:
    def __init__(self, x, y, spec, chain, harmful=True):
        self.x, self.y = x, y
        self.rmax, self.grow, self.hold, self.shrink = spec
        self.t = 0.0
        self.chain = chain            # 0 = your interceptor's burst
        self.harmful = harmful
        self.pr = 0                   # radius drawn last frame

    def r(self):
        t = self.t
        if t < self.grow:
            return self.rmax * t / self.grow
        t -= self.grow
        if t < self.hold:
            return self.rmax
        t -= self.hold
        return max(0.0, self.rmax * (1 - t / self.shrink))

    def done(self):
        return self.t >= self.grow + self.hold + self.shrink


def _arcs():
    """The crosshair spots: per arc, (x, y) from left to right."""
    out = []
    for r in ARCS:
        step = ARC_GAP / r                     # radians per spot
        pts = []
        a = math.pi                            # left, over the top, right
        while a <= 2 * math.pi:
            x = LAUNCH_X + math.cos(a) * r
            y = LAUNCH_TOP + math.sin(a) * r
            if (y <= ARC_LOW and
                    (x - CX) ** 2 + (y - CY) ** 2 <= SKY_R * SKY_R):
                pts.append((int(x + 0.5), int(y + 0.5)))
            a += step
        out.append(pts)
    return out


def _rect(x0, y0, x1, y1, m=2):
    """The rectangle around two points, m px more on each side."""
    x, y = int(min(x0, x1)) - m, int(min(y0, y1)) - m
    return (x, y, int(max(x0, x1)) - x + m + 1, int(max(y0, y1)) - y + m + 1)


class SkyShieldApp(App):
    """Sky Shield: aim along the arc, click to fire."""

    name = NAME
    color = COLOR
    icon = staticmethod(icons.shield)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._launcher = array("h", (-9, 9, -6, 4, 6, 4, 9, 9))  # base
        self.arcs = _arcs()
        self.rung = 0                 # which arc (0 = the biggest)
        self.spot = len(self.arcs[0]) // 2
        self._clear()
        self.state = READY

    def _clear(self):
        self.score = 0
        self.wave = 0
        self.cities = [INTACT] * len(CITY_X)   # 0 (GONE) = falsy
        self.shields = [True] * len(CITY_X)    # once per game
        self.launch_shield = True
        self.launch_damaged = False
        self.next_city = BONUS_CITY
        self.missiles = []
        self.shots = []
        self.bursts = []
        self.ammo = AMMO
        self.launcher_ok = True
        self.down_ms = 0
        self.to_spawn = 0
        self.spawn_ms = 0
        self.timer = 0
        self.bonus = (0, 0)
        self.new_best = False
        self._dirty = []
        self._prev_cross = None
        self._hud_key = None
        self._full = True

    # ---------- game state ----------
    def _best(self):
        return self.ctx.settings.get("skyshield_best") or 0

    def _new_game(self):
        self._clear()
        self.state = PLAY
        self._next_wave()

    def _next_wave(self):
        self.wave += 1
        self.to_spawn = min(MAX_MISSILES, FIRST_MISSILES +
                            MORE_MISSILES * (self.wave - 1))
        self.spawn_ms = 1000
        self.ammo = AMMO
        self.launcher_ok = True
        self.down_ms = 0
        self.rung = 0                 # the crosshair: top arc, middle
        self.spot = len(self.arcs[0]) // 2
        self.state = PLAY
        self._full = True

    def _max_air(self):
        return min(MAX_AIR, 3 + self.wave)

    def _speed_x(self):
        return min(SPEED_MAX, WAVE_SPEEDUP ** (self.wave - 1))

    def _pick_target(self):
        """A city still standing, now and then the launcher."""
        ts = [i for i in range(len(CITY_X)) if self.cities[i]]
        if not ts or random.random() < LAUNCHER_P:
            return -1
        return ts[random.randint(0, len(ts) - 1)]

    def _target_xy(self, t):
        return (CITY_X[t] if t >= 0 else LAUNCH_X), GROUND_Y

    def _spawn(self, x=None, y=None):
        """A missile from the top edge (or from x, y: a split)."""
        if x is None:
            a = random.uniform(215, 325) * D2R
            x, y = CX + math.cos(a) * 116, CY + math.sin(a) * 116
        t = self._pick_target()
        tx, ty = self._target_xy(t)
        m = Missile(x, y, tx + random.uniform(-3, 3), ty,
                    MISSILE_SPEED * self._speed_x(), t)
        self.missiles.append(m)
        return m

    def _crosshair(self):
        return self.arcs[self.rung][self.spot]

    def _move(self, step):
        """One knob click: step 1 = clockwise (right), -1 = left. Past an
        end: down to the middle of the next arc (the lowest arc wraps to
        the top one)."""
        s = self.spot + step
        if 0 <= s < len(self.arcs[self.rung]):
            self.spot = s
            return
        self.rung = (self.rung + 1) % len(self.arcs)
        self.spot = len(self.arcs[self.rung]) // 2
        self._full = True                       # (the guide dots move)

    def _fire(self):
        if (not self.launcher_ok or self.ammo <= 0 or
                len(self.shots) + sum(1 for b in self.bursts
                                      if b.chain == 0 and b.harmful)
                >= MAX_LIVE):
            return
        self.ammo -= 1
        self.shots.append(Shot(*self._crosshair()))
        self._dirty.append(AMMO_RECT)

    def _impact(self, m):
        """Missile m reached the ground."""
        self.missiles.remove(m)
        self._dirty.append(_rect(m.sx, m.sy, m.x, m.y))
        self.bursts.append(Burst(m.x, GROUND_Y - 2, GROUND_BURST, 0, False))
        if m.target >= 0:
            self._hit_city(m.target)
        elif self.launcher_ok:
            self._hit_launcher()

    def _hit_city(self, i):
        """Shield first, then damaged, then gone."""
        if not self.cities[i]:
            return
        if self.shields[i]:
            self.shields[i] = False
        elif self.cities[i] == INTACT:
            self.cities[i] = DAMAGED
        else:
            self.cities[i] = GONE
            if not any(self.cities):
                self.state = OVER
                self.timer = OVER_DELAY_MS
        self._dirty.append(self._city_rect(i))

    def _hit_launcher(self):
        """Shield first, then damaged (still fires), then out for
        LAUNCHER_DOWN_MS at every hit."""
        if self.launch_shield:
            self.launch_shield = False
        elif not self.launch_damaged:
            self.launch_damaged = True
        else:
            self.launcher_ok = False
            self.down_ms = LAUNCHER_DOWN_MS
            self._dirty.append(AMMO_RECT)
        self._dirty.append(self._launch_rect())

    def _standing(self):
        return sum(1 for c in self.cities if c)

    def _kill(self, m, chain):
        self.missiles.remove(m)
        self._dirty.append(_rect(m.sx, m.sy, m.x, m.y))
        self.score += POINTS * (chain + 1)
        self.bursts.append(Burst(m.x, m.y, CHAIN_BURST, chain + 1))

    def _end_wave(self):
        a = self.ammo if self.launcher_ok else 0
        self.bonus = (a * AMMO_BONUS,
                      sum(CITY_BONUS if s == INTACT else
                          DAMAGED_BONUS if s == DAMAGED else 0
                          for s in self.cities))
        self.score += self.bonus[0] + self.bonus[1]
        while self.score >= self.next_city:
            self.next_city += BONUS_CITY
            self._bonus_city()
        self.state = WAVE_END
        self.timer = WAVE_END_MS
        self._full = True

    def _bonus_city(self):
        """Rebuild a destroyed city (with a shield), else repair a damaged
        one, else give a shield back."""
        cs = self.cities
        if GONE in cs:
            i = cs.index(GONE)
            cs[i] = INTACT
            self.shields[i] = True
        elif DAMAGED in cs:
            cs[cs.index(DAMAGED)] = INTACT
        elif not all(self.shields):
            self.shields[self.shields.index(False)] = True

    def _game_over(self):
        self.state = OVER
        self.timer = 0
        if self.score > self._best():
            self.new_best = True
            self.ctx.settings.set("skyshield_best", self.score)
            self.ctx.settings.save()
        self._full = True

    # ---------- input ----------
    def enter(self):
        if self.state in (PLAY, WAVE_END):
            self._resume = self.state
            self.state = PAUSED
        self._full = True

    def on_event(self, evt, val):
        st = self.state
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if st == PLAY or st == WAVE_END:
                for _ in range(abs(val)):
                    self._move(1 if val > 0 else -1)
        elif evt == CLICK:
            if st == READY or (st == OVER and self.timer <= 0):
                self._new_game()
            elif st == PLAY:
                self._fire()
            elif st == PAUSED:
                self.state = getattr(self, "_resume", PLAY)
                self._full = True

    # ---------- simulation ----------
    def update(self, dt):
        st = self.state
        if dt > 50:
            dt = 50
        if st == WAVE_END:
            self.timer -= dt
            if self.timer <= 0:
                self._next_wave()
            return
        if st == OVER:
            if self.timer > 0:          # (the last hit plays out)
                self.timer -= dt
                self._step(dt / 1000)
                if self.timer <= 0:
                    self._game_over()
            return
        if st != PLAY:
            return
        if not self.launcher_ok:
            self.down_ms -= dt
            if self.down_ms <= 0:         # repaired
                self.launcher_ok = True
                self._dirty.append(AMMO_RECT)
                self._dirty.append(self._launch_rect())
        if self.to_spawn:
            self.spawn_ms -= dt
            room = self._max_air() - len(self.missiles)
            if self.spawn_ms <= 0 and room > 0:
                n = 2 if self.to_spawn > 1 and random.random() < 0.25 else 1
                for _ in range(min(n, room)):
                    m = self._spawn()
                    self.to_spawn -= 1
                    if (self.wave >= SPLIT_WAVE and
                            random.random() < SPLIT_P):
                        m.split_y = random.uniform(SPLIT_Y0, SPLIT_Y1)
                self.spawn_ms = (SPAWN_MS / self._speed_x() *
                                 random.uniform(0.6, 1.4))
        self._step(dt / 1000)
        if (self.state == PLAY and not self.to_spawn and
                not self.missiles and not self.shots and not self.bursts):
            self._end_wave()

    def _step(self, h):
        for s in self.shots[:]:
            s.left -= h
            if s.left <= 0:
                self.shots.remove(s)
                self._dirty.append(_rect(LAUNCH_X, LAUNCH_TOP, s.x, s.y))
                self.bursts.append(Burst(s.tx, s.ty, BURST, 0))
            else:
                s.x += s.vx * h
                s.y += s.vy * h
        for m in self.missiles[:]:
            m.x += m.vx * h
            m.y += m.vy * h
            if m.split_y is not None and m.y >= m.split_y:
                m.split_y = None
                for _ in range(3 if self.wave >= 2 * SPLIT_WAVE else 2):
                    self._spawn(m.x, m.y)
            if m.y >= m.ty:
                self._impact(m)
        for b in self.bursts[:]:
            b.t += h
            if b.done():
                self.bursts.remove(b)
                r = int(b.pr) + 3     # (clear what it drew last)
                self._dirty.append((int(b.x) - r, int(b.y) - r,
                                    2 * r + 1, 2 * r + 1))
                continue
            if not b.harmful:
                continue
            r = b.r()
            for m in self.missiles[:]:
                dx, dy = m.x - b.x, m.y - b.y
                if dx * dx + dy * dy <= r * r:
                    self._kill(m, b.chain)

    # ---------- drawing ----------
    def _city_rect(self, i):
        return (CITY_X[i] - SHIELD_RX - 1, GROUND_Y - SHIELD_RY - 2,
                2 * SHIELD_RX + 3, SHIELD_RY + 3)

    def _launch_rect(self):
        return (LAUNCH_X - LSHIELD_RX - 1, GROUND_Y - LSHIELD_RY - 2,
                2 * LSHIELD_RX + 3, LSHIELD_RY + 3)

    def _draw_ground(self, fb):
        fb.fill_rect(0, GROUND_Y, 240, 240 - GROUND_Y, GROUND_C)
        for i, x in enumerate(CITY_X):
            s = self.cities[i]
            if s == INTACT:
                fb.ellipse(x, GROUND_Y, CITY_RX, CITY_RY, CITY_C, True, 3)
                fb.fill_rect(x - 2, GROUND_Y - 4, 2, 2, 0)   # windows
                fb.fill_rect(x + 2, GROUND_Y - 4, 2, 2, 0)
            elif s == DAMAGED:              # lower, darker, no windows
                fb.ellipse(x, GROUND_Y, CITY_RX, CITY_RY // 2, CITY_DMG_C,
                           True, 3)
            else:
                fb.fill_rect(x - 6, GROUND_Y - 3, 12, 3, RUBBLE_C)
            if s and self.shields[i]:
                fb.ellipse(x, GROUND_Y, SHIELD_RX, SHIELD_RY, SHIELD_C,
                           False, 3)
        c = LAUNCH_DMG_C if self.launch_damaged else LAUNCH_C
        fb.poly(LAUNCH_X, LAUNCH_TOP, self._launcher,
                c if self.launcher_ok else RUBBLE_C, True)
        if self.launcher_ok:              # a turret with its barrel up
            fb.fill_rect(LAUNCH_X - 3, LAUNCH_TOP + 1, 7, 4, c)
            if self.launch_damaged:       # (a short one)
                fb.fill_rect(LAUNCH_X - 1, LAUNCH_TOP - 2, 3, 3, c)
            else:
                fb.fill_rect(LAUNCH_X - 1, LAUNCH_TOP - 5, 3, 6, c)
        if self.launch_shield:
            fb.ellipse(LAUNCH_X, GROUND_Y, LSHIELD_RX, LSHIELD_RY, SHIELD_C,
                       False, 3)
        if self.launcher_ok:
            for k in range(self.ammo):
                fb.fill_rect(CX - 22 + k * 3, AMMO_Y, 2, 5, ui.WHITE)

    def _draw_cross(self, fb):
        x, y = self._crosshair()
        x, y = int(x + 0.5), int(y + 0.5)
        fb.hline(x - 5, y, 4, CROSS_C)
        fb.hline(x + 2, y, 4, CROSS_C)
        fb.vline(x, y - 5, 4, CROSS_C)
        fb.vline(x, y + 2, 4, CROSS_C)
        return (x - 6, y - 6, 13, 13)

    def _draw_hud(self, fb):
        ui.text(fb, "%d" % self.score, CX, SCORE_Y, ui.WHITE)

    def _draw_scene(self, fb):
        """Everything in play (whole frame)."""
        fb.fill(0)
        if self.state in (PLAY, WAVE_END, PAUSED):
            for x, y in self.arcs[self.rung]:  # guide: the arc you are on
                fb.pixel(x, y, GUIDE_C)
        for m in self.missiles:
            fb.line(m.sx, m.sy, int(m.x), int(m.y), SKY_TRAIL_C)
        for s in self.shots:
            fb.line(LAUNCH_X, LAUNCH_TOP, int(s.x), int(s.y), SHOT_TRAIL_C)
        for b in self.bursts:
            r = int(b.r() + 0.5)
            if r > 0:
                c = (ui.ORANGE if not b.harmful else
                     BURST_C[min(b.chain, 2)] if (int(b.t * 20) & 1) else
                     ui.WHITE)
                fb.ellipse(int(b.x), int(b.y), r, r, c, True)
        for m in self.missiles:
            fb.fill_rect(int(m.x) - 1, int(m.y) - 1, 3, 3, HEAD_C)
        for s in self.shots:
            fb.fill_rect(int(s.x) - 1, int(s.y) - 1, 3, 3, ui.CYAN)
        self._draw_ground(fb)
        self._draw_hud(fb)

    def _band(self, fb, h):
        fb.fill_rect(20, CY - h // 2, 200, h, 0)

    def _draw_all(self, fb):
        st = self.state
        self._draw_scene(fb)
        if st == READY:
            self._band(fb, 70)
            ui.text(fb, "SKY", CX, CY - 22, COLOR, 2)
            ui.text(fb, "SHIELD", CX, CY - 2, COLOR, 2)
            ui.text(fb, "best %d" % self._best(), CX, CY + 16, ui.GREY)
            ui.text(fb, "turn: aim  click: fire", CX, CY + 40, ui.GREY)
            ui.text(fb, "click: start", CX, CY + 54, ui.GREY)
            return
        if st == OVER and self.timer <= 0:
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
        self._prev_cross = self._draw_cross(fb)
        if st == PAUSED:
            self._band(fb, 40)
            ui.text(fb, "PAUSED", CX, CY - 6, ui.WHITE, 2)
            ui.text(fb, "click: resume", CX, CY + 12, ui.GREY)
        elif st == WAVE_END:
            x, y, w, h = BANNER_RECT
            fb.fill_rect(x, y, w, h, 0)
            ui.text(fb, "WAVE %d CLEAR" % self.wave, CX, CY - 20,
                    ui.GREEN, 2)
            ui.text(fb, "ammo +%d  cities +%d" % self.bonus, CX, CY,
                    ui.WHITE)

    def _moving_rects(self):
        out = []
        for m in self.missiles:
            out.append(_rect(m.px, m.py, m.x, m.y))
            m.px, m.py = m.x, m.y
        for s in self.shots:
            out.append(_rect(s.px, s.py, s.x, s.y))
            s.px, s.py = s.x, s.y
        for b in self.bursts:
            r = int(max(b.pr, b.r())) + 2
            b.pr = b.r()
            out.append((int(b.x) - r, int(b.y) - r, 2 * r + 1, 2 * r + 1))
        return out

    def render(self, display):
        fb = display.fb
        if self._full:
            self._full = False
            self._dirty = []
            self._draw_all(fb)
            display.show()
            self._moving_rects()
            return
        if self.state not in (PLAY, OVER) or (self.state == OVER and
                                              self.timer <= 0):
            return
        self._render_play(display, fb)

    def _render_play(self, display, fb):
        self._draw_scene(fb)
        rects = self._moving_rects() + self._dirty
        self._dirty = []
        cross = self._draw_cross(fb) if self.state == PLAY else None
        if cross != self._prev_cross:
            if self._prev_cross:
                rects.append(self._prev_cross)
            if cross:
                rects.append(cross)
            self._prev_cross = cross
        key = self.score
        if key != self._hud_key:
            self._hud_key = key
            rects.append(SCORE_RECT)
        if sum(r[2] * r[3] for r in rects) > PUSH_FULL:
            display.show()
            return
        for x, y, w, h in rects:
            display.show_rect(x, y, w, h)
