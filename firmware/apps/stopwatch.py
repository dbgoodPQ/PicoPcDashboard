"""Phase 5: Stopwatch. Keeps running in the background.

Stopped/Running: click = start / pause
Paused:          rotate = choose RESUME / RESET, click = do it
Long press = back (stopwatch keeps running)
"""

import time
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons

CX = ui.CX
CY = ui.CY
COLOR = ui.YELLOW

IDLE, RUNNING, PAUSED = range(3)
PAUSE_OPTIONS = ("RESUME", "RESET")

HUNDREDTHS_Y = CY + 26          # hundredths line (partial updates every frame)
HUNDREDTHS_RECT = (CX - 28, HUNDREDTHS_Y - 9, 56, 18)


class Stopwatch:
    """The stopwatch itself; keeps running while its screen is closed."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.state = IDLE
        self._banked_ms = 0
        self._started_at = 0

    def elapsed_ms(self):
        """Time measured so far, ms."""
        if self.state == RUNNING:
            running_ms = time.ticks_diff(time.ticks_ms(), self._started_at)
            return self._banked_ms + running_ms
        return self._banked_ms

    def start(self):
        self._started_at = time.ticks_ms()
        self.state = RUNNING

    def pause(self):
        self._banked_ms = self.elapsed_ms()
        self.state = PAUSED

    def active(self):
        """Running or paused (not at zero)."""
        return self.state != IDLE

    def running(self):
        return self.state == RUNNING


class StopwatchApp(App):
    """Stopwatch screen: click = start / pause, long click = reset."""

    name = "Stopwatch"
    color = COLOR
    icon = staticmethod(icons.stopwatch)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.stopwatch = Stopwatch()
        self.option = 0
        self._last_key = None

    def enter(self):
        self._last_key = None  # force a full redraw

    def on_event(self, evt, val):
        stopwatch = self.stopwatch
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if stopwatch.state == PAUSED:
                self.option = (self.option + val) % len(PAUSE_OPTIONS)
        elif evt == CLICK:
            if stopwatch.state == RUNNING:
                stopwatch.pause()
                self.option = 0
            elif (stopwatch.state == PAUSED and
                  PAUSE_OPTIONS[self.option] == "RESET"):
                stopwatch.reset()
            else:
                stopwatch.start()

    # ---------- drawing ----------
    def render(self, display):
        stopwatch = self.stopwatch
        ms = stopwatch.elapsed_ms()
        secs = ms // 1000
        key = (stopwatch.state, self.option, secs)
        fb = display.fb
        if key != self._last_key:
            self._last_key = key
            fb.fill(0)
            self._draw_screen(fb, ms)
            display.show()
        elif stopwatch.state == RUNNING and secs < 3600:
            # only the hundredths changed: redraw and push just that strip
            x, y, w, h = HUNDREDTHS_RECT
            fb.fill_rect(x, y, w, h, 0)
            self._draw_hundredths(fb, ms)
            display.show_rect(x, y, w, h)

    def _draw_hundredths(self, fb, ms):
        ui.text(fb, ".%02d" % (ms % 1000 // 10), CX, HUNDREDTHS_Y, ui.WHITE, 2)

    def _draw_screen(self, fb, ms):
        stopwatch = self.stopwatch
        secs = ms // 1000
        color = ui.GREY if stopwatch.state == PAUSED else COLOR

        # ring fills once per minute
        ui.arc(fb, CX, CY, 118, 10, 0, 360, ui.DARK, 6)
        second = secs % 60
        if second:
            ui.arc(fb, CX, CY, 118, 10, -90, -90 + 6 * second, color)

        ui.text(fb, "STOPWATCH", CX, 64, COLOR, 2)
        if secs < 3600:
            ui.text(fb, "%02d:%02d" % (secs // 60, second), CX, CY - 6,
                    ui.WHITE, 4)
            self._draw_hundredths(fb, ms)
        else:
            hours = secs // 3600
            ui.text(fb, "%d:%02d:%02d" % (hours, secs // 60 % 60, second),
                    CX, CY, ui.WHITE, 3)

        if stopwatch.state == IDLE:
            ui.text(fb, "click: start", CX, 176, ui.GREY)
        elif stopwatch.state == RUNNING:
            ui.text(fb, "click: pause", CX, 176, ui.GREY)
        else:
            ui.text(fb, PAUSE_OPTIONS[self.option], CX, 172, ui.YELLOW, 2)
            ui.text(fb, "turn: choose", CX, 192, ui.GREY)
