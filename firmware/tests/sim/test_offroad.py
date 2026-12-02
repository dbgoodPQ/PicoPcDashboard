# Orbit OffRoad: physics and race flow.
# - an autopilot that jumps the rock spikes and leans to match the landing
#   slope finishes every difficulty without crashing
# - with no leaning, Easy's gyro still avoids crashes; Normal and Hard crash
# - leaning hard the wrong way crashes; a crash puts the truck back
# - driving into a spike crashes; crawling into it only bounces back
# - jumps never leave the screen; reverse drives backwards
# - spikes / lava pits: placed clear of landings, must be jumped, with wide
#   enough jump windows; mud, boost pads, lava behave
# - every real flight needs a lean on Normal; each planet's signature hill
#   (tabletop, kicker, step-down, whoops, lava gap) works as designed
# - the app runs a whole race (difficulty choice, countdown, laps, finish,
#   record saved per difficulty)
# Run: python firmware/tests/sim/test_offroad.py

import copy

import _stubs
from _stubs import check

from apps.offroad import tracks, physics as P     # noqa: E402
from core.events import ROTATE, CLICK             # noqa: E402

H = 1 / 120
EASY, NORMAL, HARD = 0, 1, 2


def obstacles(tr):
    """What must be jumped: (start, length in degrees, name)."""
    return ([(sp, tracks.SPIKE_W, "spike") for sp in tr.spikes] +
            [(at, n, "lava") for at, n, _ in tr.pits])


def must_jump(tr):
    """Start angles of what must be jumped: rock spikes and lava pits."""
    return [o[0] for o in obstacles(tr)]


def spike_ahead(t, near=3, far=9):
    """Something to jump (spike, lava pit, mud patch to hop) starts between
    `near` and `far` degrees ahead."""
    tr = t.track
    for s in must_jump(tr) + [m[0] for m in tr.mud]:
        d = (s - t.a) % 360
        if near <= d <= far:
            return True
    return False


def drive(level, diff=NORMAL, lean=True, jump_spikes=True, jump_every=None,
          secs=120, make=tracks.desert):
    tr = make()
    t = P.Truck(tr, tracks.START, diff)
    t.level = level
    time_s = 0.0
    lands = {}
    max_r = 0.0
    min_prog_drop = 0.0
    while time_s < secs and t.progress < tr.laps * 360:
        if lean == "wrong" and t.state == P.AIR:
            t.knob(1)               # keeps forcing the nose down
        elif lean and t.state == P.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= P.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        if t.state == P.GROUND:
            if jump_spikes and spike_ahead(t):
                t.jump()
            elif (jump_every and
                  int(time_s / jump_every) != int((time_s - H) / jump_every)):
                t.jump()
        t.last_land = P.LAND_NONE
        moved = t.step(H)
        t.progress += moved
        min_prog_drop = min(min_prog_drop, moved)
        if t.last_land:
            lands[t.last_land] = lands.get(t.last_land, 0) + 1
        max_r = max(max_r, t.r)
        time_s += H
    return t, time_s, lands, max_r, min_prog_drop


def crashes(lands):
    return lands.get(P.LAND_CRASH, 0)


print("physics")
tr = tracks.desert()
for pname, make in tracks.PLANETS:
    for diff in (EASY, NORMAL, HARD):
        t, secs, lands, max_r, _ = drive(P.LEVEL_MAX, diff, make=make)
        check(t.progress >= tr.laps * 360 and crashes(lands) == 0,
              "%s %s: autopilot finishes %d laps without crashing (%.1f s, %d perfect)" % (
                  pname, P.DIFFS[diff][0], tr.laps, secs, lands.get(P.LAND_PERFECT, 0)))
        if diff == NORMAL:
            g_, s_, b_ = make().medals
            check(secs < g_ < s_ < b_, "%s: medal targets above the autopilot time "
                  "(%.1f < %.1f / %.1f / %.1f)" % (pname, secs, g_, s_, b_))
    t, secs, lands, max_r, _ = drive(P.LEVEL_MAX, jump_every=1.1, make=make)
    check(max_r <= P.R_MAX + 0.01, "%s: jumps stay on screen (max r %.0f)" % (pname, max_r))
    # slow cruise climbs every hill (ice needs some momentum: level 3).
    # Leaning toward the landing so the ramp edges' nose-dive is caught.
    lv = 1 if make().grip == 1 else 3
    t, secs, lands, _, _ = drive(lv, secs=60, jump_spikes=False,
                                 make=lambda: make(spikes=False))
    check(t.progress >= 360 and crashes(lands) == 0,
          "%s: cruise level %d climbs every hill (%.1f laps in 60 s)"
          % (pname, lv, t.progress / 360))


def to_top_speed(make):
    t = P.Truck(make(spikes=False), tracks.START)
    t.level = P.LEVEL_MAX
    s = 0.0
    while t.v < P.LEVEL_MAX * P.SPEED_STEP * 0.95 and s < 10:
        t.step(H)
        s += H
    return s


desert_s, ice_s = to_top_speed(tracks.desert), to_top_speed(tracks.ice)
check(ice_s > 2 * desert_s, "ICE: slow to speed up (%.1f s to top speed, desert %.1f s)"
      % (ice_s, desert_s))
t = P.Truck(tracks.ice(spikes=False), 0)
t.state, t.r, t.vt, t.vr, t.tilt = P.AIR, t.track.surface(0) + 1, 60.0, -10.0, t.track.wide_slope(0)
t.level = 0                                  # cruise wants to stop...
while t.state == P.AIR:
    t.step(H)
v0 = t.v
for _ in range(int(0.3 / H)):
    t.step(H)
check(t.slide > 0 and abs(t.v - v0) < 0.15 * abs(v0) + 5,
      "ICE: after landing the truck slides on (%.0f -> %.0f px/s)" % (v0, t.v))


def overspeed_time(make):
    """Start 30 % over the cruise speed: how long until the cruise control
    has brought it back (within 5 %)."""
    t = P.Truck(make(spikes=False), tracks.START)
    t.level = P.LEVEL_MAX
    top = P.LEVEL_MAX * P.SPEED_STEP
    t.v = top * 1.3
    s = 0.0
    while t.v > top * 1.05 and s < 5:
        t.step(H)
        s += H
    return s


d_s, i_s = overspeed_time(tracks.desert), overspeed_time(tracks.ice)
check(i_s > 2 * d_s, "ICE: extra speed (a boost, a downhill) lasts longer (%.2f s, desert %.2f s)"
      % (i_s, d_s))

print("ledges")


def ledge_run(level, diff, react):
    """Desert without spikes, one lap at `level`, never jumping.
    react: lean toward the landing like a person (first click 0.1 s after
    leaving the ground, then one click every 0.1 s)."""
    t = P.Truck(tracks.desert(spikes=False), tracks.START, diff)
    t.level = level
    s = 0.0
    air = 0.0
    out = ""
    while t.progress < 360 and s < 60:
        if t.state == P.AIR:
            air += H
            if react and air >= 0.1 and int(air / 0.1) != int((air - H) / 0.1):
                d = t.land_slope - t.tilt
                if abs(d) >= P.LEAN_STEP / 2:
                    t.knob(-1 if d > 0 else 1)
        else:
            air = 0.0
        t.last_land = P.LAND_NONE
        t.progress += t.step(H)
        s += H
        if t.last_land:
            out += "-PORC"[t.last_land]
    return out, t.progress >= 360


for diff in (NORMAL, HARD):
    out, _ = ledge_run(1, diff, False)
    check("C" in out, "%s: rolling slowly off a ramp edge nose-dives into a crash (%s)"
          % (P.DIFFS[diff][0], out))
    # crawling at level 1 can't be saved (Easy's gyro can), from level 2 on
    # it can
    lv = 2
    out, done = ledge_run(lv, diff, True)
    check("C" not in out and done, "%s: leaning back in time saves it at level %d (%s)"
          % (P.DIFFS[diff][0], lv, out))
out, _ = ledge_run(1, EASY, False)
check(out.count("C") <= 1, "EASY: the gyro mostly saves a slow roll-off (%s)" % out)
for diff in (NORMAL, HARD):
    # (the ramp kicks the nose up: lean forward, as a person would)
    out, _ = ledge_run(5, diff, True)
    check("C" not in out, "%s: at speed you fly off the edge, no nose-dive (%s)"
          % (P.DIFFS[diff][0], out))
t, secs, lands, _, _ = drive(P.LEVEL_MAX, EASY, lean=False)
check(crashes(lands) == 0, "EASY, no leaning: the gyro avoids crashes (%d rough)"
      % lands.get(P.LAND_ROUGH, 0))
for diff in (NORMAL, HARD):
    t0, lean_s, _, _, _ = drive(P.LEVEL_MAX, diff)
    t, secs, lands, _, _ = drive(P.LEVEL_MAX, diff, lean=False)
    check(secs > lean_s + 0.5, "%s, no leaning: rough landings / crashes cost time "
          "(%.1f s vs %.1f s; %d rough, %d crashes)" % (
              P.DIFFS[diff][0], secs, lean_s, lands.get(P.LAND_ROUGH, 0), crashes(lands)))
t, secs, lands, _, drop = drive(P.LEVEL_MAX, EASY, lean="wrong")
check(crashes(lands) > 0, "leaning hard the wrong way crashes (%d)" % crashes(lands))
check(drop < -3, "a crash puts the truck back (%.0f deg)" % drop)
t, secs, lands, _, _ = drive(P.LEVEL_MAX, EASY, jump_spikes=False, secs=30)
check(crashes(lands) >= 3, "not jumping the spikes crashes into them (%d)" % crashes(lands))

t = P.Truck(tr, tracks.START)
t.level = 1                                 # crawl into the first spike
bounced = False
for _ in range(int(20 / H)):
    t.last_land = P.LAND_NONE
    t.progress += t.step(H)
    if t.v < 0:
        bounced = True
check(bounced and crashes({t.last_land: 1}) == 0 and t.state == P.GROUND,
      "crawling into a spike bounces back without crashing")

print("spike placement")


def landing_spots(make):
    """Every angle a truck lands at on `make`'s planet (without spikes):
    speeds 3..max, with and without a jump near the top of each ramp."""
    tr0 = make(spikes=False)
    ramp_tops = []
    for d in range(360):        # a ramp top = big drop right after it
        if tr0.height(d) - tr0.height(d + 1) > 4:
            ramp_tops.append(d)
    spots = []
    for level in range(3, P.LEVEL_MAX + 1):
        for jump in (False, True):
            t = P.Truck(tr0, tracks.START, EASY)
            t.level = level
            s = 0.0
            while s < 40 and t.progress < 2 * 360:
                if jump and t.state == P.GROUND:
                    for top in ramp_tops:
                        if (top - t.a) % 360 < 4:
                            t.jump()
                t.last_land = P.LAND_NONE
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
    top_v = P.LEVEL_MAX * P.SPEED_STEP
    worst = 999
    for sp, n, _ in obs:
        clear_deg = top_v * tracks.SPIKE_CLEAR_S / (tr_.surface(sp) * 0.0174533)
        for land in spots:
            gap = (sp - land) % 360          # degrees from landing to it
            if gap > 360 - n:                # landed on / in it
                gap = 0
            worst = min(worst, gap - clear_deg)
    check(worst >= 0, "%s: every spike / lava pit has >= %.1f s after the furthest "
          "landing (spare %.0f deg, %d landings)" % (tr_.name, tracks.SPIKE_CLEAR_S,
                                                      worst, len(spots)))
    tr0 = make(spikes=False)
    # the ground right in front of it must not climb: a jump there would
    # land on the rising ground and slide into it
    steepest = max(tr0.slope(sp - i) for sp, _, _ in obs for i in (0.5, 1.5, 2.5))
    check(steepest <= 10, "%s: nothing to jump on an upslope (steepest just before: "
          "%.0f deg)" % (tr_.name, steepest))



def run_up(track, sp, back):
    """Start angle `back` degrees before sp, or just past an obstacle that
    is closer."""
    for o, w, _ in obstacles(track):
        gap = (sp - (o + w)) % 360           # from its end to this one
        if 0 < gap < back + 2:
            back = gap - 2
    return (sp - back) % 360


def hits_spike(track, sp, n=tracks.SPIKE_W):
    """Top speed, never jumping, from 60 degrees before the spike (or pit
    of n degrees): crash in it? (Starts past any obstacle in between.)"""
    t = P.Truck(track, run_up(track, sp, 60), NORMAL)
    t.level = P.LEVEL_MAX
    t.v = P.LEVEL_MAX * P.SPEED_STEP
    for _ in range(int(3 / H)):
        if t.state == P.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= P.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        t.last_land = P.LAND_NONE
        t.step(H)
        if t.last_land == P.LAND_CRASH:
            return -6 < ui_ang(t.a, sp) < n + 2
        if 0 < (t.a - sp) % 360 < 90 and (t.a - sp) % 360 > n:
            return False
    return False


def ui_ang(a, b):
    return (a - b + 180) % 360 - 180


for pname, make in tracks.PLANETS:
    tr_ = make()
    for sp, n, what in obstacles(tr_):
        check(hits_spike(tr_, sp, n), "%s %s %d must be jumped (not cleared by a ramp)"
              % (pname, what, sp))

print("jumping spikes")


def spike_trial(track, spike, level, before, rescue=False, n=4):
    """Drive at `level` toward `spike`, jump `before` degrees ahead of it.
    rescue: click again just before touching down (jump buffer).
    Returns True if the truck gets past the spike without crashing."""
    t = P.Truck(track, run_up(track, spike, 75), NORMAL)
    t.level = level
    t.v = level * P.SPEED_STEP
    jumped = rescued = False
    s = 0.0
    while s < 4:
        if not jumped and t.state == P.GROUND and (spike - t.a) % 360 <= before:
            t.jump()
            jumped = True
        if t.state == P.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= P.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
            # buffered click ~0.1 s before landing
            if (rescue and jumped and not rescued and t.vr < 0
                    and t.r - t.track.surface(t.a) < 6):
                t.jump()
                rescued = True
        t.last_land = P.LAND_NONE
        t.step(H)
        s += H
        if t.last_land == P.LAND_CRASH:
            return False
        if jumped and t.state == P.GROUND and n < (t.a - spike) % 360 < 90:
            return True
    return False


def window(track, spike, level, rescue=False, n=4):
    ok = [b for b in range(1, 81) if spike_trial(track, spike, level, b, rescue, n)]
    return (min(ok), max(ok), len(ok)) if ok else (0, 0, 0)


for pname, make in tracks.PLANETS:
    tr_ = make()
    for sp, w, what in obstacles(tr_):
        for level, need in ((4, 12), (5, 18), (6, 25)):
            lo, hi, n = window(tr_, sp, level, n=w)
            check(n >= need, "%s %s %d, level %d: one jump clears it from %d..%d deg "
                  "before (%d good spots, need %d)" % (pname, what, sp, level, lo, hi,
                                                      n, need))
        lo, hi, n = window(tr_, sp, 5, rescue=True, n=w)
        lo1, hi1, n1 = window(tr_, sp, 5, n=w)
        # (80 = already the furthest tried: low gravity jumps go far enough)
        check(hi > hi1 or hi1 == 80, "%s %s %d: jumped too early -> a buffered "
              "click on landing still clears it (up to %d deg before, was %d)"
              % (pname, what, sp, hi, hi1))

print("every flight needs a lean")


def flights(make, diff):
    """Lap 2 at top speed, leaning well and jumping what must be jumped.
    At every takeoff the same flight is also flown without leaning. Returns
    the landing grades (leaning, not leaning) of real flights (FLIGHT_MIN
    degrees or more, not crest hops)."""
    tr_ = make()
    t = P.Truck(tr_, tracks.START, diff)
    t.level = P.LEVEL_MAX
    lean, still = [], []
    s = 0.0
    while t.progress < 720 and s < 40:
        was = t.state
        if t.state == P.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= P.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        if t.state == P.GROUND and spike_ahead(t):
            t.jump()
        a0 = t.a
        t.last_land = P.LAND_NONE
        t.progress += t.step(H)
        s += H
        if was == P.GROUND and t.state == P.AIR and t.progress > 360:
            ghost = copy.copy(t)            # the same flight, hands off
            while ghost.state == P.AIR:
                ghost.last_land = P.LAND_NONE
                ghost.step(H)
            if (ghost.a - a0) % 360 >= FLIGHT_MIN:
                still.append(ghost.last_land or P.LAND_CRASH)
        if t.last_land and t.progress > 360 and len(lean) < len(still):
            lean.append(t.last_land)
    return lean, still


FLIGHT_MIN = 20
for pname, make in tracks.PLANETS:
    g1, g0 = flights(make, NORMAL)
    bad = sum(1 for x in g0 if x >= P.LAND_ROUGH)
    check(bad * 2 >= len(g0), "%s NORMAL: not leaning lands rough / crashes on most "
          "flights (%d of %d)" % (pname, bad, len(g0)))
    good = sum(1 for x in g1 if x <= P.LAND_OK)
    check(good * 4 >= len(g1) * 3, "%s NORMAL: leaning right lands them (%d of %d "
          "perfect / ok)" % (pname, good, len(g1)))

print("mud, boost pads, lava")


def run(track, a, level, secs, jump_at=None, jump_ahead=6):
    """Drive from angle a at `level` (already at speed), optionally jumping
    `jump_ahead` degrees before `jump_at`; stops at a crash. Returns the
    truck, the speeds on the ground and whether it crashed."""
    t = P.Truck(track, a, NORMAL)
    t.level = level
    t.v = level * P.SPEED_STEP
    speeds = []
    crashed = False
    for _ in range(int(secs / H)):
        if t.state == P.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= P.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        elif jump_at is not None and 0 < (jump_at - t.a) % 360 <= jump_ahead:
            t.jump()
        t.last_land = P.LAND_NONE
        t.step(H)
        if t.last_land == P.LAND_CRASH or t.state == P.CRASHED:
            crashed = True
            break
        if t.state == P.GROUND:
            speeds.append((t.a, t.v))
    return t, speeds, crashed


jg = tracks.jungle()
m0, mn = jg.mud[0]
t, sp, _ = run(jg, m0 - 30, P.LEVEL_MAX, 1.5)
in_mud = [v for a, v in sp if 0 <= (a - m0) % 360 < mn]
check(in_mud and min(in_mud) <= P.MUD_V + 2,
      "mud pulls the speed down (%.0f -> %.0f px/s)" % (P.LEVEL_MAX * P.SPEED_STEP,
                                                        min(in_mud) if in_mud else 0))
t, sp, _ = run(jg, m0 - 30, P.LEVEL_MAX, 1.5, jump_at=m0)
in_mud = [v for a, v in sp if 0 <= (a - m0) % 360 < mn]
check(not in_mud, "hopping over the mud keeps the speed")
b0 = jg.boosts[0]
t, sp, _ = run(jg, b0 - 20, P.LEVEL_MAX, 0.6)
check(max(v for a, v in sp) > P.LEVEL_MAX * P.SPEED_STEP * 1.15,   # (on a climb)
      "a boost pad pushes past the cruise speed (%.0f px/s)" % max(v for a, v in sp))
vo = tracks.volcano()
for at, n, _ in vo.pits:
    t, sp, crashed = run(vo, at - 40, P.LEVEL_MAX, 2.0)
    check(crashed, "VOLCANO: driving into lava pit %d is a crash" % at)
    for _ in range(int(1.2 / H)):           # tumble, then respawn
        t.step(H)
    gap = (at - t.a) % 360
    check(t.state == P.GROUND and t.track.kind_at(t.a) != tracks.LAVA and gap >= 20,
          "...the respawn is %.0f deg before the pit, not in the lava" % gap)
    a_r = t.a
    # from a standstill: speed up (cruise to max) and jump
    t2 = P.Truck(vo, a_r, NORMAL)
    t2.level = P.LEVEL_MAX
    ok = True
    for _ in range(int(4 / H)):
        if t2.state == P.AIR:
            d = t2.land_slope - t2.tilt
            if abs(d) >= P.LEAN_STEP / 2:
                t2.knob(-1 if d > 0 else 1)
        elif 0 < (at - t2.a) % 360 <= 6:
            t2.jump()
        t2.last_land = P.LAND_NONE
        t2.step(H)
        if t2.last_land == P.LAND_CRASH or t2.state == P.CRASHED:
            ok = False
            break
        if t2.state == P.GROUND and n < (t2.a - at) % 360 < 90:
            break                           # past the pit
    check(ok and n < (t2.a - at) % 360 < 90,
          "...and from there you can speed up and clear it (now at %.0f)" % t2.a)
# landing in the lava is a crash too
t = P.Truck(vo, 0, NORMAL)
at, n, _ = vo.pits[1]
t.state, t.a, t.r, t.vt, t.vr = P.AIR, at + n / 2, vo.surface(at + n / 2) + 2, 10.0, -20.0
t.tilt = vo.wide_slope(t.a)
for _ in range(60):
    t.last_land = P.LAND_NONE
    t.step(H)
    if t.state != P.AIR:
        break
check(t.state == P.CRASHED, "landing in the lava is a crash, even a level one")


def flight_deg(make):
    t = P.Truck(make(spikes=False), tracks.START)
    t.v = P.LEVEL_MAX * P.SPEED_STEP
    t.jump()
    a0 = t.a
    while t.state == P.AIR:
        t.step(H)
    return (t.a - a0) % 360


check(flight_deg(tracks.volcano) < 0.9 * flight_deg(tracks.desert),
      "VOLCANO: heavy gravity, short jumps (%.0f deg, desert %.0f deg)"
      % (flight_deg(tracks.volcano), flight_deg(tracks.desert)))

t = P.Truck(tr, tracks.START)
t.level = P.LEVEL_MIN
for _ in range(240):
    t.progress += t.step(H)
check(t.progress < 0, "reverse drives backwards")

print("signature hills")


def ride(make, a0, a1, level, lean=True, obstacles=False):
    """From a0 at `level` (at speed) to a1. Returns the
    time, the flights [(takeoff, landing, grade, speed after)], and
    whether it crashed (it stops there)."""
    t = P.Truck(make(spikes=obstacles), a0, NORMAL)
    t.level = level
    t.v = level * P.SPEED_STEP
    s = 0.0
    out = []
    take = None
    while s < 8:
        was = t.state
        a = t.a
        if lean and t.state == P.AIR:
            d = t.land_slope - t.tilt
            if abs(d) >= P.LEAN_STEP / 2:
                t.knob(-1 if d > 0 else 1)
        t.last_land = P.LAND_NONE
        t.step(H)
        s += H
        if was == P.GROUND and t.state == P.AIR:
            take = a
        if t.last_land:
            out.append((take, t.a, t.last_land, t.v))
        if t.state == P.CRASHED:
            return s, out, True
        if t.state == P.GROUND and 0 < (t.a - a1) % 360 < 90:
            break
    return s, out, False


def lands_in(out, lo, hi):
    return [f for f in out if 0 <= (f[1] - lo) % 360 <= hi - lo]


# Desert tabletop: flat out you clear the top and land on the far slope;
# slower you land on the top
at, pts = tracks.DESERT_TABLE
up, top_end, end = at + pts[1][0], at + pts[2][0], at + pts[3][0]
s6, f6, c6 = ride(tracks.desert, at - 15, end + 20, P.LEVEL_MAX)
s4, f4, c4 = ride(tracks.desert, at - 15, end + 20, 4)
check(not c6 and lands_in(f6, top_end, end + 3),
      "DESERT tabletop: flat out clears the top, lands on the far slope (%s)"
      % ["%.0f" % f[1] for f in f6])
check(not c4 and lands_in(f4, up, top_end),
      "DESERT tabletop: at level 4 you land on the top (%s)" % ["%.0f" % f[1] for f in f4])
_, f, c = ride(tracks.desert, at - 15, end + 20, P.LEVEL_MAX, lean=False)
check(c, "DESERT tabletop: flat out without leaning crashes")

# Moon kicker: a long flight that needs a big lean
_, f, c = ride(tracks.moon, 10, 120, P.LEVEL_MAX)
kick = [x for x in f if x[0] is not None and 40 <= x[0] <= 46]
check(not c and kick and (kick[0][1] - kick[0][0]) % 360 >= 50,
      "MOON kicker: a long flight (%s deg)" % ["%.0f" % ((x[1] - x[0]) % 360) for x in kick])
_, f, c = ride(tracks.moon, 10, 120, P.LEVEL_MAX, lean=False)
check(c, "MOON kicker: without leaning it crashes")

# Ice step-down: land on the downhill (speed up), not leaning crashes
at, pts = tracks.ICE_STEP
drop, bottom = at + pts[1][0], at + pts[3][0]
_, f, c = ride(tracks.ice, at - 10, bottom + 15, P.LEVEL_MAX)
down = lands_in(f, drop, bottom)
check(not c and down and down[0][3] > P.LEVEL_MAX * P.SPEED_STEP,
      "ICE step-down: flat out you land on the downhill and speed up (%s)"
      % ["%.0f at %.0f px/s" % (x[1], x[3]) for x in f])
_, f, c = ride(tracks.ice, at - 10, bottom + 15, P.LEVEL_MAX, lean=False)
check(c, "ICE step-down: flat out without leaning crashes")

# Jungle whoops: flat out they throw you about (rough without leaning);
# crawling you roll through on the ground
at, pts = tracks.JUNGLE_WHOOPS
end = at + pts[-1][0]
_, f, c = ride(tracks.jungle, at - 10, end + 5, P.LEVEL_MAX, lean=False)
check(c or any(x[2] >= P.LAND_ROUGH for x in f),
      "JUNGLE whoops: flat out without leaning lands rough / crashes (%s)"
      % "".join("-PORC"[x[2]] for x in f))
_, f, c = ride(tracks.jungle, at - 10, end + 5, 2)
check(not c and not f, "JUNGLE whoops: at level 2 you roll through on the ground")

# Volcano gap: too slow falls in the lava, from level 3 you clear it
at, n, _ = tracks.VOLCANO_GAPS[0]
_, f, c = ride(tracks.volcano, at - 30, at + n + 20, 1, obstacles=True)
check(c, "VOLCANO gap: crawling up the ramp falls into the lava")
for lv in (3, 4, 5, 6):
    _, f, c = ride(tracks.volcano, at - 30, at + n + 20, lv, obstacles=True)
    check(not c, "VOLCANO gap: level %d clears it (lands at %s)"
          % (lv, ["%.0f" % x[1] for x in f]))
t = P.Truck(tracks.volcano(), at - 20, NORMAL)     # crawl in...
t.level = 1
for _ in range(int(8 / H)):
    t.step(H)
    if t.state == P.CRASHED:
        break
for _ in range(int(1.2 / H)):                       # ...respawn...
    t.step(H)
t.level = P.LEVEL_MAX                               # ...and go flat out
_, f, c = ride(tracks.volcano, t.a, at + n + 20, P.LEVEL_MAX, obstacles=True)
check(t.state == P.GROUND and (at - t.a) % 360 >= 20 and not c,
      "VOLCANO gap: after falling in, from the respawn (%.0f deg back) you "
      "clear it" % ((at - t.a) % 360))

print("race flow")
_stubs.temp_settings_file()
import config                               # noqa: E402
from core.settings import Settings          # noqa: E402
from apps.offroad.game import (OffRoadApp, COUNT, RACE, FINISH, TITLE, DIFF, PAUSED,  # noqa: E402
                               medal_for)
from core.events import LONG                # noqa: E402

desert = tracks.desert()
g_s = desert.medals[0]
check(medal_for(desert.medals, g_s * 1000, NORMAL) == 3, "Normal at the gold time = gold")
check(medal_for(desert.medals, g_s * 1000, EASY) == 2, "Easy: +10% turns that gold into silver")
check(medal_for(desert.medals, desert.medals[1] * 1000 + 500, NORMAL) == 1 and
      medal_for(desert.medals, desert.medals[1] * 1000 + 500, HARD) == 2,
      "Hard: -10% turns a just-missed silver (bronze) into silver")
check(medal_for(desert.medals, desert.medals[2] * 1000 + 500, NORMAL) == 0,
      "slower than bronze = no medal")
check(medal_for(desert.medals, 41000, EASY) == 1, "41 s on Easy (45.1 s counted) wins bronze")


class Apps:
    def pop(self):
        pass


class Ctx:
    def __init__(self):
        self.settings = Settings(config.DEFAULT_SETTINGS)
        self.apps = Apps()


ctx = Ctx()
g = OffRoadApp(ctx)
disp = _stubs.Display()
g.render(disp)
check(g.state == TITLE and g.diff == NORMAL and g.track.name == "DESERT",
      "planet screen on DESERT, Normal by default")
check(g.unlocked(0) and not g.unlocked(1) and not g.unlocked(2),
      "only DESERT is open at first")
g.on_event(ROTATE, 1)
g.render(disp)
check(g.track.name == "MOON", "rotating shows the next planet")
g.on_event(CLICK, 0)
check(g.state == TITLE, "a locked planet can't be chosen")
g.on_event(ROTATE, -1)
g.on_event(CLICK, 0)
check(g.state == DIFF and g.track.name == "DESERT", "click on DESERT -> difficulty screen")
g.on_event(LONG, 0)
check(g.state == TITLE, "long press goes back to the planets")
g.on_event(CLICK, 0)
g.on_event(ROTATE, 1)
g.render(disp)
check(g.diff == HARD, "rotating on the difficulty screen changes it")
g.on_event(CLICK, 0)
check(g.state == COUNT and not g.truck.indicator, "Hard race starts, no landing indicator")
check(ctx.settings.get("offroad")["diff"] == HARD, "chosen difficulty is remembered")
for _ in range(P.LEVEL_MAX):
    g.on_event(ROTATE, 1)
check(g.truck.level == P.LEVEL_MAX, "speed can be dialled in during the countdown")
g.on_event(LONG, 0)
g.render(disp)
check(g.state == PAUSED, "long press pauses the race")
g.on_event(CLICK, 0)
check(g.state == COUNT, "click resumes it")
frames = 0
while g.state != FINISH and frames < 30 * 200:
    tk = g.truck
    if g.state == RACE:
        if tk.state == P.AIR:
            d = tk.land_slope - tk.tilt
            if abs(d) >= P.LEAN_STEP / 2:
                g.on_event(ROTATE, -1 if d > 0 else 1)
        elif tk.state == P.GROUND and spike_ahead(tk, 3, 12):
            g.on_event(CLICK, 0)
    g.update(33)
    g.render(disp)
    frames += 1
check(g.state == FINISH, "race finishes (%.1f s)" % (g.race_ms / 1000))
check(len(g.laps) == tr.laps, "%d lap times recorded" % len(g.laps))
check(abs(sum(g.laps) - g.race_ms) < 1, "lap times add up to the race time")
check(g.new_best and ctx.settings.get("offroad")["best"]["DESERT/HARD"] == g.race_ms,
      "first finish is saved as the Hard record")
check(disp.rects > frames, "racing uses partial updates (%d full, %d rects)" % (disp.full, disp.rects))
check(g.medal_won == 3 and g.medal(0, HARD) == 3 and g.medal(0, NORMAL) == 0,
      "a fast Hard race wins gold on DESERT HARD (from the saved best time)")
check(g.unlocked_now == "MOON HARD" and g.unlocked(1, HARD) and g.unlocked(1)
      and not g.unlocked(1, NORMAL) and not g.unlocked(1, EASY) and not g.unlocked(2),
      "a DESERT HARD medal opens MOON on Hard only")
g.render(disp)
g.on_event(CLICK, 0)
check(g.state == TITLE, "click on the finish screen goes back to the planets")
g.on_event(ROTATE, 1)
g.render(disp)
g.on_event(CLICK, 0)
check(g.state == DIFF and g.track.name == "MOON" and g.diff == HARD,
      "MOON can now be chosen, on Hard")
g.on_event(ROTATE, -1)
g.render(disp)
check(g.diff == NORMAL, "Normal can be looked at on MOON...")
g.on_event(CLICK, 0)
check(g.state == DIFF, "...but not started (locked)")
g.on_event(ROTATE, 1)
g.on_event(CLICK, 0)
for _ in range(60):
    g.update(33)
g.on_event(LONG, 0)
g.on_event(LONG, 0)
g.render(disp)
check(g.state == TITLE and g.track.name == "MOON", "long press twice quits the race -> planets")
popped = []
ctx.apps.pop = lambda: popped.append(1)
g.on_event(LONG, 0)
check(popped, "long press on the planets leaves the game")
g2 = OffRoadApp(ctx)
check(g2.planet == 1 and g2.diff == HARD, "last planet (MOON) and difficulty remembered on reopen")
names = [n for n, _ in tracks.PLANETS]
check(names == ["DESERT", "MOON", "ICE", "JUNGLE", "VOLCANO"], "5 planets: " + " ".join(names))
check(not g2.unlocked(3) and not g2.unlocked(4), "JUNGLE and VOLCANO start locked")
best = g2._data().setdefault("best", {})
best["MOON/NORMAL"] = int(tracks.MEDALS["MOON"][2] * 1000)
best["ICE/NORMAL"] = int(tracks.MEDALS["ICE"][2] * 1000)
check(g2.unlocked(3, NORMAL) and not g2.unlocked(3, HARD) and not g2.unlocked(4),
      "an ICE Normal medal opens JUNGLE on Normal only")
best["JUNGLE/NORMAL"] = int(tracks.MEDALS["JUNGLE"][2] * 1000)
check(g2.unlocked(4, NORMAL), "a JUNGLE Normal medal opens VOLCANO on Normal")

# every planet draws and races (mud, boost pads, lava, crashes, respawns)
g3 = OffRoadApp(ctx)
g3.unlocked = lambda i, d=None: True
for i, (name, _) in enumerate(tracks.PLANETS):
    while g3.planet != i:
        g3.on_event(ROTATE, 1)
    g3.render(disp)
    g3.on_event(CLICK, 0)
    g3.on_event(CLICK, 0)
    for _ in range(P.LEVEL_MAX):
        g3.on_event(ROTATE, 1)
    for f in range(30 * 12):                 # no jumping: hit everything
        g3.update(33)
        g3.render(disp)
    check(g3.state == RACE and g3.track.name == name,
          "%s: 12 s of racing (into everything) draws fine" % name)
    g3.on_event(LONG, 0)
    g3.on_event(LONG, 0)
print("OFFROAD OK")
