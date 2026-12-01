# Settings: rotate = pick item, click = edit/confirm, rotate while editing
# = change value, long press = back (saves).

from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons

# (label, key, kind, min, max, step, choices-or-format)
ITEMS = (
    ("Knob dir", "enc_reverse", "bool", 0, 1, 1, ("Normal", "Reversed")),
    ("Pong level", "pong_level", "choice", 0, 2, 1, ("Easy", "Normal", "Hard")),
    ("Focus", "pomo_focus", "int", 5, 60, 5, "%d min"),
    ("Break", "pomo_short", "int", 1, 15, 1, "%d min"),
    ("Long break", "pomo_long", "int", 5, 30, 5, "%d min"),
    ("Long after", "pomo_rounds", "int", 2, 6, 1, "%d focus"),
    ("Auto next", "pomo_auto", "bool", 0, 1, 1, ("Off", "On")),
)


class SettingsApp(App):
    name = "Settings"
    color = ui.GREY
    icon = staticmethod(icons.gear)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.sel = 0
        self.editing = False

    def enter(self):
        self.editing = False

    def exit(self):
        self.ctx.settings.save()

    def on_event(self, evt, val):
        label, key, kind, lo, hi, step, choices = ITEMS[self.sel]
        s = self.ctx.settings
        if evt == ROTATE:
            if not self.editing:
                self.sel = (self.sel + val) % len(ITEMS)
            elif kind == "bool":
                s.set(key, not s.get(key))
                self.ctx.apply_settings()
            else:
                s.set(key, max(lo, min(hi, s.get(key) + val * step)))
                self.ctx.apply_settings()
        elif evt == CLICK:
            self.editing = not self.editing
            if not self.editing:
                s.save()
        elif evt == LONG:
            self.ctx.apps.pop()

    def draw(self, fb):
        label, key, kind, lo, hi, step, choices = ITEMS[self.sel]
        v = self.ctx.settings.get(key)
        accent = ui.YELLOW if self.editing else ui.WHITE

        if kind == "int":
            pct = (v - lo) * 100 / (hi - lo)
            ui.gauge(fb, 118, 10, pct, accent if self.editing else ui.GREY)
            vs = (choices or "%d") % v
        else:
            ui.arc(fb, ui.CX, ui.CY, 118, 10, 0, 360,
                   accent if self.editing else ui.DARK, 6)
            vs = choices[int(v)]

        ui.text(fb, "SETTINGS", ui.CX, 40, ui.GREY)
        ui.text(fb, label, ui.CX, ui.CY - 24, ui.WHITE, 2)
        ui.text(fb, vs, ui.CX, ui.CY + 12, accent, 3 if len(vs) <= 5 else 2)
        ui.text(fb, "click: done" if self.editing else "click: edit",
                ui.CX, ui.CY + 46, ui.GREY)
        ui.page_dots(fb, len(ITEMS), self.sel)
