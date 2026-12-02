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
          secs=120):
    tr = tracks.desert()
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
for diff in (EASY, NORMAL, HARD):
    t, secs, lands, _, _ = drive(P.LEVEL_MAX, diff)
    check(t.progress >= tr.laps * 360 and crashes(lands) == 0,
          "%s: autopilot finishes %d laps without crashing (%.1f s, %d perfect)" % (
              P.DIFFS[diff][0], tr.laps, secs, lands.get(P.LAND_PERFECT, 0)))
t, secs, lands, _, _ = drive(P.LEVEL_MAX, EASY, lean=False)
check(crashes(lands) == 0, "EASY, no leaning: the gyro avoids crashes (%d rough)"
      % lands.get(P.LAND_ROUGH, 0))
for diff in (NORMAL, HARD):
    t, secs, lands, _, _ = drive(P.LEVEL_MAX, diff, lean=False)
    check(crashes(lands) > 0, "%s, no leaning: crashes (%d)" % (P.DIFFS[diff][0],
                                                               crashes(lands)))
t, secs, lands, _, drop = drive(P.LEVEL_MAX, EASY, lean="wrong")
check(crashes(lands) > 0, "leaning hard the wrong way crashes (%d)" % crashes(lands))
check(drop <= -P.RESPAWN_BACK + 0.01, "a crash puts the truck back")
t, secs, lands, _, _ = drive(P.LEVEL_MAX, EASY, jump_spikes=False, secs=30)
check(crashes(lands) >= 3, "not jumping the spikes crashes into them (%d)" % crashes(lands))
t, secs, lands, max_r, _ = drive(P.LEVEL_MAX, jump_every=1.1)
check(max_r <= P.R_MAX + 0.01, "jumps stay on screen (max r %.0f)" % max_r)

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


for make in (tracks.desert,):
    tr_ = make()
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

print("jumping spikes")


def spike_trial(spike, level, before, rescue=False):
    """Drive at `level` toward `spike`, jump `before` degrees ahead of it.
    rescue: click again just before touching down (jump buffer).
    Returns True if the truck gets past the spike without crashing."""
    t = P.Truck(tr, (spike - 75) % 360, NORMAL)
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


def window(spike, level, rescue=False):
    ok = [b for b in range(1, 81) if spike_trial(spike, level, b, rescue)]
    return (min(ok), max(ok), len(ok)) if ok else (0, 0, 0)


for sp in tr.spikes:
    for level, need in ((4, 12), (5, 18), (6, 25)):
        lo, hi, n = window(sp, level)
        check(n >= need, "spike %d, level %d: one jump clears it from %d..%d deg before "
              "(%d good spots, need %d)" % (sp, level, lo, hi, n, need))
    lo, hi, n = window(sp, 5, rescue=True)
    lo1, hi1, n1 = window(sp, 5)
    check(hi > hi1, "spike %d: jumped too early -> a buffered click on landing "
          "still clears it (up to %d deg before, was %d)" % (sp, hi, hi1))

t = P.Truck(tr, tracks.START)
t.level = P.LEVEL_MIN
for _ in range(240):
    t.progress += t.step(H)
check(t.progress < 0, "reverse drives backwards")

print("race flow")
_stubs.temp_settings_file()
import config                               # noqa: E402
from core.settings import Settings          # noqa: E402
from apps.offroad.game import OffRoadApp, COUNT, RACE, FINISH, TITLE   # noqa: E402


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
check(g.state == TITLE and g.diff == NORMAL, "title screen, Normal by default")
g.on_event(ROTATE, 1)
check(g.diff == HARD, "rotating on the title changes the difficulty")
g.on_event(CLICK, 0)
check(g.state == COUNT and not g.truck.indicator, "Hard race starts, no landing indicator")
check(ctx.settings.get("offroad")["diff"] == HARD, "chosen difficulty is remembered")
for _ in range(P.LEVEL_MAX):
    g.on_event(ROTATE, 1)
check(g.truck.level == P.LEVEL_MAX, "speed can be dialled in during the countdown")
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
print("OFFROAD OK")
