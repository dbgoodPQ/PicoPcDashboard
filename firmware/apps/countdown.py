"""Timer: a countdown. Runs in the background and brings this screen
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
from core import ui, icons, timers
from core.timers import IDLE, RUNNING, PAUSED, DONE

CX = ui.CX
CY = ui.CY
COLOR = ui.ORANGE
MAX_MIN = 99

EDIT_MIN, EDIT_SEC = 1, 2      # editing the minutes / the seconds
PAUSE_OPTIONS = ("RESUME", "RESET")


class TimerCountdown(timers.Countdown):
    """The Timer's countdown: its length is kept in the settings."""

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.total_s = settings.get("timer_s")

    def total_ms(self):
        return self.total_s * 1000

    def set_total(self, seconds):
        """Set the length (s) and remember it in the settings."""
        self.total_s = seconds
        if self.settings.get("timer_s") != seconds:
            self.settings.set("timer_s", seconds)
            self.settings.save()


class CountdownApp(App):
    """Countdown screen: set minutes and seconds, start / pause, alert at zero.
    """

    name = "Timer"
    color = COLOR
    icon = staticmethod(icons.hourglass)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.timer = TimerCountdown(ctx.settings)
        self.pause_menu = timers.PauseMenu(PAUSE_OPTIONS)
        self.editing = 0            # 0, EDIT_MIN or EDIT_SEC
        self.edit_min = 0
        self.edit_sec = 0

    def tick(self):
        if self.timer.tick():
            self.ctx.apps.bring_to_front(self)

    def status_line(self):
        timer = self.timer
        if not timer.active():
            return None
        secs = timers.seconds_left(timer.remaining_ms())
        return ("TIMER " + timers.format_duration(secs),
                COLOR if timer.running() else ui.GREY)

    def on_event(self, evt, val):
        timer = self.timer
        if evt == LONG:
            if timer.state == DONE:
                timer.reset()
            self.editing = 0            # leaving mid-edit discards the edit
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if self.editing == EDIT_MIN:
                self._turn_min(val)
            elif self.editing == EDIT_SEC:
                self.edit_sec = (self.edit_sec + val) % 60
            elif timer.state == IDLE:
                self.edit_min = timer.total_s // 60
                self.edit_sec = timer.total_s % 60
                self.editing = EDIT_MIN
                self._turn_min(val)
            elif timer.state == PAUSED:
                self.pause_menu.turn(val)
        elif evt == CLICK:
            if self.editing == EDIT_MIN:
                self.editing = EDIT_SEC
            elif self.editing == EDIT_SEC:
                timer.set_total(self.edit_min * 60 + self.edit_sec)
                self.editing = 0
            elif timer.state == IDLE:
                timer.start()
            elif timer.state == RUNNING:
                timer.pause()
                self.pause_menu.reset()
            elif timer.state == PAUSED:
                if self.pause_menu.chosen() == "RESUME":
                    timer.start()
                else:
                    timer.reset()
            elif timer.state == DONE:
                timer.reset()

    def _turn_min(self, val):
        self.edit_min = max(0, min(MAX_MIN, self.edit_min + val))

    # ---------- drawing (only when something visible changed) ----------
    def frame_key(self):
        timer = self.timer
        secs = timers.seconds_left(timer.remaining_ms())
        blink = (time.ticks_ms() // 500) & 1 if timer.state == DONE else 0
        return (timer.state, self.editing, secs, self.pause_menu.index,
                self.edit_min, self.edit_sec, timer.total_s, blink)

    def draw(self, fb):
        timer = self.timer
        if timer.state == DONE:
            self._draw_alert(fb, (time.ticks_ms() // 500) & 1)
        else:
            self._draw_timer(fb,
                             timers.seconds_left(timer.remaining_ms()))

    def _draw_timer(self, fb, secs):
        timer = self.timer
        if timer.active():
            total = timer.total_ms()
            fraction = timer.remaining_ms() / total if total else 0
            timers.draw_progress_ring(fb, fraction, COLOR,
                                      timer.state == PAUSED)
        else:
            ui.arc(fb, CX, CY, timers.RING_R, timers.RING_W, 0, 360,
                   ui.DARK, 6)
            if not self.editing:
                ui.arc(fb, CX, CY, timers.RING_R, timers.RING_W, 0, 360,
                       COLOR, 6)

        ui.text(fb, "TIMER", CX, 64, COLOR, 2)

        if self.editing:
            minutes, seconds = self.edit_min, self.edit_sec
            on_min = self.editing == EDIT_MIN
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

        ui.text(fb, timers.format_minutes(secs), CX, CY - 6, ui.WHITE, 4)
        if timer.state == IDLE:
            if timer.total_s > 0:
                ui.text(fb, "click: start", CX, 172, ui.GREY)
            else:
                ui.text(fb, "set a time", CX, 172, ui.GREY)
            ui.text(fb, "turn: edit", CX, 186, ui.GREY)
        elif timer.state == RUNNING:
            ui.text(fb, "click: pause", CX, 176, ui.GREY)
        else:
            ui.text(fb, self.pause_menu.chosen(), CX, 172, ui.YELLOW, 2)
            ui.text(fb, "turn: choose", CX, 192, ui.GREY)

    def _draw_alert(self, fb, blink):
        bg, fg = (COLOR, ui.BLACK) if blink else (ui.BLACK, COLOR)
        fb.fill(bg)
        ui.text(fb, "TIME'S UP!", CX, CY - 20, fg, 2)
        ui.text(fb, timers.format_minutes(self.timer.total_s), CX, CY + 8,
                fg, 2)
        ui.text(fb, "click: ok", CX, CY + 32, fg)
