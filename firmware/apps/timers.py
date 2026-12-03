"""Time sub menu: Pomodoro, Stopwatch and Timer.
Time ring: rotate = pick, click = open, long press = back to main menu.
The three timers stay loaded: they keep running in the background, show on
the menus' timer line and pop up their alerts from any screen.
"""

from apps.menu import MenuApp
from core import ui, icons


class TimersApp(MenuApp):
    """The Time sub menu (the timer apps are created in main.build)."""

    name = "Time"
    color = ui.ORANGE
    icon = staticmethod(icons.clock)

    def __init__(self, ctx, timers):
        super().__init__(ctx, timers, root=False)
