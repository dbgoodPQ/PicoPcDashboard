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

clock_ms = [0]
tools._now = lambda: clock_ms[0]
tools._since = lambda start: clock_ms[0] - start


class Ctx:
    pass


def run_until(app, done):
    while not done():
        clock_ms[0] += 20
        app.update(20)


def roll(dice):
    app = tools.DiceTool(Ctx())
    app.count = dice
    app.faces = [1] * dice
    app.on_event(CLICK, 0)
    run_until(app, lambda: app.roll_start is None)
    return app.faces


def flip():
    app = tools.CoinTool(Ctx())
    app.on_event(CLICK, 0)
    run_until(app, lambda: app.flip_start is None)
    return app.result


def picker(maximum):
    app = tools.PickTool(Ctx())
    app.maximum = maximum

    def pick():
        app.on_event(CLICK, 0)
        run_until(app, lambda: app.step is None)
        return app.value
    return pick


def fair(name, counts, odds=None):
    """Chi-square check of `counts` against `odds` (default: all equal)."""
    total = sum(counts)
    odds = odds or [1 / len(counts)] * len(counts)
    chi2 = sum((count - total * prob) ** 2 / (total * prob)
               for count, prob in zip(counts, odds))
    limit = CHI2_999[len(counts) - 1]
    check(chi2 < limit, "%s: %d rounds, chi-square %.1f < %.1f" % (
        name, total, chi2, limit))


def total_odds(dice):
    """Exact chance of each total dice..6*dice."""
    ways = {0: 1}
    for _ in range(dice):
        next_ways = {}
        for total, count in ways.items():
            for face in range(1, 7):
                next_ways[total + face] = (next_ways.get(total + face, 0) +
                                           count)
        ways = next_ways
    return [ways[total] / 6 ** dice for total in range(dice, 6 * dice + 1)]


def merged(counts, odds, least):
    """Join the rare totals at both ends until each is expected >= least
    times (chi-square needs that)."""
    counts, odds = list(counts), list(odds)
    total = sum(counts)
    while odds[0] * total < least:
        counts[1] += counts.pop(0)
        odds[1] += odds.pop(0)
    while odds[-1] * total < least:
        counts[-2] += counts.pop()
        odds[-2] += odds.pop()
    return counts, odds


random.seed(1)

counts = [0] * 6
for _ in range(6000):
    counts[roll(1)[0] - 1] += 1
fair("dice", counts)

counts = [0, 0]
for _ in range(4000):
    counts[flip()] += 1
fair("coin", counts)

pick = picker(20)
counts = [0] * 20
for _ in range(10000):
    counts[pick() - 1] += 1
fair("pick 1-20", counts)

pick = picker(2)
counts = [0, 0]
for _ in range(4000):
    counts[pick() - 1] += 1
fair("pick 1-2 (%d / %d)" % tuple(counts), counts)

for maximum in (2, 99):
    pick = picker(maximum)
    seen = {pick() for _ in range(3000)}
    check(min(seen) == 1 and max(seen) == maximum and
          seen <= set(range(1, maximum + 1)),
          "pick 1-%d stays in range and reaches both ends" % maximum)

for dice in (2, 3, 4):
    ROLLS = 7200
    faces = [[0] * 6 for _ in range(dice)]
    pairs = [0] * 36
    totals = [0] * (5 * dice + 1)
    for _ in range(ROLLS):
        rolled = roll(dice)
        for i, face in enumerate(rolled):
            faces[i][face - 1] += 1
        pairs[(rolled[0] - 1) * 6 + rolled[1] - 1] += 1
        totals[sum(rolled) - dice] += 1
    for i in range(dice):
        fair("%d dice: die %d" % (dice, i + 1), faces[i])
    fair("%d dice: first two independent (36 pairs)" % dice, pairs)
    odds = total_odds(dice)
    if dice == 2:
        check(abs(totals[5] / ROLLS - 1 / 6) < 0.015 and
              abs(totals[0] / ROLLS - 1 / 36) < 0.008,
              "2 dice: total 7 %.1f %% (ideal 16.7 %%), 2 %.1f %% "
              "(ideal 2.8 %%)" % (100 * totals[5] / ROLLS,
                                  100 * totals[0] / ROLLS))
    counts, merged_odds = merged(totals, odds, 5)
    fair("%d dice: totals follow the exact odds" % dice, counts, merged_odds)
print("TOOLS OK")
