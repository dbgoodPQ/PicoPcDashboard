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
import apps.asteroids as asteroids           # noqa: E402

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


def new_game():
    random.seed(1)
    game = asteroids.AsteroidsApp(ctx)
    game.on_event(CLICK, 0)
    return game


def run(game, ms):
    for _ in range(int(ms / FRAME)):
        game.update(FRAME)


def rock_at(game, deg, dist, size=0, speed=0.0):
    """A rock at (deg, dist) from the centre, moving inward at speed."""
    angle = deg * math.pi / 180
    x, y = math.cos(angle) * dist, math.sin(angle) * dist
    rock = asteroids.Rock(x, y, -math.cos(angle) * speed,
                          -math.sin(angle) * speed, size)
    game.rocks.append(rock)
    return rock


# ---- start ----
print("start")
game = asteroids.AsteroidsApp(ctx)
game.render(display)
check(game.state == asteroids.READY and not game.rocks,
      "starts on the title screen")
game.on_event(ROTATE, 1)
check(game.aim == 270, "rotating on the title does nothing")
game.on_event(CLICK, 0)
check(game.state == asteroids.PLAY and game.wave == 1 and
      game.lives == asteroids.LIVES and
      game.to_spawn == asteroids.FIRST_BIG and game.wave_ms > 0,
      "click starts wave 1: 2 big rocks to come, banner")
run(game, asteroids.WAVE_PAUSE_MS - 100)
check(not game.rocks, "no rocks while the banner shows")
run(game, 200)
check(len(game.rocks) == 1 and game.to_spawn == 1, "then the first rock comes")
rock = game.rocks[0]
start_dist = math.sqrt(rock.x ** 2 + rock.y ** 2)
check(118 < start_dist <= asteroids.SPAWN_R,
      "...from the edge (%.0f px out)" % start_dist)
run(game, asteroids.SPAWN_GAP_MS)
check(len(game.rocks) == 2 and game.to_spawn == 0, "...and the next one after "
      "%d ms" % asteroids.SPAWN_GAP_MS)
miss = 0
for seed in range(200):
    random.seed(seed)
    probe = asteroids.AsteroidsApp(ctx)
    probe.on_event(CLICK, 0)
    probe._spawn()
    rock = probe.rocks[-1]
    # closest approach to the centre on its straight line
    time_to_closest = (-(rock.x * rock.vel_x + rock.y * rock.vel_y) /
                       (rock.vel_x ** 2 + rock.vel_y ** 2))
    closest_x = rock.x + rock.vel_x * time_to_closest
    closest_y = rock.y + rock.vel_y * time_to_closest
    miss = max(miss, math.sqrt(closest_x * closest_x + closest_y * closest_y))
check(miss <= asteroids.AIM_SPREAD * 1.42,
      "rocks aim close to the ship (pass within %.0f px)" % miss)

# ---- aim and fire ----
print("aim and fire")
game = new_game()
game.on_event(ROTATE, 1)
check(game.aim == 270 + asteroids.AIM_STEP,
      "clockwise turns the ship clockwise "
      "(%d deg per click)" % asteroids.AIM_STEP)
game.on_event(ROTATE, -3)
check(game.aim == 270 - 2 * asteroids.AIM_STEP,
      "counter-clockwise turns it back")
game.aim = 0
for _ in range(6):
    game.on_event(CLICK, 0)
check(len(game.shots) == asteroids.MAX_SHOTS, "at most %d shots on screen"
      % asteroids.MAX_SHOTS)
shot = game.shots[0]
check(shot[2] > 0 and abs(shot[3]) < 1e-6, "shots fly where the ship points")
game.wave_ms = 99999                  # (no rocks for now)
run(game, 1000)
check(not game.shots, "shots vanish at the edge")
game.on_event(CLICK, 0)
check(len(game.shots) == 1, "then you can fire again")

# ---- hits and splitting ----
print("hits")
game = new_game()
game.wave_ms, game.to_spawn = 99999, 0
game.aim = 0
big = rock_at(game, 0, 60, speed=10)
game.on_event(CLICK, 0)
run(game, 500)
sizes = sorted(rock.size for rock in game.rocks)
check(sizes == [1, 1] and game.score == asteroids.SIZES[0][2] and
      not game.shots,
      "a big rock hit: 2 medium, %d points" % game.score)
headings = [math.atan2(rock.vel_y, rock.vel_x) for rock in game.rocks]
spread = abs((math.degrees(headings[0] - headings[1]) + 180) % 360 - 180)
check(abs(spread - 2 * asteroids.SPLIT_DEG) < 1,
      "the pieces fly apart (%.0f deg)" % spread)
piece_speeds = [math.sqrt(rock.vel_x ** 2 + rock.vel_y ** 2)
                for rock in game.rocks]
check(all(abs(speed - 1.3 * math.sqrt(big.vel_x ** 2 + big.vel_y ** 2)) < 1e-6
          for speed in piece_speeds), "...faster than the big one")
game.rocks = []
game.score = 0
rock_at(game, 0, 60, size=1)
game.on_event(CLICK, 0)
run(game, 500)
check(sorted(rock.size for rock in game.rocks) == [2, 2] and game.score == 50,
      "a medium rock: 2 small, 50 points")
game.rocks = []
rock_at(game, 0, 60, size=2)
game.on_event(CLICK, 0)
run(game, 500)
check(not game.rocks and game.score == 150, "a small rock is gone: 100 points")
game.rocks = []
rock_at(game, 90, 60)
game.on_event(CLICK, 0)
run(game, 500)
check(len(game.rocks) == 1 and game.score == 150, "a shot that misses scores "
      "nothing")
out = asteroids.Rock(100, 0, 40, 0, 0)
game.rocks = [out]
run(game, 1500)
check(not game.rocks, "a rock drifting off the screen is gone")

# ---- waves ----
print("waves")
game = new_game()
speeds = []
bigs = []
for wave in range(1, 9):
    bigs.append(min(asteroids.MAX_BIG, asteroids.FIRST_BIG + game.wave - 1))
    speeds.append(game._rock_speed())
    game.rocks, game.to_spawn, game.wave_ms = [], 0, 0
    lives = game.lives
    run(game, FRAME)
    if game.wave == 6:
        check(game.lives == lives + 1, "an extra life after wave 5 (%d)"
              % game.lives)
check(bigs == [2, 3, 4, 5, 6, 6, 6, 6], "big rocks per wave: %s" % bigs)
check(all(faster > slower for slower, faster in zip(speeds, speeds[1:])),
      "each wave a little faster (%.0f -> %.0f px/s)"
      % (speeds[0], speeds[-1]))
game.wave = 60
check(game._rock_speed() == asteroids.ROCK_SPEED * asteroids.SPEED_MAX,
      "speed tops out at x%.1f" % asteroids.SPEED_MAX)
game.lives = asteroids.MAX_LIVES
game.wave = 10
game.rocks, game.to_spawn, game.wave_ms = [], 0, 0
run(game, FRAME)
check(game.lives == asteroids.MAX_LIVES,
      "at most %d lives" % asteroids.MAX_LIVES)

# ---- the ship hit ----
print("ship hit")
game = new_game()
game.wave_ms, game.to_spawn = 99999, 0
near = rock_at(game, 45, asteroids.SHOCK_R - 5)
far = rock_at(game, 200, asteroids.SHOCK_R + 20)
hit = rock_at(game, 90, 20, speed=30)
run(game, 300)
check(game.lives == asteroids.LIVES - 1, "a rock on the ship costs a life")
check(hit not in game.rocks and near not in game.rocks and
      far in game.rocks and game.score == 0,
      "the shockwave clears the rocks close by (no points)")
check(game.safe_ms > 0, "the ship is safe for a moment")
rock_at(game, 0, 10)
run(game, 300)
check(game.lives == asteroids.LIVES - 1, "...a rock on it now does nothing")
game.rocks = []
run(game, asteroids.SAFE_MS)
rock_at(game, 0, 10)
run(game, 100)
check(game.lives == asteroids.LIVES - 2,
      "after the safe time it can be hit again")

# ---- game over ----
print("game over")
game = new_game()
game.wave_ms, game.to_spawn = 99999, 0
game.score = 1234
for _ in range(asteroids.LIVES):
    game.safe_ms = 0
    rock_at(game, 0, 10)
    run(game, 100)
check(game.state == asteroids.OVER and game.new_best and
      ctx.settings.get("asteroid_best") == 1234,
      "last life lost: game over, best score saved")
game.render(display)
game.on_event(ROTATE, 1)
run(game, 1000)
check(game.state == asteroids.OVER, "nothing moves after the game")
game.on_event(CLICK, 0)
check(game.state == asteroids.PLAY and game.score == 0 and
      game.lives == asteroids.LIVES and game.wave == 1, "click: a new game")
game.score = 100
game.lives = 1
game.safe_ms = 0
game.wave_ms, game.to_spawn = 99999, 0
rock_at(game, 0, 10)
run(game, 100)
check(game.state == asteroids.OVER and not game.new_best and
      ctx.settings.get("asteroid_best") == 1234, "a lower score keeps the "
      "best")

# ---- pause ----
print("pause")
game = new_game()
run(game, 3000)
game.on_event(LONG, 0)
check(Apps.popped == 1, "long press: back to the Games ring")
game.enter()
check(game.state == asteroids.PAUSED, "...the game pauses")
pos = [(rock.x, rock.y) for rock in game.rocks]
run(game, 1000)
check(pos == [(rock.x, rock.y) for rock in game.rocks],
      "nothing moves while paused")
game.on_event(ROTATE, 1)
check(game.aim == 270, "no aiming while paused")
game.on_event(CLICK, 0)
check(game.state == asteroids.PLAY and not game.shots,
      "click resumes (without firing)")

# ---- drawing ----
print("drawing")
game = new_game()
display = _stubs.Display()
game.render(display)
full = display.full
game.wave_ms, game.to_spawn = 0, 0
rock_at(game, 0, 80, speed=20)
rock_at(game, 180, 80, speed=20)
game._needs_full_redraw = True
game.render(display)
display.rects = 0
game.update(FRAME)
game.render(display)
check(display.full == full + 1 and 0 < display.rects <= 8,
      "a frame pushes only what moves (%d rects)" % display.rects)
rects_before = display.rects
game.on_event(CLICK, 0)
game.update(FRAME)
game.render(display)
check(display.rects - rects_before > 0, "a shot adds its own rects")
game.score += 20
game.update(FRAME)
game.render(display)
score = game.score


class HudFb:
    """Records text drawn (the rest ignored)."""

    def __init__(self):
        self.texts = []

    def text(self, string, x, y, color):
        self.texts.append(string)

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


fb = HudFb()
game._draw_hud(fb)
check(str(score) in fb.texts, "the HUD shows the score")
for state in (asteroids.READY, asteroids.PAUSED, asteroids.OVER):
    game.state = state
    game._needs_full_redraw = True
    game.render(display)

print("ASTEROIDS OK")
