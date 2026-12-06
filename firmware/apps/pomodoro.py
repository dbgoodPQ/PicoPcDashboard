"""Phase 3: Pomodoro timer.

Focus -> break -> focus ... with a long break after N focus sessions.
The timer runs in the background (tick() is called every loop) and brings
this screen to the front with a blinking alert when a phase ends.

Ready:   rotate = choose START / SETUP, click = do it
Setup:   the Settings screen with the Pomodoro items (long press = back)
Running: click = pause
Paused:  rotate = choose RESUME / SKIP / RESET, click = do it
Alert:   click = start next phase (or dismiss, if auto-start is on)
Long press anywhere = back (timer keeps running)
"""

import sys
import time
import config
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons

MINUTE_MS = getattr(config, "POMO_MINUTE_MS", 60_000)

FOCUS, BREAK, LONG_BREAK = 0, 1, 2
PHASE_NAMES = ("FOCUS", "BREAK", "LONG BREAK")
PHASE_KEYS = ("pomo_focus", "pomo_short", "pomo_long")
PHASE_COLORS = (ui.RED, ui.GREEN, ui.CYAN)

IDLE, RUNNING, PAUSED, DONE = range(4)
PAUSE_OPTIONS = ("RESUME", "SKIP", "RESET")
ALERT_AUTO_MS = 6000  # alert shown this long when the next phase auto-starts

CX = ui.CX
CY = ui.CY


class PomodoroTimer:
    """Focus / break sessions; keeps running while its screen is closed."""

    def __init__(self, settings):
        self.settings = settings
        self.reset()

    def reset(self):
        """Back to the first focus session, stopped."""
        self.phase = FOCUS
        self.done_focus = 0
        self.state = IDLE
        self._remaining = 0
        self._end = 0
        self.finished = FOCUS     # phase that just ended (for the alert)
        self.alert_until = None

    # ----- queries -----
    def minutes(self):
        """Length of the current session, minutes."""
        return max(1, self.settings.get(PHASE_KEYS[self.phase]))

    def total_ms(self):
        """Length of the current session, ms."""
        return self.minutes() * MINUTE_MS

    def remaining_ms(self):
        """Time left in the current session, ms."""
        if self.state == RUNNING:
            return max(0, time.ticks_diff(self._end, time.ticks_ms()))
        if self.state == PAUSED:
            return self._remaining
        return self.total_ms()

    def active(self):
        """Running or paused."""
        return self.state == RUNNING or self.state == PAUSED

    def running(self):
        return self.state == RUNNING

    def alerting(self):
        """A session has just ended and the alert is showing."""
        return self.state == DONE or self.alert_until is not None

    def color(self):
        """Colour of the current phase."""
        return PHASE_COLORS[self.phase]

    def label(self):
        """FOCUS or BREAK."""
        return "FOCUS" if self.phase == FOCUS else "BREAK"

    # ----- actions -----
    def start(self):
        if self.state == PAUSED:
            duration_ms = self._remaining
        else:
            duration_ms = self.total_ms()
        self._end = time.ticks_add(time.ticks_ms(), duration_ms)
        self.state = RUNNING

    def pause(self):
        self._remaining = self.remaining_ms()
        self.state = PAUSED

    def skip(self):
        """End the current session now and go to the next one."""
        self._advance(False)
        self.state = IDLE

    def _advance(self, completed):
        if self.phase == FOCUS:
            if completed:
                self.done_focus += 1
            rounds = self.settings.get("pomo_rounds")
            self.phase = LONG_BREAK if self.done_focus >= rounds else BREAK
        else:
            if self.phase == LONG_BREAK:
                self.done_focus = 0
            self.phase = FOCUS

    def tick(self):
        """Call every loop. Returns True when a phase has just ended."""
        now = time.ticks_ms()
        if (self.alert_until is not None and
                time.ticks_diff(self.alert_until, now) <= 0):
            self.alert_until = None
        if self.state == RUNNING and time.ticks_diff(self._end, now) <= 0:
            self.finished = self.phase
            self._advance(True)
            if self.settings.get("pomo_auto"):
                self.start()
                self.alert_until = time.ticks_add(now, ALERT_AUTO_MS)
            else:
                self.state = DONE
            return True
        return False


class PomodoroApp(App):
    """Pomodoro screen: start / pause, skip, change the session length."""

    name = "Pomodoro"
    color = ui.RED
    icon = staticmethod(icons.tomato)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.timer = PomodoroTimer(ctx.settings)
        self.option = 0
        self.choice = 0        # ready screen: 0 START, 1 SETUP
        self._setup_open = False    # the SETUP page was opened
        self._last_key = None

    def enter(self):
        self._last_key = None  # force a full redraw
        self.choice = 0
        if self._setup_open:        # back from SETUP: free the settings screen
            self._setup_open = False
            sys.modules.pop("apps.settings_app", None)
            apps = sys.modules.get("apps")
            if apps is not None and hasattr(apps, "settings_app"):
                try:
                    delattr(apps, "settings_app")
                except (AttributeError, TypeError):
                    pass

    def _open_setup(self):
        from apps.settings_app import SettingsApp, POMO_ITEMS
        self._setup_open = True
        self.ctx.apps.push(SettingsApp(self.ctx, POMO_ITEMS, "POMODORO"))

    def tick(self):
        if self.timer.tick():
            self.ctx.apps.bring_to_front(self)

    def on_event(self, evt, val):
        timer = self.timer
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if timer.state == IDLE:
                self.choice = (self.choice + val) % 2
            elif timer.state == PAUSED:
                self.option = (self.option + val) % len(PAUSE_OPTIONS)
        elif evt == CLICK:
            if timer.alert_until is not None:
                timer.alert_until = None  # dismiss auto-start alert
            elif timer.state == IDLE and self.choice == 1:
                self._open_setup()
            elif timer.state == IDLE or timer.state == DONE:
                timer.start()
            elif timer.state == RUNNING:
                timer.pause()
                self.option = 0
            elif timer.state == PAUSED:
                chosen = PAUSE_OPTIONS[self.option]
                if chosen == "RESUME":
                    timer.start()
                elif chosen == "SKIP":
                    timer.skip()
                else:
                    timer.reset()

    # ---------- drawing (only when something visible changed) ----------
    def render(self, display):
        timer = self.timer
        secs = (timer.remaining_ms() + 999) // 1000
        alert = timer.alerting()
        blink = (time.ticks_ms() // 500) & 1 if alert else 0
        key = (timer.state, timer.phase, secs, self.option, alert, blink,
               timer.done_focus, timer.minutes(),
               self.ctx.settings.get("pomo_rounds"), self.choice)
        if key == self._last_key:
            return
        self._last_key = key
        fb = display.fb
        fb.fill(0)
        if alert:
            self._draw_alert(fb, blink)
        else:
            self._draw_timer(fb, secs)
        display.show()

    def _draw_timer(self, fb, secs):
        timer = self.timer
        color = timer.color()
        total = timer.total_ms()
        frac = timer.remaining_ms() / total if total else 0
        ui.arc(fb, CX, CY, 118, 10, 0, 360, ui.DARK, 6)
        if frac > 0:
            ui.arc(fb, CX, CY, 118, 10, -90, -90 + 360 * frac,
                   ui.GREY if timer.state == PAUSED else color)

        ui.text(fb, PHASE_NAMES[timer.phase], CX, 64, color, 2)
        ui.text(fb, "%02d:%02d" % (secs // 60, secs % 60), CX, CY - 4,
                ui.WHITE, 4)

        rounds = self.ctx.settings.get("pomo_rounds")
        x0 = CX - (rounds - 1) * 7
        for i in range(rounds):
            if i < timer.done_focus:
                fb.ellipse(x0 + i * 14, 148, 4, 4, ui.RED, True)
            else:
                fb.ellipse(x0 + i * 14, 148, 4, 4, ui.GREY, False)

        if timer.state == IDLE:
            for i, word in enumerate(("START", "SETUP")):
                ui.text(fb, word, CX - 44 + 88 * i, 176,
                        ui.YELLOW if i == self.choice else ui.GREY, 2)
            ui.text(fb, "turn: choose", CX, 198, ui.GREY)
        elif timer.state == RUNNING:
            ui.text(fb, "click: pause", CX, 176, ui.GREY)
        elif timer.state == PAUSED:
            ui.text(fb, PAUSE_OPTIONS[self.option], CX, 176, ui.YELLOW, 2)
            ui.text(fb, "turn: choose", CX, 196, ui.GREY)

    def _draw_alert(self, fb, blink):
        timer = self.timer
        color = PHASE_COLORS[timer.finished]
        bg, fg = (color, ui.BLACK) if blink else (ui.BLACK, color)
        fb.fill(bg)
        title = "FOCUS DONE!" if timer.finished == FOCUS else "BREAK OVER!"
        ui.text(fb, title, CX, CY - 28, fg, 2)
        next_text = "%s %d min" % (PHASE_NAMES[timer.phase], timer.minutes())
        if timer.state == DONE:
            ui.text(fb, "next: " + next_text, CX, CY + 6, fg)
            ui.text(fb, "click: start", CX, CY + 22, fg)
        else:
            ui.text(fb, next_text + " started", CX, CY + 6, fg)
            ui.text(fb, "click: ok", CX, CY + 22, fg)
