"""Core Defender logic: a good player clears levels, an idle player loses,
clearing a level wins back a life (up to 3), and a paddle swung onto
the ball at the last moment still bounces it
(the "ball passes through the paddle" bug from phase 8).
Run: python firmware/tests/sim/test_defender.py
"""

import math
import random

import _stubs
from _stubs import check

import apps.defender as defender          # noqa: E402
from core.events import CLICK, ROTATE   # noqa: E402


class Settings:
    def __init__(self):
        self.d = {"defender_best": 0}

    def get(self, k):
        return self.d[k]

    def set(self, k, v):
        self.d[k] = v

    def save(self):
        pass


class Apps:
    def pop(self):
        pass


class Ctx:
    def __init__(self):
        self.settings = Settings()
        self.apps = Apps()


def play(aim, max_level=7, max_frames=200000):
    g = defender.DefenderApp(Ctx())
    d = _stubs.Display()
    g.render(d)
    g.on_event(CLICK, 0)
    frames = 0
    while (frames < max_frames and g.state != defender.OVER and
           g.level <= max_level):
        if g.state == defender.SERVE:
            g.on_event(CLICK, 0)
        if g.state == defender.PLAY and aim:
            g.pad = (math.degrees(math.atan2(g.by, g.bx)) % 360 +
                     random.uniform(-15, 15))
        g.update(33)
        g.render(d)
        frames += 1
    return g


random.seed(2)
print("good player")
g = play(aim=True)
check(g.level > 3, "clears several levels (reached %d, score %d)"
      % (g.level, g.score))

print("idle player")
g = play(aim=False)
check(g.state == defender.OVER, "loses all lives (score %d)" % g.score)
check(g.ctx.settings.get("defender_best") == g.score, "best score saved")

print("late swing")
g = defender.DefenderApp(Ctx())
g.on_event(CLICK, 0)
g.on_event(CLICK, 0)
g.pad = 130.0                       # 40 degrees away from the ball
g.bx, g.by, g.vx, g.vy = 0.0, 45.0, 0.0, -120.0
bounced = False
for f in range(30):
    if f == 3:
        g.on_event(ROTATE, -3)      # swing onto the ball (130 -> 82)
    g.update(33)
    if g.state != defender.PLAY:
        break
    if g.vy > 0:
        bounced = True
        break
check(bounced, "paddle swung in late still bounces the ball")
print("lives")
g = defender.DefenderApp(Ctx())
g.on_event(CLICK, 0)
for lives, want in ((1, 2), (3, 3)):
    g.lives = lives
    g.state, g._timer = defender.CLEAR, 1
    g.update(33)
    check(g.lives == want and g.state == defender.SERVE,
          "level cleared with %d lives: %d lives next level" % (lives, want))
print("DEFENDER OK")
