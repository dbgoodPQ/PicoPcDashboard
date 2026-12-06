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
import apps.skyshield as skyshield           # noqa: E402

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
display = _stubs.Display()


def new_game(quiet=True):
    """A game in play; quiet: no missiles coming by themselves."""
    random.seed(1)
    game = skyshield.SkyShieldApp(ctx)
    game.on_event(CLICK, 0)
    if quiet:
        game.to_spawn = 0
    return game


def run(game, chain):
    for _ in range(int(chain / FRAME)):
        game.update(FRAME)


def add_missile(game, x, y, target=0, speed=0.0):
    target_x, target_y = game._target_xy(target)
    missile = skyshield.Missile(x, y, target_x, target_y, max(speed, 1e-3),
                                target)
    if not speed:
        missile.vel_x = missile.vel_y = 0.0
    game.missiles.append(missile)
    return missile


# ---- start, crosshair ----
print("start")
game = skyshield.SkyShieldApp(ctx)
game.render(display)
check(game.state == skyshield.READY, "starts on the title screen")
game.on_event(CLICK, 0)
check(game.state == skyshield.PLAY and game.wave == 1 and
      game.ammo == skyshield.AMMO and
      all(game.cities) and game.to_spawn == skyshield.FIRST_MISSILES,
      "click starts wave 1: %d missiles, %d interceptors, 4 cities"
      % (game.to_spawn, game.ammo))
arcs = game.arcs
check(len(arcs) == len(skyshield.ARCS) and all(len(arc) >= 5 for arc in arcs),
      "%d arcs of %s spots" % (len(arcs), [len(arc) for arc in arcs]))
check(all(left[0] < right[0]
          for arc in arcs for left, right in zip(arc, arc[1:])),
      "each arc runs left to right")
gaps = [((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        for arc in arcs for (x0, y0), (x1, y1) in zip(arc, arc[1:])]
check(all(7 <= gap <= 13 for gap in gaps),
      "about %d px per click (%.0f-%.0f)" % (skyshield.ARC_GAP, min(gaps),
                                             max(gaps)))
spots = [spot for arc in arcs for spot in arc]
check(all((x - 120) ** 2 + (y - 120) ** 2 <= skyshield.SKY_R ** 2 and
          y <= skyshield.ARC_LOW for x, y in spots),
      "every spot is on screen, above the ground")
top = min(y for _, y in spots)
low = max(y for _, y in arcs[-1])
check(top < 60 and low > skyshield.GROUND_Y - 25,
      "the arcs reach from high in the sky (%d) down to just above the "
      "cities (%d)" % (top, low))
check(game.arc_index == 0 and abs(game._crosshair()[0] - skyshield.CX) <= 6,
      "the crosshair starts at the top of the biggest arc")
x, _ = game._crosshair()
game.on_event(ROTATE, 1)
check(game._crosshair()[0] > x and game.arc_index == 0,
      "clockwise: right along it")
game.spot = len(arcs[0]) - 1
game.on_event(ROTATE, 1)
check(game.arc_index == 1 and game.spot == len(arcs[1]) // 2,
      "past the right end: down to the middle of the next arc")
game.spot = len(arcs[1]) - 1
game.on_event(ROTATE, 1)
check(game.arc_index == 2 and game.spot == len(arcs[2]) // 2,
      "...the same from the next arc's right end")
x, _ = game._crosshair()
game.on_event(ROTATE, -1)
check(game.arc_index == 2 and game._crosshair()[0] < x,
      "counter-clockwise: left along the arc")
game.spot = 0
game.on_event(ROTATE, -1)
check(game.arc_index == 3 and game.spot == len(arcs[3]) // 2,
      "past the left end: down to the middle of the next arc")
spot_i = game.spot
game.on_event(ROTATE, 1)
check(game.arc_index == 3 and game.spot == spot_i + 1,
      "clockwise on the lowest arc: right")
game.spot = 0
game.on_event(ROTATE, -1)
check(game.arc_index == 0 and game.spot == len(arcs[0]) // 2,
      "past an end of the lowest arc: back to the middle of the top arc")
game.arc_index, game.spot = 3, len(arcs[3]) - 1
game.on_event(ROTATE, 1)
check(game.arc_index == 0 and game.spot == len(arcs[0]) // 2,
      "...on both sides")
for arc_i in range(4):
    for spot_i in range(len(arcs[arc_i]) - 1):
        game.arc_index, game.spot = arc_i, spot_i
        x, _ = game._crosshair()
        game.on_event(ROTATE, 1)
        if not (game.arc_index == arc_i and game._crosshair()[0] > x):
            break
    else:
        continue
    break
check(arc_i == 3 and spot_i == len(arcs[3]) - 2,
      "clockwise moves right on every arc")
spot_count = sum(len(a) for a in arcs)
seen = {(0, len(arcs[0]) // 2)}
todo = list(seen)
while todo:
    position = todo.pop()
    for step in (1, -1):
        game.arc_index, game.spot = position
        game.on_event(ROTATE, step)
        if (game.arc_index, game.spot) not in seen:
            seen.add((game.arc_index, game.spot))
            todo.append((game.arc_index, game.spot))
all_spots = {(arc_i, spot_i)
             for arc_i in range(4) for spot_i in range(len(arcs[arc_i]))}
check(len(seen) == spot_count and seen == all_spots,
      "every spot can be reached (%d)"
      % len(seen))
random.seed(3)
target_game = new_game()
picks = [target_game._pick_target() for _ in range(2000)]
launcher_share = picks.count(-1) / len(picks)
check(0.09 < launcher_share < 0.16 and
      all(picks.count(city) > 300 for city in range(4)),
      "missiles go for the cities, the launcher now and then (%.0f%%)"
      % (launcher_share * 100))
target_game.cities = [skyshield.GONE] * 4
check(target_game._pick_target() == -1, "no city left: the launcher")

# ---- interceptors and bursts ----
print("interceptors")
game = new_game()
game.on_event(CLICK, 0)
check(len(game.shots) == 1 and game.ammo == skyshield.AMMO - 1,
      "click fires one")
shot = game.shots[0]
dist = math.sqrt((shot.target_x - shot.x) ** 2 + (shot.target_y - shot.y) ** 2)
run(game, dist / skyshield.SHOT_SPEED * 1000 - 100)
check(len(game.shots) == 1 and not game.bursts, "it flies to the crosshair")
run(game, 200)
check(not game.shots and len(game.bursts) == 1 and
      abs(game.bursts[0].x - shot.target_x) < 0.01, "...and bursts there")
burst = game.bursts[0]
burst.age = 0.0
radii = []
while not burst.done():
    radii.append(burst.radius())
    burst.age += 0.025
check(max(radii) == skyshield.BURST[0] and radii[0] < 2 and radii[-1] < 2,
      "the burst grows to %d px and shrinks away" % skyshield.BURST[0])
game = new_game()
game.missiles = [add_missile(game, 10, 10)]          # (keep the wave going)
burst = skyshield.Burst(80, 90, skyshield.BURST, 0)
burst.age = sum(skyshield.BURST[1:]) - 0.01
burst.drawn_r = 1.5
game.bursts = [burst]
game._dirty = []
run(game, FRAME)
check(not game.bursts and any(x <= 76 and y <= 86 and x + w >= 84 and
                              y + h >= 94 for x, y, w, h in game._dirty),
      "a finished burst clears what it drew last (no dot left)")
game = new_game()
for _ in range(5):
    game.on_event(CLICK, 0)
check(len(game.shots) == skyshield.MAX_LIVE and
      game.ammo == skyshield.AMMO - skyshield.MAX_LIVE,
      "at most %d in the air" % skyshield.MAX_LIVE)
game.missiles = [add_missile(game, 10, 10)]          # (keep the wave going)
run(game, 3000)
check(not game.shots and not game.bursts, "...they burst and fade")
game.ammo = 1
game.on_event(CLICK, 0)
game.on_event(CLICK, 0)
check(game.ammo == 0 and len(game.shots) == 1, "no more shots without ammo")

# ---- hits and chains ----
print("hits")
game = new_game()
first = add_missile(game, 120, 60)
game.bursts.append(skyshield.Burst(120, 60, skyshield.BURST, 0))
run(game, 300)
check(first not in game.missiles and game.score == skyshield.POINTS,
      "a missile in a burst is destroyed: %d points" % game.score)
check(any(burst.chain == 1 for burst in game.bursts), "...and bursts itself")
game = new_game()
chain = [add_missile(game, x, 60) for x in (136, 146, 156, 185)]
game.bursts.append(skyshield.Burst(117, 60, skyshield.BURST, 0))
run(game, 1500)
check(len(game.missiles) == 1 and game.score == 25 + 50 + 75,
      "a chain: each link scores more (25 + 50 + 75), the far one is "
      "missed (score %d)" % game.score)
ground_burst = skyshield.Burst(0, 0, skyshield.GROUND_BURST, 0, False)
check(not ground_burst.harmful, "ground explosions don't destroy missiles")

# ---- cities and launcher ----
print("cities")
game = new_game()
check(all(game.shields) and game.launcher_shield and
      game.cities == [skyshield.INTACT] * 4, "everything starts shielded")


def hit(game, target):
    x = skyshield.CITY_X[target] if target >= 0 else skyshield.LAUNCH_X
    add_missile(game, x, skyshield.GROUND_Y - 30, target, 40.0)
    run(game, 1200)


hit(game, 1)
check(not game.shields[1] and game.cities[1] == skyshield.INTACT and
      all(game.shields[i] for i in (0, 2, 3)),
      "1st hit on a city: only its shield breaks")
hit(game, 1)
check(game.cities[1] == skyshield.DAMAGED and game._standing() == 4,
      "2nd hit: damaged, still standing")
hit(game, 1)
check(game.cities[1] == skyshield.GONE and game._standing() == 3 and
      game.state == skyshield.PLAY, "3rd hit: destroyed")
hit(game, 1)
check(game.cities[1] == skyshield.GONE, "(a hit on its rubble does nothing)")
hit(game, -1)
check(not game.launcher_shield and not game.launcher_damaged and
      game.launcher_ok,
      "1st hit on the launcher: its shield breaks")
hit(game, -1)
check(game.launcher_damaged and game.launcher_ok,
      "2nd hit: damaged, it still fires")
hit(game, -1)
check(not game.launcher_ok, "3rd hit: it is out")
ammo_before = game.ammo
game.on_event(CLICK, 0)
check(game.ammo == ammo_before and not game.shots,
      "no firing with the launcher hit")
game.down_ms = skyshield.LAUNCHER_DOWN_MS          # (from the hit on)
add_missile(game, 10, 10)                         # (keep the wave going)
run(game, skyshield.LAUNCHER_DOWN_MS - 300)
game.on_event(CLICK, 0)
check(not game.launcher_ok and not game.shots, "...for %d s"
      % (skyshield.LAUNCHER_DOWN_MS // 1000))
run(game, 400)
game.on_event(CLICK, 0)
check(game.launcher_ok and len(game.shots) == 1 and
      game.ammo == ammo_before - 1,
      "then it is repaired, with the ammo it had")
game.shots = []
missile = add_missile(game, skyshield.LAUNCH_X, skyshield.GROUND_Y - 30, -1,
                      40.0)
run(game, 1200)
check(not game.launcher_ok, "(hit again)")
game.missiles, game.bursts = [], []
run(game, FRAME * 2)
check(game.state == skyshield.WAVE_END and
      game.bonus == (0, 3 * skyshield.CITY_BONUS),
      "wave over: bonus only for the 3 cities (launcher down: no ammo "
      "bonus) %s" % (game.bonus,))
bonus_game = new_game()
bonus_game.cities = [skyshield.INTACT, skyshield.DAMAGED, skyshield.DAMAGED,
                     skyshield.GONE]
bonus_game._end_wave()
check(bonus_game.bonus[1] ==
      skyshield.CITY_BONUS + 2 * skyshield.DAMAGED_BONUS,
      "city bonus: %d intact, %d damaged" % (skyshield.CITY_BONUS,
                                             skyshield.DAMAGED_BONUS))
game.arc_index, game.spot = 2, 0
run(game, skyshield.WAVE_END_MS + 100)
check(game.arc_index == 0 and game.spot == len(game.arcs[0]) // 2,
      "each wave starts with the crosshair in the middle of the top arc")
check(game.state == skyshield.PLAY and game.wave == 2 and game.launcher_ok and
      game.ammo == skyshield.AMMO and not game.cities[1],
      "next wave: launcher repaired, ammo back, the city stays gone")
check(not game.shields[1] and not game.launcher_shield and
      game.launcher_damaged,
      "...shields and launcher damage stay for the game")

# ---- waves, splits ----
print("waves")
game = new_game()
game.wave = 10
game.to_spawn = 20
most = 0
for _ in range(int(30000 / FRAME)):
    game.update(FRAME)
    most = max(most, sum(1 for missile in game.missiles))
    for missile in game.missiles:
        missile.split_y = None
check(most == skyshield.MAX_AIR and game.to_spawn > 0,
      "at most %d missiles fall at once, the rest wait" % skyshield.MAX_AIR)
game = new_game(False)
most = 0
while game.wave == 1 and game.state == skyshield.PLAY:
    game.update(FRAME)
    most = max(most, len(game.missiles))
check(most <= 4, "wave 1: at most 4 at once (%d)" % most)
game = new_game(False)
counts, speeds = [], []
for wave in range(1, 10):
    counts.append(game.to_spawn)
    speeds.append(game._speed_factor())
    game.to_spawn, game.missiles = 0, []
    run(game, FRAME * 2)
    run(game, skyshield.WAVE_END_MS + 100)
check(counts == [8, 10, 12, 14, 16, 18, 20, 20, 20],
      "missiles per wave: %s" % counts)
check(all(faster > slower for slower, faster in zip(speeds, speeds[1:])),
      "each wave faster (x%.2f by wave 9)" % speeds[-1])
game = new_game()
game.wave = skyshield.SPLIT_WAVE
missile = add_missile(game, 120, 60, 0, 20.0)
missile.split_y = 70
run(game, 800)
check(len(game.missiles) == 3, "a split missile becomes 3 (it + 2)")
game.wave = 2 * skyshield.SPLIT_WAVE
game.missiles = []
missile = add_missile(game, 120, 60, 0, 20.0)
missile.split_y = 70
run(game, 800)
check(len(game.missiles) == 4, "later waves: + 3")
game = new_game(False)
game.wave = 1
random.seed(2)
splits = 0
for _ in range(200):
    game.to_spawn, game.spawn_ms = 1, 0
    game.update(FRAME)
splits = sum(1 for missile in game.missiles if missile.split_y is not None)
check(splits == 0, "no splits before wave %d" % skyshield.SPLIT_WAVE)

# ---- bonus city, game over ----
print("game over")
game = new_game()
game.cities = [skyshield.GONE, skyshield.DAMAGED, skyshield.INTACT,
               skyshield.INTACT]
game.shields = [False, False, False, True]
game.score = skyshield.BONUS_CITY - 50
game.ammo = 10
run(game, FRAME * 2)
check(game.state == skyshield.WAVE_END and
      game.cities[0] == skyshield.INTACT and
      game.shields[0] and game.cities[1] == skyshield.DAMAGED and
      game.next_city == 2 * skyshield.BONUS_CITY,
      "passing %d points rebuilds a destroyed city, with a shield"
      % skyshield.BONUS_CITY)
game._bonus_city()
check(game.cities[1] == skyshield.INTACT and not game.shields[1],
      "none destroyed: a damaged one is repaired")
game._bonus_city()
check(game.shields[1], "none damaged: a shield comes back")
game = new_game()
game.cities = [skyshield.GONE, skyshield.GONE, skyshield.GONE,
               skyshield.DAMAGED]
game.shields = [False] * 4
game.score = 999
add_missile(game, skyshield.CITY_X[3], skyshield.GROUND_Y - 10, 3, 40.0)
run(game, 500)
check(game.state == skyshield.OVER and game.timer > 0,
      "the last city hit: game over "
      "(after a moment)")
game.on_event(CLICK, 0)
check(game.state == skyshield.OVER, "...a click can't skip it")
run(game, skyshield.OVER_DELAY_MS + 100)
check(game.timer <= 0 and game.new_best and
      ctx.settings.get("skyshield_best") == 999, "best score saved")
game.render(display)
game.on_event(CLICK, 0)
check(game.state == skyshield.PLAY and game.score == 0 and all(game.cities) and
      all(game.shields) and game.launcher_shield and not game.launcher_damaged,
      "click: a new game (shields back)")

# ---- pause ----
print("pause")
game = new_game(False)
run(game, 3000)
game.on_event(LONG, 0)
check(Apps.popped == 1, "long press: back to the Games ring")
game.enter()
check(game.state == skyshield.PAUSED, "...the game pauses")
pos = [(missile.x, missile.y) for missile in game.missiles]
run(game, 1000)
check(pos and pos == [(missile.x, missile.y) for missile in game.missiles],
      "nothing moves while paused")
game.on_event(CLICK, 0)
check(game.state == skyshield.PLAY and not game.shots,
      "click resumes (without firing)")

# ---- drawing ----
print("drawing")
game = new_game()
display = _stubs.Display()
add_missile(game, 60, 60, 0, 16.0)
add_missile(game, 180, 50, 2, 16.0)
game.render(display)
full = display.full
game.update(FRAME)
game.render(display)
check(display.full == full and 0 < display.rects <= 4,
      "a frame pushes only the moving heads (%d rects)" % display.rects)
rects_before = display.rects
game.on_event(ROTATE, 1)
game.update(FRAME)
game.render(display)
check(display.rects - rects_before == 2 + 2,
      "moving the crosshair pushes its old and new "
      "place (+ heads)")
full_before = display.full
game.spot = len(game.arcs[game.arc_index]) - 1
game.on_event(ROTATE, 1)
game.render(display)
check(display.full == full_before + 1,
      "stepping to another arc redraws (the guide "
      "dots move)")
rects_before = display.rects
game._destroy_missile(game.missiles[0], 0)
game.update(FRAME)
game.render(display)
check(display.rects - rects_before >= 3,
      "a destroyed missile pushes its whole trail")
for state in (skyshield.READY, skyshield.PAUSED, skyshield.WAVE_END):
    game.state = state
    game._needs_full_redraw = True
    game.render(display)
game.state, game.timer = skyshield.OVER, 0
game._needs_full_redraw = True
game.render(display)

print("SKYSHIELD OK")
