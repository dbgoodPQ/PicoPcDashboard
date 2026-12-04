"""Orbit OffRoad (phase 10-11): an off-road truck races 3 ghost trucks
(same physics, no collisions) around small planets, 5 laps.

Planets:       rotate = browse the planets, click = choose. After the
               last planet: OPTIONS (rotate = pick a line, click =
               switch it, BACK or long press = back to the planets):
               HEAT (off), WHEEL COLOR, AUTO-LEVEL, TOO FAST (on).
Difficulty:    rotate = Easy / Normal / Hard, click = start,
               long press = back to the planets
Unlocks:       Desert Easy is open at first. A 1st place opens the next
               planet at that difficulty and the next difficulty on that
               planet.
Race:          3-2-1 countdown (set the gas), you start at the back.
               Every race has its own layout: 1-3 jump hills and 1-3
               patches of cracked ground.
On the ground: rotate = gas pedal 0-6, it stays where you leave it.
               Each gas level is a speed: turn it down and the truck
               brakes to it (harder the more you turn; 0 = stop), on
               downhills it holds it. Full gas (6) never brakes:
               downhills speed you up. Hills slow you down, mud and sand
               drag, on ice the engine answers late. Click = jump.
               With the HEAT option: high gas heats the engine (gas
               5-6), low gas cools it; overheated it stalls for 2 s.
               HUD: lap and time, your place, speed bar (bright = your
               speed, dim green = the gas you set, orange = braking to
               it), thin bar = engine heat (HEAT option).
In the air:    rotate = lean the truck (match the slope to land well)
Long press in a race = pause (click = resume, long press again = quit the
race, back to the planets). Long press on the planets = leave the game.

Landing angle: perfect = keep your speed, ok = lose some, rough = lose
half, crash = tumble and restart a little way back (costs time). Lava
pits (Volcano): jump them. Cracked ground breaks under a fast truck
(wheels or a landing): slow down or jump it (after a crash there the
gas drops to 2; the TOO FAST option warns before them). The AUTO-LEVEL
option turns the truck toward the landing slope in the air (Easy most,
Hard least) and WHEEL COLOR shows how the landing would go. Harder =
stricter landings and faster ghosts.

Rendering: the planet is drawn once. Each frame only the trucks are
erased (their rectangles are repaired from the planet data), redrawn and
pushed, plus the HUD in the middle of the planet when its text changes.
"""

import gc
import math
import time
from array import array
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons
from apps.offroad import tracks
from apps.offroad import physics as phys
from apps.offroad import ai

CX = ui.CX
CY = ui.CY
D2R = ui.D2R

COLOR = ui.rgb(255, 120, 40)
NAME = "Orbit OffRoad"

TITLE, DIFF, COUNT, RACE, PAUSED, FINISH, OPTS = range(7)  # TITLE = planets

# options (OPTIONS page after the last planet): key, label, default
OPTIONS = (
    ("heat", "HEAT", False),          # engine heat and stalls
    ("wheel", "WHEEL COLOR", True),   # landing indicator in the air
    ("level", "AUTO-LEVEL", True),    # the difficulty's gyro in the air
    ("fast", "TOO FAST", True),       # crack warning
)
COUNT_MS = 3000
SUBSTEPS = 4
GHOST_SUBSTEPS = 2          # (ghost physics: half the work, same driving)
RUN = 45                    # degrees of ground drawn as one polygon, at most
FEEDBACK_MS = 900

# HUD in the middle of the planet (must stay inside its core)
HUD_W, HUD_H = 96, 48
HUD_RECT = (CX - HUD_W // 2, CY - HUD_H // 2, HUD_W, HUD_H)
HUD_R = 54                  # radius the HUD rectangle reaches
CORE_R = 28                 # deepest core a truck repair redraws
SPEED_SEGS = 9              # speed bar segments (x SPEED_STEP px/s)
HEAT_W = SPEED_SEGS * 8 - 2   # heat bar width, px
HEAT_BLINK = 0.85           # the heat bar blinks from here on
SET_C = ui.rgb(20, 85, 20)  # speed bar: up to the gas you set

# truck colours
BODY_C = ui.rgb(230, 60, 40)
CAB_C = ui.rgb(255, 120, 90)
WIN_C = ui.rgb(150, 220, 255)
WHEEL_C = ui.rgb(50, 50, 55)
HUB_C = ui.rgb(170, 170, 170)
STAR_C = ui.rgb(90, 90, 110)

DIFF_C = (ui.GREEN, ui.YELLOW, ui.RED)     # Easy / Normal / Hard
EASY = 0

# the race: 3 ghosts on a staggered grid, you at the back
GRID = 10                   # degrees between trucks on the grid
GHOSTS = (                  # name, body, cabin (fastest first)
    ("BLUE", ui.rgb(50, 110, 255), ui.rgb(130, 170, 255)),
    ("LIME", ui.rgb(80, 200, 40), ui.rgb(160, 240, 120)),
    ("PINK", ui.rgb(230, 70, 200), ui.rgb(255, 150, 230)),
)
PLACE_C = (ui.rgb(255, 205, 0), ui.rgb(200, 200, 210), ui.rgb(205, 127, 50),
           ui.GREY)        # 1st gold, 2nd silver, 3rd bronze
PLACE_N = ("1ST", "2ND", "3RD", "4TH")

# old saves (medals, phase 10): bronze times that opened the next planet
OLD_BRONZE = {"DESERT": 62.0, "MOON": 60.5, "ICE": 80.0, "JUNGLE": 57.0,
              "VOLCANO": 49.5}
OLD_BONUS = (1.10, 1.0, 0.90)

# wheel colour in the air = landing indicator
GRADE_C = {
    phys.LAND_PERFECT: ui.GREEN,
    phys.LAND_OK: ui.YELLOW,
    phys.LAND_ROUGH: ui.ORANGE,
    phys.LAND_CRASH: ui.RED,
}

LAND_TEXT = {
    phys.LAND_PERFECT: ("PERFECT!", ui.YELLOW),
    phys.LAND_ROUGH: ("ROUGH", ui.ORANGE),
    phys.LAND_CRASH: ("CRASH!", ui.RED),
}

# truck shape in its own frame: x forward, y up, origin at the ground point
_CHASSIS = ((-9, 4), (9, 4), (9, 8), (-9, 8))
_CABIN = ((-3, 8), (5, 8), (4, 12), (-3, 12))
_WINDOW = ((0, 9), (4, 9), (3, 11), (0, 11))
_WHEELS = ((-6, 3), (6, 3))
WHEEL_R = 3


MERGE_MAX = 44              # px: merged rectangles stay this small


def merge_rects(rects):
    """Rectangles that mostly overlap merged into their union (trucks side
    by side are erased and pushed once). Never into a big one: a repair
    only redraws the ground and the core just under it."""
    out = []
    for r in rects:
        i = 0
        while i < len(out):
            o = out[i]
            u = ui.union(o, r)
            if (u[2] <= MERGE_MAX and u[3] <= MERGE_MAX and
                    u[2] * u[3] <= (o[2] * o[3] + r[2] * r[3]) * 7 // 10):
                r = u
                out.pop(i)
                i = 0
            else:
                i += 1
        out.append(r)
    return out


def fmt_time(ms):
    """A race time as text: 24.5 or 1:04.5."""
    s = ms / 1000
    if s < 60:
        return "%.1f" % s
    return "%d:%04.1f" % (s // 60, s % 60)


class OffRoadApp(App):
    """Orbit OffRoad: planet and difficulty screens, the race and its results.
    """

    name = NAME
    color = COLOR
    icon = staticmethod(icons.truck)

    def __init__(self, ctx):
        super().__init__(ctx)
        data = self._data()
        if "open" not in data:
            self._migrate(data)
        if data.get("laps") != tracks.LAPS:
            # best times are for another race length: keep the places
            for v in data.get("races", {}).values():
                v[1] = 0
            data["laps"] = tracks.LAPS
            self.ctx.settings.set("offroad", data)
            self.ctx.settings.save()
        self.diff = data.get("diff", EASY)
        self.planet = data.get("planet", 0)
        if (not 0 <= self.planet < len(tracks.PLANETS) or
                not self.unlocked(self.planet)):
            self.planet = 0
        saved = data.get("opts", {})
        self.opts = {k: saved.get(k, d) for k, _, d in OPTIONS}
        self._on_opts = False      # the planet list shows OPTIONS
        self._opt_i = 0            # selected line on the options screen
        self.track = self.truck = None
        self.ghosts = []
        self._poly = array("h", [0] * 8)
        # one polygon for a run of ground (RUN degrees at most) or a band
        self._run = array("h", [0] * (4 * (RUN + 1)))
        self._run_mv = memoryview(self._run)
        self._prev_rects = []
        self._hud_key = None
        self._feedback = None      # (text, colour, ms left)
        self.place = 0             # your place at the finish (1 = won)
        self.results = []          # [(ms, name, body colour, you)], in order
        self.unlocked_now = []     # "PLANET DIFF" opened by the last race
        self._load_planet()
        self._new_race()
        self.state = TITLE

    def _load_planet(self, seed=None):
        """Build the chosen planet (only one is kept in memory). seed: a
        random layout for a race; None: the planet's default (to browse)."""
        self.track = self.truck = None
        self.ghosts = []
        self._sx = self._sy = self._ix = self._iy = None
        self._hx = self._hy = self._dx = self._dy = None
        gc.collect()
        self.track = tracks.PLANETS[self.planet][1](seed=seed)
        self._precompute()
        self.truck = phys.Truck(self.track, tracks.START, self.diff)
        self._set_opts(self.truck)
        self._full = True

    def _set_opts(self, t):
        """Your truck with the options: heat x1 or none, auto-level or
        none (the ghosts keep the difficulty's own)."""
        t.heat_k = 1.0 if self.opts["heat"] else 0.0
        if not self.opts["level"]:
            t.gyro = 0.0

    # ---------- planet geometry (computed once) ----------
    def _precompute(self):
        tr = self.track
        sx = array("h", [0] * 360)
        sy = array("h", [0] * 360)
        ix = array("h", [0] * 360)
        iy = array("h", [0] * 360)
        hx = array("h", [0] * 360)     # the HUD ring (core repairs)
        hy = array("h", [0] * 360)
        dx = array("h", [0] * 360)     # a deeper ring (core repairs)
        dy = array("h", [0] * 360)
        ri = tr.r0 - 3
        for d in range(360):
            c = math.cos(d * D2R)
            s = math.sin(d * D2R)
            r = tr.surface(d)
            sx[d] = int(CX + r * c + 0.5)
            sy[d] = int(CY + r * s + 0.5)
            ix[d] = int(CX + ri * c + 0.5)
            iy[d] = int(CY + ri * s + 0.5)
            hx[d] = int(CX + HUD_R * c + 0.5)
            hy[d] = int(CY + HUD_R * s + 0.5)
            dx[d] = int(CX + CORE_R * c + 0.5)
            dy[d] = int(CY + CORE_R * s + 0.5)
        self._sx, self._sy, self._ix, self._iy = sx, sy, ix, iy
        self._hx, self._hy = hx, hy
        self._dx, self._dy = dx, dy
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

    @staticmethod
    def _key(i, d):
        return "%s/%s" % (tracks.PLANETS[i][0], phys.DIFFS[d][0])

    def _migrate(self, data):
        """First start of the racing version: Desert Easy is open. An old
        (medal) save keeps what it had open: Desert at every difficulty,
        and each planet after a bronze on the one before."""
        keys = [self._key(0, EASY)]
        if data:
            best = data.get("best", {})
            for i in range(len(tracks.PLANETS)):
                for d in range(len(phys.DIFFS)):
                    ms = best.get(self._key(i - 1, d), 0) if i else 0
                    if i == 0 or (ms and ms / 1000 * OLD_BONUS[d] <=
                                  OLD_BRONZE[tracks.PLANETS[i - 1][0]]):
                        if self._key(i, d) not in keys:
                            keys.append(self._key(i, d))
            data.pop("best", None)          # (5-lap times: not comparable)
        data["open"] = keys
        self.ctx.settings.set("offroad", data)
        self.ctx.settings.save()

    def _record(self, i=None, d=None):
        """(best place, best time ms) on planet i at difficulty d, or
        (0, 0) before the first race there."""
        if i is None:
            i, d = self.planet, self.diff
        races = self._data().get("races", {})
        return tuple(races.get(self._key(i, d), (0, 0)))

    def unlocked(self, i, d=None):
        """Planet i is open at difficulty d (without d: at any)."""
        keys = self._data().get("open", ())
        if d is None:
            return any(self._key(i, k) in keys for k in range(len(phys.DIFFS)))
        return self._key(i, d) in keys

    def _open_diff(self):
        """Keep the difficulty if it is open here, else the hardest open."""
        if not self.unlocked(self.planet, self.diff):
            for d in range(len(phys.DIFFS) - 1, -1, -1):
                if self.unlocked(self.planet, d):
                    self.diff = d
                    break

    def _save(self):
        data = self._data()
        data["diff"] = self.diff
        data["planet"] = self.planet
        data["opts"] = dict(self.opts)
        self.ctx.settings.set("offroad", data)
        self.ctx.settings.save()

    def _new_race(self):
        """The grid: the ghosts in front (fastest first), you at the back.
        progress starts negative behind the line, so a lap is a lap."""
        tr = self.track
        seed = time.ticks_ms() & 0xFFFF
        self.ghosts = []
        for i in range(len(GHOSTS)):
            t = phys.Truck(tr, tracks.START - i * GRID, self.diff)
            t.progress = -i * GRID
            self.ghosts.append(ai.Ghost(t, ai.SKILLS[self.diff][i], seed + i))
        back = len(GHOSTS) * GRID
        self.truck = phys.Truck(tr, tracks.START - back, self.diff)
        self._set_opts(self.truck)
        self.truck.progress = -back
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

    def position(self):
        """Your place right now (1 = leading)."""
        p = self.truck.progress
        n = 1
        for g in self.ghosts:
            if g.finish_ms or g.t.progress > p:
                n += 1
        return n

    def _finish(self):
        self.state = FINISH
        ms = self.race_ms
        # the ghosts still racing: their time at their average speed so far
        total = self.track.laps * 360
        res = [(ms, "YOU", BODY_C, True)]
        for g, (name, body, _) in zip(self.ghosts, GHOSTS):
            gm = g.finish_ms
            if not gm:
                gm = int(ms * total / max(1.0, g.t.progress))
                gm = max(gm, ms + 1)
            res.append((gm, name, body, False))
        res.sort(key=lambda r: r[0])
        self.results = res
        self.place = 1 + sum(1 for g in self.ghosts if g.finish_ms)
        data = self._data()
        races = data.setdefault("races", {})
        key = self._key(self.planet, self.diff)
        old_place, old_ms = self._record()
        self.new_best = not old_ms or ms < old_ms
        races[key] = [min(self.place, old_place or 9), min(ms, old_ms or ms)]
        # a win opens the next planet (same difficulty) and the next
        # difficulty here
        self.unlocked_now = []
        if self.place == 1:
            keys = data.setdefault("open", [])
            for i, d in ((self.planet + 1, self.diff),
                         (self.planet, self.diff + 1)):
                if i < len(tracks.PLANETS) and d < len(phys.DIFFS):
                    k = self._key(i, d)
                    if k not in keys:
                        keys.append(k)
                        self.unlocked_now.append(k.replace("/", " "))
        self.ctx.settings.set("offroad", data)
        self.ctx.settings.save()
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
            elif st == DIFF or st == PAUSED or st == OPTS:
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
                self._browse(step)
            elif st == OPTS:
                self._opt_i = (self._opt_i + step) % (len(OPTIONS) + 1)
                self._full = True
            elif st == DIFF:
                self.diff = (self.diff + step) % len(phys.DIFFS)
                self._full = True
            elif st == FINISH:
                self.state = TITLE          # pick another planet
                self._full = True
        elif evt == CLICK:
            if st == TITLE and self._on_opts:
                self._opt_i = 0
                self.state = OPTS
                self._full = True
            elif st == OPTS:
                if self._opt_i < len(OPTIONS):
                    k = OPTIONS[self._opt_i][0]
                    self.opts[k] = not self.opts[k]
                    self._save()
                else:
                    self.state = TITLE      # BACK
                self._full = True
            elif st == TITLE:
                if self.unlocked(self.planet):
                    self._open_diff()
                    self.state = DIFF
                    self._full = True
            elif st == DIFF:
                if not self.unlocked(self.planet, self.diff):
                    return
                data = self._data()
                if (data.get("diff") != self.diff or
                        data.get("planet") != self.planet):
                    self._save()            # remember planet and difficulty
                self._load_planet(time.ticks_ms() & 0xFFFF)   # a new layout
                self._new_race()
            elif st == FINISH:
                self.state = TITLE          # back to the planets
                self._full = True
            elif st == RACE:
                self.truck.jump()
            elif st == PAUSED:
                self.state = getattr(self, "_resume", RACE)
                self._full = True

    def _browse(self, step):
        """Planet list: the planets, then OPTIONS (it keeps the planet
        behind it), round."""
        n = len(tracks.PLANETS)
        if self._on_opts:
            self._on_opts = False
            self.planet = 0 if step > 0 else n - 1
        elif self.planet + step in (-1, n):
            self._on_opts = True
            self._full = True
            return
        else:
            self.planet += step
        self._load_planet()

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
        h = dt / 1000 / SUBSTEPS
        total = self.track.laps * 360
        for g in self.ghosts:
            g.drive(dt / 1000)
            gt = g.t
            gh = dt / 1000 / GHOST_SUBSTEPS
            for _ in range(GHOST_SUBSTEPS):
                gt.progress += gt.step(gh)
            if not g.finish_ms and gt.progress >= total:
                g.finish_ms = self.race_ms
        t = self.truck
        for _ in range(SUBSTEPS):
            t.last_land = phys.LAND_NONE
            stalled = t.stall > 0
            t.progress += t.step(h)
            if t.last_land in LAND_TEXT:
                txt, c = LAND_TEXT[t.last_land]
                self._feedback = (txt, c, FEEDBACK_MS)
            if t.stall > 0 and not stalled:
                self._feedback = ("OVERHEAT!", ui.RED,
                                  int(phys.STALL_S * 1000))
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
    def _frame(self, t):
        """Screen position of truck t's ground point and its forward / up
        vectors."""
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

    def _draw_truck(self, fb, t=None, body=BODY_C, cab=CAB_C, fr=None):
        """Truck t (default: yours); only yours shows the landing
        indicator. fr: its _frame, if known."""
        you = t is None
        if you:
            t = self.truck
        if fr is None:
            fr = self._frame(t)
        bx, by, fx, fy, ux, uy = fr
        if t.state == phys.CRASHED and (time.ticks_ms() // 120) & 1:
            body = ui.WHITE
        self._quad(fb, _CHASSIS, fr, body)
        self._quad(fb, _CABIN, fr, cab)
        self._quad(fb, _WINDOW, fr, WIN_C)
        wheel = WHEEL_C
        if you and t.state == phys.AIR and self.opts["wheel"]:
            # landing indicator: how it would go if we landed now
            wheel = GRADE_C[t.landing_grade()]
        for x, y in _WHEELS:
            wx = int(bx + fx * x + ux * y + 0.5)
            wy = int(by + fy * x + uy * y + 0.5)
            fb.ellipse(wx, wy, WHEEL_R, WHEEL_R, wheel, True)
            fb.pixel(wx, wy, HUB_C)

    def _draw_trucks(self, fb):
        """The ghosts, then you on top."""
        for g, (_, body, cab) in zip(self.ghosts, GHOSTS):
            self._draw_truck(fb, g.t, body, cab)
        self._draw_truck(fb)

    def _draw_racer(self, fb, i, fr):
        """Racer i (ghosts 0..3, then you) with its frame fr."""
        if i < len(self.ghosts):
            _, body, cab = GHOSTS[i]
            self._draw_truck(fb, self.ghosts[i].t, body, cab, fr)
        else:
            self._draw_truck(fb, None, BODY_C, CAB_C, fr)

    def _racers(self):
        return [g.t for g in self.ghosts] + [self.truck]

    def _truck_rect(self, t, fr=None):
        bx, by, fx, fy, ux, uy = fr or self._frame(t)
        x0 = x1 = bx
        y0 = y1 = by
        for x, y in ((-9, 4), (9, 4), (9, 8), (-9, 8), (5, 12), (-3, 12),
                     (-6, 0), (6, 0)):
            px = bx + fx * x + ux * y
            py = by + fy * x + uy * y
            if px < x0:
                x0 = px
            if px > x1:
                x1 = px
            if py < y0:
                y0 = py
            if py > y1:
                y1 = py
        m = WHEEL_R + 2
        x0 = int(x0) - m
        y0 = int(y0) - m
        return (x0, y0, int(x1) + m + 1 - x0, int(y1) + m + 1 - y0)

    # ---------- background ----------
    def _fill_run(self, fb, d0, d1, color):
        """Ground slices d0..d1 (whole degrees, d1 - d0 < RUN) as one
        polygon: the surface points, then the inner edge back."""
        sx, sy, ix, iy = self._sx, self._sy, self._ix, self._iy
        p = self._run
        k = 0
        for d in range(d0, d1 + 2):
            a = d % 360
            p[k] = sx[a]
            p[k + 1] = sy[a]
            k += 2
        for d in range(d1 + 1, d0 - 1, -1):
            a = d % 360
            p[k] = ix[a]
            p[k + 1] = iy[a]
            k += 2
        fb.poly(0, 0, self._run_mv[:k], color, True)

    def _draw_soil(self, fb, d0, d1):
        """Terrain band (and its surface line) for whole degrees d0..d1.
        Runs of plain ground, mud or boost pads are filled as one polygon
        each; lava and cracks slice by slice."""
        sx, sy, ix, iy = self._sx, self._sy, self._ix, self._iy
        q = self._poly
        tr = self.track
        kind = tr.kind
        d = d0
        while d <= d1:
            a = d % 360
            k = kind[a]
            if k == tracks.LAVA or k == tracks.CRACK:
                b = (d + 1) % 360
                q[0] = ix[a]
                q[1] = iy[a]
                q[2] = sx[a]
                q[3] = sy[a]
                q[4] = sx[b]
                q[5] = sy[b]
                q[6] = ix[b]
                q[7] = iy[b]
                if k == tracks.LAVA:
                    fb.poly(0, 0, q, tracks.LAVA_C, True)
                    fb.line(sx[a], sy[a], sx[b], sy[b], tracks.LAVA_TOP_C)
                else:
                    # cracked ground: the soil with dark zigzag cracks and
                    # a broken surface line
                    fb.poly(0, 0, q, tr.soil_c, True)
                    if a % 2 == 0:
                        fb.line(sx[a], sy[a], sx[b], sy[b], tr.top_c)
                    mx = (sx[a] + sx[b] + ix[a] + ix[b]) // 4
                    my = (sy[a] + sy[b] + iy[a] + iy[b]) // 4
                    if a % 2:
                        fb.line(sx[a], sy[a], mx, my, 0)
                        fb.line(mx, my, ix[b], iy[b], 0)
                    else:
                        fb.line(sx[b], sy[b], mx, my, 0)
                        fb.line(mx, my, ix[a], iy[a], 0)
                d += 1
                continue
            # a run of the same kind
            e = d
            while e < d1 and e - d < RUN - 1 and kind[(e + 1) % 360] == k:
                e += 1
            self._fill_run(fb, d, e,
                           tracks.MUD_C if k == tracks.MUD else tr.soil_c)
            for x in range(d, e + 1):
                a = x % 360
                b = (x + 1) % 360
                if k == tracks.BOOST:
                    # a bright double line: the pad
                    fb.line(sx[a], sy[a], sx[b], sy[b], tracks.BOOST_C)
                    fb.line((sx[a] * 3 + ix[a]) // 4, (sy[a] * 3 + iy[a]) // 4,
                            (sx[b] * 3 + ix[b]) // 4, (sy[b] * 3 + iy[b]) // 4,
                            tracks.BOOST_C)
                elif k != tracks.MUD:
                    fb.line(sx[a], sy[a], sx[b], sy[b], tr.top_c)
            d = e + 1

    def _core_band(self, fb, a0, a1, color, deep=False):
        """The planet core from the HUD ring (HUD_R; deep: CORE_R) out to
        the soil, angles a0..a1, as one polygon in 3 degree steps
        (precomputed points: no trig here)."""
        ix, iy = self._ix, self._iy
        hx, hy = (self._dx, self._dy) if deep else (self._hx, self._hy)
        p = self._run
        d0 = int(math.floor(a0))
        n = min(RUN, (int(math.ceil(a1)) - d0 + 2) // 3 + 1)
        k = 0
        for i in range(n + 1):
            a = (d0 + i * 3) % 360
            p[k] = ix[a]
            p[k + 1] = iy[a]
            k += 2
        for i in range(n, -1, -1):
            a = (d0 + i * 3) % 360
            p[k] = hx[a]
            p[k + 1] = hy[a]
            k += 2
        fb.poly(0, 0, self._run_mv[:k], color, True)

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
            # (a truck on a diagonal: its rectangle's inner corner reaches
            # inside the HUD ring; redraw deeper, then the HUD again)
            deep = rmin < HUD_R + 2
            self._core_band(fb, a0, a1, tr.core_c, deep)
            if deep:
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
        if t.state == phys.GROUND:
            self._speed_seg = int(abs(t.v) / phys.SPEED_STEP + 0.5)
        seg = getattr(self, "_speed_seg", 0)
        heat = int(t.heat * HEAT_W + 0.5)
        hot = t.stall > 0 or t.heat >= HEAT_BLINK
        blink = hot and (self.race_ms // 150) % 2 == 0
        if st == COUNT:
            n = (self.count_ms + 999) // 1000
            return ("SET GAS", ui.GREY, "%d" % n, ui.WHITE, t.level, 0, heat,
                    False, False)
        fast = self._too_fast()
        if fast:
            # (blinks; more urgent than the landing feedback)
            line1 = "TOO FAST" if (self.race_ms // 200) % 2 == 0 else ""
            c1 = ui.RED
        elif self._feedback:
            line1, c1 = self._feedback[0], self._feedback[1]
        else:
            line1, c1 = "L%d/%d %s" % (min(self.lap, self.track.laps),
                                       self.track.laps,
                                       fmt_time(self.race_ms)), ui.GREY
        pos = self.position()
        return (line1, c1, "%d/%d" % (pos, len(GHOSTS) + 1),
                PLACE_C[0] if pos == 1 else ui.WHITE, t.level, seg, heat,
                blink, fast)

    def _too_fast(self):
        """On the ground, over the crack speed with cracks close ahead (or
        under you): the HUD warns (the TOO FAST option)."""
        t = self.truck
        if (not self.opts["fast"] or t.state != phys.GROUND or
                t.v <= phys.CRACK_V):
            return False
        for at, n in self.track.cracks:
            if ((at - t.a) % 360 <= phys.CRACK_WARN or
                    (t.a - at) % 360 < n):
                return True
        return False

    def _draw_hud(self, fb, content):
        line1, c1, line2, c2, level, seg, heat, blink, fast = content
        x, y, w, h = HUD_RECT
        fb.fill_rect(x, y, w, h, self.track.core_c)
        ui.text(fb, line1, CX, CY - 16, c1)
        ui.text(fb, line2, CX, CY - 1, c2, 2)
        # speed bar: one segment per SPEED_STEP px/s. Bright = your speed
        # (yellow past full gas speed: downhill), dim green up to the gas
        # you set (each level is a speed), orange = over it: braking. Red
        # when too fast for cracks ahead.
        x0 = CX - SPEED_SEGS * 4
        for i in range(SPEED_SEGS):
            if seg > i:
                c = (ui.RED if fast else
                     ui.ORANGE if level <= i < phys.LEVEL_MAX else
                     ui.GREEN if i < phys.LEVEL_MAX else ui.YELLOW)
            elif level > i:
                c = SET_C
            else:
                c = ui.DARK
            fb.fill_rect(x0 + i * 8, CY + 9, 6, 5, c)
        # engine heat: grey, orange, red; blinks when about to overheat
        # (or overheated)
        if not self.opts["heat"]:
            return
        fb.fill_rect(x0, CY + 18, HEAT_W, 3, ui.DARK)
        if heat and not blink:
            c = (ui.GREY if heat < HEAT_W // 2 else
                 ui.ORANGE if heat < HEAT_W * 4 // 5 else ui.RED)
            fb.fill_rect(x0, CY + 18, heat, 3, c)

    # ---------- screens ----------
    def _band(self, fb, h):
        fb.fill_rect(20, CY - h // 2, 200, h, 0)

    def _draw_records(self, fb, y):
        """E / N / H with your best place on this planet at each: the
        letter (dark = locked) and the place (gold = won, - = no race)."""
        for d in range(len(phys.DIFFS)):
            x = CX - 34 + d * 34
            open_ = self.unlocked(self.planet, d)
            ui.text(fb, phys.DIFFS[d][0][0], x - 5, y,
                    DIFF_C[d] if open_ else ui.DARK)
            place = self._record(self.planet, d)[0]
            if place:
                c = PLACE_C[min(place, len(PLACE_C)) - 1]
                ui.text(fb, "%d" % place, x + 5, y, c)
            else:
                ui.text(fb, "-", x + 5, y, ui.GREY if open_ else ui.DARK)

    def _how_to_open(self, d=None):
        """What opens planet / difficulty d here: a win before it."""
        i = self.planet
        if d is not None and d > 0 and (i == 0 or self.unlocked(i, d - 1)):
            return "win %s %s" % (tracks.PLANETS[i][0], phys.DIFFS[d - 1][0])
        if i == 0:
            return "win %s EASY" % tracks.PLANETS[0][0]
        return "win on %s" % tracks.PLANETS[i - 1][0]

    def _draw_all(self, fb):
        fb.fill(0)
        self._draw_planet(fb)
        st = self.state
        name = self.track.name
        if st == TITLE and self._on_opts:
            self._band(fb, 92)
            ui.text(fb, "ORBIT OFFROAD", CX, CY - 38, COLOR)
            ui.text(fb, "< OPTIONS >", CX, CY - 22, ui.WHITE, 2)
            ui.text(fb, "heat, landing help", CX, CY + 2, ui.GREY)
            ui.text(fb, "click: open", CX, CY + 26, ui.GREY)
            return
        if st == OPTS:
            self._band(fb, 104)
            ui.text(fb, "OPTIONS", CX, CY - 42, ui.WHITE, 2)
            for i in range(len(OPTIONS) + 1):
                y = CY - 20 + i * 13
                sel = i == self._opt_i
                if i < len(OPTIONS):
                    k, label, _ = OPTIONS[i]
                    on = self.opts[k]
                    s = "%-11s %3s" % (label, "ON" if on else "OFF")
                    c = (ui.YELLOW if sel else
                         ui.GREEN if on else ui.GREY)
                else:
                    s, c = "BACK", ui.YELLOW if sel else ui.GREY
                ui.text(fb, ("> %s <" if sel else "%s") % s, CX, y, c)
            return
        if st == TITLE:
            self._draw_truck(fb)
            self._band(fb, 92)
            ui.text(fb, "ORBIT OFFROAD", CX, CY - 38, COLOR)
            ui.text(fb, "< %s >" % name, CX, CY - 22, self.track.top_c, 2)
            ui.text(fb, "%d/%d" % (self.planet + 1, len(tracks.PLANETS)),
                    CX, CY - 6, ui.GREY)
            self._draw_records(fb, CY + 8)
            if self.unlocked(self.planet):
                ui.text(fb, "click: choose", CX, CY + 26, ui.GREY)
            else:
                ui.text(fb, "LOCKED", CX, CY + 22, ui.RED)
                ui.text(fb, self._how_to_open(), CX, CY + 34, ui.GREY)
            return
        if st == DIFF:
            self._draw_truck(fb)
            self._band(fb, 84)
            ui.text(fb, name, CX, CY - 32, self.track.top_c, 2)
            ui.text(fb, "< %s >" % phys.DIFFS[self.diff][0], CX, CY - 12,
                    DIFF_C[self.diff], 2)
            if not self.unlocked(self.planet, self.diff):
                ui.text(fb, "LOCKED", CX, CY + 6, ui.RED)
                ui.text(fb, self._how_to_open(self.diff), CX, CY + 18, ui.GREY)
                return
            place, ms = self._record()
            ui.text(fb, "%d trucks, %d laps"
                    % (len(GHOSTS) + 1, self.track.laps), CX, CY + 6, ui.GREY)
            ui.text(fb, "best %s %s" % (PLACE_N[place - 1],
                                        fmt_time(ms) if ms else "")
                    if place else "best -", CX, CY + 18, ui.GREY)
            ui.text(fb, "click: start", CX, CY + 30, ui.GREY)
            return
        if st == FINISH:
            self._band(fb, 124)
            p = self.place
            ui.text(fb, "%s PLACE%s" % (PLACE_N[p - 1], "!" if p == 1 else ""),
                    CX, CY - 52, PLACE_C[p - 1], 2)
            # the results: place, colour, name, time
            for n, (ms, who, body, you) in enumerate(self.results):
                y = CY - 34 + n * 11
                fb.fill_rect(CX - 52, y - 3, 6, 6, body)
                ui.text(fb, "%d %-4s %6s" % (n + 1, who, fmt_time(ms)),
                        CX + 6, y, ui.WHITE if you else ui.GREY)
            y = CY + 24
            for k in self.unlocked_now:
                ui.text(fb, "NEW: %s" % k, CX, y, ui.CYAN)
                y += 11
            if not self.unlocked_now:
                ui.text(fb, "NEW RECORD!" if self.new_best else
                        "record %s" % fmt_time(self._record()[1]), CX, y,
                        ui.YELLOW if self.new_best else ui.GREY)
                y += 11
            ui.text(fb, "click: planets", CX, CY + 48, ui.GREY)
            return
        if st in (COUNT, RACE, PAUSED):
            self._draw_trucks(fb)
        else:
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
            self._prev_rects = [self._truck_rect(t) for t in self._racers()]
            self._tick = 0
            return
        st = self.state
        if st not in (COUNT, RACE):
            return
        racers = self._racers()
        olds = self._prev_rects
        # you every frame, the ghosts every other frame (half of them each
        # frame), plus any ghost a repair would cut into
        self._tick += 1
        me = len(racers) - 1
        todo = [i for i in range(me) if (i + self._tick) % 2] + [me]
        while True:
            fix = merge_rects([olds[i] for i in todo])
            more = [i for i in range(me) if i not in todo and
                    any(o[0] < r[0] + r[2] and r[0] < o[0] + o[2] and
                        o[1] < r[1] + r[3] and r[1] < o[1] + o[3]
                        for o in (olds[i],) for r in fix)]
            if not more:
                break
            todo += more
        todo.sort()
        for r in fix:
            self._repair(fb, r)
        # HUD before the trucks: its box may touch a truck's corner
        content = self._hud_content()
        hud = content != self._hud_key
        if hud:
            self._hud_key = content
            self._draw_hud(fb, content)
        dirty = []
        for i in todo:                  # (ghosts first, you on top)
            fr = self._frame(racers[i])
            self._draw_racer(fb, i, fr)
            new = self._truck_rect(racers[i], fr)
            dirty.append(ui.union(olds[i], new))
            olds[i] = new
        for x, y, w, h in merge_rects(dirty):
            display.show_rect(x, y, w, h)
        if hud:
            display.show_rect(*HUD_RECT)
