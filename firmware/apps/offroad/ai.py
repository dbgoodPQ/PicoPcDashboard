"""Orbit OffRoad ghost drivers: computer trucks with the same physics as
the player (no collisions). They drive like a careful person: full gas
up to their pace (a gas level a little under it brakes them back to
it), less gas on downhills, easing off as the engine gets hot,
gas 3 for cracked ground, hopping lava pits and mud, and
leaning in the air toward the landing slope. They make mistakes: they
lean late or wrong, and sometimes brake too late for the cracks.
"""

from apps.offroad import physics as phys
from apps.offroad.tracks import LAVA

CRACK_SLOW = 60        # degrees: slow down this far before cracked ground
CRACK_LEVEL = 3        # ...to this gas (48 px/s, under CRACK_SPEED)
LATE_SLOW = 18              # degrees: a late braker starts slowing here
JUMP_NEAR, JUMP_FAR = 3, 9   # hop lava / mud starting this far ahead
CLICK_S = 0.03         # s between lean clicks once reacting
PIT_RUN, PIT_SPEED = 45, 70.0   # degrees before a pit: at least this fast
# degrees: flat out toward a lava gap (a slow jump falls in; its ramp climb
# costs speed)
GAP_RUN = 90

# Per difficulty, one tuple per ghost, fastest first:
# (pace x top speed, lean error (degrees), reaction (s before leaning),
#  chance to brake late for a crack, chance to miss a hop)
SKILLS = (
    ((0.56, 12, 0.30, 0.20, 0.10), (0.52, 14, 0.33, 0.25, 0.12),
     (0.47, 16, 0.36, 0.30, 0.15)),
    ((0.69, 7, 0.14, 0.07, 0.03), (0.64, 8, 0.15, 0.09, 0.04),
     (0.58, 10, 0.18, 0.12, 0.05)),
    ((0.80, 3, 0.12, 0.03, 0.02), (0.73, 4, 0.15, 0.05, 0.03),
     (0.66, 6, 0.18, 0.08, 0.05)),
)

# per planet x pace: Desert (the first race) a little easier; on Ice the
# knob's brake lets them hold their pace better; Jungle's hills suit them
PLANET_PACE = {"DESERT": 0.94, "ICE": 0.94, "JUNGLE": 0.97}


class Rand:
    """Small LCG (the same on the PC and the Pico)."""

    def __init__(self, seed):
        self.state = (seed * 7919 + 17) & 0x7FFFFFFF

    def next_float(self):
        """Next random number, 0..1."""
        self.state = (self.state * 1103515245 + 12345) & 0x7FFFFFFF
        return (self.state >> 8) / 8388608.0       # 0..1


class Ghost:
    """A computer driver for one truck; drive() works the pedal and the lean.
    """

    def __init__(self, truck, skill, seed):
        self.truck = truck
        (pace, self.lean_error, self.reaction_s, self.late_chance,
         self.miss_chance) = skill
        pace *= PLANET_PACE.get(truck.track.name, 1.0)
        self.pace_speed = pace * phys.LEVEL_MAX * phys.SPEED_STEP
        self.rand = Rand(seed)
        self.clock = 0.0       # s until the next lean click
        self.lean_offset = 0.0         # this flight's lean error
        self.flying = False
        self.crack = None      # (crack angle, slow-down distance)
        self.hop = None        # (obstacle angle, will it hop)
        self.finish_ms = 0     # race time at the finish (0 = racing)

    def drive(self, dt_s):
        """Set the pedal / lean for the next s seconds."""
        truck = self.truck
        if truck.state == phys.AIR:
            if not self.flying:
                self.flying = True
                self.lean_offset = ((self.rand.next_float() * 2 - 1) *
                                    self.lean_error)
                self.clock = self.reaction_s
            self.clock -= dt_s
            while self.clock <= 0:               # (several clicks a frame)
                self.clock += CLICK_S
                lean_gap = truck.land_slope + self.lean_offset - truck.tilt
                if abs(lean_gap) >= phys.LEAN_STEP / 2:
                    truck.knob(-1 if lean_gap > 0 else 1)
            return
        self.flying = False
        if truck.state != phys.GROUND:
            return
        if self.finish_ms:                   # past the finish: roll out
            truck.level = 0
            return
        track = truck.track
        # cracked ground ahead: slow down (a late braker starts late). The
        # plan for a patch is made once per pass.
        slow = False
        near = None
        for at, length in track.cracks:
            ahead = (at - truck.angle) % 360
            if ahead > 300 and ahead - 360 > -length:  # on them
                slow = True
                near = at
                break
            if ahead <= CRACK_SLOW:
                near = at
                if self.crack is None or self.crack[0] != at:
                    late = self.rand.next_float() < self.late_chance
                    self.crack = (at, LATE_SLOW if late else CRACK_SLOW)
                if ahead <= self.crack[1]:
                    slow = True
                break
        if near is None:
            self.crack = None
        # lava pits and mud: hop them (decided once per pass)
        lava = False
        hop = None
        top_speed = self.pace_speed
        for at, _, _ in track.pits:
            ahead = (at - truck.angle) % 360
            if ahead <= PIT_RUN:
                top_speed = max(top_speed, PIT_SPEED)   # (a slow hop falls in)
            if JUMP_NEAR <= ahead <= JUMP_FAR:
                hop = at
        for at, _, _ in track.gaps:          # (the ramp throws you over)
            ahead = (at - truck.angle) % 360
            if ahead <= GAP_RUN and not any(
                    (pit_at - truck.angle) % 360 < ahead
                    for pit_at, _, _ in track.pits):
                lava = True                  # (no pit to hop on the way)
        for at, length in track.mud:
            if JUMP_NEAR <= (at - truck.angle) % 360 <= JUMP_FAR:
                hop = at
        if hop is None:
            self.hop = None
        else:
            if self.hop is None or self.hop[0] != hop:
                lava_hop = track.kind_at(hop) == LAVA
                chance = self.miss_chance * (0.5 if lava_hop else 1)
                self.hop = (hop, self.rand.next_float() >= chance)
            if self.hop[1]:
                truck.jump()
        slope = track.ground_slope(truck.angle)
        heat = truck.heat
        if slow:
            # (the gas level's speed: it brakes down to it, then holds it;
            # far too fast: brake hard first)
            level = CRACK_LEVEL
            if truck.speed > level * phys.SPEED_STEP + 8:
                level = 0
        elif lava:
            level = phys.LEVEL_MAX
        elif truck.speed >= top_speed:
            # (brakes a little to the pace)
            level = int(top_speed / phys.SPEED_STEP)
        elif slope > 3 and (heat < 0.92 or truck.speed < 10):
            level = phys.LEVEL_MAX                 # climb
        elif slope < -3:                           # let gravity help
            level = min(phys.LEVEL_MAX, int(top_speed / phys.SPEED_STEP) + 1)
        else:
            level = phys.LEVEL_MAX if heat < 0.5 else 5 if heat < 0.8 else 4
        truck.level = level
