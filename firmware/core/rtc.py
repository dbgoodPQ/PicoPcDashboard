"""Wall-clock time: the DS3231 module (ZS-042) when it is connected, else
the Pico's own RTC (which forgets the time when unplugged).

At boot the module's time is copied into the Pico's RTC; the screens then
read the Pico's RTC, so no I2C traffic happens each frame.
Times are (year, month, day, hour, minute, second), 24 h.
"""

import machine
import config

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep",
          "Oct", "Nov", "Dec")
_DOW = (0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4)


def weekday(y, m, d):
    """0 = Monday ... 6 = Sunday."""
    if m < 3:
        y -= 1
    return (y + y // 4 - y // 100 + y // 400 + _DOW[m - 1] + d + 6) % 7


def days_in_month(y, m):
    if m == 2:
        return 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28
    return 30 if m in (4, 6, 9, 11) else 31


class Clock:
    """The time shown on the Pico."""

    def __init__(self):
        self.rtc = machine.RTC()
        self.ds = None          # DS3231, None when no module answers
        self.lost = False       # the module's time is wrong: set it
        try:
            i2c = machine.I2C(config.RTC_I2C_ID,
                              sda=machine.Pin(config.RTC_SDA),
                              scl=machine.Pin(config.RTC_SCL), freq=100_000)
            from drivers.ds3231 import DS3231, ADDR
            if ADDR in i2c.scan():
                self.ds = DS3231(i2c)
                self.lost = self.ds.lost()
                if not self.lost:
                    self._to_pico(self.ds.read())
        except (OSError, ValueError):
            self.ds = None

    def _to_pico(self, t):
        y, mo, d, h, mi, s = t
        self.rtc.datetime((y, mo, d, weekday(y, mo, d), h, mi, s, 0))

    def now(self):
        """(year, month, day, hour, minute, second)."""
        t = self.rtc.datetime()
        return (t[0], t[1], t[2], t[4], t[5], t[6])

    def set(self, t):
        """Set the time on the Pico and on the module."""
        self._to_pico(t)
        if self.ds is not None:
            try:
                self.ds.write(t, weekday(t[0], t[1], t[2]))
                self.lost = False
            except OSError:     # module unplugged since boot
                pass

    def hint(self):
        """A line telling the time may be wrong, or None."""
        if self.ds is None:
            return "no clock module"
        if self.lost:
            return "set the time"
        return None


def set_now(y, mo, d, h, mi, s):
    """Used by tools/deploy.ps1 to copy the PC's time to the module."""
    c = Clock()
    c.set((y, mo, d, h, mi, s))
    print("time set", c.now(), "module" if c.ds else "no module")
