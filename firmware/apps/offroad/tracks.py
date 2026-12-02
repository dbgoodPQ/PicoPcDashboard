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


SOIL, ROCK = 0, 1      # surface kinds (per degree)
SPIKE_W = 4            # degrees: up, flat top, flat top, down
SPIKE_H = 8            # px; its faces are ~80 degrees: a wall you must jump
STEEP = 55             # degrees: steeper than this is a wall / a drop, not
                       # ground you stand on


class Track:
    def __init__(self, name, r0, gravity, laps, dunes, ramps, spikes,
                 core_c, soil_c, top_c, rock_c, grip=1.0, medals=(0, 0, 0)):
        self.name = name
        self.r0 = r0
        self.g = gravity
        self.grip = grip          # 1 = normal; lower = ice (slow to change speed)
        self.medals = medals      # gold / silver / bronze target times, s
        self.laps = laps
        self.core_c = core_c      # planet inside
        self.soil_c = soil_c      # terrain band
        self.top_c = top_c        # thin surface line
        self.rock_c = rock_c      # spikes
        self.spikes = spikes      # start angles, for tests / hints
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
                v = v * k + _base(dunes) * (1 - k)
            h[d] = v
        for at, length, height in ramps:
            for i in range(length + 1):
                h[(at + i) % 360] += height * i / length
        kind = bytearray(360)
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
    return Track(
        "DESERT", r0=60, gravity=260.0, laps=5,
        dunes=((7, 3, 0.4), (4, 7, 1.9), (2, 13, 0.7)),
        # (start angle, length in degrees, height in px)
        ramps=((318, 13, 9), (20, 10, 7), (95, 15, 11), (215, 12, 9)),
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
        ramps=((32, 12, 18), (202, 14, 16)),     # steep: you leave nose-high
        spikes=MOON_SPIKES if spikes else (),
        core_c=ui.rgb(60, 60, 75),
        soil_c=ui.rgb(165, 165, 175),
        top_c=ui.rgb(225, 225, 235),
        rock_c=ui.rgb(95, 90, 110),
        medals=MEDALS_MOON,
    )


def ice(spikes=True):
    # low grip: speed changes slowly (weak engine and brakes), landings
    # slide. Only 2 ramps: long icy stretches with spikes you must jump.
    return Track(
        "ICE", r0=60, gravity=260.0, grip=0.35, laps=5,
        dunes=((6, 2, 2.5), (3, 4, 0.9)),
        ramps=((20, 14, 10), (190, 14, 10)),
        spikes=ICE_SPIKES if spikes else (),
        core_c=ui.rgb(40, 70, 115),
        soil_c=ui.rgb(185, 220, 245),
        top_c=ui.rgb(255, 255, 255),
        rock_c=ui.rgb(80, 105, 135),
        medals=MEDALS_ICE,
    )


# spikes and medal times: autopilot time on Normal + 15 % / 35 % / 60 %
# (rounded to 0.5 s; see test_offroad.py)
MOON_SPIKES = (172, 325)
ICE_SPIKES = (140, 320)
MEDALS_DESERT = (37.0, 43.0, 51.0)
MEDALS_MOON = (39.0, 46.0, 54.5)
MEDALS_ICE = (32.5, 38.5, 45.5)

# the planets in unlock order: (name, builder)
PLANETS = (("DESERT", desert), ("MOON", moon), ("ICE", ice))

# medal targets by planet name (without building the planet)
MEDALS = {"DESERT": MEDALS_DESERT, "MOON": MEDALS_MOON, "ICE": MEDALS_ICE}
