"""Settings: rotate = pick item, click = edit/confirm, rotate while editing
= change value, long press = back (saves).
The same screen with POMO_ITEMS is the Pomodoro SETUP page.
"Set time" opens the Set time screen (apps.settime).
"Screen off" steps through SAVER_MIN (0 = Never).
"Scores" resets the Snake / Defender / Asteroid / Sky Shield best scores:
click, turn to YES, click.
"""

import sys

from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons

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
SCORE_KEYS = ("snake_best", "defender_best", "asteroid_best",
              "skyshield_best")


class SettingsApp(App):
    """Settings screen: pick an item, click to edit, long press saves."""

    name = "Settings"
    color = ui.GREY
    icon = staticmethod(icons.gear)

    def __init__(self, ctx, items=ITEMS, title="SETTINGS"):
        super().__init__(ctx)
        self.items = items
        self.title = title
        self.sel = 0
        self.editing = False
        self.confirm = 0   # reset item: 0 = NO, 1 = YES

    def enter(self):
        self.editing = False
        self.confirm = 0
        sys.modules.pop("apps.settime", None)   # back from Set time: free it

    def exit(self):
        self.ctx.settings.save()

    def on_event(self, evt, val):
        label, key, kind, lo, hi, step, choices = self.items[self.sel]
        s = self.ctx.settings
        if evt == ROTATE:
            if not self.editing:
                self.sel = (self.sel + val) % len(self.items)
            elif kind == "reset":
                self.confirm = (self.confirm + val) % 2
            elif kind == "bool":
                s.set(key, not s.get(key))
                self.ctx.apply_settings()
            elif kind == "pick":
                v = s.get(key)
                i = SAVER_MIN.index(v) if v in SAVER_MIN else 0
                s.set(key, SAVER_MIN[(i + val) % len(SAVER_MIN)])
            else:
                s.set(key, max(lo, min(hi, s.get(key) + val * step)))
                self.ctx.apply_settings()
        elif evt == CLICK and kind == "clock":
            from apps.settime import SetTimeApp
            self.ctx.apps.push(SetTimeApp(self.ctx))
        elif evt == CLICK:
            self.editing = not self.editing
            if kind == "reset":
                if not self.editing and self.confirm:
                    for k in SCORE_KEYS:
                        s.set(k, 0)
                    s.save()
                self.confirm = 0
            elif not self.editing:
                s.save()
        elif evt == LONG:
            self.ctx.apps.pop()

    def frame_key(self):
        key, kind = self.items[self.sel][1:3]
        if kind == "clock":
            v = self.ctx.clock.now()[:5]
        else:
            v = self.ctx.settings.get(key) if key else self._scores()
        return (self.sel, self.editing, self.confirm, v)

    def _scores(self):
        g = self.ctx.settings.get
        return "Snake %d  Def %d" % (g("snake_best"), g("defender_best"))

    def draw(self, fb):
        label, key, kind, lo, hi, step, choices = self.items[self.sel]
        accent = ui.YELLOW if self.editing else ui.WHITE
        if kind == "reset":
            self._draw_reset(fb, label, choices, accent)
            ui.page_dots(fb, len(self.items), self.sel)
            return
        if kind == "clock":
            self._draw_clock(fb, label)
            ui.page_dots(fb, len(self.items), self.sel)
            return
        v = self.ctx.settings.get(key)

        if kind == "int":
            pct = (v - lo) * 100 / (hi - lo)
            ui.gauge(fb, 118, 10, pct, accent if self.editing else ui.GREY)
            vs = (choices or "%d") % v
        else:
            ui.arc(fb, ui.CX, ui.CY, 118, 10, 0, 360,
                   accent if self.editing else ui.DARK, 6)
            if kind == "pick":
                vs = "%d min" % v if v else "Never"
            else:
                vs = choices[int(v)]

        ui.text(fb, self.title, ui.CX, 40, ui.GREY)
        ui.text(fb, label, ui.CX, ui.CY - 24, ui.WHITE, 2)
        ui.text(fb, vs, ui.CX, ui.CY + 12, accent, 3 if len(vs) <= 5 else 2)
        ui.text(fb, "click: done" if self.editing else "click: edit",
                ui.CX, ui.CY + 46, ui.GREY)
        ui.page_dots(fb, len(self.items), self.sel)

    def _draw_clock(self, fb, label):
        y, mo, d, h, mi, _ = self.ctx.clock.now()
        ui.arc(fb, ui.CX, ui.CY, 118, 10, 0, 360, ui.DARK, 6)
        ui.text(fb, self.title, ui.CX, 40, ui.GREY)
        ui.text(fb, label, ui.CX, ui.CY - 24, ui.WHITE, 2)
        ui.text(fb, "%02d:%02d" % (h, mi), ui.CX, ui.CY + 8, ui.WHITE, 2)
        ui.text(fb, "%d-%02d-%02d" % (y, mo, d), ui.CX, ui.CY + 26, ui.GREY)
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
