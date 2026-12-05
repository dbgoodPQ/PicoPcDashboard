"""Set time (opened from Settings): hour, minute, day, month, year in turn.

Rotate = change the highlighted field, click = next field (after the year
the time is saved to the clock module and the Pico, seconds at 0),
long press = cancel.
"""

from core.app import App
from core.events import ROTATE, CLICK, LONG
from core.rtc import MONTHS, days_in_month
from core import ui

FIELDS = ("hour", "minute", "day", "month", "year")
YEAR_MIN, YEAR_MAX = 2024, 2099
TIME_Y = 104
DATE_Y = 148
SCALE_T, SCALE_D = 4, 2


def _part(s, i, j, scale):
    """Centre x of s[i:j] when s is drawn centred on CX."""
    w = 8 * scale
    return ui.CX - len(s) * w // 2 + (i + j) * w // 2


class SetTimeApp(App):
    """Edit the date and time field by field."""

    name = "Set time"
    color = ui.GREY

    def __init__(self, ctx):
        super().__init__(ctx)
        y, mo, d, h, mi, _ = ctx.clock.now()
        if y < YEAR_MIN:               # a Pico RTC that never was set
            y = YEAR_MIN
        self.v = [h, mi, d, mo, y]
        self.field = 0

    def on_event(self, evt, val):
        if evt == ROTATE:
            self._turn(val)
        elif evt == CLICK:
            self.field += 1
            if self.field == len(FIELDS):
                h, mi, d, mo, y = self.v
                self.ctx.clock.set((y, mo, d, h, mi, 0))
                self.ctx.apps.pop()
        elif evt == LONG:
            self.ctx.apps.pop()

    def _turn(self, val):
        v, f = self.v, self.field
        if f == 0:
            v[0] = (v[0] + val) % 24
        elif f == 1:
            v[1] = (v[1] + val) % 60
        elif f == 2:
            v[2] = (v[2] - 1 + val) % days_in_month(v[4], v[3]) + 1
        elif f == 3:
            v[3] = (v[3] - 1 + val) % 12 + 1
        else:
            v[4] = min(YEAR_MAX, max(YEAR_MIN, v[4] + val))
        v[2] = min(v[2], days_in_month(v[4], v[3]))

    def frame_key(self):
        return (tuple(self.v), self.field)

    def _draw(self, fb, s, parts, y, scale):
        """Draw s with its (i, j, field) parts, the edited one in yellow."""
        ui.text(fb, s, ui.CX, y, ui.WHITE, scale)
        for i, j, f in parts:
            if f == self.field:
                ui.text(fb, s[i:j], _part(s, i, j, scale), y, ui.YELLOW,
                        scale)

    def draw(self, fb):
        h, mi, d, mo, y = self.v
        ui.arc(fb, ui.CX, ui.CY, 118, 10, 0, 360, ui.DARK, 6)
        ui.text(fb, "SET TIME", ui.CX, 48, ui.GREY)
        t = "%02d:%02d" % (h, mi)
        self._draw(fb, t, ((0, 2, 0), (3, 5, 1)), TIME_Y, SCALE_T)
        ds = "%d %s %d" % (d, MONTHS[mo - 1], y)
        a = ds.index(" ")
        self._draw(fb, ds, ((0, a, 2), (a + 1, a + 4, 3),
                            (a + 5, a + 9, 4)), DATE_Y, SCALE_D)
        ui.text(fb, FIELDS[self.field], ui.CX, 182, ui.YELLOW)
        ui.text(fb, "turn + click", ui.CX, 198, ui.GREY)
