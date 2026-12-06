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
_MONTH_OFFSETS = (0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4)


def weekday(year, month, day):
    """0 = Monday ... 6 = Sunday."""
    if month < 3:
        year -= 1
    return (year + year // 4 - year // 100 + year // 400 +
            _MONTH_OFFSETS[month - 1] + day + 6) % 7


def days_in_month(year, month):
    if month == 2:
        return 29 if year % 4 == 0 and (year % 100 or year % 400 == 0) else 28
    return 30 if month in (4, 6, 9, 11) else 31


class Clock:
    """The time shown on the Pico."""

    def __init__(self):
        self.rtc = machine.RTC()
        self.ds3231 = None          # DS3231, None when no module answers
        self.lost = False       # the module's time is wrong: set it
        try:
            i2c = machine.I2C(config.RTC_I2C_ID,
                              sda=machine.Pin(config.RTC_SDA),
                              scl=machine.Pin(config.RTC_SCL), freq=100_000)
            from drivers.ds3231 import DS3231, ADDR
            if ADDR in i2c.scan():
                self.ds3231 = DS3231(i2c)
                self.lost = self.ds3231.lost()
                if not self.lost:
                    self._to_pico(self.ds3231.read())
        except (OSError, ValueError):
            self.ds3231 = None

    def _to_pico(self, date_time):
        year, month, day, hour, minute, second = date_time
        self.rtc.datetime((year, month, day, weekday(year, month, day),
                           hour, minute, second, 0))

    def now(self):
        """(year, month, day, hour, minute, second)."""
        pico = self.rtc.datetime()
        return (pico[0], pico[1], pico[2], pico[4], pico[5], pico[6])

    def set(self, date_time):
        """Set the time on the Pico and on the module."""
        self._to_pico(date_time)
        if self.ds3231 is not None:
            try:
                self.ds3231.write(date_time, weekday(*date_time[:3]))
                self.lost = False
            except OSError:     # module unplugged since boot
                pass

    def hint(self):
        """A line telling the time may be wrong, or None."""
        if self.ds3231 is None:
            return "no clock module"
        if self.lost:
            return "set the time"
        return None


def set_now(year, month, day, hour, minute, second):
    """Used by tools/deploy.ps1 to copy the PC's time to the module."""
    clock = Clock()
    clock.set((year, month, day, hour, minute, second))
    print("time set", clock.now(), "module" if clock.ds3231 else "no module")
