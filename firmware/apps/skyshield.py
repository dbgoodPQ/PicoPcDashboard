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
LAUNCHER_SHIELD_RX, LAUNCHER_SHIELD_RY = 13, 17  # the launcher's
LAUNCH_X = CX
LAUNCH_TOP = GROUND_Y - 9     # interceptors leave from here

ARCS = (140, 105, 70, 35)     # crosshair arcs: radius around the launcher
ARC_GAP = 10                  # px between crosshair spots (one knob click)
SKY_R = 112                   # spots stay this close to the screen centre
ARC_LOW = GROUND_Y - 8        # ...and above this
GUIDE_COLOR = ui.rgb(40, 70, 40)

SHOT_SPEED = 200.0            # px/s
AMMO = 15
MAX_LIVE = 3                  # interceptors flying or bursting at once
# burst: radius, grow / hold / shrink (s); chain bursts are smaller
BURST = (20, 0.4, 0.2, 0.4)
CHAIN_BURST = (12, 0.2, 0.1, 0.2)
GROUND_BURST = (12, 0.15, 0.1, 0.35)    # a missile hitting the ground
POINTS = 25                   # x (link in the chain)
LAUNCHER_CHANCE = 0.125            # chance a missile goes for the launcher
LAUNCHER_DOWN_MS = 5000       # a hit launcher can't fire for this long

MISSILE_SPEED = 16.0          # px/s on wave 1
WAVE_SPEEDUP = 1.08
SPEED_MAX = 3.0
FIRST_MISSILES, MORE_MISSILES, MAX_MISSILES = 8, 2, 20
SPAWN_MS = 1600               # average gap between missiles (wave 1)
MAX_AIR = 8                   # missiles falling at once: 3 + wave, at most
SPLIT_WAVE = 4
SPLIT_CHANCE = 0.25                # chance a missile splits
SPLIT_Y_MIN, SPLIT_Y_MAX = 60, 95   # ...somewhere in this height band
WAVE_END_MS = 2500            # bonus banner
OVER_DELAY_MS = 1500
AMMO_BONUS, CITY_BONUS, DAMAGED_BONUS = 5, 100, 50
INTACT, DAMAGED, GONE = 2, 1, 0   # a city's state
BONUS_CITY = 8000

MISSILE_TRAIL_COLOR = ui.rgb(255, 90, 60)
MISSILE_HEAD_COLOR = ui.WHITE
SHOT_TRAIL_COLOR = ui.rgb(60, 120, 255)
BURST_COLORS = (ui.WHITE, ui.YELLOW, ui.ORANGE)
GROUND_COLOR = ui.rgb(90, 70, 40)
CITY_COLOR = ui.rgb(80, 200, 255)
CITY_DAMAGED_COLOR = ui.rgb(40, 100, 130)
SHIELD_COLOR = ui.rgb(170, 230, 255)
RUBBLE_COLOR = ui.rgb(70, 60, 55)
LAUNCHER_COLOR = ui.rgb(230, 190, 60)   # amber: not a city
LAUNCHER_DAMAGED_COLOR = ui.rgb(140, 110, 40)
CROSSHAIR_COLOR = ui.GREEN

SCORE_Y = 18
SCORE_RECT = (CX - 40, SCORE_Y - 5, 80, 10)
AMMO_Y = GROUND_Y + 9
AMMO_RECT = (CX - 23, AMMO_Y - 1, 46, 7)
BANNER_RECT = (30, CY - 30, 180, 44)
PUSH_FULL = 30000             # px: pushing more than this = whole screen

READY, PLAY, PAUSED, WAVE_END, OVER = range(5)


class Missile:
    def __init__(self, start_x, start_y, target_x, target_y, speed, target):
        # the trail starts here
        self.start_x, self.start_y = int(start_x), int(start_y)
        self.x, self.y = float(start_x), float(start_y)
        dist = math.sqrt((target_x - start_x) ** 2 + (target_y - start_y) ** 2)
        self.vel_x = (target_x - start_x) / dist * speed
        self.vel_y = (target_y - start_y) / dist * speed
        self.target_y = target_y
        self.target = target          # city 0-3, or -1 = the launcher
        self.split_y = None
        self.drawn_x, self.drawn_y = self.x, self.y   # drawn last frame


class Shot:
    def __init__(self, target_x, target_y):
        self.x, self.y = float(LAUNCH_X), float(LAUNCH_TOP)
        self.target_x, self.target_y = target_x, target_y
        dist = math.sqrt((target_x - self.x) ** 2 + (target_y - self.y) ** 2)
        self.flight_left = dist / SHOT_SPEED            # s of flight left
        self.vel_x = (target_x - self.x) / dist * SHOT_SPEED
        self.vel_y = (target_y - self.y) / dist * SHOT_SPEED
        self.drawn_x, self.drawn_y = self.x, self.y


class Burst:
    def __init__(self, x, y, spec, chain, harmful=True):
        self.x, self.y = x, y
        self.max_r, self.grow, self.hold, self.shrink = spec
        self.age = 0.0
        self.chain = chain            # 0 = your interceptor's burst
        self.harmful = harmful
        self.drawn_r = 0                   # radius drawn last frame

    def radius(self):
        elapsed = self.age
        if elapsed < self.grow:
            return self.max_r * elapsed / self.grow
        elapsed -= self.grow
        if elapsed < self.hold:
            return self.max_r
        elapsed -= self.hold
        return max(0.0, self.max_r * (1 - elapsed / self.shrink))

    def done(self):
        return self.age >= self.grow + self.hold + self.shrink


def _arcs():
    """The crosshair spots: per arc, (x, y) from left to right."""
    arcs = []
    for radius in ARCS:
        step = ARC_GAP / radius                     # radians per spot
        spots = []
        angle = math.pi                            # left, over the top, right
        while angle <= 2 * math.pi:
            x = LAUNCH_X + math.cos(angle) * radius
            y = LAUNCH_TOP + math.sin(angle) * radius
            if (y <= ARC_LOW and
                    (x - CX) ** 2 + (y - CY) ** 2 <= SKY_R * SKY_R):
                spots.append((int(x + 0.5), int(y + 0.5)))
            angle += step
        arcs.append(spots)
    return arcs


def _rect_around(x0, y0, x1, y1, margin=2):
    """The rectangle around two points, margin px more on each side."""
    x, y = int(min(x0, x1)) - margin, int(min(y0, y1)) - margin
    return (x, y, int(max(x0, x1)) - x + margin + 1,
            int(max(y0, y1)) - y + margin + 1)


class SkyShieldApp(App):
    """Sky Shield: aim along the arc, click to fire."""

    name = NAME
    color = COLOR
    icon = staticmethod(icons.shield)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._launcher_poly = array("h", (-9, 9, -6, 4, 6, 4, 9, 9))  # base
        self.arcs = _arcs()
        self.arc_index = 0                 # which arc (0 = the biggest)
        self.spot = len(self.arcs[0]) // 2
        self._reset()
        self.state = READY

    def _reset(self):
        self.score = 0
        self.wave = 0
        self.cities = [INTACT] * len(CITY_X)   # 0 (GONE) = falsy
        self.shields = [True] * len(CITY_X)    # once per game
        self.launcher_shield = True
        self.launcher_damaged = False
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
        self._prev_crosshair = None
        self._hud_key = None
        self._needs_full_redraw = True

    # ---------- game state ----------
    def _best_score(self):
        return self.ctx.settings.get("skyshield_best") or 0

    def _new_game(self):
        self._reset()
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
        self.arc_index = 0                 # the crosshair: top arc, middle
        self.spot = len(self.arcs[0]) // 2
        self.state = PLAY
        self._needs_full_redraw = True

    def _max_air(self):
        return min(MAX_AIR, 3 + self.wave)

    def _speed_factor(self):
        return min(SPEED_MAX, WAVE_SPEEDUP ** (self.wave - 1))

    def _pick_target(self):
        """A city still standing, now and then the launcher."""
        standing = [city for city in range(len(CITY_X)) if self.cities[city]]
        if not standing or random.random() < LAUNCHER_CHANCE:
            return -1
        return standing[random.randint(0, len(standing) - 1)]

    def _target_xy(self, target):
        return (CITY_X[target] if target >= 0 else LAUNCH_X), GROUND_Y

    def _spawn(self, x=None, y=None):
        """A missile from the top edge (or from x, y: a split)."""
        if x is None:
            angle = random.uniform(215, 325) * D2R
            x, y = CX + math.cos(angle) * 116, CY + math.sin(angle) * 116
        target = self._pick_target()
        target_x, target_y = self._target_xy(target)
        missile = Missile(x, y, target_x + random.uniform(-3, 3), target_y,
                          MISSILE_SPEED * self._speed_factor(), target)
        self.missiles.append(missile)
        return missile

    def _crosshair(self):
        return self.arcs[self.arc_index][self.spot]

    def _move(self, step):
        """One knob click: step 1 = clockwise (right), -1 = left. Past an
        end: down to the middle of the next arc (the lowest arc wraps to
        the top one)."""
        spot = self.spot + step
        if 0 <= spot < len(self.arcs[self.arc_index]):
            self.spot = spot
            return
        self.arc_index = (self.arc_index + 1) % len(self.arcs)
        self.spot = len(self.arcs[self.arc_index]) // 2
        self._needs_full_redraw = True               # (the guide dots move)

    def _fire(self):
        if (not self.launcher_ok or self.ammo <= 0 or
                len(self.shots) + sum(1 for burst in self.bursts
                                      if burst.chain == 0 and burst.harmful)
                >= MAX_LIVE):
            return
        self.ammo -= 1
        self.shots.append(Shot(*self._crosshair()))
        self._dirty.append(AMMO_RECT)

    def _impact(self, missile):
        """Missile m reached the ground."""
        self.missiles.remove(missile)
        self._dirty.append(_rect_around(missile.start_x, missile.start_y,
                                        missile.x, missile.y))
        self.bursts.append(Burst(missile.x, GROUND_Y - 2, GROUND_BURST, 0,
                                 False))
        if missile.target >= 0:
            self._hit_city(missile.target)
        elif self.launcher_ok:
            self._hit_launcher()

    def _hit_city(self, city):
        """Shield first, then damaged, then gone."""
        if not self.cities[city]:
            return
        if self.shields[city]:
            self.shields[city] = False
        elif self.cities[city] == INTACT:
            self.cities[city] = DAMAGED
        else:
            self.cities[city] = GONE
            if not any(self.cities):
                self.state = OVER
                self.timer = OVER_DELAY_MS
        self._dirty.append(self._city_rect(city))

    def _hit_launcher(self):
        """Shield first, then damaged (still fires), then out for
        LAUNCHER_DOWN_MS at every hit."""
        if self.launcher_shield:
            self.launcher_shield = False
        elif not self.launcher_damaged:
            self.launcher_damaged = True
        else:
            self.launcher_ok = False
            self.down_ms = LAUNCHER_DOWN_MS
            self._dirty.append(AMMO_RECT)
        self._dirty.append(self._launcher_rect())

    def _standing(self):
        return sum(1 for city in self.cities if city)

    def _destroy_missile(self, missile, chain):
        self.missiles.remove(missile)
        self._dirty.append(_rect_around(missile.start_x, missile.start_y,
                                        missile.x, missile.y))
        self.score += POINTS * (chain + 1)
        self.bursts.append(Burst(missile.x, missile.y, CHAIN_BURST, chain + 1))

    def _end_wave(self):
        ammo_left = self.ammo if self.launcher_ok else 0
        self.bonus = (ammo_left * AMMO_BONUS,
                      sum(CITY_BONUS if city == INTACT else
                          DAMAGED_BONUS if city == DAMAGED else 0
                          for city in self.cities))
        self.score += self.bonus[0] + self.bonus[1]
        while self.score >= self.next_city:
            self.next_city += BONUS_CITY
            self._bonus_city()
        self.state = WAVE_END
        self.timer = WAVE_END_MS
        self._needs_full_redraw = True

    def _bonus_city(self):
        """Rebuild a destroyed city (with a shield), else repair a damaged
        one, else give a shield back."""
        cities = self.cities
        if GONE in cities:
            city = cities.index(GONE)
            cities[city] = INTACT
            self.shields[city] = True
        elif DAMAGED in cities:
            cities[cities.index(DAMAGED)] = INTACT
        elif not all(self.shields):
            self.shields[self.shields.index(False)] = True

    def _game_over(self):
        self.state = OVER
        self.timer = 0
        if self.score > self._best_score():
            self.new_best = True
            self.ctx.settings.set("skyshield_best", self.score)
            self.ctx.settings.save()
        self._needs_full_redraw = True

    # ---------- input ----------
    def enter(self):
        if self.state in (PLAY, WAVE_END):
            self._resume_state = self.state
            self.state = PAUSED
        self._needs_full_redraw = True

    def on_event(self, evt, val):
        state = self.state
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if state == PLAY or state == WAVE_END:
                for _ in range(abs(val)):
                    self._move(1 if val > 0 else -1)
        elif evt == CLICK:
            if state == READY or (state == OVER and self.timer <= 0):
                self._new_game()
            elif state == PLAY:
                self._fire()
            elif state == PAUSED:
                self.state = getattr(self, "_resume_state", PLAY)
                self._needs_full_redraw = True

    # ---------- simulation ----------
    def update(self, dt):
        state = self.state
        if dt > 50:
            dt = 50
        if state == WAVE_END:
            self.timer -= dt
            if self.timer <= 0:
                self._next_wave()
            return
        if state == OVER:
            if self.timer > 0:          # (the last hit plays out)
                self.timer -= dt
                self._step(dt / 1000)
                if self.timer <= 0:
                    self._game_over()
            return
        if state != PLAY:
            return
        if not self.launcher_ok:
            self.down_ms -= dt
            if self.down_ms <= 0:         # repaired
                self.launcher_ok = True
                self._dirty.append(AMMO_RECT)
                self._dirty.append(self._launcher_rect())
        if self.to_spawn:
            self.spawn_ms -= dt
            room = self._max_air() - len(self.missiles)
            if self.spawn_ms <= 0 and room > 0:
                pair = self.to_spawn > 1 and random.random() < 0.25
                count = 2 if pair else 1
                for _ in range(min(count, room)):
                    missile = self._spawn()
                    self.to_spawn -= 1
                    if (self.wave >= SPLIT_WAVE and
                            random.random() < SPLIT_CHANCE):
                        missile.split_y = random.uniform(SPLIT_Y_MIN,
                                                         SPLIT_Y_MAX)
                self.spawn_ms = (SPAWN_MS / self._speed_factor() *
                                 random.uniform(0.6, 1.4))
        self._step(dt / 1000)
        if (self.state == PLAY and not self.to_spawn and
                not self.missiles and not self.shots and not self.bursts):
            self._end_wave()

    def _step(self, step_s):
        for shot in self.shots[:]:
            shot.flight_left -= step_s
            if shot.flight_left <= 0:
                self.shots.remove(shot)
                self._dirty.append(_rect_around(LAUNCH_X, LAUNCH_TOP,
                                                shot.x, shot.y))
                self.bursts.append(Burst(shot.target_x, shot.target_y,
                                         BURST, 0))
            else:
                shot.x += shot.vel_x * step_s
                shot.y += shot.vel_y * step_s
        for missile in self.missiles[:]:
            missile.x += missile.vel_x * step_s
            missile.y += missile.vel_y * step_s
            if missile.split_y is not None and missile.y >= missile.split_y:
                missile.split_y = None
                for _ in range(3 if self.wave >= 2 * SPLIT_WAVE else 2):
                    self._spawn(missile.x, missile.y)
            if missile.y >= missile.target_y:
                self._impact(missile)
        for burst in self.bursts[:]:
            burst.age += step_s
            if burst.done():
                self.bursts.remove(burst)
                radius = int(burst.drawn_r) + 3     # (clear what it drew last)
                self._dirty.append(_rect_around(burst.x, burst.y, burst.x,
                                                burst.y, radius))
                continue
            if not burst.harmful:
                continue
            radius = burst.radius()
            for missile in self.missiles[:]:
                dx, dy = missile.x - burst.x, missile.y - burst.y
                if dx * dx + dy * dy <= radius * radius:
                    self._destroy_missile(missile, burst.chain)

    # ---------- drawing ----------
    def _city_rect(self, city):
        return (CITY_X[city] - SHIELD_RX - 1, GROUND_Y - SHIELD_RY - 2,
                2 * SHIELD_RX + 3, SHIELD_RY + 3)

    def _launcher_rect(self):
        return (LAUNCH_X - LAUNCHER_SHIELD_RX - 1,
                GROUND_Y - LAUNCHER_SHIELD_RY - 2,
                2 * LAUNCHER_SHIELD_RX + 3, LAUNCHER_SHIELD_RY + 3)

    def _draw_ground(self, fb):
        fb.fill_rect(0, GROUND_Y, 240, 240 - GROUND_Y, GROUND_COLOR)
        for city, x in enumerate(CITY_X):
            status = self.cities[city]
            if status == INTACT:
                fb.ellipse(x, GROUND_Y, CITY_RX, CITY_RY, CITY_COLOR, True, 3)
                fb.fill_rect(x - 2, GROUND_Y - 4, 2, 2, 0)   # windows
                fb.fill_rect(x + 2, GROUND_Y - 4, 2, 2, 0)
            elif status == DAMAGED:              # lower, darker, no windows
                fb.ellipse(x, GROUND_Y, CITY_RX, CITY_RY // 2,
                           CITY_DAMAGED_COLOR, True, 3)
            else:
                fb.fill_rect(x - 6, GROUND_Y - 3, 12, 3, RUBBLE_COLOR)
            if status and self.shields[city]:
                fb.ellipse(x, GROUND_Y, SHIELD_RX, SHIELD_RY, SHIELD_COLOR,
                           False, 3)
        color = (LAUNCHER_DAMAGED_COLOR if self.launcher_damaged
                 else LAUNCHER_COLOR)
        fb.poly(LAUNCH_X, LAUNCH_TOP, self._launcher_poly,
                color if self.launcher_ok else RUBBLE_COLOR, True)
        if self.launcher_ok:              # a turret with its barrel up
            fb.fill_rect(LAUNCH_X - 3, LAUNCH_TOP + 1, 7, 4, color)
            if self.launcher_damaged:       # (a short one)
                fb.fill_rect(LAUNCH_X - 1, LAUNCH_TOP - 2, 3, 3, color)
            else:
                fb.fill_rect(LAUNCH_X - 1, LAUNCH_TOP - 5, 3, 6, color)
        if self.launcher_shield:
            fb.ellipse(LAUNCH_X, GROUND_Y, LAUNCHER_SHIELD_RX,
                       LAUNCHER_SHIELD_RY, SHIELD_COLOR, False, 3)
        if self.launcher_ok:
            for shell in range(self.ammo):
                fb.fill_rect(CX - 22 + shell * 3, AMMO_Y, 2, 5, ui.WHITE)

    def _draw_crosshair(self, fb):
        x, y = self._crosshair()
        x, y = int(x + 0.5), int(y + 0.5)
        fb.hline(x - 5, y, 4, CROSSHAIR_COLOR)
        fb.hline(x + 2, y, 4, CROSSHAIR_COLOR)
        fb.vline(x, y - 5, 4, CROSSHAIR_COLOR)
        fb.vline(x, y + 2, 4, CROSSHAIR_COLOR)
        return (x - 6, y - 6, 13, 13)

    def _draw_hud(self, fb):
        ui.text(fb, "%d" % self.score, CX, SCORE_Y, ui.WHITE)

    def _draw_scene(self, fb):
        """Everything in play (whole frame)."""
        fb.fill(0)
        if self.state in (PLAY, WAVE_END, PAUSED):
            for x, y in self.arcs[self.arc_index]:  # guide: the arc you are on
                fb.pixel(x, y, GUIDE_COLOR)
        for missile in self.missiles:
            fb.line(missile.start_x, missile.start_y, int(missile.x),
                    int(missile.y), MISSILE_TRAIL_COLOR)
        for shot in self.shots:
            fb.line(LAUNCH_X, LAUNCH_TOP, int(shot.x), int(shot.y),
                    SHOT_TRAIL_COLOR)
        for burst in self.bursts:
            radius = int(burst.radius() + 0.5)
            if radius > 0:
                flash = int(burst.age * 20) & 1
                color = (ui.ORANGE if not burst.harmful else
                         BURST_COLORS[min(burst.chain, 2)] if flash else
                         ui.WHITE)
                fb.ellipse(int(burst.x), int(burst.y), radius, radius, color,
                           True)
        for missile in self.missiles:
            fb.fill_rect(int(missile.x) - 1, int(missile.y) - 1, 3, 3,
                         MISSILE_HEAD_COLOR)
        for shot in self.shots:
            fb.fill_rect(int(shot.x) - 1, int(shot.y) - 1, 3, 3, ui.CYAN)
        self._draw_ground(fb)
        self._draw_hud(fb)

    def _draw_band(self, fb, height):
        fb.fill_rect(20, CY - height // 2, 200, height, 0)

    def _draw_all(self, fb):
        state = self.state
        self._draw_scene(fb)
        if state == READY:
            self._draw_band(fb, 70)
            ui.text(fb, "SKY", CX, CY - 22, COLOR, 2)
            ui.text(fb, "SHIELD", CX, CY - 2, COLOR, 2)
            ui.text(fb, "best %d" % self._best_score(), CX, CY + 16, ui.GREY)
            ui.text(fb, "turn: aim  click: fire", CX, CY + 40, ui.GREY)
            ui.text(fb, "click: start", CX, CY + 54, ui.GREY)
            return
        if state == OVER and self.timer <= 0:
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
        self._prev_crosshair = self._draw_crosshair(fb)
        if state == PAUSED:
            self._draw_band(fb, 40)
            ui.text(fb, "PAUSED", CX, CY - 6, ui.WHITE, 2)
            ui.text(fb, "click: resume", CX, CY + 12, ui.GREY)
        elif state == WAVE_END:
            x, y, w, h = BANNER_RECT
            fb.fill_rect(x, y, w, h, 0)
            ui.text(fb, "WAVE %d CLEAR" % self.wave, CX, CY - 20,
                    ui.GREEN, 2)
            ui.text(fb, "ammo +%d  cities +%d" % self.bonus, CX, CY,
                    ui.WHITE)

    def _moving_rects(self):
        rects = []
        for missile in self.missiles:
            rects.append(_rect_around(missile.drawn_x, missile.drawn_y,
                                      missile.x, missile.y))
            missile.drawn_x, missile.drawn_y = missile.x, missile.y
        for shot in self.shots:
            rects.append(_rect_around(shot.drawn_x, shot.drawn_y, shot.x,
                                      shot.y))
            shot.drawn_x, shot.drawn_y = shot.x, shot.y
        for burst in self.bursts:
            radius = int(max(burst.drawn_r, burst.radius())) + 2
            burst.drawn_r = burst.radius()
            rects.append(_rect_around(burst.x, burst.y, burst.x, burst.y,
                                      radius))
        return rects

    def render(self, display):
        fb = display.fb
        if self._needs_full_redraw:
            self._needs_full_redraw = False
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
        crosshair = self._draw_crosshair(fb) if self.state == PLAY else None
        if crosshair != self._prev_crosshair:
            if self._prev_crosshair:
                rects.append(self._prev_crosshair)
            if crosshair:
                rects.append(crosshair)
            self._prev_crosshair = crosshair
        key = self.score
        if key != self._hud_key:
            self._hud_key = key
            rects.append(SCORE_RECT)
        if sum(rect[2] * rect[3] for rect in rects) > PUSH_FULL:
            display.show()
            return
        for x, y, w, h in rects:
            display.show_rect(x, y, w, h)
