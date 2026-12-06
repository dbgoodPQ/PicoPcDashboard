"""Phase 5: Countdown timer. Runs in the background and brings this screen
to the front with a blinking alert when it reaches zero.

Ready:      click = start, rotate = edit time
Edit:       rotate = minutes, click, rotate = seconds, click = set
Running:    click = pause
Paused:     rotate = choose RESUME / RESET, click = do it
Time's up:  click = dismiss (ready again with the same time)
Long press = back (timer keeps running)
"""

import time
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons

CX = ui.CX
CY = ui.CY
COLOR = ui.ORANGE
MAX_MIN = 99

READY, SET_MIN, SET_SEC, RUNNING, PAUSED, DONE = range(6)
PAUSE_OPTIONS = ("RESUME", "RESET")


class Countdown:
    """The countdown timer itself; keeps running while its screen is closed."""

    def __init__(self, settings):
        self.settings = settings
        self.total_s = settings.get("timer_s")
        self.state = READY
        self._end = 0
        self._remaining = 0

    def remaining_ms(self):
        """Time left, ms."""
        if self.state == RUNNING:
            return max(0, time.ticks_diff(self._end, time.ticks_ms()))
        if self.state == PAUSED:
            return self._remaining
        if self.state == DONE:
            return 0
        return self.total_s * 1000

    def active(self):
        """Running or paused."""
        return self.state == RUNNING or self.state == PAUSED

    def running(self):
        return self.state == RUNNING

    def start(self):
        if self.state != PAUSED:
            if self.total_s <= 0:
                return
            self._remaining = self.total_s * 1000
        self._end = time.ticks_add(time.ticks_ms(), self._remaining)
        self.state = RUNNING

    def pause(self):
        self._remaining = self.remaining_ms()
        self.state = PAUSED

    def reset(self):
        self.state = READY

    def set_total(self, seconds):
        """Set the length (s) and remember it in the settings."""
        self.total_s = seconds
        if self.settings.get("timer_s") != seconds:
            self.settings.set("timer_s", seconds)
            self.settings.save()

    def tick(self):
        """Returns True when the timer has just reached zero."""
        if (self.state == RUNNING and
                time.ticks_diff(self._end, time.ticks_ms()) <= 0):
            self.state = DONE
            return True
        return False


class CountdownApp(App):
    """Countdown screen: set minutes and seconds, start / pause, alert at zero.
    """

    name = "Timer"
    color = COLOR
    icon = staticmethod(icons.hourglass)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.timer = Countdown(ctx.settings)
        self.option = 0
        self.edit_min = 0
        self.edit_sec = 0
        self._last_key = None

    def enter(self):
        self._last_key = None  # force a full redraw

    def tick(self):
        if self.timer.tick():
            self.ctx.apps.bring_to_front(self)

    def on_event(self, evt, val):
        timer = self.timer
        if evt == LONG:
            if timer.state == DONE:
                timer.reset()
            elif timer.state == SET_MIN or timer.state == SET_SEC:
                timer.state = READY  # leaving mid-edit discards the edit
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if timer.state == READY:
                self.edit_min = timer.total_s // 60
                self.edit_sec = timer.total_s % 60
                timer.state = SET_MIN
                self._turn_min(val)
            elif timer.state == SET_MIN:
                self._turn_min(val)
            elif timer.state == SET_SEC:
                self.edit_sec = (self.edit_sec + val) % 60
            elif timer.state == PAUSED:
                self.option = (self.option + val) % len(PAUSE_OPTIONS)
        elif evt == CLICK:
            if timer.state == READY:
                timer.start()
            elif timer.state == SET_MIN:
                timer.state = SET_SEC
            elif timer.state == SET_SEC:
                timer.set_total(self.edit_min * 60 + self.edit_sec)
                timer.state = READY
            elif timer.state == RUNNING:
                timer.pause()
                self.option = 0
            elif timer.state == PAUSED:
                if PAUSE_OPTIONS[self.option] == "RESUME":
                    timer.start()
                else:
                    timer.reset()
            elif timer.state == DONE:
                timer.reset()

    def _turn_min(self, val):
        self.edit_min = max(0, min(MAX_MIN, self.edit_min + val))

    # ---------- drawing (only when something visible changed) ----------
    def render(self, display):
        timer = self.timer
        secs = (timer.remaining_ms() + 999) // 1000
        blink = (time.ticks_ms() // 500) & 1 if timer.state == DONE else 0
        key = (timer.state, secs, self.option, self.edit_min, self.edit_sec,
               timer.total_s, blink)
        if key == self._last_key:
            return
        self._last_key = key
        fb = display.fb
        fb.fill(0)
        if timer.state == DONE:
            self._draw_alert(fb, blink)
        else:
            self._draw_timer(fb, secs)
        display.show()

    def _draw_timer(self, fb, secs):
        timer = self.timer
        editing = timer.state == SET_MIN or timer.state == SET_SEC

        ui.arc(fb, CX, CY, 118, 10, 0, 360, ui.DARK, 6)
        if timer.state == RUNNING or timer.state == PAUSED:
            total = timer.total_s * 1000
            frac = timer.remaining_ms() / total if total else 0
            if frac > 0:
                ui.arc(fb, CX, CY, 118, 10, -90, -90 + 360 * frac,
                       ui.GREY if timer.state == PAUSED else COLOR)
        elif not editing:
            ui.arc(fb, CX, CY, 118, 10, 0, 360, COLOR, 6)

        ui.text(fb, "TIMER", CX, 64, COLOR, 2)

        if editing:
            minutes, seconds = self.edit_min, self.edit_sec
            on_min = timer.state == SET_MIN
            y = CY - 6
            ui.text(fb, "%02d" % minutes, CX - 48, y,
                    ui.YELLOW if on_min else ui.GREY, 4)
            ui.text(fb, ":", CX, y, ui.WHITE, 4)
            ui.text(fb, "%02d" % seconds, CX + 48, y,
                    ui.GREY if on_min else ui.YELLOW, 4)
            underline_x = CX - 48 if on_min else CX + 48
            fb.fill_rect(underline_x - 30, y + 20, 60, 3, ui.YELLOW)
            ui.text(fb, "turn: minutes" if on_min else "turn: seconds",
                    CX, 172, ui.GREY)
            ui.text(fb, "click: next" if on_min else "click: set", CX, 186,
                    ui.GREY)
            return

        ui.text(fb, "%02d:%02d" % (secs // 60, secs % 60), CX, CY - 6,
                ui.WHITE, 4)
        if timer.state == READY:
            if timer.total_s > 0:
                ui.text(fb, "click: start", CX, 172, ui.GREY)
            else:
                ui.text(fb, "set a time", CX, 172, ui.GREY)
            ui.text(fb, "turn: edit", CX, 186, ui.GREY)
        elif timer.state == RUNNING:
            ui.text(fb, "click: pause", CX, 176, ui.GREY)
        else:
            ui.text(fb, PAUSE_OPTIONS[self.option], CX, 172, ui.YELLOW, 2)
            ui.text(fb, "turn: choose", CX, 192, ui.GREY)

    def _draw_alert(self, fb, blink):
        bg, fg = (COLOR, ui.BLACK) if blink else (ui.BLACK, COLOR)
        fb.fill(bg)
        ui.text(fb, "TIME'S UP!", CX, CY - 20, fg, 2)
        total = self.timer.total_s
        ui.text(fb, "%02d:%02d" % (total // 60, total % 60), CX, CY + 8, fg, 2)
        ui.text(fb, "click: ok", CX, CY + 32, fg)
