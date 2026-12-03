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
PAUSE_OPTS = ("RESUME", "RESET")

CC_Y = CY + 26          # hundredths line (partial updates every frame)
CC_RECT = (CX - 28, CC_Y - 9, 56, 18)


class Stopwatch:
    """The stopwatch itself; keeps running while its screen is closed."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.state = IDLE
        self._acc = 0
        self._start = 0

    def elapsed_ms(self):
        """Time measured so far, ms."""
        if self.state == RUNNING:
            return self._acc + time.ticks_diff(time.ticks_ms(), self._start)
        return self._acc

    def start(self):
        self._start = time.ticks_ms()
        self.state = RUNNING

    def pause(self):
        self._acc = self.elapsed_ms()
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
        self.sw = Stopwatch()
        self.opt = 0
        self._last_key = None

    def enter(self):
        self._last_key = None  # force a full redraw

    def on_event(self, evt, val):
        sw = self.sw
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if sw.state == PAUSED:
                self.opt = (self.opt + val) % len(PAUSE_OPTS)
        elif evt == CLICK:
            if sw.state == RUNNING:
                sw.pause()
                self.opt = 0
            elif sw.state == PAUSED and PAUSE_OPTS[self.opt] == "RESET":
                sw.reset()
            else:
                sw.start()

    # ---------- drawing ----------
    def render(self, display):
        sw = self.sw
        ms = sw.elapsed_ms()
        secs = ms // 1000
        key = (sw.state, self.opt, secs)
        fb = display.fb
        if key != self._last_key:
            self._last_key = key
            fb.fill(0)
            self._draw(fb, ms)
            display.show()
        elif sw.state == RUNNING and secs < 3600:
            # only the hundredths changed: redraw and push just that strip
            x, y, w, h = CC_RECT
            fb.fill_rect(x, y, w, h, 0)
            self._draw_cc(fb, ms)
            display.show_rect(x, y, w, h)

    def _draw_cc(self, fb, ms):
        ui.text(fb, ".%02d" % (ms % 1000 // 10), CX, CC_Y, ui.WHITE, 2)

    def _draw(self, fb, ms):
        sw = self.sw
        secs = ms // 1000
        col = ui.GREY if sw.state == PAUSED else COLOR

        # ring fills once per minute
        ui.arc(fb, CX, CY, 118, 10, 0, 360, ui.DARK, 6)
        s = secs % 60
        if s:
            ui.arc(fb, CX, CY, 118, 10, -90, -90 + 6 * s, col)

        ui.text(fb, "STOPWATCH", CX, 64, COLOR, 2)
        if secs < 3600:
            ui.text(fb, "%02d:%02d" % (secs // 60, s), CX, CY - 6, ui.WHITE, 4)
            self._draw_cc(fb, ms)
        else:
            h = secs // 3600
            ui.text(fb, "%d:%02d:%02d" % (h, secs // 60 % 60, s), CX, CY,
                    ui.WHITE, 3)

        if sw.state == IDLE:
            ui.text(fb, "click: start", CX, 176, ui.GREY)
        elif sw.state == RUNNING:
            ui.text(fb, "click: pause", CX, 176, ui.GREY)
        else:
            ui.text(fb, PAUSE_OPTS[self.opt], CX, 172, ui.YELLOW, 2)
            ui.text(fb, "turn: choose", CX, 192, ui.GREY)
