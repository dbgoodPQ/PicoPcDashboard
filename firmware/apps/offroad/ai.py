"""Orbit OffRoad ghost drivers: computer trucks with the same physics as
the player (no collisions). They drive like a careful person: full gas
up to their pace, off the gas on downhills, easing off as the engine gets
hot, slowing down for cracked ground, hopping lava pits and mud, and
leaning in the air toward the landing slope. They make mistakes: they
lean late or wrong, and sometimes brake too late for the cracks.
"""

from apps.offroad import physics as phys
from apps.offroad.tracks import LAVA

CRACK_SLOW = 60        # degrees: slow down this far before cracked ground
CRACK_SAFE = phys.CRACK_V - 8   # ...to this speed
LATE = 18              # degrees: a late braker starts slowing here
JUMP_NEAR, JUMP_FAR = 3, 9   # hop lava / mud starting this far ahead
CLICK_S = 0.03         # s between lean clicks once reacting
PIT_RUN, PIT_V = 45, 70.0   # degrees before a pit: at least this fast
# degrees: flat out toward a lava gap (a slow jump falls in; its ramp climb
# costs speed)
GAP_RUN = 90

# Per difficulty, one tuple per ghost, fastest first:
# (pace x top speed, lean error (degrees), reaction (s before leaning),
#  chance to brake late for a crack, chance to miss a hop)
SKILLS = (
    ((0.54, 12, 0.30, 0.20, 0.10), (0.50, 14, 0.33, 0.25, 0.12),
     (0.45, 16, 0.36, 0.30, 0.15)),
    ((0.62, 7, 0.14, 0.10, 0.05), (0.58, 8, 0.15, 0.13, 0.06),
     (0.53, 10, 0.18, 0.18, 0.08)),
    ((0.75, 3, 0.12, 0.03, 0.02), (0.68, 4, 0.15, 0.05, 0.03),
     (0.62, 6, 0.18, 0.08, 0.05)),
)

# per planet x pace: Desert (the first race) a little easier
PLANET_PACE = {"DESERT": 0.94}


class Rand:
    """Small LCG (the same on the PC and the Pico)."""

    def __init__(self, seed):
        self.x = (seed * 7919 + 17) & 0x7FFFFFFF

    def f(self):
        """Next random number, 0..1."""
        self.x = (self.x * 1103515245 + 12345) & 0x7FFFFFFF
        return (self.x >> 8) / 8388608.0       # 0..1


class Ghost:
    """A computer driver for one truck; drive() works the pedal and the lean.
    """

    def __init__(self, truck, skill, seed):
        self.t = truck
        pace, self.err, self.react, self.late_p, self.miss_p = skill
        pace *= PLANET_PACE.get(truck.track.name, 1.0)
        self.vmax = pace * phys.LEVEL_MAX * phys.SPEED_STEP
        self.rnd = Rand(seed)
        self.clock = 0.0       # s until the next lean click
        self.aim = 0.0         # this flight's lean error
        self.flying = False
        self.crack = None      # (crack angle, slow-down distance)
        self.hop = None        # (obstacle angle, will it hop)
        self.finish_ms = 0     # race time at the finish (0 = racing)

    def drive(self, s):
        """Set the pedal / lean for the next s seconds."""
        t = self.t
        if t.state == phys.AIR:
            if not self.flying:
                self.flying = True
                self.aim = (self.rnd.f() * 2 - 1) * self.err
                self.clock = self.react
            self.clock -= s
            while self.clock <= 0:               # (several clicks a frame)
                self.clock += CLICK_S
                d = t.land_slope + self.aim - t.tilt
                if abs(d) >= phys.LEAN_STEP / 2:
                    t.knob(-1 if d > 0 else 1)
            return
        self.flying = False
        if t.state != phys.GROUND:
            return
        if self.finish_ms:                   # past the finish: roll out
            t.level = 0 if t.v < 30 else phys.LEVEL_MIN
            return
        tr = t.track
        # cracked ground ahead: slow down (a late braker starts late). The
        # plan for a patch is made once per pass.
        slow = False
        near = None
        for at, n in tr.cracks:
            ahead = (at - t.a) % 360
            if ahead > 300 and ahead - 360 > -n:  # on them
                slow = True
                near = at
                break
            if ahead <= CRACK_SLOW:
                near = at
                if self.crack is None or self.crack[0] != at:
                    late = self.rnd.f() < self.late_p
                    self.crack = (at, LATE if late else CRACK_SLOW)
                if ahead <= self.crack[1]:
                    slow = True
                break
        if near is None:
            self.crack = None
        # lava pits and mud: hop them (decided once per pass)
        lava = False
        hop = None
        vmax = self.vmax
        for at, n, _ in tr.pits:
            ahead = (at - t.a) % 360
            if ahead <= PIT_RUN:
                vmax = max(vmax, PIT_V)       # (a slow hop falls in)
            if JUMP_NEAR <= ahead <= JUMP_FAR:
                hop = at
        for at, n, _ in tr.gaps:             # (the ramp throws you over)
            ahead = (at - t.a) % 360
            if ahead <= GAP_RUN and not any(
                    (p - t.a) % 360 < ahead for p, _, _ in tr.pits):
                lava = True                  # (no pit to hop on the way)
        for at, n in tr.mud:
            if JUMP_NEAR <= (at - t.a) % 360 <= JUMP_FAR:
                hop = at
        if hop is None:
            self.hop = None
        else:
            if self.hop is None or self.hop[0] != hop:
                p = self.miss_p * (0.5 if tr.kind_at(hop) == LAVA else 1)
                self.hop = (hop, self.rnd.f() >= p)
            if self.hop[1]:
                t.jump()
        sl = tr.ground_slope(t.a)
        heat = t.heat
        if slow:
            want = min(vmax, CRACK_SAFE)
            lv = (phys.LEVEL_MAX if t.v < want - 3 else 0 if t.v < want + 2
                  else phys.LEVEL_MIN)
        elif lava:
            lv = phys.LEVEL_MAX
        elif t.v >= vmax:
            lv = 0
        elif sl > 3 and (heat < 0.92 or t.v < 10):
            lv = phys.LEVEL_MAX                 # climb
        elif sl < -3:
            lv = 2                           # let gravity do it
        else:
            lv = phys.LEVEL_MAX if heat < 0.5 else 5 if heat < 0.8 else 4
        t.level = lv
