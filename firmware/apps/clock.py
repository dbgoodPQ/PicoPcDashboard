"""Clock: the home screen (bottom of the app stack, shown at boot).

A digital 24-hour face: HH:MM, the seconds under it, then the date. A timer
running in the background shows on a line below. Click = main menu; apps
opened from the main menu come back here.
"""

import gc

from core.app import App
from core.events import CLICK
from core.lazy import unload_all
from core.rtc import DAYS, MONTHS, weekday
from core import ui
from apps.menu import timer_line

TIME_Y = 96
SEC_Y = 136
DATE_Y = 166
TIMER_Y = 194
HINT_Y = 52


class ClockApp(App):
    """Full-screen clock; click opens the main menu."""

    name = "Clock"
    color = ui.WHITE

    def __init__(self, ctx, menu):
        super().__init__(ctx)
        self.menu = menu

    def enter(self):
        # home again: free the code of games / tools not in use
        unload_all(self.menu.items)
        gc.collect()

    def on_event(self, evt, val):
        if evt == CLICK:
            self.ctx.apps.push(self.menu)

    def frame_key(self):
        return (self.ctx.clock.now(), timer_line(self.ctx),
                self.ctx.clock.hint())

    def draw(self, fb):
        year, month, day, hour, minute, second = self.ctx.clock.now()
        ui.text(fb, "%02d:%02d" % (hour, minute), ui.CX, TIME_Y, ui.WHITE, 5)
        ui.text(fb, "%02d" % second, ui.CX, SEC_Y, ui.GREY, 2)
        date_text = "%s %s %d" % (DAYS[weekday(year, month, day)],
                                  MONTHS[month - 1], day)
        ui.text(fb, date_text, ui.CX, DATE_Y, ui.CYAN, 2)
        line = timer_line(self.ctx)
        if line:
            ui.text(fb, line[0], ui.CX, TIMER_Y, line[1])
        hint = self.ctx.clock.hint()
        if hint:
            ui.text(fb, hint, ui.CX, HINT_Y, ui.ORANGE)
