"""Games sub menu (phase 7, Core Defender phase 8, Orbit OffRoad phase 10,
Round Mines phase 12a, Asteroid Ring phase 12b, Sky Shield phase 12c).
Games ring: rotate = pick, click = open, long press = back to main menu.
In a game, long press pauses it and returns to the Games ring.
Each game's code is loaded when it is first opened and freed when you go
back to the main menu (see core/lazy.py).
"""

from apps.menu import MenuApp
from apps import catalogue
from core.lazy import LazyApp
from core import ui, icons


class GamesApp(MenuApp):
    """The Games sub menu."""

    name = "Games"
    color = ui.GREEN
    icon = staticmethod(icons.gamepad)

    def __init__(self, ctx):
        super().__init__(ctx, [LazyApp(ctx, entry)
                               for entry in catalogue.GAMES], root=False)
