"""Asteroid Ring: aiming, the shot limit, hits and splitting, rocks leaving
the screen, waves (more and faster rocks, an extra life), the ship hit
(shockwave, safe time), game over with the best score, pausing and
partial screen updates."""

import math
import random

import _stubs
from _stubs import check

_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
from core.settings import Settings           # noqa: E402
from core.events import CLICK, ROTATE, LONG  # noqa: E402
import apps.asteroids as ast                 # noqa: E402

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


def new_game():
    random.seed(1)
    g = ast.AsteroidsApp(ctx)
    g.on_event(CLICK, 0)
    return g


def run(g, ms):
    for _ in range(int(ms / FRAME)):
        g.update(FRAME)


def rock_at(g, deg, dist, size=0, speed=0.0):
    """A rock at (deg, dist) from the centre, moving inward at speed."""
    a = deg * math.pi / 180
    x, y = math.cos(a) * dist, math.sin(a) * dist
    r = ast.Rock(x, y, -math.cos(a) * speed, -math.sin(a) * speed, size)
    g.rocks.append(r)
    return r


# ---- start ----
print("start")
g = ast.AsteroidsApp(ctx)
g.render(disp)
check(g.state == ast.READY and not g.rocks, "starts on the title screen")
g.on_event(ROTATE, 1)
check(g.aim == 270, "rotating on the title does nothing")
g.on_event(CLICK, 0)
check(g.state == ast.PLAY and g.wave == 1 and g.lives == ast.LIVES and
      g.to_spawn == ast.FIRST_BIG and g.wave_ms > 0,
      "click starts wave 1: 2 big rocks to come, banner")
run(g, ast.WAVE_PAUSE_MS - 100)
check(not g.rocks, "no rocks while the banner shows")
run(g, 200)
check(len(g.rocks) == 1 and g.to_spawn == 1, "then the first rock comes")
r = g.rocks[0]
d0 = math.sqrt(r.x ** 2 + r.y ** 2)
check(118 < d0 <= ast.SPAWN_R, "...from the edge (%.0f px out)" % d0)
run(g, ast.SPAWN_GAP_MS)
check(len(g.rocks) == 2 and g.to_spawn == 0, "...and the next one after "
      "%d ms" % ast.SPAWN_GAP_MS)
miss = 0
for k in range(200):
    random.seed(k)
    g2 = ast.AsteroidsApp(ctx)
    g2.on_event(CLICK, 0)
    g2._spawn()
    rr = g2.rocks[-1]
    # closest approach to the centre on its straight line
    t = -(rr.x * rr.vx + rr.y * rr.vy) / (rr.vx ** 2 + rr.vy ** 2)
    cx, cy = rr.x + rr.vx * t, rr.y + rr.vy * t
    miss = max(miss, math.sqrt(cx * cx + cy * cy))
check(miss <= ast.AIM_SPREAD * 1.42,
      "rocks aim close to the ship (pass within %.0f px)" % miss)

# ---- aim and fire ----
print("aim and fire")
g = new_game()
g.on_event(ROTATE, 1)
check(g.aim == 270 + ast.AIM_STEP, "clockwise turns the ship clockwise "
      "(%d deg per click)" % ast.AIM_STEP)
g.on_event(ROTATE, -3)
check(g.aim == 270 - 2 * ast.AIM_STEP, "counter-clockwise turns it back")
g.aim = 0
for _ in range(6):
    g.on_event(CLICK, 0)
check(len(g.shots) == ast.MAX_SHOTS, "at most %d shots on screen"
      % ast.MAX_SHOTS)
s = g.shots[0]
check(s[2] > 0 and abs(s[3]) < 1e-6, "shots fly where the ship points")
g.wave_ms = 99999                  # (no rocks for now)
run(g, 1000)
check(not g.shots, "shots vanish at the edge")
g.on_event(CLICK, 0)
check(len(g.shots) == 1, "then you can fire again")

# ---- hits and splitting ----
print("hits")
g = new_game()
g.wave_ms, g.to_spawn = 99999, 0
g.aim = 0
big = rock_at(g, 0, 60, speed=10)
g.on_event(CLICK, 0)
run(g, 500)
sizes = sorted(r.size for r in g.rocks)
check(sizes == [1, 1] and g.score == ast.SIZES[0][2] and not g.shots,
      "a big rock hit: 2 medium, %d points" % g.score)
vs = [math.atan2(r.vy, r.vx) for r in g.rocks]
spread = abs((math.degrees(vs[0] - vs[1]) + 180) % 360 - 180)
check(abs(spread - 2 * ast.SPLIT_DEG) < 1, "the pieces fly apart (%.0f deg)"
      % spread)
sp = [math.sqrt(r.vx ** 2 + r.vy ** 2) for r in g.rocks]
check(all(abs(v - 1.3 * math.sqrt(big.vx ** 2 + big.vy ** 2)) < 1e-6
          for v in sp), "...faster than the big one")
g.rocks = []
g.score = 0
rock_at(g, 0, 60, size=1)
g.on_event(CLICK, 0)
run(g, 500)
check(sorted(r.size for r in g.rocks) == [2, 2] and g.score == 50,
      "a medium rock: 2 small, 50 points")
g.rocks = []
rock_at(g, 0, 60, size=2)
g.on_event(CLICK, 0)
run(g, 500)
check(not g.rocks and g.score == 150, "a small rock is gone: 100 points")
g.rocks = []
rock_at(g, 90, 60)
g.on_event(CLICK, 0)
run(g, 500)
check(len(g.rocks) == 1 and g.score == 150, "a shot that misses scores "
      "nothing")
out = ast.Rock(100, 0, 40, 0, 0)
g.rocks = [out]
run(g, 1500)
check(not g.rocks, "a rock drifting off the screen is gone")

# ---- waves ----
print("waves")
g = new_game()
speeds = []
bigs = []
for w in range(1, 9):
    bigs.append(min(ast.MAX_BIG, ast.FIRST_BIG + g.wave - 1))
    speeds.append(g._speed())
    g.rocks, g.to_spawn, g.wave_ms = [], 0, 0
    lives = g.lives
    run(g, FRAME)
    if g.wave == 6:
        check(g.lives == lives + 1, "an extra life after wave 5 (%d)"
              % g.lives)
check(bigs == [2, 3, 4, 5, 6, 6, 6, 6], "big rocks per wave: %s" % bigs)
check(all(b > a for a, b in zip(speeds, speeds[1:])),
      "each wave a little faster (%.0f -> %.0f px/s)"
      % (speeds[0], speeds[-1]))
g.wave = 60
check(g._speed() == ast.ROCK_SPEED * ast.SPEED_MAX,
      "speed tops out at x%.1f" % ast.SPEED_MAX)
g.lives = ast.MAX_LIVES
g.wave = 10
g.rocks, g.to_spawn, g.wave_ms = [], 0, 0
run(g, FRAME)
check(g.lives == ast.MAX_LIVES, "at most %d lives" % ast.MAX_LIVES)

# ---- the ship hit ----
print("ship hit")
g = new_game()
g.wave_ms, g.to_spawn = 99999, 0
near = rock_at(g, 45, ast.SHOCK_R - 5)
far = rock_at(g, 200, ast.SHOCK_R + 20)
hit = rock_at(g, 90, 20, speed=30)
run(g, 300)
check(g.lives == ast.LIVES - 1, "a rock on the ship costs a life")
check(hit not in g.rocks and near not in g.rocks and far in g.rocks and
      g.score == 0, "the shockwave clears the rocks close by (no points)")
check(g.safe_ms > 0, "the ship is safe for a moment")
rock_at(g, 0, 10)
run(g, 300)
check(g.lives == ast.LIVES - 1, "...a rock on it now does nothing")
g.rocks = []
run(g, ast.SAFE_MS)
rock_at(g, 0, 10)
run(g, 100)
check(g.lives == ast.LIVES - 2, "after the safe time it can be hit again")

# ---- game over ----
print("game over")
g = new_game()
g.wave_ms, g.to_spawn = 99999, 0
g.score = 1234
for _ in range(ast.LIVES):
    g.safe_ms = 0
    rock_at(g, 0, 10)
    run(g, 100)
check(g.state == ast.OVER and g.new_best and
      ctx.settings.get("asteroid_best") == 1234,
      "last life lost: game over, best score saved")
g.render(disp)
g.on_event(ROTATE, 1)
run(g, 1000)
check(g.state == ast.OVER, "nothing moves after the game")
g.on_event(CLICK, 0)
check(g.state == ast.PLAY and g.score == 0 and g.lives == ast.LIVES and
      g.wave == 1, "click: a new game")
g.score = 100
g.lives = 1
g.safe_ms = 0
g.wave_ms, g.to_spawn = 99999, 0
rock_at(g, 0, 10)
run(g, 100)
check(g.state == ast.OVER and not g.new_best and
      ctx.settings.get("asteroid_best") == 1234, "a lower score keeps the "
      "best")

# ---- pause ----
print("pause")
g = new_game()
run(g, 3000)
g.on_event(LONG, 0)
check(Apps.popped == 1, "long press: back to the Games ring")
g.enter()
check(g.state == ast.PAUSED, "...the game pauses")
pos = [(r.x, r.y) for r in g.rocks]
run(g, 1000)
check(pos == [(r.x, r.y) for r in g.rocks], "nothing moves while paused")
g.on_event(ROTATE, 1)
check(g.aim == 270, "no aiming while paused")
g.on_event(CLICK, 0)
check(g.state == ast.PLAY and not g.shots, "click resumes (without firing)")

# ---- drawing ----
print("drawing")
g = new_game()
disp = _stubs.Display()
g.render(disp)
full = disp.full
g.wave_ms, g.to_spawn = 0, 0
rock_at(g, 0, 80, speed=20)
rock_at(g, 180, 80, speed=20)
g._full = True
g.render(disp)
disp.rects = 0
g.update(FRAME)
g.render(disp)
check(disp.full == full + 1 and 0 < disp.rects <= 8,
      "a frame pushes only what moves (%d rects)" % disp.rects)
n = disp.rects
g.on_event(CLICK, 0)
g.update(FRAME)
g.render(disp)
check(disp.rects - n > 0, "a shot adds its own rects")
g.score += 20
g.update(FRAME)
g.render(disp)
s = g.score


class HudFb:
    """Records text drawn (the rest ignored)."""

    def __init__(self):
        self.texts = []

    def text(self, s, x, y, c):
        self.texts.append(s)

    def __getattr__(self, name):
        return lambda *a, **k: None


fb = HudFb()
g._draw_hud(fb)
check(str(s) in fb.texts, "the HUD shows the score")
for st in (ast.READY, ast.PAUSED, ast.OVER):
    g.state = st
    g._full = True
    g.render(disp)

print("ASTEROIDS OK")
