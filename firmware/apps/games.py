# Phase 7: Games sub menu.
# Games ring: rotate = pick, click = open, long press = back to main menu.
# In a game, long press pauses it and returns to the Games ring.

from apps.menu import MenuApp
from apps.pong import PongApp
from apps.snake import SnakeApp
from core import ui, icons


class GamesApp(MenuApp):
    name = "Games"
    color = ui.GREEN
    icon = staticmethod(icons.gamepad)

    def __init__(self, ctx):
        super().__init__(ctx, [PongApp(ctx), SnakeApp(ctx)], root=False)
