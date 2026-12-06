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

# TITLE = the planets screen
TITLE, DIFFICULTY, COUNT, RACE, PAUSED, FINISH, OPTS = range(7)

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
SET_COLOR = ui.rgb(20, 85, 20)  # speed bar: up to the gas you set

# truck colours
BODY_COLOR = ui.rgb(230, 60, 40)
CABIN_COLOR = ui.rgb(255, 120, 90)
WINDOW_COLOR = ui.rgb(150, 220, 255)
WHEEL_COLOR = ui.rgb(50, 50, 55)
HUB_COLOR = ui.rgb(170, 170, 170)
STAR_COLOR = ui.rgb(90, 90, 110)

DIFFICULTY_COLORS = (ui.GREEN, ui.YELLOW, ui.RED)     # Easy / Normal / Hard
EASY = 0

# the race: 3 ghosts on a staggered grid, you at the back
GRID = 10                   # degrees between trucks on the grid
GHOSTS = (                  # name, body, cabin (fastest first)
    ("BLUE", ui.rgb(50, 110, 255), ui.rgb(130, 170, 255)),
    ("LIME", ui.rgb(80, 200, 40), ui.rgb(160, 240, 120)),
    ("PINK", ui.rgb(230, 70, 200), ui.rgb(255, 150, 230)),
)
# 1st gold, 2nd silver, 3rd bronze
PLACE_COLORS = (ui.rgb(255, 205, 0), ui.rgb(200, 200, 210),
                ui.rgb(205, 127, 50), ui.GREY)
PLACE_NAMES = ("1ST", "2ND", "3RD", "4TH")

# old saves (medals, phase 10): bronze times that opened the next planet
OLD_BRONZE = {"DESERT": 62.0, "MOON": 60.5, "ICE": 80.0, "JUNGLE": 57.0,
              "VOLCANO": 49.5}
OLD_BONUS = (1.10, 1.0, 0.90)

# wheel colour in the air = landing indicator
GRADE_COLORS = {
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
    merged = []
    for rect in rects:
        i = 0
        while i < len(merged):
            other = merged[i]
            union_rect = ui.union(other, rect)
            areas = other[2] * other[3] + rect[2] * rect[3]
            if (union_rect[2] <= MERGE_MAX and union_rect[3] <= MERGE_MAX and
                    union_rect[2] * union_rect[3] <= areas * 7 // 10):
                rect = union_rect
                merged.pop(i)
                i = 0
            else:
                i += 1
        merged.append(rect)
    return merged


def _overlaps(a, b):
    """Do rectangles a and b (x, y, w, h) overlap?"""
    return (a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and
            a[1] < b[1] + b[3] and b[1] < a[1] + a[3])


def format_time(ms):
    """A race time as text: 24.5 or 1:04.5."""
    secs = ms / 1000
    if secs < 60:
        return "%.1f" % secs
    return "%d:%04.1f" % (secs // 60, secs % 60)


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
            for race in data.get("races", {}).values():
                race[1] = 0
            data["laps"] = tracks.LAPS
            self.ctx.settings.set("offroad", data)
            self.ctx.settings.save()
        self.difficulty = data.get("diff", EASY)
        self.planet = data.get("planet", 0)
        if (not 0 <= self.planet < len(tracks.PLANETS) or
                not self.unlocked(self.planet)):
            self.planet = 0
        saved = data.get("opts", {})
        self.options = {key: saved.get(key, default)
                        for key, _, default in OPTIONS}
        self._on_options = False   # the planet list shows OPTIONS
        self._option_index = 0     # selected line on the options screen
        self.track = self.truck = None
        self.ghosts = []
        self._poly = array("h", [0] * 8)
        # one polygon for a run of ground (RUN degrees at most) or a band
        self._run_poly = array("h", [0] * (4 * (RUN + 1)))
        self._run_view = memoryview(self._run_poly)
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
        self._top_x = self._top_y = None
        self._inner_x = self._inner_y = None
        self._hud_ring_x = self._hud_ring_y = None
        self._core_ring_x = self._core_ring_y = None
        gc.collect()
        self.track = tracks.PLANETS[self.planet][1](seed=seed)
        self._precompute()
        self.truck = phys.Truck(self.track, tracks.START, self.difficulty)
        self._apply_options(self.truck)
        self._needs_full_redraw = True

    def _apply_options(self, truck):
        """Your truck with the options: heat x1 or none, auto-level or
        none (the ghosts keep the difficulty's own)."""
        truck.heat_factor = 1.0 if self.options["heat"] else 0.0
        if not self.options["level"]:
            truck.gyro = 0.0

    # ---------- planet geometry (computed once) ----------
    def _precompute(self):
        track = self.track
        top_x = array("h", [0] * 360)
        top_y = array("h", [0] * 360)
        inner_x = array("h", [0] * 360)
        inner_y = array("h", [0] * 360)
        hud_ring_x = array("h", [0] * 360)     # the HUD ring (core repairs)
        hud_ring_y = array("h", [0] * 360)
        core_ring_x = array("h", [0] * 360)     # a deeper ring (core repairs)
        core_ring_y = array("h", [0] * 360)
        inner_r = track.base_radius - 3
        for deg in range(360):
            cos_d = math.cos(deg * D2R)
            sin_d = math.sin(deg * D2R)
            radius = track.surface(deg)
            top_x[deg] = int(CX + radius * cos_d + 0.5)
            top_y[deg] = int(CY + radius * sin_d + 0.5)
            inner_x[deg] = int(CX + inner_r * cos_d + 0.5)
            inner_y[deg] = int(CY + inner_r * sin_d + 0.5)
            hud_ring_x[deg] = int(CX + HUD_R * cos_d + 0.5)
            hud_ring_y[deg] = int(CY + HUD_R * sin_d + 0.5)
            core_ring_x[deg] = int(CX + CORE_R * cos_d + 0.5)
            core_ring_y[deg] = int(CY + CORE_R * sin_d + 0.5)
        self._top_x, self._top_y = top_x, top_y
        self._inner_x, self._inner_y = inner_x, inner_y
        self._hud_ring_x, self._hud_ring_y = hud_ring_x, hud_ring_y
        self._core_ring_x, self._core_ring_y = core_ring_x, core_ring_y
        stars = []
        seed = 12345
        for _ in range(40):
            # tiny LCG: the same sky every time, without random's state
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            angle = (seed % 3600) / 10
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            star_r = 92 + seed % 27
            stars.append((int(CX + star_r * math.cos(angle * D2R)),
                          int(CY + star_r * math.sin(angle * D2R))))
        self._stars = stars

    # ---------- race state ----------
    def _data(self):
        return self.ctx.settings.get("offroad")

    @staticmethod
    def _race_key(planet, difficulty):
        return "%s/%s" % (tracks.PLANETS[planet][0],
                          phys.DIFFICULTIES[difficulty][0])

    def _migrate(self, data):
        """First start of the racing version: Desert Easy is open. An old
        (medal) save keeps what it had open: Desert at every difficulty,
        and each planet after a bronze on the one before."""
        keys = [self._race_key(0, EASY)]
        if data:
            best = data.get("best", {})
            for planet in range(len(tracks.PLANETS)):
                for difficulty in range(len(phys.DIFFICULTIES)):
                    prev_ms = (best.get(self._race_key(planet - 1, difficulty),
                                        0) if planet else 0)
                    bronze = OLD_BRONZE[tracks.PLANETS[planet - 1][0]]
                    if planet == 0 or (prev_ms and prev_ms / 1000 *
                                       OLD_BONUS[difficulty] <= bronze):
                        if self._race_key(planet, difficulty) not in keys:
                            keys.append(self._race_key(planet, difficulty))
            data.pop("best", None)          # (5-lap times: not comparable)
        data["open"] = keys
        self.ctx.settings.set("offroad", data)
        self.ctx.settings.save()

    def _record(self, planet=None, difficulty=None):
        """(best place, best time ms) on the planet at the difficulty, or
        (0, 0) before the first race there."""
        if planet is None:
            planet, difficulty = self.planet, self.difficulty
        races = self._data().get("races", {})
        return tuple(races.get(self._race_key(planet, difficulty), (0, 0)))

    def unlocked(self, planet, difficulty=None):
        """The planet is open at the difficulty (without one: at any)."""
        keys = self._data().get("open", ())
        if difficulty is None:
            return any(self._race_key(planet, each) in keys
                       for each in range(len(phys.DIFFICULTIES)))
        return self._race_key(planet, difficulty) in keys

    def _open_difficulty(self):
        """Keep the difficulty if it is open here, else the hardest open."""
        if not self.unlocked(self.planet, self.difficulty):
            for difficulty in range(len(phys.DIFFICULTIES) - 1, -1, -1):
                if self.unlocked(self.planet, difficulty):
                    self.difficulty = difficulty
                    break

    def _save(self):
        data = self._data()
        data["diff"] = self.difficulty
        data["planet"] = self.planet
        data["opts"] = dict(self.options)
        self.ctx.settings.set("offroad", data)
        self.ctx.settings.save()

    def _new_race(self):
        """The grid: the ghosts in front (fastest first), you at the back.
        progress starts negative behind the line, so a lap is a lap."""
        track = self.track
        seed = time.ticks_ms() & 0xFFFF
        self.ghosts = []
        for i in range(len(GHOSTS)):
            truck = phys.Truck(track, tracks.START - i * GRID, self.difficulty)
            truck.progress = -i * GRID
            skill = ai.SKILLS[self.difficulty][i]
            self.ghosts.append(ai.Ghost(truck, skill, seed + i))
        back = len(GHOSTS) * GRID
        self.truck = phys.Truck(track, tracks.START - back, self.difficulty)
        self._apply_options(self.truck)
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
        self._needs_full_redraw = True

    def position(self):
        """Your place right now (1 = leading)."""
        my_progress = self.truck.progress
        place = 1
        for ghost in self.ghosts:
            if ghost.finish_ms or ghost.truck.progress > my_progress:
                place += 1
        return place

    def _finish(self):
        self.state = FINISH
        my_ms = self.race_ms
        # the ghosts still racing: their time at their average speed so far
        total = self.track.laps * 360
        results = [(my_ms, "YOU", BODY_COLOR, True)]
        for ghost, (name, body, _) in zip(self.ghosts, GHOSTS):
            ghost_ms = ghost.finish_ms
            if not ghost_ms:
                ghost_ms = int(my_ms * total / max(1.0, ghost.truck.progress))
                ghost_ms = max(ghost_ms, my_ms + 1)
            results.append((ghost_ms, name, body, False))
        results.sort(key=lambda result: result[0])
        self.results = results
        self.place = 1 + sum(1 for ghost in self.ghosts if ghost.finish_ms)
        data = self._data()
        races = data.setdefault("races", {})
        key = self._race_key(self.planet, self.difficulty)
        old_place, old_ms = self._record()
        self.new_best = not old_ms or my_ms < old_ms
        races[key] = [min(self.place, old_place or 9),
                      min(my_ms, old_ms or my_ms)]
        # a win opens the next planet (same difficulty) and the next
        # difficulty here
        self.unlocked_now = []
        if self.place == 1:
            keys = data.setdefault("open", [])
            for planet, difficulty in ((self.planet + 1, self.difficulty),
                                       (self.planet, self.difficulty + 1)):
                if (planet < len(tracks.PLANETS) and
                        difficulty < len(phys.DIFFICULTIES)):
                    key = self._race_key(planet, difficulty)
                    if key not in keys:
                        keys.append(key)
                        self.unlocked_now.append(key.replace("/", " "))
        self.ctx.settings.set("offroad", data)
        self.ctx.settings.save()
        self._needs_full_redraw = True

    # ---------- input ----------
    def enter(self):
        if self.state in (COUNT, RACE):
            self._resume_state = self.state
            self.state = PAUSED
        self._needs_full_redraw = True

    def on_event(self, evt, val):
        state = self.state
        step = 1 if val > 0 else -1
        if evt == LONG:
            if state == COUNT or state == RACE:
                self._resume_state = state      # pause, with resume / quit
                self.state = PAUSED
                self._needs_full_redraw = True
            elif state == DIFFICULTY or state == PAUSED or state == OPTS:
                self.state = TITLE          # back to the planets (quit race)
                self._needs_full_redraw = True
            else:
                self.ctx.apps.pop()
        elif evt == ROTATE:
            if state == RACE:
                self.truck.knob(val)
            elif state == COUNT:
                self.truck.set_level(val)   # dial in a speed before GO
            elif state == TITLE:
                self._browse(step)
            elif state == OPTS:
                self._option_index = ((self._option_index + step) %
                                      (len(OPTIONS) + 1))
                self._needs_full_redraw = True
            elif state == DIFFICULTY:
                self.difficulty = ((self.difficulty + step) %
                                   len(phys.DIFFICULTIES))
                self._needs_full_redraw = True
            elif state == FINISH:
                self.state = TITLE          # pick another planet
                self._needs_full_redraw = True
        elif evt == CLICK:
            if state == TITLE and self._on_options:
                self._option_index = 0
                self.state = OPTS
                self._needs_full_redraw = True
            elif state == OPTS:
                if self._option_index < len(OPTIONS):
                    key = OPTIONS[self._option_index][0]
                    self.options[key] = not self.options[key]
                    self._save()
                else:
                    self.state = TITLE      # BACK
                self._needs_full_redraw = True
            elif state == TITLE:
                if self.unlocked(self.planet):
                    self._open_difficulty()
                    self.state = DIFFICULTY
                    self._needs_full_redraw = True
            elif state == DIFFICULTY:
                if not self.unlocked(self.planet, self.difficulty):
                    return
                data = self._data()
                if (data.get("diff") != self.difficulty or
                        data.get("planet") != self.planet):
                    self._save()            # remember planet and difficulty
                self._load_planet(time.ticks_ms() & 0xFFFF)   # a new layout
                self._new_race()
            elif state == FINISH:
                self.state = TITLE          # back to the planets
                self._needs_full_redraw = True
            elif state == RACE:
                self.truck.jump()
            elif state == PAUSED:
                self.state = getattr(self, "_resume_state", RACE)
                self._needs_full_redraw = True

    def _browse(self, step):
        """Planet list: the planets, then OPTIONS (it keeps the planet
        behind it), round."""
        count = len(tracks.PLANETS)
        if self._on_options:
            self._on_options = False
            self.planet = 0 if step > 0 else count - 1
        elif self.planet + step in (-1, count):
            self._on_options = True
            self._needs_full_redraw = True
            return
        else:
            self.planet += step
        self._load_planet()

    # ---------- simulation ----------
    def update(self, dt):
        if dt > 50:
            dt = 50
        state = self.state
        if state == COUNT:
            self.count_ms -= dt
            if self.count_ms <= 0:
                self.state = RACE
            return
        if state != RACE:
            return
        self.race_ms += dt
        step_s = dt / 1000 / SUBSTEPS
        total = self.track.laps * 360
        for ghost in self.ghosts:
            ghost.drive(dt / 1000)
            ghost_truck = ghost.truck
            ghost_step_s = dt / 1000 / GHOST_SUBSTEPS
            for _ in range(GHOST_SUBSTEPS):
                ghost_truck.progress += ghost_truck.step(ghost_step_s)
            if not ghost.finish_ms and ghost_truck.progress >= total:
                ghost.finish_ms = self.race_ms
        truck = self.truck
        for _ in range(SUBSTEPS):
            truck.last_land = phys.LAND_NONE
            stalled = truck.stall > 0
            truck.progress += truck.step(step_s)
            if truck.last_land in LAND_TEXT:
                text, color = LAND_TEXT[truck.last_land]
                self._feedback = (text, color, FEEDBACK_MS)
            if truck.stall > 0 and not stalled:
                self._feedback = ("OVERHEAT!", ui.RED,
                                  int(phys.STALL_S * 1000))
        if self._feedback:
            text, color, ms_left = self._feedback
            ms_left -= dt
            self._feedback = (text, color, ms_left) if ms_left > 0 else None
        # laps: progress is unwrapped degrees from the start line
        laps_done = int(truck.progress // 360)
        if laps_done >= self.lap:
            self.laps.append(self.race_ms - self._lap_start)
            self._lap_start = self.race_ms
            self.lap = laps_done + 1
            if laps_done >= self.track.laps:
                self._finish()

    # ---------- truck drawing ----------
    def _truck_frame(self, truck):
        """Screen position of the truck's ground point and its forward / up
        vectors."""
        angle = truck.angle * D2R
        norm_x, norm_y = math.cos(angle), math.sin(angle)
        tan_x, tan_y = -norm_y, norm_x
        pitch = truck.tilt * D2R
        cos_p, sin_p = math.cos(pitch), math.sin(pitch)
        fwd_x = tan_x * cos_p + norm_x * sin_p
        fwd_y = tan_y * cos_p + norm_y * sin_p
        up_x = norm_x * cos_p - tan_x * sin_p
        up_y = norm_y * cos_p - tan_y * sin_p
        return (CX + norm_x * truck.radius, CY + norm_y * truck.radius,
                fwd_x, fwd_y, up_x, up_y)

    def _draw_quad(self, fb, points, frame, color):
        base_x, base_y, fwd_x, fwd_y, up_x, up_y = frame
        poly = self._poly
        i = 0
        for x, y in points:
            poly[i] = int(base_x + fwd_x * x + up_x * y + 0.5)
            poly[i + 1] = int(base_y + fwd_y * x + up_y * y + 0.5)
            i += 2
        fb.poly(0, 0, poly, color, True)

    def _draw_truck(self, fb, truck=None, body=BODY_COLOR, cabin=CABIN_COLOR,
                    frame=None):
        """A truck (default: yours); only yours shows the landing
        indicator. frame: its _truck_frame, if known."""
        you = truck is None
        if you:
            truck = self.truck
        if frame is None:
            frame = self._truck_frame(truck)
        base_x, base_y, fwd_x, fwd_y, up_x, up_y = frame
        if truck.state == phys.CRASHED and (time.ticks_ms() // 120) & 1:
            body = ui.WHITE
        self._draw_quad(fb, _CHASSIS, frame, body)
        self._draw_quad(fb, _CABIN, frame, cabin)
        self._draw_quad(fb, _WINDOW, frame, WINDOW_COLOR)
        wheel = WHEEL_COLOR
        if you and truck.state == phys.AIR and self.options["wheel"]:
            # landing indicator: how it would go if we landed now
            wheel = GRADE_COLORS[truck.landing_grade()]
        for x, y in _WHEELS:
            wheel_x = int(base_x + fwd_x * x + up_x * y + 0.5)
            wheel_y = int(base_y + fwd_y * x + up_y * y + 0.5)
            fb.ellipse(wheel_x, wheel_y, WHEEL_R, WHEEL_R, wheel, True)
            fb.pixel(wheel_x, wheel_y, HUB_COLOR)

    def _draw_trucks(self, fb):
        """The ghosts, then you on top."""
        for ghost, (_, body, cabin) in zip(self.ghosts, GHOSTS):
            self._draw_truck(fb, ghost.truck, body, cabin)
        self._draw_truck(fb)

    def _draw_racer(self, fb, i, frame):
        """Racer i (ghosts 0..3, then you) with its frame."""
        if i < len(self.ghosts):
            _, body, cabin = GHOSTS[i]
            self._draw_truck(fb, self.ghosts[i].truck, body, cabin, frame)
        else:
            self._draw_truck(fb, None, BODY_COLOR, CABIN_COLOR, frame)

    def _racers(self):
        return [ghost.truck for ghost in self.ghosts] + [self.truck]

    def _truck_rect(self, truck, frame=None):
        frame = frame or self._truck_frame(truck)
        base_x, base_y, fwd_x, fwd_y, up_x, up_y = frame
        x0 = x1 = base_x
        y0 = y1 = base_y
        for x, y in ((-9, 4), (9, 4), (9, 8), (-9, 8), (5, 12), (-3, 12),
                     (-6, 0), (6, 0)):
            corner_x = base_x + fwd_x * x + up_x * y
            corner_y = base_y + fwd_y * x + up_y * y
            if corner_x < x0:
                x0 = corner_x
            if corner_x > x1:
                x1 = corner_x
            if corner_y < y0:
                y0 = corner_y
            if corner_y > y1:
                y1 = corner_y
        margin = WHEEL_R + 2
        x0 = int(x0) - margin
        y0 = int(y0) - margin
        return (x0, y0, int(x1) + margin + 1 - x0, int(y1) + margin + 1 - y0)

    # ---------- background ----------
    def _fill_run(self, fb, first, last, color):
        """Ground slices first..last (whole degrees, last - first < RUN) as
        one polygon: the surface points, then the inner edge back."""
        top_x, top_y = self._top_x, self._top_y
        inner_x, inner_y = self._inner_x, self._inner_y
        poly = self._run_poly
        pos = 0
        for deg in range(first, last + 2):
            here = deg % 360
            poly[pos] = top_x[here]
            poly[pos + 1] = top_y[here]
            pos += 2
        for deg in range(last + 1, first - 1, -1):
            here = deg % 360
            poly[pos] = inner_x[here]
            poly[pos + 1] = inner_y[here]
            pos += 2
        fb.poly(0, 0, self._run_view[:pos], color, True)

    def _draw_soil(self, fb, first, last):
        """Terrain band (and its surface line) for whole degrees
        first..last. Runs of plain ground, mud or boost pads are filled as
        one polygon each; lava and cracks slice by slice."""
        top_x, top_y = self._top_x, self._top_y
        inner_x, inner_y = self._inner_x, self._inner_y
        poly = self._poly
        track = self.track
        kind = track.kind
        deg = first
        while deg <= last:
            here = deg % 360
            slice_kind = kind[here]
            if slice_kind == tracks.LAVA or slice_kind == tracks.CRACK:
                there = (deg + 1) % 360
                x0, y0 = top_x[here], top_y[here]       # the surface line
                x1, y1 = top_x[there], top_y[there]
                poly[0] = inner_x[here]
                poly[1] = inner_y[here]
                poly[2] = x0
                poly[3] = y0
                poly[4] = x1
                poly[5] = y1
                poly[6] = inner_x[there]
                poly[7] = inner_y[there]
                if slice_kind == tracks.LAVA:
                    fb.poly(0, 0, poly, tracks.LAVA_COLOR, True)
                    fb.line(x0, y0, x1, y1, tracks.LAVA_TOP_COLOR)
                else:
                    # cracked ground: the soil with dark zigzag cracks and
                    # a broken surface line
                    fb.poly(0, 0, poly, track.soil_color, True)
                    if here % 2 == 0:
                        fb.line(x0, y0, x1, y1, track.top_color)
                    mid_x = (x0 + x1 + inner_x[here] + inner_x[there]) // 4
                    mid_y = (y0 + y1 + inner_y[here] + inner_y[there]) // 4
                    if here % 2:
                        fb.line(x0, y0, mid_x, mid_y, 0)
                        fb.line(mid_x, mid_y, inner_x[there], inner_y[there],
                                0)
                    else:
                        fb.line(x1, y1, mid_x, mid_y, 0)
                        fb.line(mid_x, mid_y, inner_x[here], inner_y[here], 0)
                deg += 1
                continue
            # a run of the same kind
            run_end = deg
            while (run_end < last and run_end - deg < RUN - 1 and
                   kind[(run_end + 1) % 360] == slice_kind):
                run_end += 1
            self._fill_run(fb, deg, run_end,
                           tracks.MUD_COLOR if slice_kind == tracks.MUD
                           else track.soil_color)
            for slice_deg in range(deg, run_end + 1):
                here = slice_deg % 360
                there = (slice_deg + 1) % 360
                x0, y0 = top_x[here], top_y[here]       # the surface line
                x1, y1 = top_x[there], top_y[there]
                if slice_kind == tracks.BOOST:
                    # a bright double line: the pad
                    fb.line(x0, y0, x1, y1, tracks.BOOST_COLOR)
                    fb.line((x0 * 3 + inner_x[here]) // 4,
                            (y0 * 3 + inner_y[here]) // 4,
                            (x1 * 3 + inner_x[there]) // 4,
                            (y1 * 3 + inner_y[there]) // 4,
                            tracks.BOOST_COLOR)
                elif slice_kind != tracks.MUD:
                    fb.line(x0, y0, x1, y1, track.top_color)
            deg = run_end + 1

    def _core_band(self, fb, start_angle, end_angle, color, deep=False):
        """The planet core from the HUD ring (HUD_R; deep: CORE_R) out to
        the soil, angles start_angle..end_angle, as one polygon in 3 degree
        steps (precomputed points: no trig here)."""
        inner_x, inner_y = self._inner_x, self._inner_y
        if deep:
            ring_x, ring_y = self._core_ring_x, self._core_ring_y
        else:
            ring_x, ring_y = self._hud_ring_x, self._hud_ring_y
        poly = self._run_poly
        first = int(math.floor(start_angle))
        count = min(RUN, (int(math.ceil(end_angle)) - first + 2) // 3 + 1)
        pos = 0
        for i in range(count + 1):
            here = (first + i * 3) % 360
            poly[pos] = inner_x[here]
            poly[pos + 1] = inner_y[here]
            pos += 2
        for i in range(count, -1, -1):
            here = (first + i * 3) % 360
            poly[pos] = ring_x[here]
            poly[pos + 1] = ring_y[here]
            pos += 2
        fb.poly(0, 0, self._run_view[:pos], color, True)

    def _draw_flag(self, fb):
        angle = tracks.START * D2R
        radius = self.track.surface(tracks.START)
        x0 = int(CX + radius * math.cos(angle))
        y0 = int(CY + radius * math.sin(angle))
        fb.vline(x0, y0 - 14, 14, ui.WHITE)
        for col in range(3):
            for row in range(2):
                color = ui.WHITE if (col + row) & 1 else ui.BLACK
                fb.fill_rect(x0 + 1 + col * 3, y0 - 14 + row * 3, 3, 3, color)

    def _draw_planet(self, fb):
        track = self.track
        for x, y in self._stars:
            fb.pixel(x, y, STAR_COLOR)
        core_r = track.base_radius - 2
        fb.ellipse(CX, CY, core_r, core_r, track.core_color, True)
        self._draw_soil(fb, 0, 359)
        self._draw_flag(fb)

    def _repair(self, fb, rect):
        """Erase `rect` and redraw the background inside it."""
        x, y, w, h = rect
        fb.fill_rect(x, y, w, h, 0)
        track = self.track
        # angular span and nearest radius of the rectangle
        angles = []
        for corner_x, corner_y in ((x, y), (x + w, y), (x, y + h),
                                   (x + w, y + h)):
            angles.append(math.atan2(corner_y - CY, corner_x - CX) / D2R)
        base = angles[0]
        offsets = [ui.ang_diff(angle, base) for angle in angles]
        start_angle = base + min(offsets) - 1
        end_angle = base + max(offsets) + 1
        near_x = min(max(CX, x), x + w)
        near_y = min(max(CY, y), y + h)
        min_radius = math.sqrt((near_x - CX) ** 2 + (near_y - CY) ** 2)
        for star_x, star_y in self._stars:
            if x <= star_x < x + w and y <= star_y < y + h:
                fb.pixel(star_x, star_y, STAR_COLOR)
        if min_radius < track.base_radius:
            # (a truck on a diagonal: its rectangle's inner corner reaches
            # inside the HUD ring; redraw deeper, then the HUD again)
            deep = min_radius < HUD_R + 2
            self._core_band(fb, start_angle, end_angle, track.core_color, deep)
            if deep:
                self._hud_key = None          # erased part of the HUD
        self._draw_soil(fb, int(math.floor(start_angle)),
                        int(math.ceil(end_angle)))
        middle = (start_angle + end_angle) / 2
        half_span = (end_angle - start_angle) / 2
        if abs(ui.ang_diff(tracks.START, middle)) <= half_span + 6:
            self._draw_flag(fb)

    # ---------- HUD ----------
    def _hud_content(self):
        state = self.state
        truck = self.truck
        # speed bar in segments of SPEED_STEP; in the air the speed along
        # the ground is not known, keep the last
        if truck.state == phys.GROUND:
            self._speed_seg = int(abs(truck.speed) / phys.SPEED_STEP + 0.5)
        seg = getattr(self, "_speed_seg", 0)
        heat = int(truck.heat * HEAT_W + 0.5)
        hot = truck.stall > 0 or truck.heat >= HEAT_BLINK
        blink = hot and (self.race_ms // 150) % 2 == 0
        if state == COUNT:
            secs_left = (self.count_ms + 999) // 1000
            return ("SET GAS", ui.GREY, "%d" % secs_left, ui.WHITE,
                    truck.level, 0, heat, False, False)
        fast = self._too_fast()
        if fast:
            # (blinks; more urgent than the landing feedback)
            line1 = "TOO FAST" if (self.race_ms // 200) % 2 == 0 else ""
            color1 = ui.RED
        elif self._feedback:
            line1, color1 = self._feedback[0], self._feedback[1]
        else:
            line1 = "L%d/%d %s" % (min(self.lap, self.track.laps),
                                   self.track.laps, format_time(self.race_ms))
            color1 = ui.GREY
        pos = self.position()
        return (line1, color1, "%d/%d" % (pos, len(GHOSTS) + 1),
                PLACE_COLORS[0] if pos == 1 else ui.WHITE, truck.level, seg,
                heat, blink, fast)

    def _too_fast(self):
        """On the ground, over the crack speed with cracks close ahead (or
        under you): the HUD warns (the TOO FAST option)."""
        truck = self.truck
        if (not self.options["fast"] or truck.state != phys.GROUND or
                truck.speed <= phys.CRACK_SPEED):
            return False
        for at, length in self.track.cracks:
            if ((at - truck.angle) % 360 <= phys.CRACK_WARN or
                    (truck.angle - at) % 360 < length):
                return True
        return False

    def _draw_hud(self, fb, content):
        line1, color1, line2, color2, level, seg, heat, blink, fast = content
        x, y, w, h = HUD_RECT
        fb.fill_rect(x, y, w, h, self.track.core_color)
        ui.text(fb, line1, CX, CY - 16, color1)
        ui.text(fb, line2, CX, CY - 1, color2, 2)
        # speed bar: one segment per SPEED_STEP px/s. Bright = your speed
        # (yellow past full gas speed: downhill), dim green up to the gas
        # you set (each level is a speed), orange = over it: braking. Red
        # when too fast for cracks ahead.
        bar_x = CX - SPEED_SEGS * 4
        for i in range(SPEED_SEGS):
            if seg > i:
                color = (ui.RED if fast else
                         ui.ORANGE if level <= i < phys.LEVEL_MAX else
                         ui.GREEN if i < phys.LEVEL_MAX else ui.YELLOW)
            elif level > i:
                color = SET_COLOR
            else:
                color = ui.DARK
            fb.fill_rect(bar_x + i * 8, CY + 9, 6, 5, color)
        # engine heat: grey, orange, red; blinks when about to overheat
        # (or overheated)
        if not self.options["heat"]:
            return
        fb.fill_rect(bar_x, CY + 18, HEAT_W, 3, ui.DARK)
        if heat and not blink:
            color = (ui.GREY if heat < HEAT_W // 2 else
                     ui.ORANGE if heat < HEAT_W * 4 // 5 else ui.RED)
            fb.fill_rect(bar_x, CY + 18, heat, 3, color)

    # ---------- screens ----------
    def _draw_band(self, fb, height):
        fb.fill_rect(20, CY - height // 2, 200, height, 0)

    def _draw_records(self, fb, y):
        """E / N / H with your best place on this planet at each: the
        letter (dark = locked) and the place (gold = won, - = no race)."""
        for difficulty in range(len(phys.DIFFICULTIES)):
            x = CX - 34 + difficulty * 34
            is_open = self.unlocked(self.planet, difficulty)
            ui.text(fb, phys.DIFFICULTIES[difficulty][0][0], x - 5, y,
                    DIFFICULTY_COLORS[difficulty] if is_open else ui.DARK)
            place = self._record(self.planet, difficulty)[0]
            if place:
                color = PLACE_COLORS[min(place, len(PLACE_COLORS)) - 1]
                ui.text(fb, "%d" % place, x + 5, y, color)
            else:
                ui.text(fb, "-", x + 5, y, ui.GREY if is_open else ui.DARK)

    def _how_to_open(self, difficulty=None):
        """What opens this planet / difficulty: a win before it."""
        planet = self.planet
        if (difficulty is not None and difficulty > 0 and
                (planet == 0 or self.unlocked(planet, difficulty - 1))):
            return "win %s %s" % (tracks.PLANETS[planet][0],
                                  phys.DIFFICULTIES[difficulty - 1][0])
        if planet == 0:
            return "win %s EASY" % tracks.PLANETS[0][0]
        return "win on %s" % tracks.PLANETS[planet - 1][0]

    def _draw_all(self, fb):
        fb.fill(0)
        self._draw_planet(fb)
        state = self.state
        name = self.track.name
        if state == TITLE and self._on_options:
            self._draw_band(fb, 92)
            ui.text(fb, "ORBIT OFFROAD", CX, CY - 38, COLOR)
            ui.text(fb, "< OPTIONS >", CX, CY - 22, ui.WHITE, 2)
            ui.text(fb, "heat, landing help", CX, CY + 2, ui.GREY)
            ui.text(fb, "click: open", CX, CY + 26, ui.GREY)
            return
        if state == OPTS:
            self._draw_band(fb, 104)
            ui.text(fb, "OPTIONS", CX, CY - 42, ui.WHITE, 2)
            for i in range(len(OPTIONS) + 1):
                y = CY - 20 + i * 13
                selected = i == self._option_index
                if i < len(OPTIONS):
                    key, label, _ = OPTIONS[i]
                    enabled = self.options[key]
                    line = "%-11s %3s" % (label, "ON" if enabled else "OFF")
                    color = (ui.YELLOW if selected else
                             ui.GREEN if enabled else ui.GREY)
                else:
                    line, color = "BACK", ui.YELLOW if selected else ui.GREY
                ui.text(fb, ("> %s <" if selected else "%s") % line, CX, y,
                        color)
            return
        if state == TITLE:
            self._draw_truck(fb)
            self._draw_band(fb, 92)
            ui.text(fb, "ORBIT OFFROAD", CX, CY - 38, COLOR)
            ui.text(fb, "< %s >" % name, CX, CY - 22, self.track.top_color, 2)
            ui.text(fb, "%d/%d" % (self.planet + 1, len(tracks.PLANETS)),
                    CX, CY - 6, ui.GREY)
            self._draw_records(fb, CY + 8)
            if self.unlocked(self.planet):
                ui.text(fb, "click: choose", CX, CY + 26, ui.GREY)
            else:
                ui.text(fb, "LOCKED", CX, CY + 22, ui.RED)
                ui.text(fb, self._how_to_open(), CX, CY + 34, ui.GREY)
            return
        if state == DIFFICULTY:
            self._draw_truck(fb)
            self._draw_band(fb, 84)
            ui.text(fb, name, CX, CY - 32, self.track.top_color, 2)
            ui.text(fb, "< %s >" % phys.DIFFICULTIES[self.difficulty][0], CX,
                    CY - 12, DIFFICULTY_COLORS[self.difficulty], 2)
            if not self.unlocked(self.planet, self.difficulty):
                ui.text(fb, "LOCKED", CX, CY + 6, ui.RED)
                ui.text(fb, self._how_to_open(self.difficulty), CX, CY + 18,
                        ui.GREY)
                return
            place, record_ms = self._record()
            ui.text(fb, "%d trucks, %d laps"
                    % (len(GHOSTS) + 1, self.track.laps), CX, CY + 6, ui.GREY)
            if place:
                best = "best %s %s" % (PLACE_NAMES[place - 1],
                                       format_time(record_ms)
                                       if record_ms else "")
            else:
                best = "best -"
            ui.text(fb, best, CX, CY + 18, ui.GREY)
            ui.text(fb, "click: start", CX, CY + 30, ui.GREY)
            return
        if state == FINISH:
            self._draw_band(fb, 124)
            place = self.place
            ui.text(fb, "%s PLACE%s" % (PLACE_NAMES[place - 1],
                                        "!" if place == 1 else ""),
                    CX, CY - 52, PLACE_COLORS[place - 1], 2)
            # the results: place, colour, name, time
            for row, (ms, who, body, you) in enumerate(self.results):
                y = CY - 34 + row * 11
                fb.fill_rect(CX - 52, y - 3, 6, 6, body)
                ui.text(fb, "%d %-4s %6s" % (row + 1, who, format_time(ms)),
                        CX + 6, y, ui.WHITE if you else ui.GREY)
            y = CY + 24
            for opened in self.unlocked_now:
                ui.text(fb, "NEW: %s" % opened, CX, y, ui.CYAN)
                y += 11
            if not self.unlocked_now:
                ui.text(fb, "NEW RECORD!" if self.new_best else
                        "record %s" % format_time(self._record()[1]), CX, y,
                        ui.YELLOW if self.new_best else ui.GREY)
                y += 11
            ui.text(fb, "click: planets", CX, CY + 48, ui.GREY)
            return
        if state in (COUNT, RACE, PAUSED):
            self._draw_trucks(fb)
        else:
            self._draw_truck(fb)
        content = self._hud_content()
        self._draw_hud(fb, content)
        self._hud_key = content
        if state == PAUSED:
            self._draw_band(fb, 48)
            ui.text(fb, "PAUSED", CX, CY - 12, ui.WHITE, 2)
            ui.text(fb, "click: resume", CX, CY + 4, ui.GREY)
            ui.text(fb, "long: quit race", CX, CY + 16, ui.GREY)

    def render(self, display):
        fb = display.fb
        if self._needs_full_redraw:
            self._needs_full_redraw = False
            self._draw_all(fb)
            display.show()
            self._prev_rects = [self._truck_rect(truck)
                                for truck in self._racers()]
            self._frame_count = 0
            return
        state = self.state
        if state not in (COUNT, RACE):
            return
        racers = self._racers()
        old_rects = self._prev_rects
        # you every frame, the ghosts every other frame (half of them each
        # frame), plus any ghost a repair would cut into
        self._frame_count += 1
        you_i = len(racers) - 1
        redraw = [i for i in range(you_i)
                  if (i + self._frame_count) % 2] + [you_i]
        while True:
            repairs = merge_rects([old_rects[i] for i in redraw])
            extra = [i for i in range(you_i) if i not in redraw and
                     any(_overlaps(old_rects[i], fix_rect)
                         for fix_rect in repairs)]
            if not extra:
                break
            redraw += extra
        redraw.sort()
        for rect in repairs:
            self._repair(fb, rect)
        # HUD before the trucks: its box may touch a truck's corner
        content = self._hud_content()
        hud_changed = content != self._hud_key
        if hud_changed:
            self._hud_key = content
            self._draw_hud(fb, content)
        dirty = []
        for i in redraw:                  # (ghosts first, you on top)
            frame = self._truck_frame(racers[i])
            self._draw_racer(fb, i, frame)
            new_rect = self._truck_rect(racers[i], frame)
            dirty.append(ui.union(old_rects[i], new_rect))
            old_rects[i] = new_rect
        for x, y, w, h in merge_rects(dirty):
            display.show_rect(x, y, w, h)
        if hud_changed:
            display.show_rect(*HUD_RECT)
