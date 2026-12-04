"""Sky Shield: the crosshair arc, interceptor flight and bursts, hits and
chain scoring, ammo and in-flight limits, city and launcher hits, split
missiles, waves and the end of wave bonus, the bonus city, game over with
the best score, pausing and partial screen updates."""

import math
import random

import _stubs
from _stubs import check

_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
from core.settings import Settings           # noqa: E402
from core.events import CLICK, ROTATE, LONG  # noqa: E402
import apps.skyshield as sky                 # noqa: E402

FRAME = 33


class Apps:
    popped = 0

    def pop(self):
        Apps.popped += 1


class Ctx:
    pass


ctx = Ctx()
ctx.settings = Settings(config.DEFAULT_SETTINGS)
ctx.apps = Apps()
disp = _stubs.Display()


def new_game(quiet=True):
    """A game in play; quiet: no missiles coming by themselves."""
    random.seed(1)
    g = sky.SkyShieldApp(ctx)
    g.on_event(CLICK, 0)
    if quiet:
        g.to_spawn = 0
    return g


def run(g, ms):
    for _ in range(int(ms / FRAME)):
        g.update(FRAME)


def missile(g, x, y, target=0, speed=0.0):
    tx, ty = g._target_xy(target)
    m = sky.Missile(x, y, tx, ty, max(speed, 1e-3), target)
    if not speed:
        m.vx = m.vy = 0.0
    g.missiles.append(m)
    return m


# ---- start, crosshair ----
print("start")
g = sky.SkyShieldApp(ctx)
g.render(disp)
check(g.state == sky.READY, "starts on the title screen")
g.on_event(CLICK, 0)
check(g.state == sky.PLAY and g.wave == 1 and g.ammo == sky.AMMO and
      all(g.cities) and g.to_spawn == sky.FIRST_MISSILES,
      "click starts wave 1: %d missiles, %d interceptors, 4 cities"
      % (g.to_spawn, g.ammo))
A = g.arcs
check(len(A) == len(sky.ARCS) and all(len(a) >= 5 for a in A),
      "%d arcs of %s spots" % (len(A), [len(a) for a in A]))
check(all(a[k][0] < a[k + 1][0] for a in A for k in range(len(a) - 1)),
      "each arc runs left to right")
gaps = [((a[k + 1][0] - a[k][0]) ** 2 + (a[k + 1][1] - a[k][1]) ** 2) ** 0.5
        for a in A for k in range(len(a) - 1)]
check(all(7 <= d <= 13 for d in gaps),
      "about %d px per click (%.0f-%.0f)" % (sky.ARC_GAP, min(gaps),
                                             max(gaps)))
pts = [p for a in A for p in a]
check(all((x - 120) ** 2 + (y - 120) ** 2 <= sky.SKY_R ** 2 and
          y <= sky.ARC_LOW for x, y in pts), "every spot is on screen, "
      "above the ground")
top = min(y for _, y in pts)
low = max(y for _, y in A[-1])
check(top < 60 and low > sky.GROUND_Y - 25,
      "the arcs reach from high in the sky (%d) down to just above the "
      "cities (%d)" % (top, low))
check(g.rung == 0 and abs(g._crosshair()[0] - sky.CX) <= 6,
      "the crosshair starts at the top of the biggest arc")
x, _ = g._crosshair()
g.on_event(ROTATE, 1)
check(g._crosshair()[0] > x and g.rung == 0, "clockwise: right along it")
g.spot = len(A[0]) - 1
g.on_event(ROTATE, 1)
check(g.rung == 1 and g.spot == len(A[1]) // 2,
      "past the right end: down to the middle of the next arc")
g.spot = len(A[1]) - 1
g.on_event(ROTATE, 1)
check(g.rung == 2 and g.spot == len(A[2]) // 2,
      "...the same from the next arc's right end")
x, _ = g._crosshair()
g.on_event(ROTATE, -1)
check(g.rung == 2 and g._crosshair()[0] < x,
      "counter-clockwise: left along the arc")
g.spot = 0
g.on_event(ROTATE, -1)
check(g.rung == 3 and g.spot == len(A[3]) // 2,
      "past the left end: down to the middle of the next arc")
k = g.spot
g.on_event(ROTATE, 1)
check(g.rung == 3 and g.spot == k + 1, "clockwise on the lowest arc: right")
g.spot = 0
g.on_event(ROTATE, -1)
check(g.rung == 0 and g.spot == len(A[0]) // 2,
      "past an end of the lowest arc: back to the middle of the top arc")
g.rung, g.spot = 3, len(A[3]) - 1
g.on_event(ROTATE, 1)
check(g.rung == 0 and g.spot == len(A[0]) // 2, "...on both sides")
for r in range(4):
    for k in range(len(A[r]) - 1):
        g.rung, g.spot = r, k
        x, _ = g._crosshair()
        g.on_event(ROTATE, 1)
        if not (g.rung == r and g._crosshair()[0] > x):
            break
    else:
        continue
    break
check(r == 3 and k == len(A[3]) - 2,
      "clockwise moves right on every arc")
n = sum(len(a) for a in A)
seen = {(0, len(A[0]) // 2)}
todo = list(seen)
while todo:
    st = todo.pop()
    for d in (1, -1):
        g.rung, g.spot = st
        g.on_event(ROTATE, d)
        if (g.rung, g.spot) not in seen:
            seen.add((g.rung, g.spot))
            todo.append((g.rung, g.spot))
seen2 = {(r, k) for r in range(4) for k in range(len(A[r]))}
check(len(seen) == n and seen == seen2, "every spot can be reached (%d)"
      % len(seen))
random.seed(3)
gt = new_game()
picks = [gt._pick_target() for _ in range(2000)]
lp = picks.count(-1) / len(picks)
check(0.09 < lp < 0.16 and all(picks.count(c) > 300 for c in range(4)),
      "missiles go for the cities, the launcher now and then (%.0f%%)"
      % (lp * 100))
gt.cities = [sky.GONE] * 4
check(gt._pick_target() == -1, "no city left: the launcher")

# ---- interceptors and bursts ----
print("interceptors")
g = new_game()
g.on_event(CLICK, 0)
check(len(g.shots) == 1 and g.ammo == sky.AMMO - 1, "click fires one")
s = g.shots[0]
d = math.sqrt((s.tx - s.x) ** 2 + (s.ty - s.y) ** 2)
run(g, d / sky.SHOT_SPEED * 1000 - 100)
check(len(g.shots) == 1 and not g.bursts, "it flies to the crosshair")
run(g, 200)
check(not g.shots and len(g.bursts) == 1 and
      abs(g.bursts[0].x - s.tx) < 0.01, "...and bursts there")
b = g.bursts[0]
b.t = 0.0
rs = []
while not b.done():
    rs.append(b.r())
    b.t += 0.025
check(max(rs) == sky.BURST[0] and rs[0] < 2 and rs[-1] < 2,
      "the burst grows to %d px and shrinks away" % sky.BURST[0])
g = new_game()
g.missiles = [missile(g, 10, 10)]          # (keep the wave going)
b = sky.Burst(80, 90, sky.BURST, 0)
b.t = sum(sky.BURST[1:]) - 0.01
b.pr = 1.5
g.bursts = [b]
g._dirty = []
run(g, FRAME)
check(not g.bursts and any(x <= 76 and y <= 86 and x + w >= 84 and
                           y + h >= 94 for x, y, w, h in g._dirty),
      "a finished burst clears what it drew last (no dot left)")
g = new_game()
for _ in range(5):
    g.on_event(CLICK, 0)
check(len(g.shots) == sky.MAX_LIVE and g.ammo == sky.AMMO - sky.MAX_LIVE,
      "at most %d in the air" % sky.MAX_LIVE)
g.missiles = [missile(g, 10, 10)]          # (keep the wave going)
run(g, 3000)
check(not g.shots and not g.bursts, "...they burst and fade")
g.ammo = 1
g.on_event(CLICK, 0)
g.on_event(CLICK, 0)
check(g.ammo == 0 and len(g.shots) == 1, "no more shots without ammo")

# ---- hits and chains ----
print("hits")
g = new_game()
m1 = missile(g, 120, 60)
g.bursts.append(sky.Burst(120, 60, sky.BURST, 0))
run(g, 300)
check(m1 not in g.missiles and g.score == sky.POINTS,
      "a missile in a burst is destroyed: %d points" % g.score)
check(any(b.chain == 1 for b in g.bursts), "...and bursts itself")
g = new_game()
ms = [missile(g, 136, 60), missile(g, 146, 60), missile(g, 156, 60),
      missile(g, 185, 60)]
g.bursts.append(sky.Burst(117, 60, sky.BURST, 0))
run(g, 1500)
check(len(g.missiles) == 1 and g.score == 25 + 50 + 75,
      "a chain: each link scores more (25 + 50 + 75), the far one is "
      "missed (score %d)" % g.score)
gr = sky.Burst(0, 0, sky.GROUND_BURST, 0, False)
check(not gr.harmful, "ground explosions don't destroy missiles")

# ---- cities and launcher ----
print("cities")
g = new_game()
check(all(g.shields) and g.launch_shield and
      g.cities == [sky.INTACT] * 4, "everything starts shielded")


def hit(g, t):
    missile(g, sky.CITY_X[t] if t >= 0 else sky.LAUNCH_X,
            sky.GROUND_Y - 30, t, 40.0)
    run(g, 1200)


hit(g, 1)
check(not g.shields[1] and g.cities[1] == sky.INTACT and
      all(g.shields[i] for i in (0, 2, 3)),
      "1st hit on a city: only its shield breaks")
hit(g, 1)
check(g.cities[1] == sky.DAMAGED and g._standing() == 4,
      "2nd hit: damaged, still standing")
hit(g, 1)
check(g.cities[1] == sky.GONE and g._standing() == 3 and
      g.state == sky.PLAY, "3rd hit: destroyed")
hit(g, 1)
check(g.cities[1] == sky.GONE, "(a hit on its rubble does nothing)")
hit(g, -1)
check(not g.launch_shield and not g.launch_damaged and g.launcher_ok,
      "1st hit on the launcher: its shield breaks")
hit(g, -1)
check(g.launch_damaged and g.launcher_ok,
      "2nd hit: damaged, it still fires")
hit(g, -1)
check(not g.launcher_ok, "3rd hit: it is out")
a = g.ammo
g.on_event(CLICK, 0)
check(g.ammo == a and not g.shots, "no firing with the launcher hit")
g.down_ms = sky.LAUNCHER_DOWN_MS          # (from the hit on)
missile(g, 10, 10)                         # (keep the wave going)
run(g, sky.LAUNCHER_DOWN_MS - 300)
g.on_event(CLICK, 0)
check(not g.launcher_ok and not g.shots, "...for %d s"
      % (sky.LAUNCHER_DOWN_MS // 1000))
run(g, 400)
g.on_event(CLICK, 0)
check(g.launcher_ok and len(g.shots) == 1 and g.ammo == a - 1,
      "then it is repaired, with the ammo it had")
g.shots = []
m = missile(g, sky.LAUNCH_X, sky.GROUND_Y - 30, -1, 40.0)
run(g, 1200)
check(not g.launcher_ok, "(hit again)")
g.missiles, g.bursts = [], []
run(g, FRAME * 2)
check(g.state == sky.WAVE_END and g.bonus == (0, 3 * sky.CITY_BONUS),
      "wave over: bonus only for the 3 cities (launcher down: no ammo "
      "bonus) %s" % (g.bonus,))
gb = new_game()
gb.cities = [sky.INTACT, sky.DAMAGED, sky.DAMAGED, sky.GONE]
gb._end_wave()
check(gb.bonus[1] == sky.CITY_BONUS + 2 * sky.DAMAGED_BONUS,
      "city bonus: %d intact, %d damaged" % (sky.CITY_BONUS,
                                             sky.DAMAGED_BONUS))
g.rung, g.spot = 2, 0
run(g, sky.WAVE_END_MS + 100)
check(g.rung == 0 and g.spot == len(g.arcs[0]) // 2,
      "each wave starts with the crosshair in the middle of the top arc")
check(g.state == sky.PLAY and g.wave == 2 and g.launcher_ok and
      g.ammo == sky.AMMO and not g.cities[1],
      "next wave: launcher repaired, ammo back, the city stays gone")
check(not g.shields[1] and not g.launch_shield and g.launch_damaged,
      "...shields and launcher damage stay for the game")

# ---- waves, splits ----
print("waves")
g = new_game()
g.wave = 10
g.to_spawn = 20
most = 0
for _ in range(int(30000 / FRAME)):
    g.update(FRAME)
    most = max(most, sum(1 for m in g.missiles))
    for m in g.missiles:
        m.split_y = None
check(most == sky.MAX_AIR and g.to_spawn > 0,
      "at most %d missiles fall at once, the rest wait" % sky.MAX_AIR)
g = new_game(False)
most = 0
while g.wave == 1 and g.state == sky.PLAY:
    g.update(FRAME)
    most = max(most, len(g.missiles))
check(most <= 4, "wave 1: at most 4 at once (%d)" % most)
g = new_game(False)
counts, speeds = [], []
for w in range(1, 10):
    counts.append(g.to_spawn)
    speeds.append(g._speed_x())
    g.to_spawn, g.missiles = 0, []
    run(g, FRAME * 2)
    run(g, sky.WAVE_END_MS + 100)
check(counts == [8, 10, 12, 14, 16, 18, 20, 20, 20],
      "missiles per wave: %s" % counts)
check(all(b > a for a, b in zip(speeds, speeds[1:])),
      "each wave faster (x%.2f by wave 9)" % speeds[-1])
g = new_game()
g.wave = sky.SPLIT_WAVE
m = missile(g, 120, 60, 0, 20.0)
m.split_y = 70
run(g, 800)
check(len(g.missiles) == 3, "a split missile becomes 3 (it + 2)")
g.wave = 2 * sky.SPLIT_WAVE
g.missiles = []
m = missile(g, 120, 60, 0, 20.0)
m.split_y = 70
run(g, 800)
check(len(g.missiles) == 4, "later waves: + 3")
g = new_game(False)
g.wave = 1
random.seed(2)
splits = 0
for _ in range(200):
    g.to_spawn, g.spawn_ms = 1, 0
    g.update(FRAME)
splits = sum(1 for m in g.missiles if m.split_y is not None)
check(splits == 0, "no splits before wave %d" % sky.SPLIT_WAVE)

# ---- bonus city, game over ----
print("game over")
g = new_game()
g.cities = [sky.GONE, sky.DAMAGED, sky.INTACT, sky.INTACT]
g.shields = [False, False, False, True]
g.score = sky.BONUS_CITY - 50
g.ammo = 10
run(g, FRAME * 2)
check(g.state == sky.WAVE_END and g.cities[0] == sky.INTACT and
      g.shields[0] and g.cities[1] == sky.DAMAGED and
      g.next_city == 2 * sky.BONUS_CITY,
      "passing %d points rebuilds a destroyed city, with a shield"
      % sky.BONUS_CITY)
g._bonus_city()
check(g.cities[1] == sky.INTACT and not g.shields[1],
      "none destroyed: a damaged one is repaired")
g._bonus_city()
check(g.shields[1], "none damaged: a shield comes back")
g = new_game()
g.cities = [sky.GONE, sky.GONE, sky.GONE, sky.DAMAGED]
g.shields = [False] * 4
g.score = 999
missile(g, sky.CITY_X[3], sky.GROUND_Y - 10, 3, 40.0)
run(g, 500)
check(g.state == sky.OVER and g.timer > 0, "the last city hit: game over "
      "(after a moment)")
g.on_event(CLICK, 0)
check(g.state == sky.OVER, "...a click can't skip it")
run(g, sky.OVER_DELAY_MS + 100)
check(g.timer <= 0 and g.new_best and
      ctx.settings.get("skyshield_best") == 999, "best score saved")
g.render(disp)
g.on_event(CLICK, 0)
check(g.state == sky.PLAY and g.score == 0 and all(g.cities) and
      all(g.shields) and g.launch_shield and not g.launch_damaged,
      "click: a new game (shields back)")

# ---- pause ----
print("pause")
g = new_game(False)
run(g, 3000)
g.on_event(LONG, 0)
check(Apps.popped == 1, "long press: back to the Games ring")
g.enter()
check(g.state == sky.PAUSED, "...the game pauses")
pos = [(m.x, m.y) for m in g.missiles]
run(g, 1000)
check(pos and pos == [(m.x, m.y) for m in g.missiles],
      "nothing moves while paused")
g.on_event(CLICK, 0)
check(g.state == sky.PLAY and not g.shots, "click resumes (without firing)")

# ---- drawing ----
print("drawing")
g = new_game()
disp = _stubs.Display()
missile(g, 60, 60, 0, 16.0)
missile(g, 180, 50, 2, 16.0)
g.render(disp)
full = disp.full
g.update(FRAME)
g.render(disp)
check(disp.full == full and 0 < disp.rects <= 4,
      "a frame pushes only the moving heads (%d rects)" % disp.rects)
n = disp.rects
g.on_event(ROTATE, 1)
g.update(FRAME)
g.render(disp)
check(disp.rects - n == 2 + 2, "moving the crosshair pushes its old and new "
      "place (+ heads)")
f0 = disp.full
g.spot = len(g.arcs[g.rung]) - 1
g.on_event(ROTATE, 1)
g.render(disp)
check(disp.full == f0 + 1, "stepping to another arc redraws (the guide "
      "dots move)")
n = disp.rects
g._kill(g.missiles[0], 0)
g.update(FRAME)
g.render(disp)
check(disp.rects - n >= 3, "a destroyed missile pushes its whole trail")
for st in (sky.READY, sky.PAUSED, sky.WAVE_END):
    g.state = st
    g._full = True
    g.render(disp)
g.state, g.timer = sky.OVER, 0
g._full = True
g.render(disp)

print("SKYSHIELD OK")
