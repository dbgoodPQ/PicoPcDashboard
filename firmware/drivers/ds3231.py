"""DS3231 real-time clock (the ZS-042 module) on I2C.

It keeps the time on its coin cell while the Pico is unplugged (drift about
a minute a year). Times are (year, month, day, hour, minute, second), 24 h.
"""

ADDR = 0x68
_TIME = 0x00       # 7 registers: s, min, h, weekday, day, month, year (BCD)
_CONTROL = 0x0E    # bit 7 EOSC: 1 stops the oscillator on battery
_STATUS = 0x0F     # bit 7 OSF: the oscillator stopped (time lost)


def _bcd(b):
    return (b >> 4) * 10 + (b & 0x0F)


def _to_bcd(v):
    return (v // 10) << 4 | v % 10


class DS3231:
    """Read and set the time of a DS3231."""

    def __init__(self, i2c):
        self.i2c = i2c

    def read(self):
        """(year, month, day, hour, minute, second)."""
        b = self.i2c.readfrom_mem(ADDR, _TIME, 7)
        h = b[2]
        if h & 0x40:                       # 12-hour mode (not set by us)
            hour = _bcd(h & 0x1F) % 12 + (12 if h & 0x20 else 0)
        else:
            hour = _bcd(h & 0x3F)
        year = 2000 + _bcd(b[6]) + (100 if b[5] & 0x80 else 0)
        return (year, _bcd(b[5] & 0x1F), _bcd(b[4] & 0x3F), hour,
                _bcd(b[1] & 0x7F), _bcd(b[0] & 0x7F))

    def write(self, t, weekday):
        """Set the time t = (year, month, day, hour, minute, second);
        weekday 0 = Monday. Also restarts a stopped clock."""
        y, mo, d, h, mi, s = t
        self.i2c.writeto_mem(ADDR, _TIME, bytes((
            _to_bcd(s), _to_bcd(mi), _to_bcd(h), weekday + 1, _to_bcd(d),
            _to_bcd(mo), _to_bcd(y % 100))))
        c = self.i2c.readfrom_mem(ADDR, _CONTROL, 1)[0]
        self.i2c.writeto_mem(ADDR, _CONTROL, bytes((c & 0x7F,)))
        st = self.i2c.readfrom_mem(ADDR, _STATUS, 1)[0]
        self.i2c.writeto_mem(ADDR, _STATUS, bytes((st & 0x7F,)))

    def lost(self):
        """True when the clock stopped at some point (new module, flat
        battery): the time it shows is wrong until it is set."""
        return bool(self.i2c.readfrom_mem(ADDR, _STATUS, 1)[0] & 0x80)
