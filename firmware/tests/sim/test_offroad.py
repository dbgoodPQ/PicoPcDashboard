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

H = 1 / 120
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
_step = phys.Truck.step


TRAP_SLOW = 60        # degrees: slow down this far before cracked ground
TRAP_V = phys.CRACK_V - 8  # ...to this speed (gas 3)


def trap_ahead(t):
    """Safe speed while cracked ground is ahead (or under us), else None."""
    for at, n in t.track.cracks:
        if (t.a - at + TRAP_SLOW) % 360 < TRAP_SLOW + n:
            return TRAP_V
    return None


def heat_driver(t):
    """Flat out, minding the engine heat: full gas up hills, at most gas 4
    down them, easing off on the flat as the engine gets hot, flat out
    toward a lava gap. Takes the speed traps (cracked ground) at gas 3's
    speed."""
    v = trap_ahead(t) if getattr(t, "traps", True) else None
    if v:                       # (gas 3 brakes down to 48 and holds it;
        return 0 if t.v > v + 8 else 3      # far too fast: brake hard first)
    if any((g - t.a) % 360 <= 90 for g, _, _ in t.track.gaps):
        return phys.LEVEL_MAX   # flat out toward a lava gap (its ramp)
    sl = t.track.ground_slope(t.a)
    if sl > 3 and (t.heat < 0.92 or t.v < 10):
        return phys.LEVEL_MAX
    if sl < -3:                 # careful downhill: brakes above gas 4
        return min(4, int(t.v / phys.SPEED_STEP) + 1)
    return phys.LEVEL_MAX if t.heat < 0.5 else 5 if t.heat < 0.8 else 4


def _held_step(self, h, engine_on=True):
    want = getattr(self, "hold", None)
    if self.state == phys.GROUND:
        if want is not None:
            self.level = (phys.LEVEL_MAX if self.v < want else
                          int(want / phys.SPEED_STEP + 0.5))
        elif getattr(self, "smart", False):
            self.level = heat_driver(self)
    return _step(self, h, engine_on)


phys.Truck.step = _held_step


def set_speed(t, level):
    """Flat out at LEVEL_MAX (minding the heat), else hold level x SPEED_STEP
    with the pedal."""
    t.level = level
    t.hold = None if level >= phys.LEVEL_MAX else level * phys.SPEED_STEP
    t.smart = level >= phys.LEVEL_MAX
    t.traps = False             # (whole races slow down for the traps)


def obstacles(tr):
    """What must be jumped: (start, length in degrees, name)."""
    return [(at, n, "lava") for at, n, _ in tr.pits]


def must_jump(tr):
    """Start angles of what must be jumped: lava pits."""
    return [o[0] for o in obstacles(tr)]


def jump_ahead(t, near=3, far=9):
    """Something to jump (lava pit, mud patch to hop) starts between
    `near` and `far` degrees ahead."""
    tr = t.track
    for s in must_jump(tr) + [m[0] for m in tr.mud]:
        d = (s - t.a) % 360
        if near <= d <= far:
            return True
    return False


def drive(level, diff=NORMAL, lean=True, jump_pits=True, jump_every=None,
          secs=120, make=tracks.desert, smart=True):
    tr = make()
    t = phys.Truck(tr, tracks.START, diff)
    set_speed(t, level)
    t.smart = t.smart and smart     # False: flat out, never minding the heat
    t.traps = smart                 # ...or the speed traps
    time_s = 0.0
    lands = {}
    max_r = 0.0
    min_prog_drop = 0.0
    while time_s < secs and t.progress < tr.laps * 360:
        if lean == "wrong" and t.state == phys.AIR:
            t.knob(1)               # keeps forcing the nose down
        elif lean and t.state == phys.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= phys.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        if t.state == phys.GROUND:
            if jump_pits and jump_ahead(t):
                t.jump()
            elif (jump_every and
                  int(time_s / jump_every) != int((time_s - H) / jump_every)):
                t.jump()
        t.last_land = phys.LAND_NONE
        moved = t.step(H)
        t.progress += moved
        min_prog_drop = min(min_prog_drop, moved)
        if t.last_land:
            lands[t.last_land] = lands.get(t.last_land, 0) + 1
        max_r = max(max_r, t.r)
        time_s += H
    return t, time_s, lands, max_r, min_prog_drop


def crashes(lands):
    return lands.get(phys.LAND_CRASH, 0)


print("physics")
tr = tracks.desert()
for pname, make in tracks.PLANETS:
    for diff in (EASY, NORMAL, HARD):
        t, secs, lands, max_r, _ = drive(phys.LEVEL_MAX, diff, make=make)
        check(t.progress >= tr.laps * 360 and crashes(lands) == 0,
              "%s %s: autopilot finishes %d laps without crashing "
              "(%.1f s, %d perfect)"
              % (pname, phys.DIFFS[diff][0], tr.laps, secs,
                 lands.get(phys.LAND_PERFECT, 0)))
    t, secs, lands, max_r, _ = drive(phys.LEVEL_MAX, jump_every=1.1, make=make)
    check(max_r <= phys.R_MAX + 0.01,
          "%s: jumps stay on screen (max r %.0f)" % (pname, max_r))
    # slow cruise climbs every hill (ice needs some momentum: level 3).
    # Leaning toward the landing so the ramp edges' nose-dive is caught.
    lv = 1 if make().grip == 1 else 3
    t, secs, lands, _, _ = drive(lv, secs=60, jump_pits=False,
                                 make=lambda: make(hazards=False))
    check(t.progress >= 360 and crashes(lands) == 0,
          "%s: cruise level %d climbs every hill (%.1f laps in 60 s)"
          % (pname, lv, t.progress / 360))


def to_top_speed(make):
    t = phys.Truck(make(hazards=False, layout=PLAIN), tracks.START)
    t.level = phys.LEVEL_MAX
    s = 0.0
    while t.v < phys.LEVEL_MAX * phys.SPEED_STEP * 0.7 and s < 10:
        t.step(H)
        s += H
    return s


jungle_s, ice_s = to_top_speed(tracks.jungle), to_top_speed(tracks.ice)
check(ice_s > 1.3 * jungle_s, "ICE: slow to speed up (%.1f s to 70%% of "
      "top speed, jungle %.1f s)" % (ice_s, jungle_s))
t = phys.Truck(tracks.ice(hazards=False, layout=PLAIN), 0)
t.state, t.r = phys.AIR, t.track.surface(0) + 1
t.vt, t.vr, t.tilt = 60.0, -10.0, t.track.wide_slope(0)
t.level = phys.LEVEL_MIN                        # full brake...
while t.state == phys.AIR:
    t.step(H)
v0 = t.v
for _ in range(int(0.3 / H)):
    t.step(H)
check(t.slide > 0 and abs(t.v - v0) < 0.15 * abs(v0) + 5,
      "ICE: after landing the truck slides on (%.0f -> %.0f px/s)" % (v0, t.v))


# the gas pedal: hills slow you down, downhills speed you up
t = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
t.level = phys.LEVEL_MAX
up, down = [], []
for _ in range(int(20 / H)):
    t.progress += t.step(H)
    if t.state == phys.GROUND and t.progress > 90:
        s_ = t.track.ground_slope(t.a)
        if s_ > 12:
            up.append(t.v)
        elif s_ < -12:
            down.append(t.v)
top = phys.LEVEL_MAX * phys.SPEED_STEP
check(up and min(up) < 0.85 * top,
      "full gas slows down uphill (%.0f px/s, top %.0f)"
      % (min(up) if up else 0, top))
check(down and max(down) > top,
      "and speeds up downhill (%.0f px/s)" % max(down or [0]))


def climb(more_at=None):
    """Desert ramp (305..333) from level 4's flat speed: speed at the top.
    more_at: floor the pedal from this angle on."""
    t = phys.Truck(tracks.desert(hazards=False, layout=(((2, 318),), ())), 305)
    t.level, t.gas, t.v = 4, 4.0, 4 * phys.SPEED_STEP
    v = t.v
    for _ in range(int(3 / H)):
        if more_at is not None and t.a >= more_at:
            t.level = phys.LEVEL_MAX
        t.step(H)
        if t.state != phys.GROUND or t.a >= 333:
            break
        v = t.v
    return v


print("engine heat")


def heat_time(diff, level):
    """Hold `level` from a cold engine: s until it overheats (or None)."""
    t = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START,
                   diff)
    t.level = level
    for i in range(int(40 / H)):
        t.step(H)
        if t.stall > 0:
            return i * H
    return None


hn = heat_time(NORMAL, phys.LEVEL_MAX)
check(hn and 5 < hn < 10,
      "NORMAL: full gas overheats the engine (%.1f s)" % (hn or 0))
check(heat_time(NORMAL, 4) is None, "gas 4 never overheats")
he, hh = heat_time(EASY, phys.LEVEL_MAX), heat_time(HARD, phys.LEVEL_MAX)
check(he > hn > hh, "Easy heats slower, Hard faster (%.1f / %.1f / %.1f s)"
      % (he, hn, hh))
t = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
t.heat, t.level = 1.0, 4
t.step(H)
check(t.heat < 1, "easing off cools the engine")
t = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
t.level, t.v, t.gas, t.heat = phys.LEVEL_MAX, 60.0, phys.LEVEL_MAX, 0.999
t.step(H)
v0 = t.v
for _ in range(int(0.5 / H)):
    t.step(H)
check(t.stall > 0 and t.v < v0 - 15, "overheated: the engine stalls, no power "
      "(%.0f -> %.0f px/s)" % (v0, t.v))
for _ in range(int(phys.STALL_S / H)):
    t.step(H)
check(t.stall <= 0 and abs(t.heat - phys.HEAT_RESTART) < 0.15,
      "after the stall it restarts half hot (%.2f)" % t.heat)
t = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
t.v, t.heat, t.level = 60.0, 0.999, phys.LEVEL_MAX
t.step(H)
t.level = phys.LEVEL_MIN
for _ in range(int(0.5 / H)):
    t.step(H)
check(t.stall > 0 and t.v < 5,
      "the brakes still work while stalled (%.0f px/s)" % t.v)
for pname, make in tracks.PLANETS:
    _, smart_s, _, _, _ = drive(phys.LEVEL_MAX, make=make)
    _, flat_s, lands, _, _ = drive(phys.LEVEL_MAX, make=make, smart=False)
    check(flat_s > smart_s + 2, "%s: full gas all race is slower than "
          "minding the heat (%.1f s vs %.1f s)" % (pname, flat_s, smart_s))

flat4 = 4 * phys.SPEED_STEP
check(climb() < flat4 - 20, "the gas is power, not a speed: at the same gas a "
      "climb costs speed (%.0f -> %.0f px/s)" % (flat4, climb()))
check(climb(318) > climb() + 20, "more gas on the climb keeps the speed "
      "(%.0f px/s vs %.0f)" % (climb(318), climb()))


def flat_speed(make):
    """Full gas from the start (flat): speed after 1.5 s."""
    t = phys.Truck(make(hazards=False, layout=PLAIN), tracks.START)
    t.level = phys.LEVEL_MAX
    for _ in range(int(1.5 / H)):
        t.step(H)
    return t.v


check(flat_speed(tracks.desert) < flat_speed(tracks.jungle) - 3,
      "DESERT: sand drags (%.0f px/s after 1.5 s, jungle %.0f)"
      % (flat_speed(tracks.desert), flat_speed(tracks.jungle)))


def gas_half_time(make):
    """Floor the pedal from a standstill: s until the engine gives half."""
    t = phys.Truck(make(hazards=False, layout=PLAIN), tracks.START)
    t.level = phys.LEVEL_MAX
    s = 0.0
    while t.gas < phys.LEVEL_MAX / 2 and s < 5:
        t.step(H)
        s += H
    return s


check(gas_half_time(tracks.ice) > 0.3 > gas_half_time(tracks.jungle),
      "ICE: the engine answers late (%.2f s to half gas, jungle %.2f s)"
      % (gas_half_time(tracks.ice), gas_half_time(tracks.jungle)))

print("ledges")


def ledge_run(level, diff, react):
    """Desert without hazards, one lap at `level`, never jumping.
    react: lean toward the landing like a person (first click 0.1 s after
    leaving the ground, then one click every 0.1 s)."""
    t = phys.Truck(tracks.desert(hazards=False, layout=DESERT_OLD),
                   tracks.START, diff)
    set_speed(t, level)
    s = 0.0
    air = 0.0
    out = ""
    while t.progress < 360 and s < 60:
        if t.state == phys.AIR:
            air += H
            if react and air >= 0.1 and int(air / 0.1) != int((air - H) / 0.1):
                d = t.land_slope - t.tilt
                if abs(d) >= phys.LEAN_STEP / 2:
                    t.knob(-1 if d > 0 else 1)
        else:
            air = 0.0
        t.last_land = phys.LAND_NONE
        t.progress += t.step(H)
        s += H
        if t.last_land:
            out += "-PORC"[t.last_land]
    return out, t.progress >= 360


for diff in (NORMAL, HARD):
    out, _ = ledge_run(1, diff, False)
    check("C" in out, "%s: rolling slowly off a ramp edge nose-dives into "
          "a crash (%s)" % (phys.DIFFS[diff][0], out))
    # crawling at level 1 can't be saved (Easy's gyro can), from level 2 on
    # it can
    lv = 2
    out, done = ledge_run(lv, diff, True)
    check("C" not in out and done,
          "%s: leaning back in time saves it at level %d (%s)"
          % (phys.DIFFS[diff][0], lv, out))
out, _ = ledge_run(1, EASY, False)
check(out.count("C") <= 1,
      "EASY: the gyro mostly saves a slow roll-off (%s)" % out)
for diff in (NORMAL, HARD):
    # (the ramp kicks the nose up: lean forward, as a person would)
    out, _ = ledge_run(5, diff, True)
    check("C" not in out,
          "%s: at speed you fly off the edge, no nose-dive (%s)"
          % (phys.DIFFS[diff][0], out))
t, secs, lands, _, _ = drive(phys.LEVEL_MAX, EASY, lean=False)
check(crashes(lands) == 0,
      "EASY, no leaning: the gyro avoids crashes (%d rough)"
      % lands.get(phys.LAND_ROUGH, 0))


def desert4():
    return tracks.desert(layout=DESERT_OLD)        # (4 hills: many landings)


for diff in (NORMAL, HARD):
    t0, lean_s, _, _, _ = drive(phys.LEVEL_MAX, diff, make=desert4)
    t, secs, lands, _, _ = drive(phys.LEVEL_MAX, diff, lean=False,
                                 make=desert4)
    # (Normal's auto-level saves most of it: rough landings, little time)
    check(secs > lean_s + 0.5 if diff == HARD else
          lands.get(phys.LAND_ROUGH, 0) + crashes(lands) > 0,
          "%s, no leaning: rough landings / crashes "
          "cost time (%.1f s vs %.1f s; %d rough, %d crashes)"
          % (phys.DIFFS[diff][0], secs, lean_s,
             lands.get(phys.LAND_ROUGH, 0), crashes(lands)))
t, secs, lands, _, drop = drive(phys.LEVEL_MAX, EASY, lean="wrong")
check(crashes(lands) > 0,
      "leaning hard the wrong way crashes (%d)" % crashes(lands))
check(drop < -3, "a crash puts the truck back (%.0f deg)" % drop)
t, secs, lands, _, _ = drive(phys.LEVEL_MAX, EASY, jump_pits=False, secs=30,
                             make=tracks.volcano)
check(crashes(lands) >= 3,
      "not jumping the lava pits crashes in them (%d)" % crashes(lands))

print("lava pit placement")


def landing_spots(make):
    """Every angle a truck lands at on `make`'s planet (without hazards):
    speeds 3..max, with and without a jump near the top of each ramp."""
    tr0 = make(hazards=False)
    ramp_tops = []
    for d in range(360):        # a ramp top = big drop right after it
        if tr0.height(d) - tr0.height(d + 1) > 4:
            ramp_tops.append(d)
    spots = []
    for level in range(3, phys.LEVEL_MAX + 1):
        for jump in (False, True):
            t = phys.Truck(tr0, tracks.START, EASY)
            set_speed(t, level)
            s = 0.0
            while s < 40 and t.progress < 2 * 360:
                if jump and t.state == phys.GROUND:
                    for top in ramp_tops:
                        if (top - t.a) % 360 < 4:
                            t.jump()
                t.last_land = phys.LAND_NONE
                t.progress += t.step(H)
                if t.last_land:
                    spots.append(t.a)
                s += H
    return spots


for _, make in tracks.PLANETS:
    tr_ = make()
    obs = obstacles(tr_)
    if not obs:
        continue
    spots = landing_spots(make)
    top_v = phys.LEVEL_MAX * phys.SPEED_STEP
    worst = 999
    for sp, n, _ in obs:
        clear_deg = top_v * tracks.PIT_CLEAR_S / (tr_.surface(sp) * 0.0174533)
        for land in spots:
            gap = (sp - land) % 360          # degrees from landing to it
            if gap > 360 - n:                # landed on / in it
                gap = 0
            worst = min(worst, gap - clear_deg)
    check(worst >= 0, "%s: every lava pit has >= %.1f s after the furthest "
          "landing (spare %.0f deg, %d landings)"
          % (tr_.name, tracks.PIT_CLEAR_S, worst, len(spots)))
    tr0 = make(hazards=False)
    # the ground right in front of it must not climb: a jump there would
    # land on the rising ground and slide into it
    steepest = max(tr0.slope(sp - i)
                   for sp, _, _ in obs for i in (0.5, 1.5, 2.5))
    check(steepest <= 10, "%s: nothing to jump on an upslope (steepest just "
          "before: %.0f deg)" % (tr_.name, steepest))


def run_up(track, sp, back):
    """Start angle `back` degrees before sp, or just past an obstacle that
    is closer (or past cracked ground: the speed traps)."""
    cracks = [(at, n, "cracks") for at, n in track.cracks]
    for o, w, _ in obstacles(track) + cracks:
        gap = (sp - (o + w)) % 360           # from its end to this one
        if 0 < gap < back + 2:
            back = gap - 2
    return (sp - back) % 360


def hits_pit(track, sp, n):
    """Top speed, never jumping, from 60 degrees before the lava pit (of n
    degrees) at sp: crash in it? (Starts past any obstacle in between.)"""
    t = phys.Truck(track, run_up(track, sp, 60), NORMAL)
    set_speed(t, phys.LEVEL_MAX)
    t.v = phys.LEVEL_MAX * phys.SPEED_STEP
    for _ in range(int(3 / H)):
        if t.state == phys.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= phys.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        t.last_land = phys.LAND_NONE
        t.step(H)
        if t.last_land == phys.LAND_CRASH:
            return -6 < ui_ang(t.a, sp) < n + 2
        if 0 < (t.a - sp) % 360 < 90 and (t.a - sp) % 360 > n:
            return False
    return False


def ui_ang(a, b):
    return (a - b + 180) % 360 - 180


for pname, make in tracks.PLANETS:
    tr_ = make()
    for sp, n, what in obstacles(tr_):
        check(hits_pit(tr_, sp, n),
              "%s %s %d must be jumped (not cleared by a ramp)"
              % (pname, what, sp))

print("jumping lava pits")


def pit_trial(track, pit, level, before, rescue=False, n=4):
    """Drive at `level` toward the pit at `pit`, jump `before` degrees
    ahead of it. rescue: click again just before touching down (jump
    buffer). Returns True if the truck gets past it without crashing."""
    t = phys.Truck(track, run_up(track, pit, 75), NORMAL)
    set_speed(t, level)
    t.v = level * phys.SPEED_STEP
    jumped = rescued = False
    s = 0.0
    while s < 4:
        if (not jumped and t.state == phys.GROUND and
                (pit - t.a) % 360 <= before):
            t.jump()
            jumped = True
        if t.state == phys.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= phys.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
            # buffered click ~0.1 s before landing
            if (rescue and jumped and not rescued and t.vr < 0
                    and t.r - t.track.surface(t.a) < 6):
                t.jump()
                rescued = True
        t.last_land = phys.LAND_NONE
        t.step(H)
        s += H
        if t.last_land == phys.LAND_CRASH:
            return False
        if jumped and t.state == phys.GROUND and n < (t.a - pit) % 360 < 90:
            return True
    return False


def window(track, pit, level, rescue=False, n=4):
    ok = [b for b in range(1, 81)
          if pit_trial(track, pit, level, b, rescue, n)]
    return (min(ok), max(ok), len(ok)) if ok else (0, 0, 0)


for pname, make in tracks.PLANETS:
    tr_ = make()
    for sp, w, what in obstacles(tr_):
        for level, need in ((4, 12), (5, 18), (6, 18)):
            lo, hi, n = window(tr_, sp, level, n=w)
            check(n >= need, "%s %s %d, level %d: one jump clears it from "
                  "%d..%d deg before (%d good spots, need %d)"
                  % (pname, what, sp, level, lo, hi, n, need))
        lo, hi, n = window(tr_, sp, 5, rescue=True, n=w)
        lo1, hi1, n1 = window(tr_, sp, 5, n=w)
        # (80 = already the furthest tried: low gravity jumps go far enough)
        check(hi > hi1 or hi1 == 80, "%s %s %d: jumped too early -> a "
              "buffered click on landing still clears it (up to %d deg "
              "before, was %d)"
              % (pname, what, sp, hi, hi1))

print("every flight needs a lean")


def flights(make, diff):
    """Lap 2 at top speed, leaning well and jumping what must be jumped.
    At every takeoff the same flight is also flown without leaning. Returns
    the landing grades (leaning, not leaning) of real flights (FLIGHT_MIN
    degrees or more, not crest hops)."""
    tr_ = make(hazards=False, layout=OLD_HILLS[make().name])   # (no traps: fly
    t = phys.Truck(tr_, tracks.START, diff)    # flat out)
    t.level, t.heat_k = phys.LEVEL_MAX, 0
    lean, still = [], []
    s = 0.0
    while t.progress < 720 and s < 40:
        was = t.state
        if t.state == phys.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= phys.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        if t.state == phys.GROUND and jump_ahead(t):
            t.jump()
        a0 = t.a
        t.last_land = phys.LAND_NONE
        t.progress += t.step(H)
        s += H
        if was == phys.GROUND and t.state == phys.AIR and t.progress > 360:
            ghost = copy.copy(t)            # the same flight, hands off
            while ghost.state == phys.AIR:
                ghost.last_land = phys.LAND_NONE
                ghost.step(H)
            if (ghost.a - a0) % 360 >= FLIGHT_MIN:
                still.append(ghost.last_land or phys.LAND_CRASH)
        if t.last_land and t.progress > 360 and len(lean) < len(still):
            lean.append(t.last_land)
    return lean, still


FLIGHT_MIN = 20
for pname, make in tracks.PLANETS:
    g1, g0 = flights(make, NORMAL)
    bad = sum(1 for x in g0 if x >= phys.LAND_ROUGH)
    check(bad * 2 >= len(g0), "%s NORMAL: not leaning lands rough / crashes "
          "on most flights (%d of %d)" % (pname, bad, len(g0)))
    good = sum(1 for x in g1 if x <= phys.LAND_OK)
    check(good * 4 >= len(g1) * 3, "%s NORMAL: leaning right lands them "
          "(%d of %d perfect / ok)" % (pname, good, len(g1)))

print("mud, boost pads, lava")


def run(track, a, level, secs, jump_at=None, jump_ahead=6):
    """Drive from angle a at `level` (already at speed), optionally jumping
    `jump_ahead` degrees before `jump_at`; stops at a crash. Returns the
    truck, the speeds on the ground and whether it crashed."""
    t = phys.Truck(track, a, NORMAL)
    set_speed(t, level)
    t.v = level * phys.SPEED_STEP
    speeds = []
    crashed = False
    for _ in range(int(secs / H)):
        if t.state == phys.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= phys.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        elif jump_at is not None and 0 < (jump_at - t.a) % 360 <= jump_ahead:
            t.jump()
        t.last_land = phys.LAND_NONE
        t.step(H)
        if t.last_land == phys.LAND_CRASH or t.state == phys.CRASHED:
            crashed = True
            break
        if t.state == phys.GROUND:
            speeds.append((t.a, t.v))
    return t, speeds, crashed


jg = tracks.jungle(layout=(((2, 98),), ()))  # (the ramp after the boost pad)
m0, mn = jg.mud[0]
t, sp, _ = run(jg, m0 - 30, phys.LEVEL_MAX, 1.5)
in_mud = [v for a, v in sp if 0 <= (a - m0) % 360 < mn]
check(in_mud and min(in_mud) <= 48,
      "mud pulls the speed down (%.0f -> %.0f px/s)"
      % (phys.LEVEL_MAX * phys.SPEED_STEP, min(in_mud) if in_mud else 0))
t, sp, _ = run(jg, m0 - 30, phys.LEVEL_MAX, 1.5, jump_at=m0)
in_mud = [v for a, v in sp if 0 <= (a - m0) % 360 < mn]
check(not in_mud, "hopping over the mud keeps the speed")
b0 = jg.boosts[0]
t, sp, _ = run(jg, b0 - 20, phys.LEVEL_MAX, 0.6)
k, phys.BOOST_ENGINE = phys.BOOST_ENGINE, 1.0
t, sp0, _ = run(jg, b0 - 20, phys.LEVEL_MAX, 0.6)
phys.BOOST_ENGINE = k
check(sp[-1][1] > sp0[-1][1] + 10,               # (the pad is before a ramp)
      "a boost pad carries more speed up the ramp (%.0f vs %.0f px/s)"
      % (sp[-1][1], sp0[-1][1]))
vo = tracks.volcano(layout=(((3, 60), (2, 170)), ()))
for at, n, _ in vo.pits:
    t, sp, crashed = run(vo, at - 40, phys.LEVEL_MAX, 2.0)
    check(crashed, "VOLCANO: driving into lava pit %d is a crash" % at)
    for _ in range(int(1.2 / H)):           # tumble, then respawn
        t.step(H)
    gap = (at - t.a) % 360
    check(t.state == phys.GROUND and t.track.kind_at(t.a) != tracks.LAVA and
          gap >= 20,
          "...the respawn is %.0f deg before the pit, not in the lava" % gap)
    a_r = t.a
    # from a standstill: speed up (full gas) and jump
    t2 = phys.Truck(vo, a_r, NORMAL)
    t2.level = phys.LEVEL_MAX
    ok = True
    for _ in range(int(4 / H)):
        if t2.state == phys.AIR:
            d = t2.land_slope - t2.tilt
            if abs(d) >= phys.LEAN_STEP / 2:
                t2.knob(-1 if d > 0 else 1)
        elif 0 < (at - t2.a) % 360 <= 6:
            t2.jump()
        t2.last_land = phys.LAND_NONE
        t2.step(H)
        if t2.last_land == phys.LAND_CRASH or t2.state == phys.CRASHED:
            ok = False
            break
        if t2.state == phys.GROUND and n < (t2.a - at) % 360 < 90:
            break                           # past the pit
    check(ok and n < (t2.a - at) % 360 < 90,
          "...and from there you can speed up and clear it (now at %.0f)"
          % t2.a)
# landing in the lava is a crash too
t = phys.Truck(vo, 0, NORMAL)
at, n, _ = vo.pits[1]
t.state, t.a = phys.AIR, at + n / 2
t.r, t.vt, t.vr = vo.surface(at + n / 2) + 2, 10.0, -20.0
t.tilt = vo.wide_slope(t.a)
for _ in range(60):
    t.last_land = phys.LAND_NONE
    t.step(H)
    if t.state != phys.AIR:
        break
check(t.state == phys.CRASHED,
      "landing in the lava is a crash, even a level one")


def flight_deg(make):
    t = phys.Truck(make(hazards=False, layout=PLAIN), tracks.START)
    t.v = phys.LEVEL_MAX * phys.SPEED_STEP
    t.jump()
    a0 = t.a
    while t.state == phys.AIR:
        t.step(H)
    return (t.a - a0) % 360


check(flight_deg(tracks.volcano) < 0.9 * flight_deg(tracks.desert),
      "VOLCANO: heavy gravity, short jumps (%.0f deg, desert %.0f deg)"
      % (flight_deg(tracks.volcano), flight_deg(tracks.desert)))

# brakes: gas 0 is a full brake: it stops the truck and holds it on a hill
t = phys.Truck(tracks.desert(hazards=False, layout=PLAIN), tracks.START)
t.v = phys.LEVEL_MAX * phys.SPEED_STEP
t.level = 0
s = 0.0
while t.v > 0 and s < 3:
    t.step(H)
    s += H
check(t.v == 0 and s < 0.8, "gas 0 stops the truck from top speed (%.2f s)"
      % s)
dt_ = tracks.desert(hazards=False, layout=DESERT_OLD)
hill = max(range(360),
           key=lambda d: (dt_.ground_slope(d)
                          if dt_.ground_slope(d) < 30 else 0))
t = phys.Truck(dt_, hill)
t.level = 0
a0 = t.a
for _ in range(120):
    t.step(H)
check(abs(ui_ang(t.a, a0)) < 0.5,
      "gas 0 holds the truck on a %.0f deg hill" % dt_.ground_slope(hill))


def turn_down(level, secs):
    """From full gas at top speed on the flat, turn the gas down to
    `level`: the speed after secs (Jungle: no sand)."""
    t = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
    t.v = phys.LEVEL_MAX * phys.SPEED_STEP
    t.level = t.gas = level
    for _ in range(int(secs / H)):
        t.step(H)
    return t.v


v3 = turn_down(3, 0.6)
check(abs(v3 - 3 * phys.SPEED_STEP) < 4, "turning the gas from 6 down to 3 "
      "brakes to gas 3's speed (96 -> %.0f px/s in 0.6 s)" % v3)
drops = [phys.LEVEL_MAX * phys.SPEED_STEP - turn_down(lv, 0.15)
         for lv in (5, 4, 3, 2)]
check(drops[0] < drops[1] < drops[2] <= drops[3] + 0.5 and drops[0] > 1,
      "more clicks down brake harder (in 0.15 s: %s px/s)"
      % " / ".join("%.0f" % d for d in drops))
# downhills: below full gas the brake holds the level's speed; full gas
# never brakes (it speeds up: see the gas pedal checks)
t = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START)
t.level, t.gas, t.v = 3, 3.0, 3 * phys.SPEED_STEP
down = []
for _ in range(int(20 / H)):
    t.progress += t.step(H)
    if (t.state == phys.GROUND and t.track.ground_slope(t.a) < -12 and
            t.boost <= 0):          # (a boost pad goes past it)
        down.append(t.v)
check(down and max(down) < 3 * phys.SPEED_STEP + 6,
      "gas 3 holds its speed down the hills (at most %.0f px/s)" % max(down))
t = phys.Truck(tracks.desert(hazards=False, layout=PLAIN), tracks.START)
t.level, t.gas, t.v = 4, 4.0, 30.0
braked = False
for _ in range(int(1 / H)):
    t.step(H)
    if t.v >= 4 * phys.SPEED_STEP - 0.5:
        break
    braked = braked or t.braking
check(not braked and t.v > 40, "below the gas level's speed it never "
      "brakes: gas 4 speeds up (30 -> %.0f px/s)" % t.v)

print("signature hills")


def ride(make, a0, a1, level, lean=True, obstacles=False, jump=False):
    """From a0 at `level` (at speed) to a1. Returns the
    time, the flights [(takeoff, landing, grade, speed after)], and
    whether it crashed (it stops there). Without leaning: on Hard (no
    auto-level)."""
    t = phys.Truck(make(hazards=obstacles), a0, NORMAL if lean else HARD)
    set_speed(t, level)
    t.smart = False             # (short rides: no heat to mind)
    t.v = level * phys.SPEED_STEP
    t.gas = max(0, level)       # (at speed: the engine is already up)
    s = 0.0
    out = []
    take = None
    while s < 8:
        was = t.state
        a = t.a
        if lean and t.state == phys.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= phys.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        elif jump and t.state == phys.GROUND and jump_ahead(t):
            t.jump()
        t.last_land = phys.LAND_NONE
        t.step(H)
        s += H
        if was == phys.GROUND and t.state == phys.AIR:
            take = a
        if t.last_land:
            out.append((take, t.a, t.last_land, t.v))
        if t.state == phys.CRASHED:
            return s, out, True
        if t.state == phys.GROUND and 0 < (t.a - a1) % 360 < 90:
            break
    return s, out, False


def lands_in(out, lo, hi):
    return [f for f in out if 0 <= (f[1] - lo) % 360 <= hi - lo]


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


at, pts = 92, tracks.DESERT_TABLE
up, top_end, end = at + pts[1][0], at + pts[2][0], at + pts[3][0]
s6, f6, c6 = ride(sig_desert, at - 15, end + 20, phys.LEVEL_MAX)
s4, f4, c4 = ride(sig_desert, at - 15, end + 20, 4)
check(not c6 and f6,          # (redone with the planet redesign)
      "DESERT tabletop: flat out lands without crashing (%s)"
      % ["%.0f" % f[1] for f in f6])
check(not c4 and lands_in(f4, up, top_end),
      "DESERT tabletop: at level 4 you land on the top (%s)"
      % ["%.0f" % f[1] for f in f4])
_, f, c = ride(sig_desert, at - 15, end + 20, phys.LEVEL_MAX, lean=False)
check(c, "DESERT tabletop: flat out without leaning crashes")

# Moon kicker: a long flight that needs a big lean
_, f, c = ride(sig_moon, 10, 120, phys.LEVEL_MAX)
kick = [x for x in f if x[0] is not None and 40 <= x[0] <= 46]
check(not c and kick and (kick[0][1] - kick[0][0]) % 360 >= 45,
      "MOON kicker: a long flight (%s deg)"
      % ["%.0f" % ((x[1] - x[0]) % 360) for x in kick])
_, f, c = ride(sig_moon, 10, 120, phys.LEVEL_MAX, lean=False)
check(c, "MOON kicker: without leaning it crashes")

# Ice step-down: land on the downhill (speed up), not leaning crashes
at, pts = 80, tracks.ICE_STEP
drop, bottom = at + pts[1][0], at + pts[3][0]
_, f, c = ride(sig_ice, at - 10, bottom + 15, phys.LEVEL_MAX)
down = lands_in(f, drop, bottom)
check(not c and down,
      "ICE step-down: flat out you land on the downhill (%s)"
      % ["%.0f at %.0f px/s" % (x[1], x[3]) for x in f])
_, f, c = ride(sig_ice, at - 10, bottom + 15, 4, lean=False)
check(c or any(x[2] >= phys.LAND_ROUGH for x in f),
      "ICE step-down: slower (gas 4) without leaning lands rough")

# Jungle whoops: flat out they throw you about (rough without leaning);
# crawling you roll through on the ground
at, pts = 25, tracks.JUNGLE_WHOOPS
end = at + pts[-1][0]
_, f, c = ride(sig_jungle, at - 10, end + 5, phys.LEVEL_MAX, lean=False)
check(c or any(x[2] >= phys.LAND_ROUGH for x in f),
      "JUNGLE whoops: flat out without leaning lands rough / crashes (%s)"
      % "".join("-PORC"[x[2]] for x in f))
_, f, c = ride(sig_jungle, at - 10, end + 5, 2)
check(not c and not f,
      "JUNGLE whoops: at level 2 you roll through on the ground")

# Volcano gap: too slow falls in the lava, from level 3 you clear it, flat
# out you come down on the cracks after it (a speed trap)
at, n, _ = sig_volcano().gaps[0]
_, f, c = ride(sig_volcano, at - 30, at + n + 20, 1, obstacles=True)
check(c, "VOLCANO gap: crawling up the ramp falls into the lava")
for lv in (3, 4, 5, 6):
    _, f, c = ride(sig_volcano, at - 30, at + n + 20, lv, obstacles=True)
    check(not c, "VOLCANO gap: level %d clears it (lands at %s)"
          % (lv, ["%.0f" % x[1] for x in f]))
t = phys.Truck(sig_volcano(), at - 20, NORMAL)     # crawl in...
set_speed(t, 1)
for _ in range(int(8 / H)):
    t.step(H)
    if t.state == phys.CRASHED:
        break
for _ in range(int(1.2 / H)):                       # ...respawn...
    t.step(H)
_, f, c = ride(sig_volcano, t.a, at + n + 20, 4, obstacles=True)   # ...go
check(t.state == phys.GROUND and (at - t.a) % 360 >= 20 and not c,
      "VOLCANO gap: after falling in, from the respawn (%.0f deg back) you "
      "clear it" % ((at - t.a) % 360))

print("speed traps")


def crack_layout(make, at):
    """make's planet with no hills and one patch of cracks at `at`."""
    return make(layout=((), (at,)))


def ground_spot(make):
    """An angle on plain soil where a flat-out truck stays on the ground
    from 30 degrees before it to 15 after (no crest hop over it)."""
    tr_ = make(layout=PLAIN)
    for a in range(300, 600, 5):
        a %= 360
        if any(tr_.kind_at(a + i) != tracks.SOIL for i in range(-30, 16)):
            continue
        t = phys.Truck(tr_, a - 30)
        t.level = t.gas = phys.LEVEL_MAX
        t.heat_k, t.v = 0, phys.LEVEL_MAX * phys.SPEED_STEP
        while t.state == phys.GROUND and ui_ang(t.a, a) < 15:
            t.step(H)
        if t.state == phys.GROUND:
            return a
    return None


# the rule: cracks break under a truck faster than CRACK_V (wheels or a
# landing); slower it drives over them; a jump clears them
for pname, make in tracks.PLANETS:
    cs = ground_spot(make)
    tr_ = crack_layout(make, cs)
    t = phys.Truck(tr_, cs - 20)
    set_speed(t, 2)
    t.v = 2 * phys.SPEED_STEP
    for _ in range(int(2 / H)):
        t.step(H)
    check(t.state == phys.GROUND and ui_ang(t.a, cs) > tracks.CRACK_W,
          "%s: slow (gas 2) you drive over cracked ground" % pname)
    t = phys.Truck(tr_, cs - 30)
    t.level = t.gas = phys.LEVEL_MAX
    t.v = phys.LEVEL_MAX * phys.SPEED_STEP
    crashed = False
    for _ in range(int(1 / H)):
        t.step(H)
        crashed = crashed or t.state == phys.CRASHED
    check(crashed, "%s: flat out the cracks break under you" % pname)
    # the restart drops the gas to CRACK_LEVEL: left alone, the truck then
    # drives over the cracks instead of breaking them again
    for _ in range(int(1.5 / H)):
        t.step(H)
    lv = t.level
    again = False
    for _ in range(int(6 / H)):
        t.step(H)
        again = again or t.state == phys.CRASHED
        if t.state == phys.GROUND and ui_ang(t.a, cs) > tracks.CRACK_W:
            break
    check(lv == phys.CRACK_LEVEL and not again and
          ui_ang(t.a, cs) > tracks.CRACK_W,
          "%s: after a crash on the cracks the gas drops to %d and the "
          "restart drives over them" % (pname, lv))
# any other crash keeps the gas where it was
cs = ground_spot(tracks.desert)
t = phys.Truck(tracks.desert(layout=PLAIN), cs)
t.level = phys.LEVEL_MAX
t.state = phys.AIR
t.r = t.track.surface(t.a) + 1
t.vt, t.vr, t.tilt = 60.0, -10.0, t.track.wide_slope(t.a) + 90
for _ in range(int(1.5 / H)):
    t.step(H)
check(t.state == phys.GROUND and t.level == phys.LEVEL_MAX,
      "a landing crash off the cracks keeps the gas (%d)" % t.level)
for vt, want in ((40.0, False), (90.0, True)):
    t = phys.Truck(crack_layout(tracks.desert, 300), tracks.START)
    t.state, t.a = phys.AIR, 301
    t.r = t.track.surface(t.a) + 1
    t.vt, t.vr, t.tilt = vt, -10.0, t.track.wide_slope(t.a)
    for _ in range(int(0.2 / H)):
        t.step(H)
    check((t.state == phys.CRASHED) == want,
          "landing on cracks at %.0f px/s: %s"
          % (vt, "crash" if want else "fine"))
for _ in range(int(1.5 / H)):
    t.step(H)
check(t.state == phys.GROUND and (300 - t.a) % 360 >= 20,
      "...and you restart before the cracks (%.0f deg)" % ((300 - t.a) % 360))
cs = ground_spot(tracks.desert)
t = phys.Truck(crack_layout(tracks.desert, cs), cs - 40)
t.level = t.gas = phys.LEVEL_MAX
t.v = phys.LEVEL_MAX * phys.SPEED_STEP
jumped = False
for _ in range(int(3 / H)):
    if jumped and t.state == phys.GROUND:
        break
    if not jumped and t.state == phys.GROUND and (cs - t.a) % 360 < 6:
        jumped = t.jump()
    if t.state == phys.AIR:
        d = t.land_slope - t.tilt
        if abs(d) >= phys.LEAN_STEP / 2:
            t.knob(-1 if d > 0 else 1)
    t.step(H)
check(jumped and t.state == phys.GROUND and ui_ang(t.a, cs) > tracks.CRACK_W,
      "flat out, a jump clears the cracks (at %.0f, now %.0f)" % (cs, t.a))

print("random layouts")
SEEDS = range(12)
for pname, make in tracks.PLANETS:
    spec = getattr(tracks, pname)
    counts = set()
    for seed in range(200):
        hills, cracks = tracks.random_layout(spec, seed)
        counts.add((len(hills), len(cracks)))
        assert 1 <= len(hills) <= 3 and 1 <= len(cracks) <= 3
    nh = sorted(set(h for h, _ in counts))
    nt = sorted(set(c for _, c in counts))
    # (Moon's long jumps and Volcano's lava pits leave room for 2 hills)
    check(nh[0] == 1 and nh[-1] >= 2 and nt == [1, 2, 3],
          "%s: 1-%d hills and 1-%d traps (%d combinations in 200 layouts)"
          % (pname, nh[-1], nt[-1], len(counts)))
    check(tracks.random_layout(spec, 7) == tracks.random_layout(spec, 7) !=
          tracks.random_layout(spec, 8), "%s: a seed gives one layout" % pname)


def hill_reach(make, i, at, v0):
    """Flat out (from v0) over pool hill i at `at`, alone: degrees past
    the hill's end where flights that took off from it come down."""
    spec = getattr(tracks, make().name)
    hill = spec["pool"][i]
    end = at + tracks._body(hill)
    tr_ = make(hazards=False, layout=(((i, at),), ()))
    t = phys.Truck(tr_, at - 40, NORMAL)
    t.level = t.gas = phys.LEVEL_MAX
    t.heat_k, t.v = 0, v0
    far = 0
    took = False
    s = 0.0
    while s < 4:
        if t.state == phys.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= phys.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        st = t.state
        t.last_land = phys.LAND_NONE
        t.step(H)
        s += H
        if st == phys.GROUND and t.state == phys.AIR:
            took = -3 <= ui_ang(t.a, at) and ui_ang(t.a, end) <= 3
        if t.last_land and took:
            far = max(far, ui_ang(t.a, end))
            took = False
        if t.state == phys.GROUND and ui_ang(t.a, end) > 100:
            break
    return far


# every hill's landing zone (where nothing else is placed) covers where
# flat-out flights come down, wherever the hill is
for pname, make in tracks.PLANETS:
    spec = getattr(tracks, pname)
    for i, hill in enumerate(spec["pool"]):
        reach = max(hill_reach(make, i, at, v) for at in range(310, 610, 50)
                    for v in (96, 105))
        check(reach <= hill[-1], "%s hill %d: flights land within %d deg "
              "after it (furthest %.0f)" % (pname, i, hill[-1], reach))

# random races: the autopilot (minding the heat, slowing for the cracks)
# finishes clean; flat out the cracks break
for pname, make in tracks.PLANETS:
    bad, flat = [], 0
    for seed in SEEDS:
        mk = lambda hazards=True, layout=None, _s=seed: make(hazards, _s)  # noqa
        t, secs, lands, _, _ = drive(phys.LEVEL_MAX, make=mk, secs=90)
        if crashes(lands) or t.progress < t.track.laps * 360:
            bad.append(seed)
        hr, phys.HEAT_RATE = phys.HEAT_RATE, (0,) * len(phys.HEAT_RATE)
        # (jumps the lava only)
        t, secs, lands, _, _ = drive(phys.LEVEL_MAX, make=mk, smart=False,
                                     secs=12, jump_pits=pname == "VOLCANO")
        phys.HEAT_RATE = hr
        flat += crashes(lands) > 0
    check(not bad, "%s: autopilot clean on %d random layouts (failed: %s)"
          % (pname, len(SEEDS), bad))
    check(flat == len(SEEDS),
          "%s: flat out crashes on the cracks (%d of %d layouts)"
          % (pname, flat, len(SEEDS)))

# on top of a lava pit's far rim (a landing can end there) you drive on:
# the pit wall is behind you
vp = tracks.volcano(layout=PLAIN)
at, n, _ = vp.pits[0]
t = phys.Truck(vp, at + n + 0.1)
t.level = phys.LEVEL_MAX
moved = 0.0
for _ in range(int(2 / H)):
    moved += t.step(H)
check(moved > 20,
      "on a pit's far rim you drive away (%.0f deg in 2 s)" % moved)
# falling into a lava gap: restart before its ramp with room to speed up,
# but never in front of a lava pit (just past it instead)
vg = tracks.volcano(layout=(((3, 60),), ()))
gat = vg.gaps[0][0]
t = phys.Truck(vg, gat + 3)
t.crash_dir = 1
sp = t._respawn_spot()
pit_end = vg.pits[0][0] + vg.pits[0][1]
check(pit_end < sp <= pit_end + 5 and 60 - sp >= 25,
      "a lava gap after a pit: restart just past the pit (%.0f), %.0f deg "
      "before the ramp" % (sp, 60 - sp))

print("ghosts")
from apps.offroad import ai                 # noqa: E402
from apps.offroad import game               # noqa: E402
GRID = 10
FR = 1 / 30


def auto_race(make, diff, seed):
    """The autopilot from the back of the grid: race time (s)."""
    tr_ = make(seed=seed)
    t = phys.Truck(tr_, tracks.START - len(game.GHOSTS) * GRID, diff)
    t.progress = -len(game.GHOSTS) * GRID
    set_speed(t, phys.LEVEL_MAX)
    t.traps = True
    s = 0.0
    while t.progress < tr_.laps * 360 and s < 200:
        if t.state == phys.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= phys.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        elif jump_ahead(t):
            t.jump()
        t.progress += t.step(H)
        s += H
    return s


def ghost_race(make, diff, seed):
    """The 3 ghosts on their grid, driven like the game does (once a
    30 fps frame, GHOST_SUBSTEPS physics steps): their times (s, 999 = not
    finished)."""
    tr_ = make(seed=seed)
    gs = []
    for i in range(len(game.GHOSTS)):
        t = phys.Truck(tr_, tracks.START - i * GRID, diff)
        t.progress = -i * GRID
        t.smart, t.hold = False, None
        gs.append(ai.Ghost(t, ai.SKILLS[diff][i], seed * 5 + i))
    s = 0.0
    while s < 120 and not all(g.finish_ms for g in gs):
        for g in gs:
            if g.finish_ms:
                continue
            g.drive(FR)
            for _ in range(game.GHOST_SUBSTEPS):
                g.t.progress += g.t.step(FR / game.GHOST_SUBSTEPS)
            if g.t.progress >= tr_.laps * 360:
                g.finish_ms = int(s * 1000) + 1
        s += FR
    return [g.finish_ms / 1000 if g.finish_ms else 999 for g in gs]


# every ghost finishes every race; harder = faster ghosts; the autopilot
# (from the back) beats the Easy and Normal leaders but not every Hard one
SEEDS_G = range(4)
for pname, make in tracks.PLANETS:
    lead = []
    for diff in (EASY, NORMAL, HARD):
        ratios = []
        for seed in SEEDS_G:
            a = auto_race(make, diff, seed)
            g = ghost_race(make, diff, seed)
            check(max(g) < 2 * a, "%s %s seed %d: all 3 ghosts finish (%s)"
                  % (pname, phys.DIFFS[diff][0], seed,
                     " ".join("%.1f" % x for x in g)))
            ratios.append(min(g) / a)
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
    OffRoadApp, COUNT, RACE, FINISH, TITLE, DIFF, PAUSED, OPTS)
from core.events import LONG                # noqa: E402
from core import ui                         # noqa: E402


class Apps:
    def pop(self):
        pass


class Ctx:
    def __init__(self):
        self.settings = Settings(config.DEFAULT_SETTINGS)
        self.apps = Apps()


def autopilot(g):
    """One frame of a good driver through the game's controls."""
    tk = g.truck
    if g.state == RACE:
        if tk.state == phys.AIR:
            d = tk.land_slope - tk.tilt
            if abs(d) >= phys.LEAN_STEP / 2:
                g.on_event(ROTATE, -1 if d > 0 else 1)
        elif tk.state == phys.GROUND and jump_ahead(tk, 3, 12):
            g.on_event(CLICK, 0)
        elif tk.state == phys.GROUND and heat_driver(tk) != tk.level:
            g.on_event(ROTATE, heat_driver(tk) - tk.level)   # mind the heat
    g.update(33)
    g.render(disp)


ctx = Ctx()
g = OffRoadApp(ctx)
disp = _stubs.Display()
g.render(disp)
check(g.state == TITLE and g.diff == EASY and g.track.name == "DESERT",
      "planet screen on DESERT, Easy by default")
check(g.unlocked(0, EASY) and not g.unlocked(0, NORMAL) and
      not g.unlocked(0, HARD) and not g.unlocked(1),
      "only DESERT EASY is open at first")
g.on_event(ROTATE, 1)
g.render(disp)
check(g.track.name == "MOON", "rotating shows the next planet")
g.on_event(CLICK, 0)
check(g.state == TITLE, "a locked planet can't be chosen")
g.on_event(ROTATE, -1)
g.on_event(CLICK, 0)
check(g.state == DIFF and g.track.name == "DESERT",
      "click on DESERT -> difficulty screen")
g.on_event(LONG, 0)
check(g.state == TITLE, "long press goes back to the planets")
g.on_event(CLICK, 0)
g.on_event(ROTATE, 1)
g.render(disp)
check(g.diff == NORMAL, "rotating on the difficulty screen changes it")
g.on_event(CLICK, 0)
check(g.state == DIFF, "DESERT NORMAL is locked: can't start")
g.on_event(ROTATE, -1)
g.on_event(CLICK, 0)
check(g.state == COUNT and g.opts == {"heat": False, "wheel": True,
                                      "level": True, "fast": True},
      "Easy race starts; options by default: no heat, wheel colour, "
      "auto-level and TOO FAST on")
check(g.truck.heat_k == 0 and g.truck.gyro == phys.DIFFS[0][1] and
      all(x.t.heat_k == phys.DIFFS[0][6] for x in g.ghosts),
      "your engine doesn't heat (the ghosts' does), auto-level on")
check(phys.DIFFS[0][1] > phys.DIFFS[1][1] > phys.DIFFS[2][1] > 0,
      "auto-level Easy > Normal > Hard > 0 (%s)"
      % [d[1] for d in phys.DIFFS])
check(len(g.ghosts) == 3 and g.position() == 4 and
      ui_ang(tracks.START, g.truck.a) == 3 * game.GRID and
      [ui_ang(tracks.START, x.t.a) for x in g.ghosts] == [0, 10, 20],
      "3 ghosts on the grid, you at the back (4/4)")
for _ in range(phys.LEVEL_MAX):
    g.on_event(ROTATE, 1)
check(g.truck.level == phys.LEVEL_MAX and
      all(x.t.level == 0 for x in g.ghosts),
      "you dial in the gas during the countdown")
g.on_event(LONG, 0)
g.render(disp)
check(g.state == PAUSED, "long press pauses the race")
g.on_event(CLICK, 0)
check(g.state == COUNT, "click resumes it")
frames = 0
places = set()
while g.state != FINISH and frames < 30 * 120:
    autopilot(g)
    frames += 1
    if g.state == RACE:
        places.add(g.position())
check(g.state == FINISH, "race finishes (%.1f s)" % (g.race_ms / 1000))
check(len(places) >= 3, "your place changes as you pass (%s)" % sorted(places))
check(len(g.laps) == g.track.laps == 5, "5 laps, %d lap times" % len(g.laps))
check(abs(sum(g.laps) - g.race_ms) < 1, "lap times add up to the race time")
check(disp.rects > frames, "racing uses partial updates (%d full, %d rects)"
      % (disp.full, disp.rects))
check(g.place == 1 and g.results[0][3] and len(g.results) == 4 and
      [r[0] for r in g.results] == sorted(r[0] for r in g.results),
      "the autopilot wins Easy: results in order (%s)"
      % " ".join("%s %.1f" % (r[1], r[0] / 1000) for r in g.results))
rec = ctx.settings.get("offroad")["races"]["DESERT/EASY"]
check(rec == [1, g.race_ms],
      "the win is saved: best place and time (%s)" % rec)
check(g.unlocked_now == ["MOON EASY", "DESERT NORMAL"] and
      g.unlocked(1, EASY) and g.unlocked(0, NORMAL) and
      not g.unlocked(1, NORMAL) and not g.unlocked(0, HARD),
      "a win opens the next planet (same difficulty) and the next "
      "difficulty (%s)" % g.unlocked_now)
g.render(disp)
g.on_event(CLICK, 0)
check(g.state == TITLE, "click on the finish screen goes back to the planets")

# a lost race: no unlock, the place is saved
g.on_event(CLICK, 0)
g.on_event(ROTATE, 1)
g.on_event(CLICK, 0)
check(g.state == COUNT and g.diff == NORMAL, "DESERT NORMAL can now be raced")
for _ in range(120):
    g.update(33)
for x in g.ghosts:
    x.finish_ms = 1
g.truck.progress = g.track.laps * 360 + 1
g.update(33)
check(g.state == FINISH and g.place == 4 and g.results[-1][3] and
      not g.unlocked_now and not g.unlocked(1, NORMAL),
      "last place: 4th, nothing opens")
check(ctx.settings.get("offroad")["races"]["DESERT/NORMAL"][0] == 4,
      "4th is saved")
g.render(disp)
g.on_event(CLICK, 0)
g.on_event(ROTATE, 1)
g.render(disp)
g.on_event(CLICK, 0)
check(g.state == DIFF and g.track.name == "MOON" and g.diff == EASY,
      "MOON can be chosen, on Easy (the hardest open there)")
g.on_event(ROTATE, 1)
g.render(disp)
g.on_event(CLICK, 0)
check(g.state == DIFF, "...MOON NORMAL is still locked")
g.on_event(ROTATE, -1)
g.on_event(CLICK, 0)
for _ in range(60):
    g.update(33)
g.on_event(LONG, 0)
g.on_event(LONG, 0)
g.render(disp)
check(g.state == TITLE and g.track.name == "MOON",
      "long press twice quits the race -> planets")
popped = []
ctx.apps.pop = lambda: popped.append(1)
g.on_event(LONG, 0)
check(popped, "long press on the planets leaves the game")
g2 = OffRoadApp(ctx)
check(g2.planet == 1 and g2.diff == EASY,
      "last planet (MOON) and difficulty remembered on reopen")
names = [n for n, _ in tracks.PLANETS]
check(names == ["DESERT", "MOON", "ICE", "JUNGLE", "VOLCANO"],
      "5 planets: " + " ".join(names))

# an old (medal era) save keeps what it had open
old = {"diff": NORMAL, "planet": 1,
       "best": {"DESERT/NORMAL": 60000, "MOON/NORMAL": 70000,
                "DESERT/HARD": 70000}}
ctx.settings.set("offroad", old)
g4 = OffRoadApp(ctx)
check(all(g4.unlocked(0, d) for d in (EASY, NORMAL, HARD)) and
      g4.unlocked(1, NORMAL) and not g4.unlocked(1, EASY) and
      not g4.unlocked(1, HARD) and not g4.unlocked(2),
      "old save: DESERT all, MOON NORMAL (its bronze) stay open, nothing else")
check("best" not in ctx.settings.get("offroad") and g4.planet == 1 and
      g4.diff == NORMAL,
      "old 5-lap times dropped, planet and difficulty kept")

# a 3-lap save: best times cleared (not comparable), places and unlocks kept
ctx.settings.set("offroad", {"open": ["DESERT/EASY", "MOON/EASY"],
                             "races": {"DESERT/EASY": [1, 25000]}})
g5 = OffRoadApp(ctx)
d5 = ctx.settings.get("offroad")
check(d5["races"]["DESERT/EASY"] == [1, 0] and d5["laps"] == tracks.LAPS and
      g5.unlocked(1, EASY) and g5._record(0, EASY) == (1, 0),
      "3-lap save: best time cleared, place and unlocks kept (%s)"
      % d5["races"])
g5.planet, g5.diff = 0, EASY
g5.render(disp)

# TOO FAST: before cracks over CRACK_V, on Easy and Normal only
cs = ground_spot(tracks.desert)
gw = OffRoadApp(ctx)
gw.track = crack_layout(tracks.desert, cs)
gw.state, gw.race_ms = RACE, 0
for diff, a, v, want in ((EASY, cs - 20, 80, True),
                         (NORMAL, cs - 20, 80, True),
                         (NORMAL, cs + 3, 80, True),
                         (HARD, cs - 20, 80, True),
                         (NORMAL, cs - 20, 40, False),
                         (NORMAL, cs - 60, 80, False),
                         (NORMAL, cs + 20, 80, False)):
    gw.truck = phys.Truck(gw.track, a, diff)
    gw.truck.v = float(v)
    c = gw._hud_content()
    check(c[8] == want and (c[0] == "TOO FAST") == want and
          (c[1] == ui.RED) == want,
          "%s, %+d deg from cracks at %d px/s: %s" % (
              phys.DIFFS[diff][0], ui_ang(a, cs), v,
              "TOO FAST, red speed bar" if want else "no warning"))
gw.opts["fast"] = False
gw.truck = phys.Truck(gw.track, cs - 20, NORMAL)
gw.truck.v = 80.0
check(not gw._too_fast(), "TOO FAST option off: no warning")
gw.opts["fast"] = True
gw.render(disp)

# options: after the last planet, OPTIONS; click opens it, click switches
print("options")
go = OffRoadApp(ctx)
go.planet = len(tracks.PLANETS) - 1
go._load_planet()
go.on_event(ROTATE, 1)
go.render(disp)
check(go._on_opts and go.state == TITLE and
      go.planet == len(tracks.PLANETS) - 1,
      "rotating past the last planet shows OPTIONS")
go.on_event(ROTATE, 1)
check(not go._on_opts and go.planet == 0 and go.track.name == "DESERT",
      "...and on round to the first planet")
go.on_event(ROTATE, -1)
check(go._on_opts, "...and back (OPTIONS before the first planet)")
go.on_event(CLICK, 0)
go.render(disp)
check(go.state == OPTS and go._opt_i == 0, "click opens the options")
go.on_event(CLICK, 0)                       # HEAT on
for _ in range(2):
    go.on_event(ROTATE, 1)
go.on_event(CLICK, 0)                       # AUTO-LEVEL off
go.render(disp)
check(go.opts == {"heat": True, "wheel": True, "level": False,
                  "fast": True} and
      ctx.settings.get("offroad")["opts"] == go.opts,
      "click switches an option, saved (%s)" % go.opts)
go.on_event(ROTATE, -1)
go.on_event(ROTATE, -1)
go.on_event(ROTATE, -1)
check(go._opt_i == len(game.OPTIONS), "the list goes round to BACK")
go.on_event(CLICK, 0)
check(go.state == TITLE and go._on_opts, "BACK: to the planets (OPTIONS)")
go.on_event(CLICK, 0)
go.on_event(LONG, 0)
check(go.state == TITLE, "long press leaves the options too")
check(OffRoadApp(ctx).opts == go.opts, "options remembered on reopen")
for diff in (EASY, NORMAL, HARD):
    go.diff = diff
    go._load_planet(1)
    go._new_race()
    check(go.truck.heat_k == 1.0 and go.truck.gyro == 0,
          "%s, HEAT on: x1 heating like every difficulty; AUTO-LEVEL off: "
          "none" % phys.DIFFS[diff][0])


def opt_heat(diff):
    """Your truck (with the options) at full gas on the flat: s until it
    overheats, or None."""
    t = phys.Truck(tracks.jungle(hazards=False, layout=PLAIN), tracks.START,
                   diff)
    go._set_opts(t)
    t.level = phys.LEVEL_MAX
    for i in range(int(40 / H)):
        t.step(H)
        if t.stall > 0:
            return i * H
    return None


hs = [opt_heat(d) for d in (EASY, NORMAL, HARD)]
check(hs[0] and hs[0] == hs[1] == hs[2],
      "HEAT on: full gas overheats in the same time on every difficulty "
      "(%s s)" % hs)
go.opts["heat"] = False
check(opt_heat(HARD) is None, "HEAT off: full gas never stalls")


class WheelFb:
    """Records the wheel colours (anything else: ignored)."""

    def __init__(self):
        self.wheels = set()

    def ellipse(self, x, y, rx, ry, c, f=False):
        if rx == game.WHEEL_R:
            self.wheels.add(c)

    def __getattr__(self, name):
        return lambda *a, **k: None


go.truck.state = phys.AIR
for on in (True, False):
    go.opts["wheel"] = on
    fb = WheelFb()
    go._draw_truck(fb)
    check((fb.wheels == {game.WHEEL_C}) != on,
          "WHEEL COLOR %s: %s" % ("on" if on else "off",
                                  "graded wheels" if on else "plain wheels"))
go.opts.update(heat=False, wheel=True, level=True, fast=True)
go._save()


class BarFb:
    """Records the speed bar's segment colours (anything else: ignored)."""

    def __init__(self):
        self.bar = []

    def fill_rect(self, x, y, w, h, c):
        if y == game.CY + 9 and w == 6:
            self.bar.append(c)

    def __getattr__(self, name):
        return lambda *a, **k: None


def bar(level, seg, fast=False):
    fb = BarFb()
    gw._draw_hud(fb, ("", 0, "", 0, level, seg, 0, False, fast))
    return fb.bar


G_, S_, O_, D_ = ui.GREEN, game.SET_C, ui.ORANGE, ui.DARK
check(bar(4, 2) == [G_, G_, S_, S_, D_, D_, D_, D_, D_],
      "speed bar: bright = your speed, dim green up to the gas you set")
check(bar(2, 5) == [G_, G_, O_, O_, O_, D_, D_, D_, D_],
      "speed bar: over the gas you set = orange (braking)")
check(bar(6, 8) == [G_] * 6 + [ui.YELLOW] * 2 + [D_],
      "speed bar: full gas never brakes (past it = yellow, downhill)")
check(bar(3, 5, True) == [ui.RED] * 5 + [D_] * 4,
      "speed bar: red when too fast for cracks ahead")

# every planet draws and races (mud, boost pads, lava, crashes, respawns)
g3 = OffRoadApp(ctx)
g3.unlocked = lambda i, d=None: True
for i, (name, _) in enumerate(tracks.PLANETS):
    while g3.planet != i:
        g3.on_event(ROTATE, 1)
    g3.render(disp)
    g3.on_event(CLICK, 0)
    g3.on_event(CLICK, 0)
    for _ in range(phys.LEVEL_MAX):
        g3.on_event(ROTATE, 1)
    for f in range(30 * 12):                 # no jumping: hit everything
        g3.update(33)
        g3.render(disp)
    check(g3.state == RACE and g3.track.name == name and
          all(x.t.progress > 200 for x in g3.ghosts),
          "%s: 12 s of racing (into everything) draws fine, the ghosts "
          "race" % name)
    g3.on_event(LONG, 0)
    g3.on_event(LONG, 0)
print("OFFROAD OK")
