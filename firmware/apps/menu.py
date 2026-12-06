"""Main menu: apps arranged around the ring, rotate to pick, click to open,
long press = back to the clock. An app opened from it replaces it, so its
long press also returns to the clock. Sub menus (root=False) keep the
usual stack: back from an app returns to the sub menu.
Timers running in the background (Pomodoro, Timer, Stopwatch, in the Time
sub menu) are shown on a small line in the centre of every menu, cycling
every 2 s when several are active.
"""

import gc
import time

from core.app import App
from core.lazy import unload_all
from core.events import ROTATE, CLICK, LONG
from core import ui

RING_R = 82
TIMER_CYCLE_MS = 2000


def _format_duration(secs):
    if secs >= 3600:
        return "%dh%02d" % (secs // 3600, secs // 60 % 60)
    return "%02d:%02d" % (secs // 60, secs % 60)


def timer_line(ctx):
    """(text, colour) for a timer running in the background, or None."""
    lines = []
    pomodoro = ctx.pomodoro
    if pomodoro is not None and pomodoro.active():
        secs = (pomodoro.remaining_ms() + 999) // 1000
        lines.append(("%s %s" % (pomodoro.label(), _format_duration(secs)),
                      pomodoro.color() if pomodoro.running() else ui.GREY))
    countdown = ctx.countdown
    if countdown is not None and countdown.active():
        secs = (countdown.remaining_ms() + 999) // 1000
        lines.append(("TIMER " + _format_duration(secs),
                      ui.ORANGE if countdown.running() else ui.GREY))
    stopwatch = ctx.stopwatch
    if stopwatch is not None and stopwatch.active():
        secs = stopwatch.elapsed_ms() // 1000
        lines.append(("WATCH " + _format_duration(secs),
                      ui.YELLOW if stopwatch.running() else ui.GREY))
    if not lines:
        return None
    return lines[(time.ticks_ms() // TIMER_CYCLE_MS) % len(lines)]


class MenuApp(App):
    """A ring of apps: rotate to pick, click to open. Also the base of the sub
    menus."""

    name = "Menu"

    def __init__(self, ctx, items, root=True):
        super().__init__(ctx)
        self.items = items
        self.selected = 0
        self.root = root

    def on_event(self, evt, val):
        if evt == ROTATE:
            self.selected = (self.selected + val) % len(self.items)
        elif evt == CLICK:
            item = self.items[self.selected]
            if item.available():
                load = getattr(item, "load", None)  # LazyApp: import on open
                app = load() if load else item
                if self.root:
                    self.ctx.apps.replace(app)  # its back goes to the clock
                else:
                    self.ctx.apps.push(app)
        elif evt == LONG:
            self.ctx.apps.pop()  # main menu: to the clock; sub menu: back

    def enter(self):
        if self.root:
            # back at the top level: free the code of games/tools not in use
            unload_all(self.items)
            gc.collect()

    def _timer_line(self):
        return timer_line(self.ctx)

    def frame_key(self):
        return (self.selected, tuple(item.available() for item in self.items),
                self._timer_line())

    def draw(self, fb):
        count = len(self.items)
        step = 360 / count
        for i, item in enumerate(self.items):
            x, y = ui.polar(ui.CX, ui.CY, RING_R, -90 + i * step)
            available = item.available()
            if i == self.selected:
                if available:
                    fb.ellipse(x, y, 24, 24, item.color, True)
                    if item.icon:
                        item.icon(fb, x, y, ui.BLACK, item.color)
                else:
                    fb.ellipse(x, y, 24, 24, ui.DARK, True)
                    fb.ellipse(x, y, 24, 24, ui.GREY)
                    if item.icon:
                        item.icon(fb, x, y, ui.GREY, ui.DARK)
            else:
                fb.ellipse(x, y, 18, 18, ui.DARK, True)
                if item.icon:
                    item.icon(fb, x, y,
                              item.color if available else ui.GREY, ui.DARK)

        selected_item = self.items[self.selected]
        available = selected_item.available()

        # highlight arc on the outer edge pointing at the selection
        angle = -90 + self.selected * step
        ui.arc(fb, ui.CX, ui.CY, 119, 4, angle - 18, angle + 18,
               selected_item.color if available else ui.GREY)

        name = selected_item.name
        ui.text(fb, name, ui.CX, ui.CY - 4, ui.WHITE if available else ui.GREY,
                2 if len(name) <= 7 else 1)
        ui.text(fb, "click to open" if available else "not available", ui.CX,
                ui.CY + 18, ui.GREY)
        line = self._timer_line()
        if line:
            ui.text(fb, line[0], ui.CX, ui.CY + 36, line[1])
