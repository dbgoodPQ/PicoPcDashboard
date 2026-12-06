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
        self.data = {"defender_best": 0}

    def get(self, key):
        return self.data[key]

    def set(self, key, value):
        self.data[key] = value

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
    game = defender.DefenderApp(Ctx())
    display = _stubs.Display()
    game.render(display)
    game.on_event(CLICK, 0)
    frames = 0
    while (frames < max_frames and game.state != defender.OVER and
           game.level <= max_level):
        if game.state == defender.SERVE:
            game.on_event(CLICK, 0)
        if game.state == defender.PLAY and aim:
            ball_angle = math.degrees(math.atan2(game.ball_y, game.ball_x))
            game.paddle_angle = (ball_angle % 360 +
                                 random.uniform(-15, 15))
        game.update(33)
        game.render(display)
        frames += 1
    return game


random.seed(2)
print("good player")
game = play(aim=True)
check(game.level > 3, "clears several levels (reached %d, score %d)"
      % (game.level, game.score))

print("idle player")
game = play(aim=False)
check(game.state == defender.OVER, "loses all lives (score %d)" % game.score)
check(game.ctx.settings.get("defender_best") == game.score, "best score saved")

print("late swing")
game = defender.DefenderApp(Ctx())
game.on_event(CLICK, 0)
game.on_event(CLICK, 0)
game.paddle_angle = 130.0               # 40 degrees away from the ball
game.ball_x, game.ball_y = 0.0, 45.0
game.ball_vel_x, game.ball_vel_y = 0.0, -120.0
bounced = False
for frame in range(30):
    if frame == 3:
        game.on_event(ROTATE, -3)      # swing onto the ball (130 -> 82)
    game.update(33)
    if game.state != defender.PLAY:
        break
    if game.ball_vel_y > 0:
        bounced = True
        break
check(bounced, "paddle swung in late still bounces the ball")
print("lives")
game = defender.DefenderApp(Ctx())
game.on_event(CLICK, 0)
for lives, want in ((1, 2), (3, 3)):
    game.lives = lives
    game.state, game._state_timer = defender.CLEAR, 1
    game.update(33)
    check(game.lives == want and game.state == defender.SERVE,
          "level cleared with %d lives: %d lives next level" % (lives, want))
print("DEFENDER OK")
