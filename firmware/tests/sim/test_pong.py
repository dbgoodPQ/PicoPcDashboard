"""Pong difficulty, played by a simulated player modelled on recorded
games (reaction 50-400 ms, knob up to 300 deg/s in 9-degree clicks, misjudging
the arrival by ~6 deg, hitting mostly with the middle of the paddle).

The simulated player places its returns differently from a real one, so
the CPU's miss rate here is scaled by REAL_PER_SIM (real / simulated, measured
on recorded games) before it is checked against CPU_MISS, the rate wanted
on each level. With the real player's own miss rates (PLAYER_MISS) each
level must be harder than the one before. The CPU must also miss more on
fast balls than on slow ones, and no level may have a sure-win shot."""

import math
import random
import sys
from math import comb

import _stubs
from _stubs import check

_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
from core.settings import Settings           # noqa: E402
from core.events import ROTATE               # noqa: E402
import apps.pong as pong                     # noqa: E402

REACT = (50, 400)     # ms before the first knob click
KNOB = 300            # deg/s while turning
JUDGE = 6             # deg: misjudged arrival (standard deviation)
AIM = 0.35            # where on the paddle (standard deviation, 1 = end)
SEEDS = (1, 2, 3)
REAL_PER_SIM = (1.5, 1.11, 1.29)    # CPU misses: recorded / simulated
CPU_MISS = (0.04, 0.05, 0.03)       # wanted CPU misses (Easy, Normal, Hard)
PLAYER_MISS = (0.03, 0.052, 0.06)   # the recorded player's misses


class Ctx:
    pass


def new_game(level):
    ctx = Ctx()
    ctx.settings = Settings(config.DEFAULT_SETTINGS)
    ctx.settings.set("pong_level", level)
    return pong.PongApp(ctx)


def play(level, shots=400, seed=1):
    """(share of the player's shots the CPU misses, share of the CPU's
    shots the player misses, the CPU's [misses, shots] on balls slower than
    FAST and on faster ones)."""
    random.seed(seed)
    g = new_game(level)
    g._serve()
    cpu_miss = cpu_ret = you_miss = you_ret = 0
    me = {}
    by_speed = [[0, 0], [0, 0]]

    def new_shot():
        me["wait"] = random.uniform(*REACT)
        me["judge"] = random.gauss(0, JUDGE)
        me["aim"] = (max(-0.95, min(0.95, random.gauss(0, AIM))) *
                     pong.PADDLE_HALF_DEG)
        me["acc"] = 0.0

    new_shot()
    up = g.ball_vel_y < 0
    while cpu_miss + cpu_ret + you_miss + you_ret < shots * 2:
        ex = g._predict_arrival_angle()
        if ex is not None and ex < 180:          # ball coming to the player
            tgt = ex - me["aim"] + me["judge"]
            if me["wait"] > 0:
                me["wait"] -= 33
            else:
                me["acc"] += KNOB * 0.033
                while (me["acc"] >= pong.PAD_STEP and
                       abs(tgt - g.player_angle) > pong.PAD_STEP / 2):
                    me["acc"] -= pong.PAD_STEP
                    g.on_event(ROTATE, 1 if tgt > g.player_angle else -1)
                if abs(tgt - g.player_angle) <= pong.PAD_STEP / 2:
                    me["acc"] = 0.0
        score = g.score[:]
        fast = g.ball_speed >= FAST
        g.update(33)
        if g.state == pong.POINT:
            if g.score[0] > score[0]:
                cpu_miss += 1
                by_speed[fast][0] += 1
                by_speed[fast][1] += 1
            you_miss += g.score[1] > score[1]
            g.score = [0, 0]
            g._serve()
            up = g.ball_vel_y < 0
            new_shot()
            continue
        now_up = g.ball_vel_y < 0
        if up and not now_up:                    # CPU sent it back
            cpu_ret += 1
            by_speed[fast][1] += 1
            new_shot()
        elif now_up and not up:
            you_ret += 1
        up = now_up
    return (cpu_miss / max(1, cpu_miss + cpu_ret),
            you_miss / max(1, you_miss + you_ret), by_speed)


def game_win(cpu_miss, you_miss):
    """Chance to win a game (first to WIN_SCORE points): a point is won
    when the CPU misses before the player does."""
    p = cpu_miss / (cpu_miss + you_miss - cpu_miss * you_miss)
    n = pong.WIN_SCORE
    return sum(comb(n - 1 + k, k) * p ** n * (1 - p) ** k for k in range(n))


def edge_shot_miss(level, a, off, tries=20):
    """The player returns from ring angle `a` with paddle offset `off`
    (-1..1, an edge = the shortest, widest shots); the CPU waits where the
    level makes it wait. Share of these shots the CPU misses."""
    miss = 0
    for seed in range(tries):
        random.seed(seed)
        g = new_game(level)
        g._serve()
        rad = a * pong.D2R
        g.ball_x = g.ball_y = 0.0            # ball on its way to angle a
        g.ball_vel_x, g.ball_vel_y = math.cos(rad), math.sin(rad)
        g.cpu_angle = g.cpu_target_angle = g._cpu_home_angle()
        g.player_angle = a - off * pong.PADDLE_HALF_DEG
        r = pong.R_HIT + 0.1
        g.ball_x, g.ball_y = r * math.cos(rad), r * math.sin(rad)
        g.ball_speed = (pong.LEVELS[level][pong.BALL_START_SPEED] +
                        pong.LEVELS[level][pong.BALL_MAX_SPEED]) / 2
        g._ball_at_ring(r * r)               # the player's hit
        for _ in range(200):
            g.update(20)
            if g.ball_missed or g.ball_vel_y > 0:
                break
        miss += g.ball_missed
    return miss / tries


FAST = 200            # px/s
rates = []
by_speed = []
for lv in range(3):
    r = [play(lv, seed=s) for s in SEEDS]
    rates.append((sum(x[0] for x in r) / len(r),
                  sum(x[1] for x in r) / len(r)))
    n = [[sum(x[2][k][j] for x in r) for j in (0, 1)] for k in (0, 1)]
    by_speed.append([m / max(1, k) for m, k in n])
worst = [max(edge_shot_miss(lv, a, off) for a in (20, 40, 140, 160)
             for off in (-1, 1)) for lv in range(3)]
real = [rates[i][0] * REAL_PER_SIM[i] for i in range(3)]
win = [game_win(real[i], PLAYER_MISS[i]) for i in range(3)]
for i, name in enumerate(pong.LEVEL_NAMES):
    print("  %-6s CPU misses %4.1f%% (sim %4.1f%%), the recorded player "
          "%4.1f%%: wins %2.0f%% of games" % (
              name, 100 * real[i], 100 * rates[i][0],
              100 * PLAYER_MISS[i], 100 * win[i]))
check(all(abs(real[i] - CPU_MISS[i]) < 0.012 for i in range(3)),
      "CPU misses: Easy ~4 %, Normal ~5 %, Hard ~3 %")
check(win[0] > win[1] > win[2] > 0.1,
      "each level is harder than the one before (and beatable)")
check(all(f > s for s, f in by_speed),
      "the CPU misses more on fast balls (slow / fast: %s)" % ", ".join(
          "%.1f%% / %.1f%%" % (100 * s, 100 * f) for s, f in by_speed))
check(max(worst) < 0.5, "no sure-win shot from the ends of your half "
      "(worst missed: %s)" % ", ".join("%.0f%%" % (100 * w) for w in worst))
print("PONG OK")
sys.exit(0)
