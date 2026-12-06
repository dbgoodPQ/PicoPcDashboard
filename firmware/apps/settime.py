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
TIME_SCALE, DATE_SCALE = 4, 2


def _part_x(text, start, end, scale):
    """Centre x of s[i:j] when s is drawn centred on CX."""
    char_w = 8 * scale
    return ui.CX - len(text) * char_w // 2 + (start + end) * char_w // 2


class SetTimeApp(App):
    """Edit the date and time field by field."""

    name = "Set time"
    color = ui.GREY

    def __init__(self, ctx):
        super().__init__(ctx)
        year, month, day, hour, minute, _ = ctx.clock.now()
        if year < YEAR_MIN:            # a Pico RTC that never was set
            year = YEAR_MIN
        self.values = [hour, minute, day, month, year]
        self.field = 0

    def on_event(self, evt, val):
        if evt == ROTATE:
            self._turn(val)
        elif evt == CLICK:
            self.field += 1
            if self.field == len(FIELDS):
                hour, minute, day, month, year = self.values
                self.ctx.clock.set((year, month, day, hour, minute, 0))
                self.ctx.apps.pop()
        elif evt == LONG:
            self.ctx.apps.pop()

    def _turn(self, val):
        values, field = self.values, self.field
        if field == 0:
            values[0] = (values[0] + val) % 24
        elif field == 1:
            values[1] = (values[1] + val) % 60
        elif field == 2:
            month_days = days_in_month(values[4], values[3])
            values[2] = (values[2] - 1 + val) % month_days + 1
        elif field == 3:
            values[3] = (values[3] - 1 + val) % 12 + 1
        else:
            values[4] = min(YEAR_MAX, max(YEAR_MIN, values[4] + val))
        values[2] = min(values[2], days_in_month(values[4], values[3]))

    def frame_key(self):
        return (tuple(self.values), self.field)

    def _draw_line(self, fb, text, parts, year, scale):
        """Draw s with its (i, j, field) parts, the edited one in yellow."""
        ui.text(fb, text, ui.CX, year, ui.WHITE, scale)
        for start, end, field in parts:
            if field == self.field:
                ui.text(fb, text[start:end], _part_x(text, start, end, scale),
                        year, ui.YELLOW, scale)

    def draw(self, fb):
        hour, minute, day, month, year = self.values
        ui.arc(fb, ui.CX, ui.CY, 118, 10, 0, 360, ui.DARK, 6)
        ui.text(fb, "SET TIME", ui.CX, 48, ui.GREY)
        time_text = "%02d:%02d" % (hour, minute)
        self._draw_line(fb, time_text, ((0, 2, 0), (3, 5, 1)), TIME_Y,
                        TIME_SCALE)
        date_text = "%d %s %d" % (day, MONTHS[month - 1], year)
        space = date_text.index(" ")
        date_parts = ((0, space, 2), (space + 1, space + 4, 3),
                      (space + 5, space + 9, 4))
        self._draw_line(fb, date_text, date_parts, DATE_Y, DATE_SCALE)
        ui.text(fb, FIELDS[self.field], ui.CX, 182, ui.YELLOW)
        ui.text(fb, "turn + click", ui.CX, 198, ui.GREY)
