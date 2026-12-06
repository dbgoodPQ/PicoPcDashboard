"""Game session contract (core.game), for every game through the real
AppManager and knob events: start a game, cover it with another screen and
come back: PAUSED; turning does nothing; click: back in the same state;
long press on PAUSED: leave (OffRoad: back to the planet list).
Run: python firmware/tests/sim/test_game_session.py
"""

import _stubs
from _stubs import check

_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
from core.settings import Settings           # noqa: E402
from core.app import AppManager, App         # noqa: E402
from core.events import CLICK, ROTATE, LONG  # noqa: E402
from core.game import PAUSED                 # noqa: E402

GAMES = (
    ("apps.snake", "SnakeApp", 1),
    ("apps.pong", "PongApp", 1),
    ("apps.defender", "DefenderApp", 1),
    ("apps.asteroids", "AsteroidsApp", 1),
    ("apps.skyshield", "SkyShieldApp", 1),
    ("apps.mines", "MinesApp", 1),
    ("apps.offroad.game", "OffRoadApp", 2),    # planet, then difficulty
)


class Ctx:
    pass


class Screen(App):
    pass


display = _stubs.Display()


def ev(ctx, evt, val=0):
    ctx.apps.on_event(evt, val)
    ctx.apps.update(16)
    ctx.apps.render(display)


for module_name, class_name, start_clicks in GAMES:
    print(class_name)
    ctx = Ctx()
    ctx.settings = Settings(config.DEFAULT_SETTINGS)
    ctx.apply_settings = lambda: None
    ctx.apps = AppManager()
    ctx.apps.push(Screen(ctx))
    module = __import__(module_name, None, None, (class_name,))
    game = getattr(module, class_name)(ctx)
    ctx.apps.push(game)
    ctx.apps.render(display)
    for _ in range(start_clicks):
        ev(ctx, CLICK)
    live = game.state
    check(live in game.LIVE_STATES, "a click starts the game")

    ctx.apps.push(Screen(ctx))                 # e.g. a timer alert
    ctx.apps.pop()
    check(game.state == PAUSED, "covered and back: PAUSED")
    ev(ctx, ROTATE, 3)
    ev(ctx, ROTATE, -5)
    check(game.state == PAUSED, "turning the knob does nothing")
    ev(ctx, CLICK)
    check(game.state == live, "click: back in the same state")

    ctx.apps.push(Screen(ctx))
    ctx.apps.pop()
    ev(ctx, LONG)
    if class_name == "OffRoadApp":
        check(ctx.apps.top is game and game.state == module.TITLE,
              "long press on PAUSED: back to the planet list")
    else:
        check(ctx.apps.top is not game, "long press on PAUSED: leave")

print("all games follow the game session contract")
