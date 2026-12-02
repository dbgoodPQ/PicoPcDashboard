# Orbit OffRoad: physics and race flow.
# - an autopilot that jumps the rock spikes and leans to match the landing
#   slope finishes every difficulty without crashing
# - with no leaning, Easy's gyro still avoids crashes; Normal and Hard crash
# - leaning hard the wrong way crashes; a crash puts the truck back
# - driving into a spike crashes; crawling into it only bounces back
# - jumps never leave the screen; reverse drives backwards
# - the app runs a whole race (difficulty choice, countdown, laps, finish,
#   record saved per difficulty)
# Run: python firmware/tests/sim/test_offroad.py

import _stubs
from _stubs import check

from apps.offroad import tracks, physics as P     # noqa: E402
from core.events import ROTATE, CLICK             # noqa: E402

H = 1 / 120
EASY, NORMAL, HARD = 0, 1, 2


def spike_ahead(t, near=3, far=9):
    """A rock spike starts between `near` and `far` degrees ahead."""
    for s in t.track.spikes:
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
    t, secs, lands, _, _ = drive(lv, secs=60, make=lambda: make(spikes=False))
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
t = P.Truck(tracks.ice(), 0)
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
    out, _ = ledge_run(5, diff, False)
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
    if not tr_.spikes:
        continue
    spots = landing_spots(make)
    top_v = P.LEVEL_MAX * P.SPEED_STEP
    worst = 999
    for sp in tr_.spikes:
        clear_deg = top_v * tracks.SPIKE_CLEAR_S / (tr_.surface(sp) * 0.0174533)
        for land in spots:
            gap = (sp - land) % 360          # degrees from landing to spike
            if gap > 360 - tracks.SPIKE_W:   # landed on the spike itself
                gap = 0
            worst = min(worst, gap - clear_deg)
    check(worst >= 0, "%s: every spike has >= %.1f s after the furthest landing "
          "(spare %.0f deg, %d landings)" % (tr_.name, tracks.SPIKE_CLEAR_S, worst, len(spots)))
    tr0 = make(spikes=False)
    # the ground right in front of a spike must not climb: a jump there
    # would land on the rising ground and slide into the spike
    steepest = max(tr0.slope(sp - i) for sp in tr_.spikes for i in (0.5, 1.5, 2.5))
    check(steepest <= 10, "%s: no spike on an upslope (steepest just before: %.0f deg)"
          % (tr_.name, steepest))



def hits_spike(track, sp):
    """Top speed, never jumping, from 60 degrees before the spike: crash?"""
    t = P.Truck(track, (sp - 60) % 360, NORMAL)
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
            return abs(ui_ang(t.a, sp)) < 6
        if 0 < (t.a - sp) % 360 < 90 and (t.a - sp) % 360 > tracks.SPIKE_W:
            return False
    return False


def ui_ang(a, b):
    return (a - b + 180) % 360 - 180


for pname, make in tracks.PLANETS:
    tr_ = make()
    for sp in tr_.spikes:
        check(hits_spike(tr_, sp), "%s spike %d must be jumped (not cleared by a ramp)"
              % (pname, sp))

print("jumping spikes")


def spike_trial(track, spike, level, before, rescue=False):
    """Drive at `level` toward `spike`, jump `before` degrees ahead of it.
    rescue: click again just before touching down (jump buffer).
    Returns True if the truck gets past the spike without crashing."""
    t = P.Truck(track, (spike - 75) % 360, NORMAL)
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
            if rescue and not rescued and t.vr < 0 and t.r - t.track.surface(t.a) < 6:
                t.jump()
                rescued = True
        t.last_land = P.LAND_NONE
        t.step(H)
        s += H
        if t.last_land == P.LAND_CRASH:
            return False
        if jumped and t.state == P.GROUND and 4 < (t.a - spike) % 360 < 90:
            return True
    return False


def window(track, spike, level, rescue=False):
    ok = [b for b in range(1, 81) if spike_trial(track, spike, level, b, rescue)]
    return (min(ok), max(ok), len(ok)) if ok else (0, 0, 0)


for pname, make in tracks.PLANETS:
    tr_ = make()
    for sp in tr_.spikes:
        for level, need in ((4, 12), (5, 18), (6, 25)):
            lo, hi, n = window(tr_, sp, level)
            check(n >= need, "%s spike %d, level %d: one jump clears it from %d..%d deg "
                  "before (%d good spots, need %d)" % (pname, sp, level, lo, hi, n, need))
        lo, hi, n = window(tr_, sp, 5, rescue=True)
        lo1, hi1, n1 = window(tr_, sp, 5)
        # (80 = already the furthest tried: low gravity jumps go far enough)
        check(hi > hi1 or hi1 == 80, "%s spike %d: jumped too early -> a buffered "
              "click on landing still clears it (up to %d deg before, was %d)"
              % (pname, sp, hi, hi1))

t = P.Truck(tr, tracks.START)
t.level = P.LEVEL_MIN
for _ in range(240):
    t.progress += t.step(H)
check(t.progress < 0, "reverse drives backwards")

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
print("OFFROAD OK")
