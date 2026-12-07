"""Settings: rotate = pick item, click = edit/confirm, rotate while editing
= change value, long press = back (saves).
The same screen with POMO_ITEMS is the Pomodoro SETUP page.
"Set time" opens the Set time screen (apps.settime).
"Screen off" steps through SAVER_MIN (0 = Never).
"Scores" shows every game's record in turn (core.scores) and resets them
all: click, turn to YES, click.
"""

import time

from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, scores
from core.lazy import forget
from apps.catalogue import SETTINGS

# (label, key, kind, min, max, step, choices-or-format)
ITEMS = (
    ("Set time", None, "clock", 0, 0, 0, None),
    ("Knob dir", "enc_reverse", "bool", 0, 1, 1, ("Normal", "Reversed")),
    ("Screen off", "saver_min", "pick", 0, 0, 1, None),
    ("Scores", None, "reset", 0, 1, 1, ("NO", "YES")),
)
POMO_ITEMS = (
    ("Focus", "pomo_focus", "int", 5, 60, 5, "%d min"),
    ("Break", "pomo_short", "int", 1, 15, 1, "%d min"),
    ("Long break", "pomo_long", "int", 5, 30, 5, "%d min"),
    ("Long after", "pomo_rounds", "int", 2, 6, 1, "%d focus"),
    ("Auto next", "pomo_auto", "bool", 0, 1, 1, ("Off", "On")),
)
SAVER_MIN = (5, 10, 15, 30, 0)     # minutes; 0 = never
SCORE_CYCLE_MS = 2000     # Scores row: each record shows this long


class SettingsApp(App):
    """Settings screen: pick an item, click to edit, long press saves."""

    name = SETTINGS.name
    color = SETTINGS.color
    icon = staticmethod(SETTINGS.icon)

    def __init__(self, ctx, items=ITEMS, title="SETTINGS"):
        super().__init__(ctx)
        self.items = items
        self.title = title
        self.selected = 0
        self.editing = False
        self.confirm = 0   # reset item: 0 = NO, 1 = YES

    def enter(self):
        self.editing = False
        self.confirm = 0
        forget("apps.settime")          # back from Set time: free it

    def exit(self):
        self.ctx.settings.save()

    def on_event(self, evt, val):
        label, key, kind, lo, hi, step, choices = self.items[self.selected]
        settings = self.ctx.settings
        if evt == ROTATE:
            if not self.editing:
                self.selected = (self.selected + val) % len(self.items)
            elif kind == "reset":
                self.confirm = (self.confirm + val) % 2
            elif kind == "bool":
                settings.set(key, not settings.get(key))
                self.ctx.apply_settings()
            elif kind == "pick":
                value = settings.get(key)
                index = SAVER_MIN.index(value) if value in SAVER_MIN else 0
                settings.set(key, SAVER_MIN[(index + val) % len(SAVER_MIN)])
            else:
                value = settings.get(key) + val * step
                settings.set(key, max(lo, min(hi, value)))
                self.ctx.apply_settings()
        elif evt == CLICK and kind == "clock":
            from apps.settime import SetTimeApp
            self.ctx.apps.push(SetTimeApp(self.ctx))
        elif evt == CLICK:
            self.editing = not self.editing
            if kind == "reset":
                if not self.editing and self.confirm:
                    scores.reset_all(settings)
                self.confirm = 0
            elif not self.editing:
                settings.save()
        elif evt == LONG:
            self.ctx.apps.pop()

    def frame_key(self):
        key, kind = self.items[self.selected][1:3]
        if kind == "clock":
            value = self.ctx.clock.now()[:5]
        else:
            value = self.ctx.settings.get(key) if key else self._scores()
        return (self.selected, self.editing, self.confirm, value)

    def _scores(self):
        """The record shown now: each one in turn, SCORE_CYCLE_MS apiece."""
        lines = scores.summary(self.ctx.settings)
        if not lines:
            return "none yet"
        return lines[(time.ticks_ms() // SCORE_CYCLE_MS) % len(lines)]

    def draw(self, fb):
        label, key, kind, lo, hi, step, choices = self.items[self.selected]
        accent = ui.YELLOW if self.editing else ui.WHITE
        if kind == "reset":
            self._draw_reset(fb, label, choices, accent)
            ui.page_dots(fb, len(self.items), self.selected)
            return
        if kind == "clock":
            self._draw_clock(fb, label)
            ui.page_dots(fb, len(self.items), self.selected)
            return
        value = self.ctx.settings.get(key)

        if kind == "int":
            pct = (value - lo) * 100 / (hi - lo)
            ui.gauge(fb, 118, 10, pct, accent if self.editing else ui.GREY)
            value_text = (choices or "%d") % value
        else:
            ui.arc(fb, ui.CX, ui.CY, 118, 10, 0, 360,
                   accent if self.editing else ui.DARK, 6)
            if kind == "pick":
                value_text = "%d min" % value if value else "Never"
            else:
                value_text = choices[int(value)]

        ui.text(fb, self.title, ui.CX, 40, ui.GREY)
        ui.text(fb, label, ui.CX, ui.CY - 24, ui.WHITE, 2)
        ui.text(fb, value_text, ui.CX, ui.CY + 12, accent,
                3 if len(value_text) <= 5 else 2)
        ui.text(fb, "click: done" if self.editing else "click: edit",
                ui.CX, ui.CY + 46, ui.GREY)
        ui.page_dots(fb, len(self.items), self.selected)

    def _draw_clock(self, fb, label):
        year, month, day, hour, minute, _ = self.ctx.clock.now()
        ui.arc(fb, ui.CX, ui.CY, 118, 10, 0, 360, ui.DARK, 6)
        ui.text(fb, self.title, ui.CX, 40, ui.GREY)
        ui.text(fb, label, ui.CX, ui.CY - 24, ui.WHITE, 2)
        ui.text(fb, "%02d:%02d" % (hour, minute), ui.CX, ui.CY + 8,
                ui.WHITE, 2)
        ui.text(fb, "%d-%02d-%02d" % (year, month, day), ui.CX, ui.CY + 26,
                ui.GREY)
        ui.text(fb, "click: set", ui.CX, ui.CY + 46, ui.GREY)

    def _draw_reset(self, fb, label, choices, accent):
        ui.arc(fb, ui.CX, ui.CY, 118, 10, 0, 360,
               ui.RED if self.editing else ui.DARK, 6)
        ui.text(fb, self.title, ui.CX, 40, ui.GREY)
        ui.text(fb, label, ui.CX, ui.CY - 24, ui.WHITE, 2)
        if self.editing:
            ui.text(fb, "reset best?", ui.CX, ui.CY - 2, ui.GREY)
            ui.text(fb, choices[self.confirm], ui.CX, ui.CY + 18,
                    ui.RED if self.confirm else accent, 3)
            ui.text(fb, "turn + click", ui.CX, ui.CY + 46, ui.GREY)
        else:
            ui.text(fb, "best", ui.CX, ui.CY - 2, ui.GREY)
            ui.text(fb, self._scores(), ui.CX, ui.CY + 12, ui.WHITE)
            ui.text(fb, "click: reset", ui.CX, ui.CY + 46, ui.GREY)
