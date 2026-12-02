# Orbit OffRoad (phase 10): an off-road truck races around small planets.
#
# Planets:       rotate = browse the planets, click = choose (bronze on a
#                planet unlocks the next one)
# Difficulty:    rotate = Easy / Normal / Hard, click = start,
#                long press = back to the planets
# On the ground: rotate = gas pedal, it stays where you leave it
#                (clockwise more gas, anticlockwise less, below 0 = brake).
#                Hills slow you down, downhills speed you up, mud and sand
#                drag, on ice the engine answers late. Click = jump.
#                High gas heats the engine (gas 5-6), low gas cools it;
#                overheated it stalls for 2 s. HUD: green bar = speed,
#                white tick = gas, thin bar = engine heat.
# In the air:    rotate = lean the truck (match the slope to land well)
# Long press in a race = pause (click = resume, long press again = quit the
# race, back to the planets). Long press on the planets = leave the game.
#
# Landing angle: perfect = keep your speed, ok = lose some, rough = lose
# half, crash = tumble and restart a little way back (costs time). Rock
# spikes are walls: jump them or crash. Easy auto-levels the truck a little
# in the air and colours the wheels with how the landing would go; Normal
# and Hard do not (Hard is the strictest).
#
# Medals: bronze / silver / gold target times per planet. The difficulty
# adjusts the time they are judged on: Easy +10 %, Hard -10 %.
#
# Rendering: the planet is drawn once. Each frame only the truck is
# erased (its rectangle is repaired from the planet data), redrawn and
# pushed, plus the HUD in the middle of the planet when its text changes.

import gc
import math
import time
from array import array
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons
from apps.offroad import tracks
from apps.offroad import physics as P

CX = ui.CX
CY = ui.CY
D2R = ui.D2R

COLOR = ui.rgb(255, 120, 40)
NAME = "Orbit OffRoad"

TITLE, DIFF, COUNT, RACE, PAUSED, FINISH = range(6)   # TITLE = planets
COUNT_MS = 3000
SUBSTEPS = 4
FEEDBACK_MS = 900

# HUD in the middle of the planet (must stay inside its core)
HUD_W, HUD_H = 96, 48
HUD_RECT = (CX - HUD_W // 2, CY - HUD_H // 2, HUD_W, HUD_H)
HUD_R = 54                  # radius the HUD rectangle reaches
SPEED_SEGS = 9              # speed bar segments (x SPEED_STEP px/s)
HEAT_W = SPEED_SEGS * 8 - 2   # heat bar width, px
HEAT_BLINK = 0.85           # the heat bar blinks from here on

# truck colours
BODY_C = ui.rgb(230, 60, 40)
CAB_C = ui.rgb(255, 120, 90)
WIN_C = ui.rgb(150, 220, 255)
WHEEL_C = ui.rgb(50, 50, 55)
HUB_C = ui.rgb(170, 170, 170)
STAR_C = ui.rgb(90, 90, 110)

DIFF_C = (ui.GREEN, ui.YELLOW, ui.RED)     # Easy / Normal / Hard
DIFF_BONUS = (1.10, 1.0, 0.90)              # time x for medals

# medals: 0 = none, 1 = bronze, 2 = silver, 3 = gold
MEDAL_C = (ui.GREY, ui.rgb(205, 127, 50), ui.rgb(200, 200, 210),
           ui.rgb(255, 205, 0))
MEDAL_N = ("NO MEDAL", "BRONZE", "SILVER", "GOLD")


def medal_for(medals, ms, diff):
    """Medal for a race time: the difficulty bonus applied, then compared
    with the planet's gold / silver / bronze targets."""
    if not ms:
        return 0
    t = ms / 1000 * DIFF_BONUS[diff]
    g, s, b = medals
    return 3 if t <= g else 2 if t <= s else 1 if t <= b else 0

# wheel colour in the air = landing indicator
GRADE_C = {
    P.LAND_PERFECT: ui.GREEN,
    P.LAND_OK: ui.YELLOW,
    P.LAND_ROUGH: ui.ORANGE,
    P.LAND_CRASH: ui.RED,
}

LAND_TEXT = {
    P.LAND_PERFECT: ("PERFECT!", ui.YELLOW),
    P.LAND_ROUGH: ("ROUGH", ui.ORANGE),
    P.LAND_CRASH: ("CRASH!", ui.RED),
}

# truck shape in its own frame: x forward, y up, origin at the ground point
_CHASSIS = ((-9, 4), (9, 4), (9, 8), (-9, 8))
_CABIN = ((-3, 8), (5, 8), (4, 12), (-3, 12))
_WINDOW = ((0, 9), (4, 9), (3, 11), (0, 11))
_WHEELS = ((-6, 3), (6, 3))
WHEEL_R = 3


def fmt_time(ms):
    s = ms / 1000
    if s < 60:
        return "%.1f" % s
    return "%d:%04.1f" % (s // 60, s % 60)


class OffRoadApp(App):
    name = NAME
    color = COLOR
    icon = staticmethod(icons.truck)

    def __init__(self, ctx):
        super().__init__(ctx)
        data = self._data()
        self.diff = data.get("diff", P.NORMAL)
        self.planet = data.get("planet", 0)
        if not (0 <= self.planet < len(tracks.PLANETS)) or not self.unlocked(self.planet):
            self.planet = 0
        self.track = self.truck = None
        self._poly = array("h", [0] * 8)
        self._prev_rect = None
        self._hud_key = None
        self._feedback = None      # (text, colour, ms left)
        self.medal_won = 0         # medal won by the last race
        self.unlocked_now = None   # planet unlocked by the last race
        self._load_planet()
        self._new_race()
        self.state = TITLE

    def _load_planet(self):
        """Build the chosen planet (only one is kept in memory)."""
        self.track = self.truck = None
        self._sx = self._sy = self._ix = self._iy = None
        gc.collect()
        self.track = tracks.PLANETS[self.planet][1]()
        self._precompute()
        self.truck = P.Truck(self.track, tracks.START, self.diff)
        self._full = True

    # ---------- planet geometry (computed once) ----------
    def _precompute(self):
        tr = self.track
        sx = array("h", [0] * 360)
        sy = array("h", [0] * 360)
        ix = array("h", [0] * 360)
        iy = array("h", [0] * 360)
        ri = tr.r0 - 3
        for d in range(360):
            c = math.cos(d * D2R)
            s = math.sin(d * D2R)
            r = tr.surface(d)
            sx[d] = int(CX + r * c + 0.5)
            sy[d] = int(CY + r * s + 0.5)
            ix[d] = int(CX + ri * c + 0.5)
            iy[d] = int(CY + ri * s + 0.5)
        self._sx, self._sy, self._ix, self._iy = sx, sy, ix, iy
        stars = []
        seed = 12345
        for _ in range(40):
            # tiny LCG: the same sky every time, without random's state
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            a = (seed % 3600) / 10
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            r = 92 + seed % 27
            stars.append((int(CX + r * math.cos(a * D2R)),
                          int(CY + r * math.sin(a * D2R))))
        self._stars = stars

    # ---------- race state ----------
    def _data(self):
        return self.ctx.settings.get("offroad")

    def _record_key(self):
        return "%s/%s" % (self.track.name, P.DIFFS[self.diff][0])

    def _best(self):
        return self._data().get("best", {}).get(self._record_key(), 0)

    def medal(self, i, d):
        """Medal on planet i at difficulty d, from the best time there."""
        name = tracks.PLANETS[i][0]
        ms = self._data().get("best", {}).get("%s/%s" % (name, P.DIFFS[d][0]), 0)
        return medal_for(tracks.MEDALS[name], ms, d)

    def unlocked(self, i, d=None):
        """Planet i at difficulty d is open: the first planet always, the
        others after a medal on the planet before at the same difficulty.
        Without d: open at any difficulty."""
        if i == 0:
            return True
        if d is None:
            return any(self.medal(i - 1, k) for k in range(len(P.DIFFS)))
        return self.medal(i - 1, d) >= 1

    def _open_diff(self):
        """Keep the difficulty if it is open here, else the hardest open."""
        if not self.unlocked(self.planet, self.diff):
            for d in range(len(P.DIFFS) - 1, -1, -1):
                if self.unlocked(self.planet, d):
                    self.diff = d
                    break

    def _save(self, best_ms=None):
        data = self._data()
        data["diff"] = self.diff
        data["planet"] = self.planet
        if best_ms is not None:
            data.setdefault("best", {})[self._record_key()] = best_ms
        self.ctx.settings.set("offroad", data)
        self.ctx.settings.save()

    def _new_race(self):
        self.truck = P.Truck(self.track, tracks.START, self.diff)
        self.race_ms = 0
        self._speed_seg = 0
        self.lap = 1
        self.laps = []             # lap split times, ms
        self._lap_start = 0
        self.count_ms = COUNT_MS
        self.new_best = False
        self._feedback = None
        self.state = COUNT
        self._full = True

    def _finish(self):
        self.state = FINISH
        best = self._best()
        self.new_best = not best or self.race_ms < best
        old = self.medal(self.planet, self.diff)
        self.medal_won = medal_for(self.track.medals, self.race_ms, self.diff)
        self.unlocked_now = None
        if old == 0 and self.medal_won and self.planet + 1 < len(tracks.PLANETS):
            self.unlocked_now = "%s %s" % (tracks.PLANETS[self.planet + 1][0],
                                           P.DIFFS[self.diff][0])
        if self.new_best:
            self._save(self.race_ms)
        self._full = True

    # ---------- input ----------
    def enter(self):
        if self.state in (COUNT, RACE):
            self._resume = self.state
            self.state = PAUSED
        self._full = True

    def on_event(self, evt, val):
        st = self.state
        step = 1 if val > 0 else -1
        if evt == LONG:
            if st == COUNT or st == RACE:
                self._resume = st           # pause, with resume / quit
                self.state = PAUSED
                self._full = True
            elif st == DIFF or st == PAUSED:
                self.state = TITLE          # back to the planets (quit race)
                self._full = True
            else:
                self.ctx.apps.pop()
        elif evt == ROTATE:
            if st == RACE:
                self.truck.knob(val)
            elif st == COUNT:
                self.truck.set_level(val)   # dial in a speed before GO
            elif st == TITLE:
                self.planet = (self.planet + step) % len(tracks.PLANETS)
                self._load_planet()
            elif st == DIFF:
                self.diff = (self.diff + step) % len(P.DIFFS)
                self._full = True
            elif st == FINISH:
                self.state = TITLE          # pick another planet
                self._full = True
        elif evt == CLICK:
            if st == TITLE:
                if self.unlocked(self.planet):
                    self._open_diff()
                    self.state = DIFF
                    self._full = True
            elif st == DIFF:
                if not self.unlocked(self.planet, self.diff):
                    return
                data = self._data()
                if data.get("diff") != self.diff or data.get("planet") != self.planet:
                    self._save()            # remember planet and difficulty
                self._new_race()
            elif st == FINISH:
                self.state = TITLE          # back to the planets
                self._full = True
            elif st == RACE:
                self.truck.jump()
            elif st == PAUSED:
                self.state = getattr(self, "_resume", RACE)
                self._full = True

    # ---------- simulation ----------
    def update(self, dt):
        if dt > 50:
            dt = 50
        st = self.state
        if st == COUNT:
            self.count_ms -= dt
            if self.count_ms <= 0:
                self.state = RACE
            return
        if st != RACE:
            return
        self.race_ms += dt
        t = self.truck
        h = dt / 1000 / SUBSTEPS
        for _ in range(SUBSTEPS):
            t.last_land = P.LAND_NONE
            stalled = t.stall > 0
            t.progress += t.step(h)
            if t.last_land in LAND_TEXT:
                txt, c = LAND_TEXT[t.last_land]
                self._feedback = (txt, c, FEEDBACK_MS)
            if t.stall > 0 and not stalled:
                self._feedback = ("OVERHEAT!", ui.RED, int(P.STALL_S * 1000))
        if self._feedback:
            txt, c, ms = self._feedback
            ms -= dt
            self._feedback = (txt, c, ms) if ms > 0 else None
        # laps: progress is unwrapped degrees from the start line
        done = int(t.progress // 360)
        if done >= self.lap:
            self.laps.append(self.race_ms - self._lap_start)
            self._lap_start = self.race_ms
            self.lap = done + 1
            if done >= self.track.laps:
                self._finish()

    # ---------- truck drawing ----------
    def _frame(self):
        """Screen position of the ground point and forward/up vectors."""
        t = self.truck
        a = t.a * D2R
        nx, ny = math.cos(a), math.sin(a)
        tx, ty = -ny, nx
        p = t.tilt * D2R
        cp, sp = math.cos(p), math.sin(p)
        fx, fy = tx * cp + nx * sp, ty * cp + ny * sp
        ux, uy = nx * cp - tx * sp, ny * cp - ty * sp
        return CX + nx * t.r, CY + ny * t.r, fx, fy, ux, uy

    def _quad(self, fb, pts, frame, color):
        bx, by, fx, fy, ux, uy = frame
        q = self._poly
        i = 0
        for x, y in pts:
            q[i] = int(bx + fx * x + ux * y + 0.5)
            q[i + 1] = int(by + fy * x + uy * y + 0.5)
            i += 2
        fb.poly(0, 0, q, color, True)

    def _draw_truck(self, fb):
        fr = self._frame()
        bx, by, fx, fy, ux, uy = fr
        crashed = self.truck.state == P.CRASHED
        body = BODY_C
        if crashed and (time.ticks_ms() // 120) & 1:
            body = ui.WHITE
        self._quad(fb, _CHASSIS, fr, body)
        self._quad(fb, _CABIN, fr, CAB_C)
        self._quad(fb, _WINDOW, fr, WIN_C)
        wheel = WHEEL_C
        if self.truck.state == P.AIR and self.truck.indicator:
            # landing indicator: how it would go if we landed now
            wheel = GRADE_C[self.truck.landing_grade()]
        for x, y in _WHEELS:
            wx = int(bx + fx * x + ux * y + 0.5)
            wy = int(by + fy * x + uy * y + 0.5)
            fb.ellipse(wx, wy, WHEEL_R, WHEEL_R, wheel, True)
            fb.pixel(wx, wy, HUB_C)

    def _truck_rect(self):
        bx, by, fx, fy, ux, uy = self._frame()
        x0 = x1 = bx
        y0 = y1 = by
        for x, y in ((-9, 4), (9, 4), (9, 8), (-9, 8), (5, 12), (-3, 12),
                     (-6, 0), (6, 0)):
            px = bx + fx * x + ux * y
            py = by + fy * x + uy * y
            if px < x0: x0 = px
            if px > x1: x1 = px
            if py < y0: y0 = py
            if py > y1: y1 = py
        m = WHEEL_R + 2
        x0 = int(x0) - m
        y0 = int(y0) - m
        return (x0, y0, int(x1) + m + 1 - x0, int(y1) + m + 1 - y0)

    # ---------- background ----------
    def _draw_soil(self, fb, d0, d1):
        """Terrain band (and its surface line) for whole degrees d0..d1."""
        sx, sy, ix, iy = self._sx, self._sy, self._ix, self._iy
        q = self._poly
        tr = self.track
        kind = tr.kind
        for d in range(d0, d1 + 1):
            a = d % 360
            b = (d + 1) % 360
            q[0] = ix[a]; q[1] = iy[a]
            q[2] = sx[a]; q[3] = sy[a]
            q[4] = sx[b]; q[5] = sy[b]
            q[6] = ix[b]; q[7] = iy[b]
            k = kind[a]
            if k == tracks.LAVA:
                fb.poly(0, 0, q, tracks.LAVA_C, True)
                fb.line(sx[a], sy[a], sx[b], sy[b], tracks.LAVA_TOP_C)
                continue
            fb.poly(0, 0, q, tracks.MUD_C if k == tracks.MUD else tr.soil_c, True)
            if k == tracks.ROCK:
                self._draw_rock(fb, a)
            elif k == tracks.BOOST:
                # a bright double line: the pad
                fb.line(sx[a], sy[a], sx[b], sy[b], tracks.BOOST_C)
                fb.line((sx[a] * 3 + ix[a]) // 4, (sy[a] * 3 + iy[a]) // 4,
                        (sx[b] * 3 + ix[b]) // 4, (sy[b] * 3 + iy[b]) // 4,
                        tracks.BOOST_C)
            elif k != tracks.MUD:
                fb.line(sx[a], sy[a], sx[b], sy[b], tr.top_c)

    def _draw_rock(self, fb, a):
        tr = self.track
        q = self._poly
        r_top0 = tr.surface(a)
        r_top1 = tr.surface(a + 1)
        # the rock sits a little into the ground, like a boulder
        r_base = max(min(r_top0, r_top1) - tracks.SPIKE_H, tr.r0 - 3)
        pts = ((r_base, a), (r_top0, a), (r_top1, a + 1), (r_base, a + 1))
        i = 0
        for r, d in pts:
            q[i] = int(CX + r * math.cos(d * D2R) + 0.5)
            q[i + 1] = int(CY + r * math.sin(d * D2R) + 0.5)
            i += 2
        fb.poly(0, 0, q, tr.rock_c, True)

    def _draw_flag(self, fb):
        a = tracks.START * D2R
        r = self.track.surface(tracks.START)
        x0 = int(CX + r * math.cos(a))
        y0 = int(CY + r * math.sin(a))
        fb.vline(x0, y0 - 14, 14, ui.WHITE)
        for i in range(3):
            for j in range(2):
                c = ui.WHITE if (i + j) & 1 else ui.BLACK
                fb.fill_rect(x0 + 1 + i * 3, y0 - 14 + j * 3, 3, 3, c)

    def _draw_planet(self, fb):
        tr = self.track
        for x, y in self._stars:
            fb.pixel(x, y, STAR_C)
        fb.ellipse(CX, CY, tr.r0 - 2, tr.r0 - 2, tr.core_c, True)
        self._draw_soil(fb, 0, 359)
        self._draw_flag(fb)

    def _repair(self, fb, rect):
        """Erase `rect` and redraw the background inside it."""
        x, y, w, h = rect
        fb.fill_rect(x, y, w, h, 0)
        tr = self.track
        # angular span and nearest radius of the rectangle
        angs = []
        for px, py in ((x, y), (x + w, y), (x, y + h), (x + w, y + h)):
            angs.append(math.atan2(py - CY, px - CX) / D2R)
        base = angs[0]
        rel = [ui.ang_diff(a, base) for a in angs]
        a0 = base + min(rel) - 1
        a1 = base + max(rel) + 1
        nx = min(max(CX, x), x + w)
        ny = min(max(CY, y), y + h)
        rmin = math.sqrt((nx - CX) ** 2 + (ny - CY) ** 2)
        for sx, sy in self._stars:
            if x <= sx < x + w and y <= sy < y + h:
                fb.pixel(sx, sy, STAR_C)
        if rmin < tr.r0:
            r_in = max(rmin - 2, HUD_R)
            if r_in < tr.r0 - 2:
                ui.arc(fb, CX, CY, tr.r0 - 2, tr.r0 - 2 - r_in, a0, a1,
                       tr.core_c, 3)
            if rmin <= HUD_R:
                self._hud_key = None          # erased part of the HUD
        self._draw_soil(fb, int(math.floor(a0)), int(math.ceil(a1)))
        if abs(ui.ang_diff(tracks.START, (a0 + a1) / 2)) <= (a1 - a0) / 2 + 6:
            self._draw_flag(fb)

    # ---------- HUD ----------
    def _hud_content(self):
        st = self.state
        t = self.truck
        # speed bar in segments of SPEED_STEP; in the air the speed along
        # the ground is not known, keep the last
        if t.state == P.GROUND:
            self._speed_seg = int(abs(t.v) / P.SPEED_STEP + 0.5)
        seg = getattr(self, "_speed_seg", 0)
        heat = int(t.heat * HEAT_W + 0.5)
        hot = t.stall > 0 or t.heat >= HEAT_BLINK
        blink = hot and (self.race_ms // 150) % 2 == 0
        if st == COUNT:
            n = (self.count_ms + 999) // 1000
            return ("SET GAS", ui.GREY, "%d" % n, ui.WHITE, t.level, 0, heat, False)
        if self._feedback:
            line1, c1 = self._feedback[0], self._feedback[1]
        else:
            line1, c1 = "LAP %d/%d" % (min(self.lap, self.track.laps),
                                       self.track.laps), ui.GREY
        return (line1, c1, fmt_time(self.race_ms), ui.WHITE, t.level, seg,
                heat, blink)

    def _draw_hud(self, fb, content):
        line1, c1, line2, c2, level, seg, heat, blink = content
        x, y, w, h = HUD_RECT
        fb.fill_rect(x, y, w, h, self.track.core_c)
        ui.text(fb, line1, CX, CY - 16, c1)
        ui.text(fb, line2, CX, CY - 1, c2, 2)
        # speed bar: one segment per SPEED_STEP px/s, yellow past full
        # gas speed on the flat (downhill)
        x0 = CX - SPEED_SEGS * 4
        for i in range(SPEED_SEGS):
            c = ui.DARK
            if seg > i:
                c = ui.GREEN if i < P.LEVEL_MAX else ui.YELLOW
            fb.fill_rect(x0 + i * 8, CY + 9, 6, 5, c)
        # the gas pedal: a tick under the speed it gives on the flat,
        # white at 0 and red ticks left of the bar when braking
        if level > 0:
            fb.fill_rect(x0 + (level - 1) * 8, CY + 14, 6, 2, ui.WHITE)
        elif level == 0:
            fb.fill_rect(x0 - 5, CY + 9, 2, 7, ui.WHITE)
        else:
            for i in range(-level):
                fb.fill_rect(x0 - 5 - i * 4, CY + 9, 2, 7, ui.RED)
        # engine heat: grey, orange, red; blinks when about to overheat
        # (or overheated)
        fb.fill_rect(x0, CY + 18, HEAT_W, 3, ui.DARK)
        if heat and not blink:
            c = (ui.GREY if heat < HEAT_W // 2 else
                 ui.ORANGE if heat < HEAT_W * 4 // 5 else ui.RED)
            fb.fill_rect(x0, CY + 18, heat, 3, c)

    # ---------- screens ----------
    def _band(self, fb, h):
        fb.fill_rect(20, CY - h // 2, 200, h, 0)

    def _draw_medals(self, fb, y):
        """E / N / H with this planet's medal at each difficulty: a dot in
        the medal colour, a grey ring = none yet, dark = locked."""
        for d in range(len(P.DIFFS)):
            x = CX - 30 + d * 30
            open_ = self.unlocked(self.planet, d)
            ui.text(fb, P.DIFFS[d][0][0], x - 6, y, DIFF_C[d] if open_ else ui.DARK)
            m = self.medal(self.planet, d)
            if m:
                fb.ellipse(x + 6, y, 4, 4, MEDAL_C[m], True)
            else:
                fb.ellipse(x + 6, y, 4, 4, ui.GREY if open_ else ui.DARK)

    def _draw_all(self, fb):
        fb.fill(0)
        self._draw_planet(fb)
        st = self.state
        name = self.track.name
        if st == TITLE:
            self._draw_truck(fb)
            self._band(fb, 92)
            ui.text(fb, "ORBIT OFFROAD", CX, CY - 38, COLOR)
            ui.text(fb, "< %s >" % name, CX, CY - 22, self.track.top_c, 2)
            ui.text(fb, "%d/%d" % (self.planet + 1, len(tracks.PLANETS)),
                    CX, CY - 6, ui.GREY)
            self._draw_medals(fb, CY + 8)
            if self.unlocked(self.planet):
                ui.text(fb, "click: choose", CX, CY + 26, ui.GREY)
            else:
                ui.text(fb, "LOCKED", CX, CY + 22, ui.RED)
                ui.text(fb, "medal on %s" % tracks.PLANETS[self.planet - 1][0],
                        CX, CY + 34, ui.GREY)
            return
        if st == DIFF:
            self._draw_truck(fb)
            self._band(fb, 84)
            ui.text(fb, name, CX, CY - 32, self.track.top_c, 2)
            ui.text(fb, "< %s >" % P.DIFFS[self.diff][0], CX, CY - 12,
                    DIFF_C[self.diff], 2)
            if not self.unlocked(self.planet, self.diff):
                ui.text(fb, "LOCKED", CX, CY + 6, ui.RED)
                ui.text(fb, "medal on %s %s" % (tracks.PLANETS[self.planet - 1][0],
                                                P.DIFFS[self.diff][0]),
                        CX, CY + 18, ui.GREY)
                return
            bonus = ("time +10%", "", "time -10%")[self.diff]
            if bonus:
                ui.text(fb, bonus, CX, CY + 6, ui.GREY)
            best = self._best()
            ui.text(fb, "best %s" % (fmt_time(best) if best else "-"),
                    CX, CY + 18, ui.GREY)
            ui.text(fb, "click: start", CX, CY + 30, ui.GREY)
            return
        if st == FINISH:
            self._band(fb, 100)
            ui.text(fb, "FINISH", CX, CY - 42, ui.GREEN, 2)
            ui.text(fb, fmt_time(self.race_ms), CX, CY - 24, ui.WHITE, 2)
            # how the medal was judged: the time after the difficulty bonus
            adj = self.race_ms * DIFF_BONUS[self.diff]
            if self.diff == P.NORMAL:
                judged = "NORMAL"
            else:
                judged = "%s %s = %s" % (P.DIFFS[self.diff][0],
                                         ("+10%", "", "-10%")[self.diff],
                                         fmt_time(adj))
            ui.text(fb, judged, CX, CY - 8, DIFF_C[self.diff])
            ui.text(fb, MEDAL_N[self.medal_won], CX, CY + 4, MEDAL_C[self.medal_won])
            if self.medal_won < 3:
                # the next medal up: its target and how far off this run was
                target = self.track.medals[2 - self.medal_won]
                ui.text(fb, "%s %s: %.1fs to go" % (
                    MEDAL_N[self.medal_won + 1], fmt_time(target * 1000),
                    adj / 1000 - target), CX, CY + 16, ui.GREY)
            if self.unlocked_now:
                ui.text(fb, "%s UNLOCKED!" % self.unlocked_now, CX, CY + 28,
                        ui.CYAN)
            elif self.new_best:
                ui.text(fb, "NEW RECORD!", CX, CY + 28, ui.YELLOW)
            else:
                ui.text(fb, "record %s" % fmt_time(self._best()), CX, CY + 28,
                        ui.GREY)
            ui.text(fb, "click: planets", CX, CY + 40, ui.GREY)
            return
        self._draw_truck(fb)
        content = self._hud_content()
        self._draw_hud(fb, content)
        self._hud_key = content
        if st == PAUSED:
            self._band(fb, 48)
            ui.text(fb, "PAUSED", CX, CY - 12, ui.WHITE, 2)
            ui.text(fb, "click: resume", CX, CY + 4, ui.GREY)
            ui.text(fb, "long: quit race", CX, CY + 16, ui.GREY)

    def render(self, display):
        fb = display.fb
        if self._full:
            self._full = False
            self._draw_all(fb)
            display.show()
            self._prev_rect = self._truck_rect()
            return
        st = self.state
        if st not in (COUNT, RACE):
            return
        old = self._prev_rect
        self._repair(fb, old)
        # HUD before the truck: its box may touch the truck's corner
        content = self._hud_content()
        hud = content != self._hud_key
        if hud:
            self._hud_key = content
            self._draw_hud(fb, content)
        self._draw_truck(fb)
        new = self._truck_rect()
        self._prev_rect = new
        dirty = ui.union(old, new)
        display.show_rect(dirty[0], dirty[1], dirty[2], dirty[3])
        if hud:
            display.show_rect(HUD_RECT[0], HUD_RECT[1], HUD_RECT[2], HUD_RECT[3])
