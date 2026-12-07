"""Orbit OffRoad: physics and race flow.
- an autopilot that jumps the lava pits, minds the engine heat, slows for
  the speed traps and leans to match the landing slope finishes every
  difficulty without crashing
- with no leaning, Easy's gyro still avoids crashes; Normal and Hard crash
  (Normal's lighter gyro doesn't save you)
- leaning hard the wrong way crashes; a crash puts the truck back
- jumps never leave the screen; gas pedal, brakes, engine heat
- lava pits: placed clear of landings, must be jumped, with wide enough
  jump windows; mud, boost pads, lava behave; speed traps (cracks)
- every real flight needs a lean on Normal; each planet's signature hill
  (tabletop, kicker, step-down, whoops, lava gap) works as designed
- the app runs a whole race (difficulty choice, countdown, laps, finish,
  record saved per difficulty)
Run: python firmware/tests/sim/test_offroad.py
"""

import copy

import _stubs
from _stubs import check

from apps.offroad import tracks, physics as phys     # noqa: E402
from core.events import ROTATE, CLICK             # noqa: E402

STEP_S = 1 / 120
EASY, NORMAL, HARD = 0, 1, 2
PLAIN = ((), ())        # a layout with no hills and no traps: the ground waves
# the old fixed Desert hills (ledge / ramp tests)
DESERT_OLD = (((2, 318), (1, 20), (2, 215), (3, 92)), ())
# every planet's old fixed hills (several kinds of flights per lap)
OLD_HILLS = {"DESERT": DESERT_OLD, "MOON": (((3, 32), (2, 202)), ()),
             "ICE": (((2, 190), (3, 80)), ()),
             "JUNGLE": (((2, 98), (3, 25)), ()),
             "VOLCANO": (((3, 60), (2, 170)), ())}

# The knob is a gas pedal. Test drivers that want a speed below flat out
# drive like a person: full gas while slower than level x SPEED_STEP, off
# the gas above it, braking when well above it.
_real_step = phys.Truck.step


TRAP_SLOW = 60        # degrees: slow down this far before cracked ground
TRAP_V = phys.CRACK_SPEED - 8  # ...to this speed (gas 3)


def trap_ahead(truck):
    """Safe speed while cracked ground is ahead (or under us), else None."""
    for at, length in truck.track.cracks:
        if (truck.angle - at + TRAP_SLOW) % 360 < TRAP_SLOW + length:
            return TRAP_V
    return None


def heat_driver(truck):
    """Flat out, minding the engine heat: full gas up hills, at most gas 4
    down them, easing off on the flat as the engine gets hot, flat out
    toward a lava gap. Takes the speed traps (cracked ground) at gas 3's
    speed."""
    safe = trap_ahead(truck) if getattr(truck, "traps", True) else None
    if safe:            # (gas 3 brakes down to 48 and holds it; far too
        return 0 if truck.speed > safe + 8 else 3   # fast: brake hard first)
    if any((gap_at - truck.angle) % 360 <= 90
           for gap_at, _, _ in truck.track.gaps):
        return phys.LEVEL_MAX   # flat out toward a lava gap (its ramp)
    sl = truck.track.ground_slope(truck.angle)
    if sl > 3 and (truck.heat < 0.92 or truck.speed < 10):
        return phys.LEVEL_MAX
    if sl < -3:                 # careful downhill: brakes above gas 4
        return min(4, int(truck.speed / phys.SPEED_STEP) + 1)
    return phys.LEVEL_MAX if truck.heat < 0.5 else 5 if truck.heat < 0.8 else 4


def _held_step(self, step_s, engine_on=True):
    want = getattr(self, "hold", None)
    if self.state == phys.GROUND:
        if want is not None:
            self.level = (phys.LEVEL_MAX if self.speed < want else
                          int(want / phys.SPEED_STEP + 0.5))
        elif getattr(self, "smart", False):
            self.level = heat_driver(self)
    return _real_step(self, step_s, engine_on)


phys.Truck.step = _held_step


def set_speed(truck, level):
    """Flat out at LEVEL_MAX (minding the heat), else hold level x SPEED_STEP
    with the pedal."""
    truck.level = level
    truck.hold = None if level >= phys.LEVEL_MAX else level * phys.SPEED_STEP
    truck.smart = level >= phys.LEVEL_MAX
    truck.traps = False             # (whole races slow down for the traps)


def obstacles(track):
    """What must be jumped: (start, length in degrees, name)."""
    return [(at, length, "lava") for at, length, _ in track.pits]


def must_jump(track):
    """Start angles of what must be jumped: lava pits."""
    return [obstacle[0] for obstacle in obstacles(track)]


def jump_ahead(truck, near=3, far=9):
    """Something to jump (lava pit, mud patch to hop) starts between
    `near` and `far` degrees ahead."""
    track = truck.track
    for start in must_jump(track) + [mud[0] for mud in track.mud]:
        ahead = (start - truck.angle) % 360
        if near <= ahead <= far:
            return True
    return False


def drive(level, difficulty=NORMAL, lean=True, jump_pits=True, jump_every=None,
          secs=120, make=tracks.desert, smart=True):
    track = make()
    truck = phys.Truck(track, tracks.START, difficulty)
    set_speed(truck, level)
    # False: flat out, never minding the heat or the speed traps
    truck.smart = truck.smart and smart
    truck.traps = smart
    time_s = 0.0
    lands = {}
    max_radius = 0.0
    min_progress_step = 0.0
    while time_s < secs and truck.progress < track.laps * 360:
        if lean == "wrong" and truck.state == phys.AIR:
            truck.knob(1)               # keeps forcing the nose down
        elif lean and truck.state == phys.AIR:
            lean_gap = truck.land_slope - truck.tilt
            if abs(lean_gap) >= phys.LEAN_STEP / 2:
                truck.knob(-1 if lean_gap > 0 else 1)
        if truck.state == phys.GROUND:
            if jump_pits and jump_ahead(truck):
                truck.jump()
            elif (jump_every and int(time_s / jump_every) !=
                  int((time_s - STEP_S) / jump_every)):
                truck.jump()
        truck.last_land = phys.LAND_NONE
        moved = truck.step(STEP_S)
        truck.progress += moved
        min_progress_step = min(min_progress_step, moved)
        if truck.last_land:
            lands[truck.last_land] = lands.get(truck.last_land, 0) + 1
        max_radius = max(max_radius, truck.radius)
        time_s += STEP_S
    return truck, time_s, lands, max_radius, min_progress_step


def crashes(lands):
    return lands.get(phys.LAND_CRASH, 0)


print("physics")
track = tracks.desert()
for pname, make in tracks.PLANETS:
    for difficulty in (EASY, NORMAL, HARD):
        truck, secs, lands, max_radius, _ = drive(phys.LEVEL_MAX, difficulty,
                                                  make=make)
        check(truck.progress >= track.laps * 360 and crashes(lands) == 0,
              "%s %s: autopilot finishes %d laps without crashing "
              "(%.1f s, %d perfect)"
              % (pname, phys.DIFFICULTIES[difficulty][0], track.laps, secs,
                 lands.get(phys.LAND_PERFECT, 0)))
    truck, secs, lands, max_radius, _ = drive(phys.LEVEL_MAX, jump_every=1.1,
                                              make=make)
    check(max_radius <= phys.R_MAX + 0.01,
          "%s: jumps stay on screen (max r %.0f)" % (pname, max_radius))
    # slow cruise climbs every hill (ice needs some momentum: level 3).
    # Leaning toward the landing so the ramp edges' nose-dive is caught.
    level = 1 if make().grip == 1 else 3
    truck, secs, lands, _, _ = drive(level, secs=60, jump_pits=False,
                                     make=lambda: make(hazards=False))
    check(truck.progress >= 360 and crashes(lands) == 0,
          "%s: cruise level %d climbs every hill (%.1f laps in 60 s)"
          % (pname, level, truck.progress / 360))


def to_top_speed(make):
    truck = phys.Truck(make(hazards=False, layout=PLAIN), tracks.START)
    truck.level = phys.LEVEL_MAX
    elapsed = 0.0
    while (truck.speed < phys.LEVEL_MAX * phys.SPEED_STEP * 0.7 and
           elapsed < 10):
        truck.step(STEP_S)
        elapsed += STEP_S
    return elapsed


jungle_s, ice_s = to_top_speed(tracks.jungle), to_top_speed(tracks.ice)
check(ice_s > 1.3 * jungle_s, "ICE: slow to speed up (%.1f s to 70%% of "
      "top speed, jungle %.1f s)" % (ice_s, jungle_s))
truck = phys.Truck(tracks.ice(hazards=False, layout=PLAIN), 0)
truck.state, truck.radius = phys.AIR, truck.track.surface(0) + 1
truck.vel_tangent, truck.vel_radial = 60.0, -10.0
truck.tilt = truck.track.wide_slope(0)
truck.level = phys.LEVEL_MIN                        # full brake...
while truck.state == phys.AIR:
    truck.step(STEP_S)
speed_before = truck.speed
for _ in range(int(0.3 / STEP_S)):
    truck.step(STEP_S)
check(truck.slide > 0 and
      abs(truck.speed - speed_before) < 0.15 * abs(speed_before) + 5,
      "ICE: after landing the truck slides on (%.0f -> %.0f px/s)"
      % (speed_before, truck.speed))


# the gas pedal: hills slow you down, downhills speed you up
truck = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
truck.level = phys.LEVEL_MAX
up, down = [], []
for _ in range(int(20 / STEP_S)):
    truck.progress += truck.step(STEP_S)
    if truck.state == phys.GROUND and truck.progress > 90:
        slope = truck.track.ground_slope(truck.angle)
        if slope > 12:
            up.append(truck.speed)
        elif slope < -12:
            down.append(truck.speed)
top = phys.LEVEL_MAX * phys.SPEED_STEP
check(up and min(up) < 0.85 * top,
      "full gas slows down uphill (%.0f px/s, top %.0f)"
      % (min(up) if up else 0, top))
check(down and max(down) > top,
      "and speeds up downhill (%.0f px/s)" % max(down or [0]))


def climb(more_at=None):
    """Desert ramp (305..333) from level 4's flat speed: speed at the top.
    more_at: floor the pedal from this angle on."""
    track = tracks.desert(hazards=False, layout=(((2, 318),), ()))
    truck = phys.Truck(track, 305)
    truck.level, truck.gas, truck.speed = 4, 4.0, 4 * phys.SPEED_STEP
    speed = truck.speed
    for _ in range(int(3 / STEP_S)):
        if more_at is not None and truck.angle >= more_at:
            truck.level = phys.LEVEL_MAX
        truck.step(STEP_S)
        if truck.state != phys.GROUND or truck.angle >= 333:
            break
        speed = truck.speed
    return speed


print("engine heat")


def heat_time(difficulty, level):
    """Hold `level` from a cold engine: s until it overheats (or None)."""
    truck = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN),
                       tracks.START, difficulty)
    truck.level = level
    for i in range(int(40 / STEP_S)):
        truck.step(STEP_S)
        if truck.stall > 0:
            return i * STEP_S
    return None


normal_s = heat_time(NORMAL, phys.LEVEL_MAX)
check(normal_s and 5 < normal_s < 10,
      "NORMAL: full gas overheats the engine (%.1f s)" % (normal_s or 0))
check(heat_time(NORMAL, 4) is None, "gas 4 never overheats")
easy_s = heat_time(EASY, phys.LEVEL_MAX)
hard_s = heat_time(HARD, phys.LEVEL_MAX)
check(easy_s > normal_s > hard_s,
      "Easy heats slower, Hard faster (%.1f / %.1f / %.1f s)"
      % (easy_s, normal_s, hard_s))
truck = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
truck.heat, truck.level = 1.0, 4
truck.step(STEP_S)
check(truck.heat < 1, "easing off cools the engine")
truck = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
truck.level, truck.speed = phys.LEVEL_MAX, 60.0
truck.gas, truck.heat = phys.LEVEL_MAX, 0.999
truck.step(STEP_S)
speed_before = truck.speed
for _ in range(int(0.5 / STEP_S)):
    truck.step(STEP_S)
check(truck.stall > 0 and truck.speed < speed_before - 15,
      "overheated: the engine stalls, no power "
      "(%.0f -> %.0f px/s)" % (speed_before, truck.speed))
for _ in range(int(phys.STALL_S / STEP_S)):
    truck.step(STEP_S)
check(truck.stall <= 0 and abs(truck.heat - phys.HEAT_RESTART) < 0.15,
      "after the stall it restarts half hot (%.2f)" % truck.heat)
truck = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
truck.speed, truck.heat, truck.level = 60.0, 0.999, phys.LEVEL_MAX
truck.step(STEP_S)
truck.level = phys.LEVEL_MIN
for _ in range(int(0.5 / STEP_S)):
    truck.step(STEP_S)
check(truck.stall > 0 and truck.speed < 5,
      "the brakes still work while stalled (%.0f px/s)" % truck.speed)
for pname, make in tracks.PLANETS:
    _, smart_s, _, _, _ = drive(phys.LEVEL_MAX, make=make)
    _, flat_s, lands, _, _ = drive(phys.LEVEL_MAX, make=make, smart=False)
    check(flat_s > smart_s + 2, "%s: full gas all race is slower than "
          "minding the heat (%.1f s vs %.1f s)" % (pname, flat_s, smart_s))

speed_4 = 4 * phys.SPEED_STEP
check(climb() < speed_4 - 20,
      "the gas is power, not a speed: at the same gas a "
      "climb costs speed (%.0f -> %.0f px/s)" % (speed_4, climb()))
check(climb(318) > climb() + 20, "more gas on the climb keeps the speed "
      "(%.0f px/s vs %.0f)" % (climb(318), climb()))


def flat_speed(make):
    """Full gas from the start (flat): speed after 1.5 s."""
    truck = phys.Truck(make(hazards=False, layout=PLAIN), tracks.START)
    truck.level = phys.LEVEL_MAX
    for _ in range(int(1.5 / STEP_S)):
        truck.step(STEP_S)
    return truck.speed


check(flat_speed(tracks.desert) < flat_speed(tracks.jungle) - 3,
      "DESERT: sand drags (%.0f px/s after 1.5 s, jungle %.0f)"
      % (flat_speed(tracks.desert), flat_speed(tracks.jungle)))


def gas_half_time(make):
    """Floor the pedal from a standstill: s until the engine gives half."""
    truck = phys.Truck(make(hazards=False, layout=PLAIN), tracks.START)
    truck.level = phys.LEVEL_MAX
    elapsed = 0.0
    while truck.gas < phys.LEVEL_MAX / 2 and elapsed < 5:
        truck.step(STEP_S)
        elapsed += STEP_S
    return elapsed


check(gas_half_time(tracks.ice) > 0.3 > gas_half_time(tracks.jungle),
      "ICE: the engine answers late (%.2f s to half gas, jungle %.2f s)"
      % (gas_half_time(tracks.ice), gas_half_time(tracks.jungle)))

print("ledges")


def ledge_run(level, difficulty, react):
    """Desert without hazards, one lap at `level`, never jumping.
    react: lean toward the landing like a person (first click 0.1 s after
    leaving the ground, then one click every 0.1 s)."""
    truck = phys.Truck(tracks.desert(hazards=False, layout=DESERT_OLD),
                       tracks.START, difficulty)
    set_speed(truck, level)
    elapsed = 0.0
    air = 0.0
    grades = ""
    while truck.progress < 360 and elapsed < 60:
        if truck.state == phys.AIR:
            air += STEP_S
            if (react and air >= 0.1 and
                    int(air / 0.1) != int((air - STEP_S) / 0.1)):
                lean_gap = truck.land_slope - truck.tilt
                if abs(lean_gap) >= phys.LEAN_STEP / 2:
                    truck.knob(-1 if lean_gap > 0 else 1)
        else:
            air = 0.0
        truck.advance(STEP_S, 1)
        elapsed += STEP_S
        if truck.last_land:
            grades += "-PORC"[truck.last_land]
    return grades, truck.progress >= 360


for difficulty in (NORMAL, HARD):
    grades, _ = ledge_run(1, difficulty, False)
    check("C" in grades, "%s: rolling slowly off a ramp edge nose-dives into "
          "a crash (%s)" % (phys.DIFFICULTIES[difficulty][0], grades))
    # crawling at level 1 can't be saved (Easy's gyro can), from level 2 on
    # it can
    level = 2
    grades, done = ledge_run(level, difficulty, True)
    check("C" not in grades and done,
          "%s: leaning back in time saves it at level %d (%s)"
          % (phys.DIFFICULTIES[difficulty][0], level, grades))
grades, _ = ledge_run(1, EASY, False)
check(grades.count("C") <= 1,
      "EASY: the gyro mostly saves a slow roll-off (%s)" % grades)
for difficulty in (NORMAL, HARD):
    # (the ramp kicks the nose up: lean forward, as a person would)
    grades, _ = ledge_run(5, difficulty, True)
    check("C" not in grades,
          "%s: at speed you fly off the edge, no nose-dive (%s)"
          % (phys.DIFFICULTIES[difficulty][0], grades))
truck, secs, lands, _, _ = drive(phys.LEVEL_MAX, EASY, lean=False)
check(crashes(lands) == 0,
      "EASY, no leaning: the gyro avoids crashes (%d rough)"
      % lands.get(phys.LAND_ROUGH, 0))


def desert4():
    return tracks.desert(layout=DESERT_OLD)        # (4 hills: many landings)


for difficulty in (NORMAL, HARD):
    _, lean_s, _, _, _ = drive(phys.LEVEL_MAX, difficulty, make=desert4)
    truck, secs, lands, _, _ = drive(phys.LEVEL_MAX, difficulty, lean=False,
                                     make=desert4)
    # (Normal's auto-level saves most of it: rough landings, little time)
    check(secs > lean_s + 0.5 if difficulty == HARD else
          lands.get(phys.LAND_ROUGH, 0) + crashes(lands) > 0,
          "%s, no leaning: rough landings / crashes "
          "cost time (%.1f s vs %.1f s; %d rough, %d crashes)"
          % (phys.DIFFICULTIES[difficulty][0], secs, lean_s,
             lands.get(phys.LAND_ROUGH, 0), crashes(lands)))
truck, secs, lands, _, drop = drive(phys.LEVEL_MAX, EASY, lean="wrong")
check(crashes(lands) > 0,
      "leaning hard the wrong way crashes (%d)" % crashes(lands))
check(drop < -3, "a crash puts the truck back (%.0f deg)" % drop)
truck, secs, lands, _, _ = drive(phys.LEVEL_MAX, EASY, jump_pits=False,
                                 secs=30, make=tracks.volcano)
check(crashes(lands) >= 3,
      "not jumping the lava pits crashes in them (%d)" % crashes(lands))

print("lava pit placement")


def landing_spots(make):
    """Every angle a truck lands at on `make`'s planet (without hazards):
    speeds 3..max, with and without a jump near the top of each ramp."""
    plain_track = make(hazards=False)
    ramp_tops = []
    for deg in range(360):        # a ramp top = big drop right after it
        if plain_track.height(deg) - plain_track.height(deg + 1) > 4:
            ramp_tops.append(deg)
    spots = []
    for level in range(3, phys.LEVEL_MAX + 1):
        for jump in (False, True):
            truck = phys.Truck(plain_track, tracks.START, EASY)
            set_speed(truck, level)
            elapsed = 0.0
            while elapsed < 40 and truck.progress < 2 * 360:
                if jump and truck.state == phys.GROUND:
                    for top in ramp_tops:
                        if (top - truck.angle) % 360 < 4:
                            truck.jump()
                truck.advance(STEP_S, 1)
                if truck.last_land:
                    spots.append(truck.angle)
                elapsed += STEP_S
    return spots


for _, make in tracks.PLANETS:
    track = make()
    to_jump = obstacles(track)
    if not to_jump:
        continue
    spots = landing_spots(make)
    top_speed = phys.LEVEL_MAX * phys.SPEED_STEP
    worst = 999
    for pit_at, length, _ in to_jump:
        clear_deg = (top_speed * tracks.PIT_CLEAR_S /
                     (track.surface(pit_at) * 0.0174533))
        for land in spots:
            gap = (pit_at - land) % 360          # degrees from landing to it
            if gap > 360 - length:                # landed on / in it
                gap = 0
            worst = min(worst, gap - clear_deg)
    check(worst >= 0, "%s: every lava pit has >= %.1f s after the furthest "
          "landing (spare %.0f deg, %d landings)"
          % (track.name, tracks.PIT_CLEAR_S, worst, len(spots)))
    plain_track = make(hazards=False)
    # the ground right in front of it must not climb: a jump there would
    # land on the rising ground and slide into it
    steepest = max(plain_track.slope(pit_at - i)
                   for pit_at, _, _ in to_jump for i in (0.5, 1.5, 2.5))
    check(steepest <= 10, "%s: nothing to jump on an upslope (steepest just "
          "before: %.0f deg)" % (track.name, steepest))


def run_up(track, target, back):
    """Start angle `back` degrees before target, or just past an obstacle
    that is closer (or past cracked ground: the speed traps)."""
    cracks = [(at, length, "cracks") for at, length in track.cracks]
    for obstacle, length, _ in obstacles(track) + cracks:
        gap = (target - (obstacle + length)) % 360  # from its end to target
        if 0 < gap < back + 2:
            back = gap - 2
    return (target - back) % 360


def hits_pit(track, pit_at, length):
    """Top speed, never jumping, from 60 degrees before the lava pit (of
    `length` degrees) at pit_at: crash in it? (Starts past any obstacle in
    between.)"""
    truck = phys.Truck(track, run_up(track, pit_at, 60), NORMAL)
    set_speed(truck, phys.LEVEL_MAX)
    truck.speed = phys.LEVEL_MAX * phys.SPEED_STEP
    for _ in range(int(3 / STEP_S)):
        if truck.state == phys.AIR:
            lean_gap = truck.land_slope - truck.tilt
            if abs(lean_gap) >= phys.LEAN_STEP / 2:
                truck.knob(-1 if lean_gap > 0 else 1)
        truck.advance(STEP_S, 1)
        if truck.last_land == phys.LAND_CRASH:
            return -6 < ui_ang(truck.angle, pit_at) < length + 2
        past = (truck.angle - pit_at) % 360
        if 0 < past < 90 and past > length:
            return False
    return False


def ui_ang(angle_a, angle_b):
    return (angle_a - angle_b + 180) % 360 - 180


for pname, make in tracks.PLANETS:
    track = make()
    for pit_at, length, what in obstacles(track):
        check(hits_pit(track, pit_at, length),
              "%s %s %d must be jumped (not cleared by a ramp)"
              % (pname, what, pit_at))

print("jumping lava pits")


def pit_trial(track, pit, level, before, rescue=False, pit_len=4):
    """Drive at `level` toward the pit at `pit`, jump `before` degrees
    ahead of it. rescue: click again just before touching down (jump
    buffer). Returns True if the truck gets past it without crashing."""
    truck = phys.Truck(track, run_up(track, pit, 75), NORMAL)
    set_speed(truck, level)
    truck.speed = level * phys.SPEED_STEP
    jumped = rescued = False
    elapsed = 0.0
    while elapsed < 4:
        if (not jumped and truck.state == phys.GROUND and
                (pit - truck.angle) % 360 <= before):
            truck.jump()
            jumped = True
        if truck.state == phys.AIR:
            lean_gap = truck.land_slope - truck.tilt
            if abs(lean_gap) >= phys.LEAN_STEP / 2:
                truck.knob(-1 if lean_gap > 0 else 1)
            # buffered click ~0.1 s before landing
            if (rescue and jumped and not rescued and truck.vel_radial < 0
                    and truck.radius - truck.track.surface(truck.angle) < 6):
                truck.jump()
                rescued = True
        truck.advance(STEP_S, 1)
        elapsed += STEP_S
        if truck.last_land == phys.LAND_CRASH:
            return False
        if (jumped and truck.state == phys.GROUND and
                pit_len < (truck.angle - pit) % 360 < 90):
            return True
    return False


def window(track, pit, level, rescue=False, pit_len=4):
    good_spots = [before for before in range(1, 81)
                  if pit_trial(track, pit, level, before, rescue, pit_len)]
    if not good_spots:
        return 0, 0, 0
    return min(good_spots), max(good_spots), len(good_spots)


for pname, make in tracks.PLANETS:
    track = make()
    for pit_at, pit_len, what in obstacles(track):
        for level, need in ((4, 12), (5, 18), (6, 18)):
            first, last, good = window(track, pit_at, level, pit_len=pit_len)
            check(good >= need, "%s %s %d, level %d: one jump clears it from "
                  "%d..%d deg before (%d good spots, need %d)"
                  % (pname, what, pit_at, level, first, last, good, need))
        first, last, good = window(track, pit_at, 5, rescue=True,
                                   pit_len=pit_len)
        first_plain, last_plain, good_plain = window(track, pit_at, 5,
                                                     pit_len=pit_len)
        # (80 = already the furthest tried: low gravity jumps go far enough)
        check(last > last_plain or last_plain == 80,
              "%s %s %d: jumped too early -> a "
              "buffered click on landing still clears it (up to %d deg "
              "before, was %d)"
              % (pname, what, pit_at, last, last_plain))

print("every flight needs a lean")


def flights(make, difficulty):
    """Lap 2 at top speed, leaning well and jumping what must be jumped.
    At every takeoff the same flight is also flown without leaning. Returns
    the landing grades (leaning, not leaning) of real flights (FLIGHT_MIN
    degrees or more, not crest hops)."""
    # (no traps: fly flat out)
    track = make(hazards=False, layout=OLD_HILLS[make().name])
    truck = phys.Truck(track, tracks.START, difficulty)
    truck.level, truck.heat_factor = phys.LEVEL_MAX, 0
    lean, still = [], []
    elapsed = 0.0
    while truck.progress < 720 and elapsed < 40:
        was = truck.state
        if truck.state == phys.AIR:
            lean_gap = truck.land_slope - truck.tilt
            if abs(lean_gap) >= phys.LEAN_STEP / 2:
                truck.knob(-1 if lean_gap > 0 else 1)
        if truck.state == phys.GROUND and jump_ahead(truck):
            truck.jump()
        start_angle = truck.angle
        truck.advance(STEP_S, 1)
        elapsed += STEP_S
        if (was == phys.GROUND and truck.state == phys.AIR and
                truck.progress > 360):
            ghost = copy.copy(truck)            # the same flight, hands off
            while ghost.state == phys.AIR:
                ghost.advance(STEP_S, 1)
            if (ghost.angle - start_angle) % 360 >= FLIGHT_MIN:
                still.append(ghost.last_land or phys.LAND_CRASH)
        if truck.last_land and truck.progress > 360 and len(lean) < len(still):
            lean.append(truck.last_land)
    return lean, still


FLIGHT_MIN = 20
for pname, make in tracks.PLANETS:
    lean_grades, still_grades = flights(make, NORMAL)
    bad = sum(1 for grade in still_grades if grade >= phys.LAND_ROUGH)
    check(bad * 2 >= len(still_grades),
          "%s NORMAL: not leaning lands rough / crashes "
          "on most flights (%d of %d)" % (pname, bad, len(still_grades)))
    good = sum(1 for grade in lean_grades if grade <= phys.LAND_OK)
    check(good * 4 >= len(lean_grades) * 3,
          "%s NORMAL: leaning right lands them "
          "(%d of %d perfect / ok)" % (pname, good, len(lean_grades)))

print("mud, boost pads, lava")


def run(track, start_angle, level, secs, jump_at=None, jump_ahead=6):
    """Drive from angle a at `level` (already at speed), optionally jumping
    `jump_ahead` degrees before `jump_at`; stops at a crash. Returns the
    truck, the speeds on the ground and whether it crashed."""
    truck = phys.Truck(track, start_angle, NORMAL)
    set_speed(truck, level)
    truck.speed = level * phys.SPEED_STEP
    speeds = []
    crashed = False
    for _ in range(int(secs / STEP_S)):
        if truck.state == phys.AIR:
            lean_gap = truck.land_slope - truck.tilt
            if abs(lean_gap) >= phys.LEAN_STEP / 2:
                truck.knob(-1 if lean_gap > 0 else 1)
        elif (jump_at is not None and
              0 < (jump_at - truck.angle) % 360 <= jump_ahead):
            truck.jump()
        truck.advance(STEP_S, 1)
        if truck.last_land == phys.LAND_CRASH or truck.state == phys.CRASHED:
            crashed = True
            break
        if truck.state == phys.GROUND:
            speeds.append((truck.angle, truck.speed))
    return truck, speeds, crashed


# (the ramp after the boost pad)
jungle_track = tracks.jungle(layout=(((2, 98),), ()))
mud_at, mud_len = jungle_track.mud[0]


def in_mud_speeds(speeds):
    return [speed for angle, speed in speeds
            if 0 <= (angle - mud_at) % 360 < mud_len]


truck, speeds, _ = run(jungle_track, mud_at - 30, phys.LEVEL_MAX, 1.5)
in_mud = in_mud_speeds(speeds)
check(in_mud and min(in_mud) <= 48,
      "mud pulls the speed down (%.0f -> %.0f px/s)"
      % (phys.LEVEL_MAX * phys.SPEED_STEP, min(in_mud) if in_mud else 0))
truck, speeds, _ = run(jungle_track, mud_at - 30, phys.LEVEL_MAX, 1.5,
                       jump_at=mud_at)
in_mud = in_mud_speeds(speeds)
check(not in_mud, "hopping over the mud keeps the speed")
boost_at = jungle_track.boosts[0]
truck, speeds, _ = run(jungle_track, boost_at - 20, phys.LEVEL_MAX, 0.6)
saved_boost, phys.BOOST_ENGINE = phys.BOOST_ENGINE, 1.0
truck, speeds_no_boost, _ = run(jungle_track, boost_at - 20, phys.LEVEL_MAX,
                                0.6)
phys.BOOST_ENGINE = saved_boost
check(speeds[-1][1] > speeds_no_boost[-1][1] + 10,
      # (the pad is before a ramp)
      "a boost pad carries more speed up the ramp (%.0f vs %.0f px/s)"
      % (speeds[-1][1], speeds_no_boost[-1][1]))
volcano_track = tracks.volcano(layout=(((3, 60), (2, 170)), ()))
for at, length, _ in volcano_track.pits:
    truck, pit_at, crashed = run(volcano_track, at - 40, phys.LEVEL_MAX, 2.0)
    check(crashed, "VOLCANO: driving into lava pit %d is a crash" % at)
    for _ in range(int(1.2 / STEP_S)):           # tumble, then respawn
        truck.step(STEP_S)
    gap = (at - truck.angle) % 360
    check(truck.state == phys.GROUND and
          truck.track.kind_at(truck.angle) != tracks.LAVA and gap >= 20,
          "...the respawn is %.0f deg before the pit, not in the lava" % gap)
    respawn_at = truck.angle
    # from a standstill: speed up (full gas) and jump
    restart = phys.Truck(volcano_track, respawn_at, NORMAL)
    restart.level = phys.LEVEL_MAX
    cleared = True
    for _ in range(int(4 / STEP_S)):
        if restart.state == phys.AIR:
            lean_gap = restart.land_slope - restart.tilt
            if abs(lean_gap) >= phys.LEAN_STEP / 2:
                restart.knob(-1 if lean_gap > 0 else 1)
        elif 0 < (at - restart.angle) % 360 <= 6:
            restart.jump()
        restart.advance(STEP_S, 1)
        if (restart.last_land == phys.LAND_CRASH or
                restart.state == phys.CRASHED):
            cleared = False
            break
        if (restart.state == phys.GROUND and
                length < (restart.angle - at) % 360 < 90):
            break                           # past the pit
    check(cleared and length < (restart.angle - at) % 360 < 90,
          "...and from there you can speed up and clear it (now at %.0f)"
          % restart.angle)
# landing in the lava is a crash too
truck = phys.Truck(volcano_track, 0, NORMAL)
at, length, _ = volcano_track.pits[1]
truck.state, truck.angle = phys.AIR, at + length / 2
truck.radius = volcano_track.surface(at + length / 2) + 2
truck.vel_tangent, truck.vel_radial = 10.0, -20.0
truck.tilt = volcano_track.wide_slope(truck.angle)
for _ in range(60):
    truck.advance(STEP_S, 1)
    if truck.state != phys.AIR:
        break
check(truck.state == phys.CRASHED,
      "landing in the lava is a crash, even a level one")


def flight_deg(make):
    truck = phys.Truck(make(hazards=False, layout=PLAIN), tracks.START)
    truck.speed = phys.LEVEL_MAX * phys.SPEED_STEP
    truck.jump()
    start_angle = truck.angle
    while truck.state == phys.AIR:
        truck.step(STEP_S)
    return (truck.angle - start_angle) % 360


check(flight_deg(tracks.volcano) < 0.9 * flight_deg(tracks.desert),
      "VOLCANO: heavy gravity, short jumps (%.0f deg, desert %.0f deg)"
      % (flight_deg(tracks.volcano), flight_deg(tracks.desert)))

# brakes: gas 0 is a full brake: it stops the truck and holds it on a hill
truck = phys.Truck(tracks.desert(hazards=False, layout=PLAIN), tracks.START)
truck.speed = phys.LEVEL_MAX * phys.SPEED_STEP
truck.level = 0
elapsed = 0.0
while truck.speed > 0 and elapsed < 3:
    truck.step(STEP_S)
    elapsed += STEP_S
check(truck.speed == 0 and elapsed < 0.8,
      "gas 0 stops the truck from top speed (%.2f s)"
      % elapsed)
desert_track = tracks.desert(hazards=False, layout=DESERT_OLD)
hill = max(range(360),
           key=lambda deg: (desert_track.ground_slope(deg)
                            if desert_track.ground_slope(deg) < 30 else 0))
truck = phys.Truck(desert_track, hill)
truck.level = 0
start_angle = truck.angle
for _ in range(120):
    truck.step(STEP_S)
check(abs(ui_ang(truck.angle, start_angle)) < 0.5,
      "gas 0 holds the truck on a %.0f deg hill"
      % desert_track.ground_slope(hill))


def turn_down(level, secs):
    """From full gas at top speed on the flat, turn the gas down to
    `level`: the speed after secs (Jungle: no sand)."""
    truck = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN),
                       tracks.START)
    truck.speed = phys.LEVEL_MAX * phys.SPEED_STEP
    truck.level = truck.gas = level
    for _ in range(int(secs / STEP_S)):
        truck.step(STEP_S)
    return truck.speed


speed_3 = turn_down(3, 0.6)
check(abs(speed_3 - 3 * phys.SPEED_STEP) < 4,
      "turning the gas from 6 down to 3 "
      "brakes to gas 3's speed (96 -> %.0f px/s in 0.6 s)" % speed_3)
drops = [phys.LEVEL_MAX * phys.SPEED_STEP - turn_down(level, 0.15)
         for level in (5, 4, 3, 2)]
check(drops[0] < drops[1] < drops[2] <= drops[3] + 0.5 and drops[0] > 1,
      "more clicks down brake harder (in 0.15 s: %s px/s)"
      % " / ".join("%.0f" % drop for drop in drops))
# downhills: below full gas the brake holds the level's speed; full gas
# never brakes (it speeds up: see the gas pedal checks)
truck = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
truck.level, truck.gas, truck.speed = 3, 3.0, 3 * phys.SPEED_STEP
down = []
for _ in range(int(20 / STEP_S)):
    truck.progress += truck.step(STEP_S)
    if (truck.state == phys.GROUND and
            truck.track.ground_slope(truck.angle) < -12 and
            truck.boost <= 0):          # (a boost pad goes past it)
        down.append(truck.speed)
check(down and max(down) < 3 * phys.SPEED_STEP + 6,
      "gas 3 holds its speed down the hills (at most %.0f px/s)" % max(down))
truck = phys.Truck(tracks.desert(hazards=False, layout=PLAIN), tracks.START)
truck.level, truck.gas, truck.speed = 4, 4.0, 30.0
braked = False
for _ in range(int(1 / STEP_S)):
    truck.step(STEP_S)
    if truck.speed >= 4 * phys.SPEED_STEP - 0.5:
        break
    braked = braked or truck.braking
check(not braked and truck.speed > 40, "below the gas level's speed it never "
      "brakes: gas 4 speeds up (30 -> %.0f px/s)" % truck.speed)

print("signature hills")


def ride(make, start_angle, finish_angle, level, lean=True, obstacles=False,
         jump=False):
    """From start_angle at `level` (at speed) to finish_angle. Returns the
    time, the flights [(takeoff, landing, grade, speed after)], and
    whether it crashed (it stops there). Without leaning: on Hard (no
    auto-level)."""
    truck = phys.Truck(make(hazards=obstacles), start_angle,
                       NORMAL if lean else HARD)
    set_speed(truck, level)
    truck.smart = False             # (short rides: no heat to mind)
    truck.speed = level * phys.SPEED_STEP
    truck.gas = max(0, level)       # (at speed: the engine is already up)
    elapsed = 0.0
    flights = []
    take = None
    while elapsed < 8:
        was = truck.state
        angle_before = truck.angle
        if lean and truck.state == phys.AIR:
            lean_gap = truck.land_slope - truck.tilt
            if abs(lean_gap) >= phys.LEAN_STEP / 2:
                truck.knob(-1 if lean_gap > 0 else 1)
        elif jump and truck.state == phys.GROUND and jump_ahead(truck):
            truck.jump()
        truck.advance(STEP_S, 1)
        elapsed += STEP_S
        if was == phys.GROUND and truck.state == phys.AIR:
            take = angle_before
        if truck.last_land:
            flights.append((take, truck.angle, truck.last_land, truck.speed))
        if truck.state == phys.CRASHED:
            return elapsed, flights, True
        if (truck.state == phys.GROUND and
                0 < (truck.angle - finish_angle) % 360 < 90):
            break
    return elapsed, flights, False


def lands_in(flights, first, last):
    return [flight for flight in flights
            if 0 <= (flight[1] - first) % 360 <= last - first]


# Desert tabletop: flat out you clear the top and land on the far slope;
# slower you land on the top
# (each signature hill alone, where the old fixed layouts had it)
def sig_desert(hazards=True):
    return tracks.desert(hazards, layout=(((3, 92),), ()))


def sig_moon(hazards=True):
    return tracks.moon(hazards, layout=(((3, 32),), ()))


def sig_ice(hazards=True):
    return tracks.ice(hazards, layout=(((3, 80),), ()))


def sig_jungle(hazards=True):
    return tracks.jungle(hazards, layout=(((3, 25),), ()))


def sig_volcano(hazards=True):
    return tracks.volcano(hazards, layout=(((3, 60),), ()))


at, points = 92, tracks.DESERT_TABLE
up, top_end, end = at + points[1][0], at + points[2][0], at + points[3][0]
_, flights_full, crashed_full = ride(sig_desert, at - 15, end + 20,
                                     phys.LEVEL_MAX)
_, flights_4, crashed_4 = ride(sig_desert, at - 15, end + 20, 4)
# (redone with the planet redesign)
check(not crashed_full and flights_full,
      "DESERT tabletop: flat out lands without crashing (%s)"
      % ["%.0f" % flight[1] for flight in flights_full])
check(not crashed_4 and lands_in(flights_4, up, top_end),
      "DESERT tabletop: at level 4 you land on the top (%s)"
      % ["%.0f" % flight[1] for flight in flights_4])
_, flights, crashed = ride(sig_desert, at - 15, end + 20, phys.LEVEL_MAX,
                           lean=False)
check(crashed, "DESERT tabletop: flat out without leaning crashes")

# Moon kicker: a long flight that needs a big lean
_, flights, crashed = ride(sig_moon, 10, 120, phys.LEVEL_MAX)
kick = [flight for flight in flights
        if flight[0] is not None and 40 <= flight[0] <= 46]
check(not crashed and kick and (kick[0][1] - kick[0][0]) % 360 >= 45,
      "MOON kicker: a long flight (%s deg)"
      % ["%.0f" % ((flight[1] - flight[0]) % 360) for flight in kick])
_, flights, crashed = ride(sig_moon, 10, 120, phys.LEVEL_MAX, lean=False)
check(crashed, "MOON kicker: without leaning it crashes")

# Ice step-down: land on the downhill (speed up), not leaning crashes
at, points = 80, tracks.ICE_STEP
drop, bottom = at + points[1][0], at + points[3][0]
_, flights, crashed = ride(sig_ice, at - 10, bottom + 15, phys.LEVEL_MAX)
down = lands_in(flights, drop, bottom)
check(not crashed and down,
      "ICE step-down: flat out you land on the downhill (%s)"
      % ["%.0f at %.0f px/s" % (flight[1], flight[3]) for flight in flights])
_, flights, crashed = ride(sig_ice, at - 10, bottom + 15, 4, lean=False)
check(crashed or any(flight[2] >= phys.LAND_ROUGH for flight in flights),
      "ICE step-down: slower (gas 4) without leaning lands rough")

# Jungle whoops: flat out they throw you about (rough without leaning);
# crawling you roll through on the ground
at, points = 25, tracks.JUNGLE_WHOOPS
end = at + points[-1][0]
_, flights, crashed = ride(sig_jungle, at - 10, end + 5, phys.LEVEL_MAX,
                           lean=False)
check(crashed or any(flight[2] >= phys.LAND_ROUGH for flight in flights),
      "JUNGLE whoops: flat out without leaning lands rough / crashes (%s)"
      % "".join("-PORC"[flight[2]] for flight in flights))
_, flights, crashed = ride(sig_jungle, at - 10, end + 5, 2)
check(not crashed and not flights,
      "JUNGLE whoops: at level 2 you roll through on the ground")

# Volcano gap: too slow falls in the lava, from level 3 you clear it, flat
# out you come down on the cracks after it (a speed trap)
at, length, _ = sig_volcano().gaps[0]
_, flights, crashed = ride(sig_volcano, at - 30, at + length + 20, 1,
                           obstacles=True)
check(crashed, "VOLCANO gap: crawling up the ramp falls into the lava")
for level in (3, 4, 5, 6):
    _, flights, crashed = ride(sig_volcano, at - 30, at + length + 20, level,
                               obstacles=True)
    check(not crashed, "VOLCANO gap: level %d clears it (lands at %s)"
          % (level, ["%.0f" % flight[1] for flight in flights]))
truck = phys.Truck(sig_volcano(), at - 20, NORMAL)     # crawl in...
set_speed(truck, 1)
for _ in range(int(8 / STEP_S)):
    truck.step(STEP_S)
    if truck.state == phys.CRASHED:
        break
for _ in range(int(1.2 / STEP_S)):                       # ...respawn...
    truck.step(STEP_S)
_, flights, crashed = ride(sig_volcano, truck.angle, at + length + 20, 4,
                           obstacles=True)                # ...go
check(truck.state == phys.GROUND and (at - truck.angle) % 360 >= 20 and
      not crashed,
      "VOLCANO gap: after falling in, from the respawn (%.0f deg back) you "
      "clear it" % ((at - truck.angle) % 360))

print("speed traps")


def crack_layout(make, at):
    """make's planet with no hills and one patch of cracks at `at`."""
    return make(layout=((), (at,)))


def ground_spot(make):
    """An angle on plain soil where a flat-out truck stays on the ground
    from 30 degrees before it to 15 after (no crest hop over it)."""
    track = make(layout=PLAIN)
    for spot in range(300, 600, 5):
        spot %= 360
        if any(track.kind_at(spot + i) != tracks.SOIL for i in range(-30, 16)):
            continue
        truck = phys.Truck(track, spot - 30)
        truck.level = truck.gas = phys.LEVEL_MAX
        truck.heat_factor, truck.speed = 0, phys.LEVEL_MAX * phys.SPEED_STEP
        while truck.state == phys.GROUND and ui_ang(truck.angle, spot) < 15:
            truck.step(STEP_S)
        if truck.state == phys.GROUND:
            return spot
    return None


# the rule: cracks break under a truck faster than CRACK_SPEED (wheels or a
# landing); slower it drives over them; a jump clears them
for pname, make in tracks.PLANETS:
    crack_at = ground_spot(make)
    track = crack_layout(make, crack_at)
    truck = phys.Truck(track, crack_at - 20)
    set_speed(truck, 2)
    truck.speed = 2 * phys.SPEED_STEP
    for _ in range(int(2 / STEP_S)):
        truck.step(STEP_S)
    check(truck.state == phys.GROUND and
          ui_ang(truck.angle, crack_at) > tracks.CRACK_W,
          "%s: slow (gas 2) you drive over cracked ground" % pname)
    truck = phys.Truck(track, crack_at - 30)
    truck.level = truck.gas = phys.LEVEL_MAX
    truck.speed = phys.LEVEL_MAX * phys.SPEED_STEP
    crashed = False
    for _ in range(int(1 / STEP_S)):
        truck.step(STEP_S)
        crashed = crashed or truck.state == phys.CRASHED
    check(crashed, "%s: flat out the cracks break under you" % pname)
    # the restart drops the gas to CRACK_LEVEL: left alone, the truck then
    # drives over the cracks instead of breaking them again
    for _ in range(int(1.5 / STEP_S)):
        truck.step(STEP_S)
    gas_after = truck.level
    again = False
    for _ in range(int(6 / STEP_S)):
        truck.step(STEP_S)
        again = again or truck.state == phys.CRASHED
        if (truck.state == phys.GROUND and
                ui_ang(truck.angle, crack_at) > tracks.CRACK_W):
            break
    check(gas_after == phys.CRACK_LEVEL and not again and
          ui_ang(truck.angle, crack_at) > tracks.CRACK_W,
          "%s: after a crash on the cracks the gas drops to %d and the "
          "restart drives over them" % (pname, gas_after))
# any other crash keeps the gas where it was
crack_at = ground_spot(tracks.desert)
truck = phys.Truck(tracks.desert(layout=PLAIN), crack_at)
truck.level = phys.LEVEL_MAX
truck.state = phys.AIR
truck.radius = truck.track.surface(truck.angle) + 1
truck.vel_tangent, truck.vel_radial = 60.0, -10.0
truck.tilt = truck.track.wide_slope(truck.angle) + 90
for _ in range(int(1.5 / STEP_S)):
    truck.step(STEP_S)
check(truck.state == phys.GROUND and truck.level == phys.LEVEL_MAX,
      "a landing crash off the cracks keeps the gas (%d)" % truck.level)
for hit_speed, want in ((40.0, False), (90.0, True)):
    truck = phys.Truck(crack_layout(tracks.desert, 300), tracks.START)
    truck.state, truck.angle = phys.AIR, 301
    truck.radius = truck.track.surface(truck.angle) + 1
    truck.vel_tangent, truck.vel_radial = hit_speed, -10.0
    truck.tilt = truck.track.wide_slope(truck.angle)
    for _ in range(int(0.2 / STEP_S)):
        truck.step(STEP_S)
    check((truck.state == phys.CRASHED) == want,
          "landing on cracks at %.0f px/s: %s"
          % (hit_speed, "crash" if want else "fine"))
for _ in range(int(1.5 / STEP_S)):
    truck.step(STEP_S)
check(truck.state == phys.GROUND and (300 - truck.angle) % 360 >= 20,
      "...and you restart before the cracks (%.0f deg)"
      % ((300 - truck.angle) % 360))
crack_at = ground_spot(tracks.desert)
truck = phys.Truck(crack_layout(tracks.desert, crack_at), crack_at - 40)
truck.level = truck.gas = phys.LEVEL_MAX
truck.speed = phys.LEVEL_MAX * phys.SPEED_STEP
jumped = False
for _ in range(int(3 / STEP_S)):
    if jumped and truck.state == phys.GROUND:
        break
    if (not jumped and truck.state == phys.GROUND and
            (crack_at - truck.angle) % 360 < 6):
        jumped = truck.jump()
    if truck.state == phys.AIR:
        lean_gap = truck.land_slope - truck.tilt
        if abs(lean_gap) >= phys.LEAN_STEP / 2:
            truck.knob(-1 if lean_gap > 0 else 1)
    truck.step(STEP_S)
check(jumped and truck.state == phys.GROUND and
      ui_ang(truck.angle, crack_at) > tracks.CRACK_W,
      "flat out, a jump clears the cracks (at %.0f, now %.0f)"
      % (crack_at, truck.angle))

print("random layouts")
SEEDS = range(12)
for pname, make in tracks.PLANETS:
    spec = getattr(tracks, pname)
    counts = set()
    for seed in range(200):
        hills, cracks = tracks.random_layout(spec, seed)
        counts.add((len(hills), len(cracks)))
        assert 1 <= len(hills) <= 3 and 1 <= len(cracks) <= 3
    hill_counts = sorted(set(hill_count for hill_count, _ in counts))
    trap_counts = sorted(set(trap_count for _, trap_count in counts))
    # (Moon's long jumps and Volcano's lava pits leave room for 2 hills)
    check(hill_counts[0] == 1 and hill_counts[-1] >= 2 and
          trap_counts == [1, 2, 3],
          "%s: 1-%d hills and 1-%d traps (%d combinations in 200 layouts)"
          % (pname, hill_counts[-1], trap_counts[-1], len(counts)))
    check(tracks.random_layout(spec, 7) == tracks.random_layout(spec, 7) !=
          tracks.random_layout(spec, 8), "%s: a seed gives one layout" % pname)


def hill_reach(make, i, at, start_speed):
    """Flat out (from v0) over pool hill i at `at`, alone: degrees past
    the hill's end where flights that took off from it come down."""
    spec = getattr(tracks, make().name)
    hill = spec["pool"][i]
    end = at + tracks._hill_length(hill)
    track = make(hazards=False, layout=(((i, at),), ()))
    truck = phys.Truck(track, at - 40, NORMAL)
    truck.level = truck.gas = phys.LEVEL_MAX
    truck.heat_factor, truck.speed = 0, start_speed
    far = 0
    took = False
    elapsed = 0.0
    while elapsed < 4:
        if truck.state == phys.AIR:
            lean_gap = truck.land_slope - truck.tilt
            if abs(lean_gap) >= phys.LEAN_STEP / 2:
                truck.knob(-1 if lean_gap > 0 else 1)
        state_before = truck.state
        truck.advance(STEP_S, 1)
        elapsed += STEP_S
        if state_before == phys.GROUND and truck.state == phys.AIR:
            took = (-3 <= ui_ang(truck.angle, at) and
                    ui_ang(truck.angle, end) <= 3)
        if truck.last_land and took:
            far = max(far, ui_ang(truck.angle, end))
            took = False
        if truck.state == phys.GROUND and ui_ang(truck.angle, end) > 100:
            break
    return far


# every hill's landing zone (where nothing else is placed) covers where
# flat-out flights come down, wherever the hill is
for pname, make in tracks.PLANETS:
    spec = getattr(tracks, pname)
    for i, hill in enumerate(spec["pool"]):
        reach = max(hill_reach(make, i, at, start_speed)
                    for at in range(310, 610, 50)
                    for start_speed in (96, 105))
        check(reach <= hill[-1], "%s hill %d: flights land within %d deg "
              "after it (furthest %.0f)" % (pname, i, hill[-1], reach))

# random races: the autopilot (minding the heat, slowing for the cracks)
# finishes clean; flat out the cracks break
for pname, make in tracks.PLANETS:
    bad, flat = [], 0
    for seed in SEEDS:
        make_seeded = lambda hazards=True, layout=None, _seed=seed: make(hazards, _seed)  # noqa
        truck, secs, lands, _, _ = drive(phys.LEVEL_MAX, make=make_seeded,
                                         secs=90)
        if crashes(lands) or truck.progress < truck.track.laps * 360:
            bad.append(seed)
        heat_rate, phys.HEAT_RATE = phys.HEAT_RATE, (0,) * len(phys.HEAT_RATE)
        # (jumps the lava only)
        truck, secs, lands, _, _ = drive(phys.LEVEL_MAX, make=make_seeded,
                                         smart=False, secs=12,
                                         jump_pits=pname == "VOLCANO")
        phys.HEAT_RATE = heat_rate
        flat += crashes(lands) > 0
    check(not bad, "%s: autopilot clean on %d random layouts (failed: %s)"
          % (pname, len(SEEDS), bad))
    check(flat == len(SEEDS),
          "%s: flat out crashes on the cracks (%d of %d layouts)"
          % (pname, flat, len(SEEDS)))

# on top of a lava pit's far rim (a landing can end there) you drive on:
# the pit wall is behind you
pit_track = tracks.volcano(layout=PLAIN)
at, length, _ = pit_track.pits[0]
truck = phys.Truck(pit_track, at + length + 0.1)
truck.level = phys.LEVEL_MAX
moved = 0.0
for _ in range(int(2 / STEP_S)):
    moved += truck.step(STEP_S)
check(moved > 20,
      "on a pit's far rim you drive away (%.0f deg in 2 s)" % moved)
# falling into a lava gap: restart before its ramp with room to speed up,
# but never in front of a lava pit (just past it instead)
gap_track = tracks.volcano(layout=(((3, 60),), ()))
gap_at = gap_track.gaps[0][0]
truck = phys.Truck(gap_track, gap_at + 3)
truck.crash_dir = 1
spot = truck._respawn_spot()
pit_end = gap_track.pits[0][0] + gap_track.pits[0][1]
check(pit_end < spot <= pit_end + 5 and 60 - spot >= 25,
      "a lava gap after a pit: restart just past the pit (%.0f), %.0f deg "
      "before the ramp" % (spot, 60 - spot))

print("ghosts")
from apps.offroad import ai                 # noqa: E402
from apps.offroad import game               # noqa: E402
GRID = 10
FRAME_S = 1 / 30


def auto_race(make, difficulty, seed):
    """The autopilot from the back of the grid: race time (s)."""
    track = make(seed=seed)
    truck = phys.Truck(track, tracks.START - len(game.GHOSTS) * GRID,
                       difficulty)
    truck.progress = -len(game.GHOSTS) * GRID
    set_speed(truck, phys.LEVEL_MAX)
    truck.traps = True
    elapsed = 0.0
    while truck.progress < track.laps * 360 and elapsed < 200:
        if truck.state == phys.AIR:
            lean_gap = truck.land_slope - truck.tilt
            if abs(lean_gap) >= phys.LEAN_STEP / 2:
                truck.knob(-1 if lean_gap > 0 else 1)
        elif jump_ahead(truck):
            truck.jump()
        truck.progress += truck.step(STEP_S)
        elapsed += STEP_S
    return elapsed


def ghost_race(make, difficulty, seed):
    """The 3 ghosts on their grid, driven like the game does (once a
    30 fps frame, GHOST_SUBSTEPS physics steps): their times (s, 999 = not
    finished)."""
    track = make(seed=seed)
    ghosts = []
    for i in range(len(game.GHOSTS)):
        truck = phys.Truck(track, tracks.START - i * GRID, difficulty)
        truck.progress = -i * GRID
        truck.smart, truck.hold = False, None
        ghosts.append(ai.Ghost(truck, ai.SKILLS[difficulty][i], seed * 5 + i))
    elapsed = 0.0
    while elapsed < 120 and not all(ghost.finish_ms for ghost in ghosts):
        for ghost in ghosts:
            if ghost.finish_ms:
                continue
            ghost.drive(FRAME_S)
            for _ in range(game.GHOST_SUBSTEPS):
                ghost.truck.progress += ghost.truck.step(
                    FRAME_S / game.GHOST_SUBSTEPS)
            if ghost.truck.progress >= track.laps * 360:
                ghost.finish_ms = int(elapsed * 1000) + 1
        elapsed += FRAME_S
    return [ghost.finish_ms / 1000 if ghost.finish_ms else 999
            for ghost in ghosts]


# every ghost finishes every race; harder = faster ghosts; the autopilot
# (from the back) beats the Easy and Normal leaders but not every Hard one
GHOST_SEEDS = range(4)
for pname, make in tracks.PLANETS:
    lead = []
    for difficulty in (EASY, NORMAL, HARD):
        ratios = []
        for seed in GHOST_SEEDS:
            auto_s = auto_race(make, difficulty, seed)
            ghost_times = ghost_race(make, difficulty, seed)
            check(max(ghost_times) < 2 * auto_s,
                  "%s %s seed %d: all 3 ghosts finish (%s)"
                  % (pname, phys.DIFFICULTIES[difficulty][0], seed,
                     " ".join("%.1f" % time for time in ghost_times)))
            ratios.append(min(ghost_times) / auto_s)
        lead.append(sum(ratios) / len(ratios))
    check(lead[0] > lead[1] > lead[2], "%s: harder = faster ghosts (leader "
          "x autopilot %.2f / %.2f / %.2f)" % ((pname,) + tuple(lead)))
    # (the autopilot is careful downhill: at most gas 4; Normal is a close
    # race for it, a player who dares more downhill wins it)
    check(lead[0] > 1.05 and lead[1] > 0.98 and lead[2] > 0.88, "%s: the "
          "autopilot beats the Easy leader, keeps up with the Normal one and "
          "is close on Hard (%.2f / %.2f / %.2f)"
          % ((pname,) + tuple(lead)))

print("race flow")
_stubs.temp_settings_file()
import config                               # noqa: E402
from core.settings import Settings          # noqa: E402
from apps.offroad.game import (  # noqa: E402
    OffRoadApp, COUNT, RACE, FINISH, TITLE, DIFFICULTY, PAUSED, OPTS)
from core.events import LONG                # noqa: E402
from core import ui                         # noqa: E402


class Apps:
    def pop(self):
        pass


class Ctx:
    def __init__(self):
        self.settings = Settings(config.DEFAULT_SETTINGS)
        self.apps = Apps()


def autopilot(app):
    """One frame of a good driver through the game's controls."""
    truck = app.truck
    if app.state == RACE:
        if truck.state == phys.AIR:
            lean_gap = truck.land_slope - truck.tilt
            if abs(lean_gap) >= phys.LEAN_STEP / 2:
                app.on_event(ROTATE, -1 if lean_gap > 0 else 1)
        elif truck.state == phys.GROUND and jump_ahead(truck, 3, 12):
            app.on_event(CLICK, 0)
        elif truck.state == phys.GROUND and heat_driver(truck) != truck.level:
            # mind the heat
            app.on_event(ROTATE, heat_driver(truck) - truck.level)
    app.update(33)
    app.render(display)


ctx = Ctx()
app = OffRoadApp(ctx)
display = _stubs.Display()
app.render(display)
check(app.state == TITLE and app.difficulty == EASY and
      app.track.name == "DESERT",
      "planet screen on DESERT, Easy by default")
check(app.unlocked(0, EASY) and not app.unlocked(0, NORMAL) and
      not app.unlocked(0, HARD) and not app.unlocked(1),
      "only DESERT EASY is open at first")
app.on_event(ROTATE, 1)
app.render(display)
check(app.track.name == "MOON", "rotating shows the next planet")
app.on_event(CLICK, 0)
check(app.state == TITLE, "a locked planet can't be chosen")
app.on_event(ROTATE, -1)
app.on_event(CLICK, 0)
check(app.state == DIFFICULTY and app.track.name == "DESERT",
      "click on DESERT -> difficulty screen")
app.on_event(LONG, 0)
check(app.state == TITLE, "long press goes back to the planets")
app.on_event(CLICK, 0)
app.on_event(ROTATE, 1)
app.render(display)
check(app.difficulty == NORMAL, "rotating on the difficulty screen changes it")
app.on_event(CLICK, 0)
check(app.state == DIFFICULTY, "DESERT NORMAL is locked: can't start")
app.on_event(ROTATE, -1)
app.on_event(CLICK, 0)
check(app.state == COUNT and app.options == {"heat": False, "wheel": True,
                                             "level": True, "fast": True},
      "Easy race starts; options by default: no heat, wheel colour, "
      "auto-level and TOO FAST on")
check(app.truck.heat_factor == 0 and
      app.truck.gyro == phys.DIFFICULTIES[0][1] and
      all(ghost.truck.heat_factor == phys.DIFFICULTIES[0][6]
          for ghost in app.ghosts),
      "your engine doesn't heat (the ghosts' does), auto-level on")
gyros = [difficulty[1] for difficulty in phys.DIFFICULTIES]
check(gyros[0] > gyros[1] > gyros[2] > 0,
      "auto-level Easy > Normal > Hard > 0 (%s)"
      % gyros)
check(len(app.ghosts) == 3 and app.position() == 4 and
      ui_ang(tracks.START, app.truck.angle) == 3 * game.GRID and
      [ui_ang(tracks.START, ghost.truck.angle)
       for ghost in app.ghosts] == [0, 10, 20],
      "3 ghosts on the grid, you at the back (4/4)")
for _ in range(phys.LEVEL_MAX):
    app.on_event(ROTATE, 1)
check(app.truck.level == phys.LEVEL_MAX and
      all(ghost.truck.level == 0 for ghost in app.ghosts),
      "you dial in the gas during the countdown")
app.on_event(LONG, 0)
app.render(display)
check(app.state == PAUSED, "long press pauses the race")
app.on_event(CLICK, 0)
check(app.state == COUNT, "click resumes it")
frames = 0
places = set()
while app.state != FINISH and frames < 30 * 120:
    autopilot(app)
    frames += 1
    if app.state == RACE:
        places.add(app.position())
check(app.state == FINISH, "race finishes (%.1f s)" % (app.race_ms / 1000))
check(len(places) >= 3, "your place changes as you pass (%s)" % sorted(places))
check(len(app.laps) == app.track.laps == 5,
      "5 laps, %d lap times" % len(app.laps))
check(abs(sum(app.laps) - app.race_ms) < 1,
      "lap times add up to the race time")
check(display.rects > frames, "racing uses partial updates (%d full, %d rects)"
      % (display.full, display.rects))
check(app.place == 1 and app.results[0][3] and len(app.results) == 4 and
      [r[0] for r in app.results] == sorted(r[0] for r in app.results),
      "the autopilot wins Easy: results in order (%s)"
      % " ".join("%s %.1f" % (r[1], r[0] / 1000) for r in app.results))
record = ctx.settings.get("offroad")["races"]["DESERT/EASY"]
check(record == [1, app.race_ms],
      "the win is saved: best place and time (%s)" % record)
check(app.unlocked_now == ["MOON EASY", "DESERT NORMAL"] and
      app.unlocked(1, EASY) and app.unlocked(0, NORMAL) and
      not app.unlocked(1, NORMAL) and not app.unlocked(0, HARD),
      "a win opens the next planet (same difficulty) and the next "
      "difficulty (%s)" % app.unlocked_now)
app.render(display)
app.on_event(CLICK, 0)
check(app.state == TITLE,
      "click on the finish screen goes back to the planets")

# a lost race: no unlock, the place is saved
app.on_event(CLICK, 0)
app.on_event(ROTATE, 1)
app.on_event(CLICK, 0)
check(app.state == COUNT and app.difficulty == NORMAL,
      "DESERT NORMAL can now be raced")
for _ in range(120):
    app.update(33)
for ghost in app.ghosts:
    ghost.finish_ms = 1
app.truck.progress = app.track.laps * 360 + 1
app.update(33)
check(app.state == FINISH and app.place == 4 and app.results[-1][3] and
      not app.unlocked_now and not app.unlocked(1, NORMAL),
      "last place: 4th, nothing opens")
check(ctx.settings.get("offroad")["races"]["DESERT/NORMAL"][0] == 4,
      "4th is saved")
app.render(display)
app.on_event(CLICK, 0)
app.on_event(ROTATE, 1)
app.render(display)
app.on_event(CLICK, 0)
check(app.state == DIFFICULTY and app.track.name == "MOON" and
      app.difficulty == EASY,
      "MOON can be chosen, on Easy (the hardest open there)")
app.on_event(ROTATE, 1)
app.render(display)
app.on_event(CLICK, 0)
check(app.state == DIFFICULTY, "...MOON NORMAL is still locked")
app.on_event(ROTATE, -1)
app.on_event(CLICK, 0)
for _ in range(60):
    app.update(33)
app.on_event(LONG, 0)
app.on_event(LONG, 0)
app.render(display)
check(app.state == TITLE and app.track.name == "MOON",
      "long press twice quits the race -> planets")
popped = []
ctx.apps.pop = lambda: popped.append(1)
app.on_event(LONG, 0)
check(popped, "long press on the planets leaves the game")
reopened = OffRoadApp(ctx)
check(reopened.planet == 1 and reopened.difficulty == EASY,
      "last planet (MOON) and difficulty remembered on reopen")
names = [planet_name for planet_name, _ in tracks.PLANETS]
check(names == ["DESERT", "MOON", "ICE", "JUNGLE", "VOLCANO"],
      "5 planets: " + " ".join(names))

# an old (medal era) save keeps what it had open
old = {"diff": NORMAL, "planet": 1,
       "best": {"DESERT/NORMAL": 60000, "MOON/NORMAL": 70000,
                "DESERT/HARD": 70000}}
ctx.settings.set("offroad", old)
old_save = OffRoadApp(ctx)
check(all(old_save.unlocked(0, difficulty)
          for difficulty in (EASY, NORMAL, HARD)) and
      old_save.unlocked(1, NORMAL) and not old_save.unlocked(1, EASY) and
      not old_save.unlocked(1, HARD) and not old_save.unlocked(2),
      "old save: DESERT all, MOON NORMAL (its bronze) stay open, nothing else")
check("best" not in ctx.settings.get("offroad") and old_save.planet == 1 and
      old_save.difficulty == NORMAL,
      "old 5-lap times dropped, planet and difficulty kept")

# a 3-lap save: best times cleared (not comparable), places and unlocks kept
ctx.settings.set("offroad", {"open": ["DESERT/EASY", "MOON/EASY"],
                             "races": {"DESERT/EASY": [1, 25000]}})
laps_save = OffRoadApp(ctx)
saved = ctx.settings.get("offroad")
check(saved["races"]["DESERT/EASY"] == [1, 0] and
      saved["laps"] == tracks.LAPS and
      laps_save.unlocked(1, EASY) and laps_save._record(0, EASY) == (1, 0),
      "3-lap save: best time cleared, place and unlocks kept (%s)"
      % saved["races"])
laps_save.planet, laps_save.difficulty = 0, EASY
laps_save.render(display)

# TOO FAST: before cracks over CRACK_SPEED, on Easy and Normal only
crack_at = ground_spot(tracks.desert)
warn_app = OffRoadApp(ctx)
warn_app.track = crack_layout(tracks.desert, crack_at)
warn_app.state, warn_app.race_ms = RACE, 0
for difficulty, start, speed, want in ((EASY, crack_at - 20, 80, True),
                                       (NORMAL, crack_at - 20, 80, True),
                                       (NORMAL, crack_at + 3, 80, True),
                                       (HARD, crack_at - 20, 80, True),
                                       (NORMAL, crack_at - 20, 40, False),
                                       (NORMAL, crack_at - 60, 80, False),
                                       (NORMAL, crack_at + 20, 80, False)):
    warn_app.truck = phys.Truck(warn_app.track, start, difficulty)
    warn_app.truck.speed = float(speed)
    content = warn_app._hud_content()
    check(content[8] == want and (content[0] == "TOO FAST") == want and
          (content[1] == ui.RED) == want,
          "%s, %+d deg from cracks at %d px/s: %s" % (
              phys.DIFFICULTIES[difficulty][0], ui_ang(start, crack_at), speed,
              "TOO FAST, red speed bar" if want else "no warning"))
warn_app.options["fast"] = False
warn_app.truck = phys.Truck(warn_app.track, crack_at - 20, NORMAL)
warn_app.truck.speed = 80.0
check(not warn_app._too_fast(), "TOO FAST option off: no warning")
warn_app.options["fast"] = True
warn_app.render(display)

# options: after the last planet, OPTIONS; click opens it, click switches
print("options")
options_app = OffRoadApp(ctx)
options_app.planet = len(tracks.PLANETS) - 1
options_app._load_planet()
options_app.on_event(ROTATE, 1)
options_app.render(display)
check(options_app._on_options and options_app.state == TITLE and
      options_app.planet == len(tracks.PLANETS) - 1,
      "rotating past the last planet shows OPTIONS")
options_app.on_event(ROTATE, 1)
check(not options_app._on_options and options_app.planet == 0 and
      options_app.track.name == "DESERT",
      "...and on round to the first planet")
options_app.on_event(ROTATE, -1)
check(options_app._on_options, "...and back (OPTIONS before the first planet)")
options_app.on_event(CLICK, 0)
options_app.render(display)
check(options_app.state == OPTS and options_app._option_index == 0,
      "click opens the options")
options_app.on_event(CLICK, 0)                       # HEAT on
for _ in range(2):
    options_app.on_event(ROTATE, 1)
options_app.on_event(CLICK, 0)                       # AUTO-LEVEL off
options_app.render(display)
check(options_app.options == {"heat": True, "wheel": True, "level": False,
                              "fast": True} and
      ctx.settings.get("offroad")["opts"] == options_app.options,
      "click switches an option, saved (%s)" % options_app.options)
options_app.on_event(ROTATE, -1)
options_app.on_event(ROTATE, -1)
options_app.on_event(ROTATE, -1)
check(options_app._option_index == len(game.OPTIONS),
      "the list goes round to BACK")
options_app.on_event(CLICK, 0)
check(options_app.state == TITLE and options_app._on_options,
      "BACK: to the planets (OPTIONS)")
options_app.on_event(CLICK, 0)
options_app.on_event(LONG, 0)
check(options_app.state == TITLE, "long press leaves the options too")
check(OffRoadApp(ctx).options == options_app.options,
      "options remembered on reopen")
for difficulty in (EASY, NORMAL, HARD):
    options_app.difficulty = difficulty
    options_app._load_planet(1)
    options_app._new_race()
    check(options_app.truck.heat_factor == 1.0 and options_app.truck.gyro == 0,
          "%s, HEAT on: x1 heating like every difficulty; AUTO-LEVEL off: "
          "none" % phys.DIFFICULTIES[difficulty][0])


def opt_heat(difficulty):
    """Your truck (with the options) at full gas on the flat: s until it
    overheats, or None."""
    truck = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN),
                       tracks.START, difficulty)
    options_app._apply_options(truck)
    truck.level = phys.LEVEL_MAX
    for i in range(int(40 / STEP_S)):
        truck.step(STEP_S)
        if truck.stall > 0:
            return i * STEP_S
    return None


stall_times = [opt_heat(difficulty) for difficulty in (EASY, NORMAL, HARD)]
check(stall_times[0] and stall_times[0] == stall_times[1] == stall_times[2],
      "HEAT on: full gas overheats in the same time on every difficulty "
      "(%s s)" % stall_times)
options_app.options["heat"] = False
check(opt_heat(HARD) is None, "HEAT off: full gas never stalls")


class WheelFb:
    """Records the wheel colours (anything else: ignored)."""

    def __init__(self):
        self.wheels = set()

    def ellipse(self, x, y, rx, ry, color, fill=False):
        if rx == game.WHEEL_R:
            self.wheels.add(color)

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


options_app.truck.state = phys.AIR
for on in (True, False):
    options_app.options["wheel"] = on
    fb = WheelFb()
    options_app._draw_truck(fb)
    check((fb.wheels == {game.WHEEL_COLOR}) != on,
          "WHEEL COLOR %s: %s" % ("on" if on else "off",
                                  "graded wheels" if on else "plain wheels"))
options_app.options.update(heat=False, wheel=True, level=True, fast=True)
options_app._save()


class BarFb:
    """Records the speed bar's segment colours (anything else: ignored)."""

    def __init__(self):
        self.bar = []

    def fill_rect(self, x, y, w, h, color):
        if y == game.CY + 9 and w == 6:
            self.bar.append(color)

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def bar(level, seg, fast=False):
    fb = BarFb()
    warn_app._draw_hud(fb, ("", 0, "", 0, level, seg, 0, False, fast))
    return fb.bar


GREEN, SET, ORANGE, DARK = ui.GREEN, game.SET_COLOR, ui.ORANGE, ui.DARK
check(bar(4, 2) == [GREEN, GREEN, SET, SET, DARK, DARK, DARK, DARK, DARK],
      "speed bar: bright = your speed, dim green up to the gas you set")
check(bar(2, 5) == [GREEN] * 2 + [ORANGE] * 3 + [DARK] * 4,
      "speed bar: over the gas you set = orange (braking)")
check(bar(6, 8) == [GREEN] * 6 + [ui.YELLOW] * 2 + [DARK],
      "speed bar: full gas never brakes (past it = yellow, downhill)")
check(bar(3, 5, True) == [ui.RED] * 5 + [DARK] * 4,
      "speed bar: red when too fast for cracks ahead")

# every planet draws and races (mud, boost pads, lava, crashes, respawns)
tour = OffRoadApp(ctx)
tour.unlocked = lambda planet, difficulty=None: True
for i, (name, _) in enumerate(tracks.PLANETS):
    while tour.planet != i:
        tour.on_event(ROTATE, 1)
    tour.render(display)
    tour.on_event(CLICK, 0)
    tour.on_event(CLICK, 0)
    for _ in range(phys.LEVEL_MAX):
        tour.on_event(ROTATE, 1)
    for frame in range(30 * 12):                 # no jumping: hit everything
        tour.update(33)
        tour.render(display)
    check(tour.state == RACE and tour.track.name == name and
          all(ghost.truck.progress > 200 for ghost in tour.ghosts),
          "%s: 12 s of racing (into everything) draws fine, the ghosts "
          "race" % name)
    tour.on_event(LONG, 0)
    tour.on_event(LONG, 0)
print("advance: substeps, progress and events")
truck = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
twin = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
truck.level = twin.level = phys.LEVEL_MAX
for _ in range(30):
    event = truck.advance(4 * STEP_S, 4)
    for _ in range(4):
        twin.progress += twin.step(STEP_S)
check(event == phys.LAND_NONE and truck.progress == twin.progress > 0,
      "4 substeps = 4 steps, progress added up (%.2f deg)" % truck.progress)
truck.heat = 0.999
events = [truck.advance(STEP_S, 1) for _ in range(3)]
check(events[0] == phys.OVERHEAT and events[1:] == [phys.LAND_NONE] * 2,
      "OVERHEAT once, when the engine stalls")
truck = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
truck.state, truck.radius = phys.AIR, truck.track.surface(truck.angle) + 3
truck.vel_tangent, truck.vel_radial = 30.0, -20.0
truck.tilt = truck.track.wide_slope(truck.angle)
landing = phys.LAND_NONE
for _ in range(60):
    landing = landing or truck.advance(STEP_S, 1)
check(landing == phys.LAND_PERFECT == truck.last_land,
      "a level landing: LAND_PERFECT")
print("OFFROAD OK")
