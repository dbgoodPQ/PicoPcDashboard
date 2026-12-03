"""Tools odds: the real Dice, Coin and Pick tools, driven with a fast fake
clock, give fair results. Chi-square tests (fixed seed, so they never fail
by bad luck) check that every face / side / number comes up equally often,
including Pick 1-2; that Pick stays within 1..N at both ends of its range;
and, with 2, 3 and 4 dice, that every die is fair, the first two dice are
independent and the totals follow the exact odds (7 is 1 in 6 with 2 dice,
2 is 1 in 36, ...)."""

import random

import _stubs                                # noqa: F401  (stubs)
from _stubs import check

import apps.tools as tools                   # noqa: E402
from core.events import CLICK                # noqa: E402

# chi-square value only a fair source exceeds 1 time in 1000, by degrees
# of freedom (number of outcomes - 1)
CHI2_999 = {1: 10.83, 5: 20.52, 10: 29.59, 13: 34.53, 15: 37.70,
            17: 40.79, 19: 43.82, 20: 45.31, 35: 66.62}

clk = [0]
tools._now = lambda: clk[0]
tools._since = lambda t: clk[0] - t


class Ctx:
    pass


def run_until(app, done):
    while not done():
        clk[0] += 20
        app.update(20)


def roll(dice):
    a = tools.DiceTool(Ctx())
    a.count = dice
    a.faces = [1] * dice
    a.on_event(CLICK, 0)
    run_until(a, lambda: a.roll_start is None)
    return a.faces


def flip():
    a = tools.CoinTool(Ctx())
    a.on_event(CLICK, 0)
    run_until(a, lambda: a.flip_start is None)
    return a.result


def picker(n):
    a = tools.PickTool(Ctx())
    a.n = n

    def pick():
        a.on_event(CLICK, 0)
        run_until(a, lambda: a.step is None)
        return a.value
    return pick


def fair(name, counts, odds=None):
    """Chi-square check of `counts` against `odds` (default: all equal)."""
    n = sum(counts)
    odds = odds or [1 / len(counts)] * len(counts)
    chi2 = sum((c - n * p) ** 2 / (n * p) for c, p in zip(counts, odds))
    limit = CHI2_999[len(counts) - 1]
    check(chi2 < limit, "%s: %d rounds, chi-square %.1f < %.1f" % (
        name, n, chi2, limit))


def total_odds(dice):
    """Exact chance of each total dice..6*dice."""
    ways = {0: 1}
    for _ in range(dice):
        nxt = {}
        for t, w in ways.items():
            for f in range(1, 7):
                nxt[t + f] = nxt.get(t + f, 0) + w
        ways = nxt
    return [ways[t] / 6 ** dice for t in range(dice, 6 * dice + 1)]


def merged(counts, odds, least):
    """Join the rare totals at both ends until each is expected >= least
    times (chi-square needs that)."""
    counts, odds = list(counts), list(odds)
    n = sum(counts)
    while odds[0] * n < least:
        counts[1] += counts.pop(0)
        odds[1] += odds.pop(0)
    while odds[-1] * n < least:
        counts[-2] += counts.pop()
        odds[-2] += odds.pop()
    return counts, odds


random.seed(1)

c = [0] * 6
for _ in range(6000):
    c[roll(1)[0] - 1] += 1
fair("dice", c)

c = [0, 0]
for _ in range(4000):
    c[flip()] += 1
fair("coin", c)

pick = picker(20)
c = [0] * 20
for _ in range(10000):
    c[pick() - 1] += 1
fair("pick 1-20", c)

pick = picker(2)
c = [0, 0]
for _ in range(4000):
    c[pick() - 1] += 1
fair("pick 1-2 (%d / %d)" % tuple(c), c)

for n in (2, 99):
    pick = picker(n)
    seen = {pick() for _ in range(3000)}
    check(min(seen) == 1 and max(seen) == n and seen <= set(range(1, n + 1)),
          "pick 1-%d stays in range and reaches both ends" % n)

for dice in (2, 3, 4):
    N = 7200
    faces = [[0] * 6 for _ in range(dice)]
    pairs = [0] * 36
    totals = [0] * (5 * dice + 1)
    for _ in range(N):
        r = roll(dice)
        for i, f in enumerate(r):
            faces[i][f - 1] += 1
        pairs[(r[0] - 1) * 6 + r[1] - 1] += 1
        totals[sum(r) - dice] += 1
    for i in range(dice):
        fair("%d dice: die %d" % (dice, i + 1), faces[i])
    fair("%d dice: first two independent (36 pairs)" % dice, pairs)
    odds = total_odds(dice)
    if dice == 2:
        check(abs(totals[5] / N - 1 / 6) < 0.015 and
              abs(totals[0] / N - 1 / 36) < 0.008,
              "2 dice: total 7 %.1f %% (ideal 16.7 %%), 2 %.1f %% "
              "(ideal 2.8 %%)" % (100 * totals[5] / N, 100 * totals[0] / N))
    c, o = merged(totals, odds, 5)
    fair("%d dice: totals follow the exact odds" % dice, c, o)
print("TOOLS OK")
