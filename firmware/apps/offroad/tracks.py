"""Orbit OffRoad planets.

A planet is a disc of radius R0 with terrain on top: a height (px above
R0) for every degree around it. Heights are built from a few smooth
"dune" waves plus ramps (a straight rise that ends in a drop, so the
truck takes off at the top). Angles: 0 = right, 90 = bottom, 270 = top;
the truck drives clockwise (increasing angle) and starts at the top.
"""

import math
from array import array
from core import ui

START = 270            # start / finish line (top of the planet)
FLAT = 14              # degrees kept flat on each side of the start line
LAPS = 5
WHEELBASE = 12         # px between the truck's wheels


SOIL, MUD, BOOST, LAVA, CRACK = range(5)   # surface kinds (per degree)
# degrees: steeper than this is a wall / a drop, not ground you stand on
STEEP = 55
BOOST_W = 3            # degrees per boost pad
PIT_LIP = 6            # px: a lava pit's far rim stands this much higher...
PIT_TAPER = 12         # ...sloping back down over this many degrees

MUD_C = ui.rgb(85, 50, 25)
BOOST_C = ui.rgb(0, 230, 255)
LAVA_C = ui.rgb(255, 80, 0)
LAVA_TOP_C = ui.rgb(255, 210, 0)


class Track:
    """A planet: its ground shape, surface kinds per degree, colours and
    hazards."""

    def __init__(self, name, r0, gravity, laps, dunes, ramps,
                 core_c, soil_c, top_c, grip=1.0,
                 mud=(), boosts=(), pits=(), shapes=(), gaps=(),
                 land_tol=1.0, drag=0.0, cracks=()):
        self.name = name
        self.r0 = r0
        self.g = gravity
        self.grip = grip          # 1 = normal; lower = ice (slow to react)
        self.drag = drag          # ground drag per px/s (sand)
        self.land_tol = land_tol  # x the landing angle limits (ice: stricter)
        self.laps = laps
        self.core_c = core_c      # planet inside
        self.soil_c = soil_c      # terrain band
        self.top_c = top_c        # thin surface line
        self.mud = mud            # (start, length): slows you down
        self.boosts = boosts      # start angles of boost pads
        self.pits = pits          # (start, length, depth): lava, jump it
        # (start, length, depth): lava right after a ramp: fly over it fast
        self.gaps = gaps
        # (start, length): cracked ground, breaks under a truck faster than
        # CRACK_V
        self.cracks = cracks
        h = array("f", [0.0] * 360)
        for d in range(360):
            a = d * ui.D2R
            v = 0.0
            for amp, freq, phase in dunes:
                v += amp * (1 + math.sin(freq * a + phase)) / 2
            # flatten around the start line so every race starts level
            off = abs(ui.ang_diff(d, START))
            if off < FLAT + 10:
                k = max(0.0, (off - FLAT) / 10)
                k = k * k * (3 - 2 * k)       # smooth: no kink to fly off
                v = v * k + _base(dunes) * (1 - k)
            h[d] = v
        for at, length, height in ramps:
            for i in range(length + 1):
                h[(at + i) % 360] += height * i / length
        for at, pts in shapes:
            # a hill drawn as (degree, height px) points joined by lines
            for j in range(len(pts) - 1):
                (d0, h0), (d1, h1) = pts[j], pts[j + 1]
                for d in range(d0, d1):
                    h[(at + d) % 360] += h0 + (h1 - h0) * (d - d0) / (d1 - d0)
            h[(at + pts[-1][0]) % 360] += pts[-1][1]
        kind = bytearray(360)
        for at, length, depth in gaps:
            # lava below both rims: too slow off the ramp and you fall in
            level = min(h[at % 360], h[(at + length) % 360]) - depth
            for i in range(1, length):
                h[(at + i) % 360] = level
            for i in range(length):
                kind[(at + i) % 360] = LAVA
        for at, length, depth in pits:
            # a dip filled with lava `depth` px below the near rim, steep
            # sides, touching the lava = crash. The far rim is a raised lip
            # (PIT_LIP px, tapering away): rolling off the near rim without
            # jumping hits the lip instead of gliding across.
            level = h[at % 360] - depth
            for i in range(1, length):
                h[(at + i) % 360] = level
            for i in range(PIT_TAPER):
                h[(at + length + i) % 360] += PIT_LIP * (1 - i / PIT_TAPER)
            for i in range(length):
                kind[(at + i) % 360] = LAVA
        for at, length in mud:
            for i in range(length):
                kind[(at + i) % 360] = MUD
        for at, length in cracks:
            for i in range(length):
                kind[(at + i) % 360] = CRACK
        for at in boosts:
            for i in range(BOOST_W):
                kind[(at + i) % 360] = BOOST
        self.h = h
        self.kind = kind

    def height(self, deg):
        """Terrain height at any angle (linear between whole degrees)."""
        deg %= 360
        i = int(deg)
        f = deg - i
        h = self.h
        return h[i] + (h[(i + 1) % 360] - h[i]) * f

    def kind_at(self, deg):
        """Surface kind (SOIL, MUD, ...) at angle deg."""
        return self.kind[int(deg % 360)]

    def surface(self, deg):
        """Radius of the ground at angle deg."""
        return self.r0 + self.height(deg)

    def slope(self, deg, half=0.5):
        """Ground angle in degrees, + = uphill when driving clockwise,
        measured between deg - half and deg + half."""
        r = self.surface(deg)
        dh = self.height(deg + half) - self.height(deg - half)
        return math.atan2(dh, 2 * half * r * ui.D2R) / ui.D2R

    def ground_slope(self, deg, s=None):
        """Slope of the ground the truck stands on. Right at a ramp edge or a
        drop the half-degree window catches the near-vertical face; use the
        ground on the other side of it instead. s: slope(deg), if known."""
        if s is None:
            s = self.slope(deg)
        if abs(s) > STEEP:
            s0 = self.slope(deg - 1)
            s1 = self.slope(deg + 1)
            s = s0 if abs(s0) < abs(s1) else s1
        return s

    def wide_slope(self, deg, span_px=WHEELBASE):
        """Slope under the whole truck (wheel to wheel): what a landing
        lands on. A single point can sit on a ramp's drop-off edge."""
        half = span_px / 2 / (self.surface(deg) * ui.D2R)
        return self.slope(deg, half)


def _base(dunes):
    return sum(a for a, _, _ in dunes) / 2


# Placing lava pits: leave at least PIT_CLEAR_S of driving at top speed
# after the furthest a ramp jump can land (tests/sim/test_offroad.py checks
# this for every planet), so there is always time to see it and jump.
PIT_CLEAR_S = 0.4

# ---------- layouts ----------
# Every race gets its own layout: 1-3 jump hills from the planet's pool
# and 1-3 speed traps (cracked ground), placed at random. The rest of a
# planet (gravity, grip, ground waves, colours, mud, boost pads, lava pits)
# stays the same.
#
# A hill in a pool: ("r", length, height, land) = a ramp, ("s", points,
# land) = a shape (points as in Track.shapes), ("g", length, height,
# gap length, gap depth, land) = a ramp straight over a lava gap. land =
# degrees after the hill that a flat-out jump can reach (measured in the
# sim at up to 105 px/s, + 4; tests check it): nothing else is placed
# there. The last hill in a
# pool is the planet's signature hill (at most one per layout).
CRACK_W = 8            # degrees of cracked ground per trap
RUN_IN = 8             # degrees kept clear before a hill
LAP_CLEAR = FLAT + 10  # degrees kept clear on each side of the start line


def _body(hill):
    if hill[0] == "s":
        return hill[1][-1][0]
    return hill[1]


HILL_SLOPE = 12        # max ground-wave slope under a hill (degrees) ...
CRACK_SLOPE = 15       # ... and under cracks


def _steep(spec, a, b, limit):
    """Do the planet's ground waves slope more than `limit` degrees
    anywhere from lap degree a to b?"""
    for x in range(a, b + 1, 2):
        d = (START + x) * ui.D2R
        dh = 0.0                      # px per radian of the waves
        for amp, freq, phase in spec["dunes"]:
            dh += amp * freq * math.cos(freq * d + phase) / 2
        if abs(dh) > 62 * math.tan(limit * ui.D2R):   # (r ~ 62 px)
            return True
    return False


class _Rand:
    """Small LCG: the same layouts on the PC and on the Pico."""

    def __init__(self, seed):
        self.x = (seed * 7919 + 1) & 0x7FFFFFFF

    def n(self, m):
        """Next random integer, 0..m-1."""
        self.x = (self.x * 1103515245 + 12345) & 0x7FFFFFFF
        return (self.x >> 8) % m


def random_layout(spec, seed):
    """(hills, cracks): hills = [(pool index, angle)], cracks = [angle].
    Footprints (a hill with its run-in and landing zone, a trap with its
    approach) never overlap each other or the planet's blocked ranges."""
    rnd = _Rand(seed * 31 + sum(ord(c) for c in spec["name"]))
    best = ([], [])
    for _ in range(100):            # (until at least one hill and one trap)
        hills, cracks = _try_layout(spec, rnd)
        if hills and cracks:
            return hills, cracks
        if len(hills) + len(cracks) > len(best[0]) + len(best[1]):
            best = (hills, cracks)
    return best


# What may not overlap: H = a hill (with its run-in), L = where its jumps
# land, C = cracks, A = a trap's approach (no landings there: time to slow
# down or jump), B = blocked by the planet (lava pits and the run-up to
# them), P = where a fast hop over a pit comes down, G = a lava-gap ramp
# (not in P: landing on its face, you are too slow to clear the gap). A hill
# may stand in an approach (you take it slowly), landing zones may overlap
# each other and run past the finish line.
_CLASH = {"H": "HLCB", "L": "HCAB", "C": "HLCB", "A": "LB", "G": "P"}


def _try_layout(spec, rnd):
    pool = spec["pool"]
    approach = spec.get("approach", 30)
    spans = [("B", a, b) for a, b in spec.get("blocked", ())]
    spans += [("P", a, b) for a, b in spec.get("pit_land", ())]
    # mud, boost pads: not on cracks nor their approach (hopping out of
    # mud or a boost would land you on them)
    keep_off = spec.get("no_crack", ())
    room = 360 - 2 * LAP_CLEAR
    hills, cracks = [], []

    def ok(kind, a, b):
        bad = _CLASH[kind]
        for k, x, y in spans:
            if k in bad and a < y and x < b:
                return False
        return True

    def add(kind, a, b):
        spans.append((kind, a, b))
        if b > 360:                             # (past the finish line)
            spans.append((kind, a - 360, b - 360))

    sig = len(pool) - 1
    for _ in range(1 + rnd.n(3)):
        for _ in range(40):
            i = rnd.n(len(pool))
            if i == sig and any(h[0] == sig for h in hills):
                continue
            hill = pool[i]
            x = LAP_CLEAR + RUN_IN + rnd.n(room)
            end = x + _body(hill)
            if (end <= 360 - LAP_CLEAR and ok("H", x - RUN_IN, end) and
                    (hill[0] != "g" or ok("G", x - RUN_IN, end)) and
                    ok("L", end, end + hill[-1]) and
                    # (a steep wave under the run-in or the start of the
                    # hill makes it a wall)
                    not _steep(spec, x - RUN_IN, min(end, x + 12),
                               HILL_SLOPE)):
                add("H", x - RUN_IN, end)
                add("L", end, end + hill[-1])
                hills.append((i, (START + x) % 360))
                break
    for _ in range(1 + rnd.n(3)):
        for _ in range(40):
            x = LAP_CLEAR + rnd.n(room - CRACK_W)
            end = x + CRACK_W + 3
            if (ok("C", x, end) and ok("A", x - approach, x) and
                    all(not (x - approach < v and u < x + CRACK_W)
                        for u, v in keep_off) and
                    not _steep(spec, x, x + CRACK_W, CRACK_SLOPE)):
                add("C", x, end)
                add("A", x - approach, x)
                cracks.append((START + x) % 360)
                break
    return hills, cracks


def build(spec, hazards=True, seed=None, layout=None):
    """A planet's Track. seed: a random layout (None: seed 0, the layout
    shown on the planet screen); layout: (hills, cracks) given instead."""
    if layout is None:
        layout = random_layout(spec, seed or 0)
    hills, cracks = layout
    ramps, shapes, gaps = [], [], []
    for i, at in hills:
        hill = spec["pool"][i]
        if hill[0] == "s":
            shapes.append((at, hill[1]))
        else:
            ramps.append((at, hill[1], hill[2]))
            if hill[0] == "g" and hazards:
                gaps.append((at + hill[1], hill[3], hill[4]))
    return Track(
        spec["name"], r0=60, gravity=spec["g"], laps=LAPS,
        grip=spec.get("grip", 1.0), land_tol=spec.get("land_tol", 1.0),
        drag=spec.get("drag", 0.0), dunes=spec["dunes"],
        ramps=ramps, shapes=shapes, gaps=gaps,
        pits=spec.get("pits", ()) if hazards else (),
        mud=spec.get("mud", ()), boosts=spec.get("boosts", ()),
        cracks=[(at, CRACK_W) for at in cracks] if hazards else (),
        core_c=spec["core_c"], soil_c=spec["soil_c"], top_c=spec["top_c"],
    )


def _lap(a, b):
    """Absolute angles a..b as a (from, to) range in lap degrees."""
    x = (a - START) % 360
    return (x, x + (b - a) % 360)


# tabletop: up, a long flat top, down. Clear it (jump at the lip) and land
# on the far slope, or land on the top and lose speed
DESERT_TABLE = ((0, 0), (10, 10), (36, 10), (48, 0))
# step-down: a long gentle climb, then a drop onto a downhill. Land on the
# downhill nose-down; a bad landing slides on the ice
ICE_STEP = ((0, 0), (24, 12), (25, 7), (75, -5), (90, 0))
# whoops: a row of bumps. Flat out they throw you from crest to crest
# (rough landings); slow down to roll them, or fly the whole row
JUNGLE_WHOOPS = ((0, 0), (5, 4), (10, 0), (15, 4), (20, 0), (25, 4), (30, 0),
                 (35, 4), (40, 0), (45, 4), (50, 0))

DESERT = dict(
    # sand drags a little; a tabletop
    name="DESERT", g=260.0, drag=0.35,
    dunes=((7, 3, 0.4), (4, 7, 1.9), (2, 13, 0.7)),
    pool=(("r", 8, 5, 40), ("r", 11, 8, 35), ("r", 13, 11, 32),
          ("s", DESERT_TABLE, 18)),
    core_c=ui.rgb(110, 70, 40), soil_c=ui.rgb(215, 165, 90),
    top_c=ui.rgb(250, 215, 140),
)
MOON = dict(
    # low gravity: long floaty jumps; smooth craters and hills so the
    # landing slope is easy to read. Big kickers: you leave nose-high
    name="MOON", g=140.0, approach=40,
    dunes=((7, 3, 1.2), (4, 5, 0.3)),
    pool=(("r", 8, 5, 91), ("r", 11, 8, 87), ("r", 13, 11, 76),
          ("r", 14, 15, 68)),
    core_c=ui.rgb(60, 60, 75), soil_c=ui.rgb(165, 165, 175),
    top_c=ui.rgb(225, 225, 235),
)
ICE = dict(
    # low grip: the engine and brakes answer late, landings slide and must
    # be cleaner (brake early for the cracks); a step-down onto a downhill
    name="ICE", g=260.0, grip=0.35, land_tol=0.75, approach=60,
    dunes=((6, 2, 2.5), (3, 4, 0.9)),
    pool=(("r", 8, 5, 47), ("r", 11, 8, 42), ("r", 14, 10, 42),
          ("s", ICE_STEP, 44)),
    core_c=ui.rgb(40, 70, 115), soil_c=ui.rgb(185, 220, 245),
    top_c=ui.rgb(255, 255, 255),
)
JUNGLE_MUD = ((145, 22), (250, 20), (300, 20))
JUNGLE = dict(
    # mud (hop it to keep your speed), a boost pad, whoops
    name="JUNGLE", g=260.0,
    dunes=((5, 4, 0.7), (3, 9, 2.1)),
    mud=JUNGLE_MUD, boosts=(96,),
    no_crack=tuple(_lap(a, a + n) for a, n in JUNGLE_MUD) + (_lap(93, 102),),
    pool=(("r", 8, 5, 59), ("r", 11, 8, 57), ("r", 13, 10, 53),
          ("s", JUNGLE_WHOOPS, 33)),
    core_c=ui.rgb(45, 35, 20), soil_c=ui.rgb(60, 140, 50),
    top_c=ui.rgb(140, 220, 90),
)
VOLCANO_PITS = ((20, 8, 5), (158, 8, 5))
VOLCANO = dict(
    # heavy gravity: short, sharp jumps that come down hard (cleaner
    # landings); lava pits to jump, a ramp straight over a lava gap (too
    # slow and you fall in)
    name="VOLCANO", g=360.0, land_tol=0.75,
    dunes=((6, 3, 0.2), (3, 6, 1.1)),
    pits=VOLCANO_PITS, boosts=(52, 136),
    # a hill's landing must leave time to jump a pit: keep hills (and
    # cracks) off the pits and the ground just before them
    blocked=tuple(_lap(a - 35, a + n + 12) for a, n, _ in VOLCANO_PITS),
    pit_land=tuple(_lap(a + n, a + n + 30) for a, n, _ in VOLCANO_PITS),
    no_crack=(_lap(49, 58), _lap(133, 142)),
    pool=(("r", 8, 5, 46), ("r", 11, 8, 43), ("r", 12, 10, 41),
          ("g", 12, 10, 10, 6, 41)),
    core_c=ui.rgb(90, 20, 10), soil_c=ui.rgb(70, 62, 60),
    top_c=ui.rgb(150, 120, 105),
)


def desert(hazards=True, seed=None, layout=None):
    """The Desert planet (a random layout unless seed / layout is given)."""
    return build(DESERT, hazards, seed, layout)


def moon(hazards=True, seed=None, layout=None):
    """The Moon planet (low gravity)."""
    return build(MOON, hazards, seed, layout)


def ice(hazards=True, seed=None, layout=None):
    """The Ice planet (low grip)."""
    return build(ICE, hazards, seed, layout)


def jungle(hazards=True, seed=None, layout=None):
    """The Jungle planet (mud)."""
    return build(JUNGLE, hazards, seed, layout)


def volcano(hazards=True, seed=None, layout=None):
    """The Volcano planet (heavy gravity, lava)."""
    return build(VOLCANO, hazards, seed, layout)


# the planets in unlock order: (name, builder)
PLANETS = (("DESERT", desert), ("MOON", moon), ("ICE", ice),
           ("JUNGLE", jungle), ("VOLCANO", volcano))
