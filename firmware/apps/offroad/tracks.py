# Orbit OffRoad planets.
#
# A planet is a disc of radius R0 with terrain on top: a height (px above
# R0) for every degree around it. Heights are built from a few smooth
# "dune" waves plus ramps (a straight rise that ends in a drop, so the
# truck takes off at the top). Angles: 0 = right, 90 = bottom, 270 = top;
# the truck drives clockwise (increasing angle) and starts at the top.

import math
from array import array
from core import ui

START = 270            # start / finish line (top of the planet)
FLAT = 14              # degrees kept flat on each side of the start line
WHEELBASE = 12         # px between the truck's wheels


SOIL, ROCK, MUD, BOOST, LAVA = range(5)   # surface kinds (per degree)
SPIKE_W = 4            # degrees: up, flat top, flat top, down
SPIKE_H = 8            # px; its faces are ~80 degrees: a wall you must jump
STEEP = 55             # degrees: steeper than this is a wall / a drop, not
                       # ground you stand on
BOOST_W = 3            # degrees per boost pad
PIT_LIP = 6            # px: a lava pit's far rim stands this much higher...
PIT_TAPER = 12         # ...sloping back down over this many degrees

MUD_C = ui.rgb(85, 50, 25)
BOOST_C = ui.rgb(0, 230, 255)
LAVA_C = ui.rgb(255, 80, 0)
LAVA_TOP_C = ui.rgb(255, 210, 0)


class Track:
    def __init__(self, name, r0, gravity, laps, dunes, ramps, spikes,
                 core_c, soil_c, top_c, rock_c, grip=1.0, medals=(0, 0, 0),
                 mud=(), boosts=(), pits=(), shapes=(), gaps=(), land_tol=1.0, drag=0.0):
        self.name = name
        self.r0 = r0
        self.g = gravity
        self.grip = grip          # 1 = normal; lower = ice (slow to change speed)
        self.drag = drag          # ground drag per px/s (sand)
        self.land_tol = land_tol  # x the landing angle limits (ice: stricter)
        self.medals = medals      # gold / silver / bronze target times, s
        self.laps = laps
        self.core_c = core_c      # planet inside
        self.soil_c = soil_c      # terrain band
        self.top_c = top_c        # thin surface line
        self.rock_c = rock_c      # spikes
        self.spikes = spikes      # start angles, for tests / hints
        self.mud = mud            # (start, length): slows you down
        self.boosts = boosts      # start angles of boost pads
        self.pits = pits          # (start, length, depth): lava, jump it
        self.gaps = gaps          # (start, length, depth): lava right after
                                  # a ramp: fly over it fast enough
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
        for at in boosts:
            for i in range(BOOST_W):
                kind[(at + i) % 360] = BOOST
        for at in spikes:
            for i in range(1, SPIKE_W - 1):
                h[(at + i) % 360] += SPIKE_H
            for i in range(SPIKE_W - 1):        # the 3 slices it covers
                kind[(at + i) % 360] = ROCK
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
        return self.kind[int(deg % 360)]

    def surface(self, deg):
        return self.r0 + self.height(deg)

    def slope(self, deg, half=0.5):
        """Ground angle in degrees, + = uphill when driving clockwise,
        measured between deg - half and deg + half."""
        r = self.surface(deg)
        dh = self.height(deg + half) - self.height(deg - half)
        return math.atan2(dh, 2 * half * r * ui.D2R) / ui.D2R

    def ground_slope(self, deg):
        """Slope of the ground the truck stands on. Right at a ramp edge or a
        spike the half-degree window catches the near-vertical face; use the
        ground on the other side of it instead."""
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


# Placing spikes: leave at least SPIKE_CLEAR_S of driving at top speed
# after the furthest a ramp jump can land (tests/sim/test_offroad.py checks
# this for every planet), so there is always time to see it and jump.
SPIKE_CLEAR_S = 0.4


def desert(spikes=True):
    # three ramps and a tabletop (clear it flat out, land on the far slope)
    return Track(
        "DESERT", r0=60, gravity=260.0, laps=5, drag=0.35,
        dunes=((7, 3, 0.4), (4, 7, 1.9), (2, 13, 0.7)),
        # (start angle, length in degrees, height in px)
        ramps=((318, 13, 9), (20, 10, 7), (215, 12, 9)),
        shapes=(DESERT_TABLE,),
        # rock spikes (start angles): jump them or crash
        # (on flat / downhill ground: a spike on an upslope is hard to
        # clear because a jump lands on the rising ground in front of it)
        spikes=(202, 306) if spikes else (),
        core_c=ui.rgb(110, 70, 40),
        soil_c=ui.rgb(215, 165, 90),
        top_c=ui.rgb(250, 215, 140),
        rock_c=ui.rgb(120, 110, 105),
        medals=MEDALS_DESERT,
    )


def moon(spikes=True):
    # low gravity: long floaty jumps. Two big launch ramps, long ground
    # stretches with spikes in between; smooth craters and hills (no small
    # bumps) so the landing slope is easy to read.
    return Track(
        "MOON", r0=60, gravity=140.0, laps=5,
        dunes=((7, 3, 1.2), (4, 5, 0.3)),
        # two big kickers: steep, you leave nose-high and lean a lot
        ramps=((32, 12, 18), (202, 14, 16)),
        spikes=MOON_SPIKES if spikes else (),
        core_c=ui.rgb(60, 60, 75),
        soil_c=ui.rgb(165, 165, 175),
        top_c=ui.rgb(225, 225, 235),
        rock_c=ui.rgb(95, 90, 110),
        medals=MEDALS_MOON,
    )


def ice(spikes=True):
    # low grip: speed changes slowly (weak engine and brakes), landings
    # slide and must be cleaner. A ramp and a step-down onto a downhill.
    return Track(
        "ICE", r0=60, gravity=260.0, grip=0.35, land_tol=0.75, laps=5,
        dunes=((6, 2, 2.5), (3, 4, 0.9)),
        ramps=((190, 14, 10),),
        shapes=(ICE_STEP,),
        spikes=ICE_SPIKES if spikes else (),
        core_c=ui.rgb(40, 70, 115),
        soil_c=ui.rgb(185, 220, 245),
        top_c=ui.rgb(255, 255, 255),
        rock_c=ui.rgb(80, 105, 135),
        medals=MEDALS_ICE,
    )


def jungle(spikes=True):
    # whoops (a row of bumps), mud in the landing zones (hop it to keep
    # your speed), a boost pad up the ramp. (spikes=False: no spike)
    return Track(
        "JUNGLE", r0=60, gravity=260.0, laps=5,
        dunes=JUNGLE_DUNES,
        ramps=JUNGLE_RAMPS,
        shapes=(JUNGLE_WHOOPS,),
        spikes=JUNGLE_SPIKES if spikes else (),
        mud=JUNGLE_MUD,
        boosts=JUNGLE_BOOSTS,
        core_c=ui.rgb(45, 35, 20),
        soil_c=ui.rgb(60, 140, 50),
        top_c=ui.rgb(140, 220, 90),
        rock_c=ui.rgb(110, 105, 95),
        medals=MEDALS_JUNGLE,
    )


def volcano(spikes=True):
    # heavy gravity: short, sharp jumps that come down hard (cleaner
    # landings); lava pits to jump, and a ramp over a lava gap (with a boost
    # pad before it). (spikes=False: no lava at all)
    return Track(
        "VOLCANO", r0=60, gravity=360.0, land_tol=0.75, laps=5,
        dunes=VOLCANO_DUNES,
        ramps=VOLCANO_RAMPS,
        spikes=VOLCANO_SPIKES if spikes else (),
        pits=VOLCANO_PITS if spikes else (),
        gaps=VOLCANO_GAPS if spikes else (),
        boosts=VOLCANO_BOOSTS,
        core_c=ui.rgb(90, 20, 10),
        soil_c=ui.rgb(70, 62, 60),
        top_c=ui.rgb(150, 120, 105),
        rock_c=ui.rgb(35, 30, 30),
        medals=MEDALS_VOLCANO,
    )


# layouts, spikes and medal times: medals = autopilot time on Normal
# + 15 % / 35 % / 60 % (rounded to 0.5 s; see test_offroad.py)
MOON_SPIKES = (26, 184)
# tabletop: up, a long flat top, down. Clear it (jump at the lip) and land
# on the far slope, or land on the top and lose speed
# step-down: a long gentle climb, then a drop onto a downhill. Land on the
# downhill nose-down; a bad landing slides on the ice
ICE_STEP = (80, ((0, 0), (24, 12), (25, 7), (75, -5), (90, 0)))
DESERT_TABLE = (92, ((0, 0), (10, 10), (36, 10), (48, 0)))
ICE_SPIKES = (30,)
JUNGLE_DUNES = ((5, 4, 0.7), (3, 9, 2.1))
JUNGLE_RAMPS = ((98, 13, 10),)
# whoops: a row of bumps. Flat out they throw you from crest to crest
# (rough landings); slow down to roll them, or fly the whole row
JUNGLE_WHOOPS = (25, ((0, 0), (5, 4), (10, 0), (15, 4), (20, 0), (25, 4), (30, 0),
                       (35, 4), (40, 0), (45, 4), (50, 0)))
JUNGLE_SPIKES = (236,)
JUNGLE_MUD = ((145, 22), (250, 20), (300, 20))
JUNGLE_BOOSTS = (96,)
VOLCANO_DUNES = ((6, 3, 0.2), (3, 6, 1.1))
VOLCANO_RAMPS = ((60, 12, 10), (170, 12, 10))
VOLCANO_SPIKES = ()
# a ramp straight over a lava gap: too slow and you fall short into it
VOLCANO_GAPS = ((72, 10, 6),)
VOLCANO_PITS = ((20, 8, 5), (158, 8, 5))
VOLCANO_BOOSTS = (52, 136)
MEDALS_DESERT = (44.5, 52.0, 61.5)
MEDALS_MOON = (36.5, 43.0, 51.0)
MEDALS_ICE = (56.5, 66.0, 78.5)
MEDALS_JUNGLE = (40.0, 47.0, 55.5)
MEDALS_VOLCANO = (33.0, 38.5, 46.0)

# the planets in unlock order: (name, builder)
PLANETS = (("DESERT", desert), ("MOON", moon), ("ICE", ice),
           ("JUNGLE", jungle), ("VOLCANO", volcano))

# medal targets by planet name (without building the planet)
MEDALS = {"DESERT": MEDALS_DESERT, "MOON": MEDALS_MOON, "ICE": MEDALS_ICE,
          "JUNGLE": MEDALS_JUNGLE, "VOLCANO": MEDALS_VOLCANO}
