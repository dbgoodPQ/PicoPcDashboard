"""Games sub menu (phase 7, Core Defender phase 8, Orbit OffRoad phase 10,
Round Mines phase 12a, Asteroid Ring phase 12b, Sky Shield phase 12c).
Games ring: rotate = pick, click = open, long press = back to main menu.
In a game, long press pauses it and returns to the Games ring.
Each game's code is loaded when it is first opened and freed when you go
back to the main menu (see core/lazy.py).
"""

from apps.menu import MenuApp
from core.lazy import LazyApp
from core import ui, icons

SNAKE_COLOR = ui.rgb(150, 230, 50)   # same as apps/snake.py
OFFROAD_COLOR = ui.rgb(255, 120, 40)  # same as apps/offroad/game.py
MINES_COLOR = ui.rgb(230, 60, 60)     # same as apps/mines.py
ASTEROID_COLOR = ui.rgb(170, 140, 255)  # same as apps/asteroids.py
SKY_COLOR = ui.rgb(80, 200, 255)      # same as apps/skyshield.py


class GamesApp(MenuApp):
    """The Games sub menu."""

    name = "Games"
    color = ui.GREEN
    icon = staticmethod(icons.gamepad)

    def __init__(self, ctx):
        super().__init__(ctx, [
            LazyApp(ctx, "apps.pong", "PongApp", "Pong", ui.GREEN, icons.pong),
            LazyApp(ctx, "apps.snake", "SnakeApp", "Snake", SNAKE_COLOR,
                    icons.snake),
            LazyApp(ctx, "apps.defender", "DefenderApp", "Defender", ui.ORANGE,
                    icons.defender),
            LazyApp(ctx, "apps.offroad.game", "OffRoadApp", "Orbit OffRoad",
                    OFFROAD_COLOR, icons.truck),
            LazyApp(ctx, "apps.mines", "MinesApp", "Round Mines", MINES_COLOR,
                    icons.mine),
            LazyApp(ctx, "apps.asteroids", "AsteroidsApp", "Asteroid Ring",
                    ASTEROID_COLOR, icons.rock),
            LazyApp(ctx, "apps.skyshield", "SkyShieldApp", "Sky Shield",
                    SKY_COLOR, icons.shield),
        ], root=False)
