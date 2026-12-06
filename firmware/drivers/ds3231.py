"""DS3231 real-time clock (the ZS-042 module) on I2C.

It keeps the time on its coin cell while the Pico is unplugged (drift about
a minute a year). Times are (year, month, day, hour, minute, second), 24 h.
"""

ADDR = 0x68
_TIME = 0x00       # 7 registers: s, min, h, weekday, day, month, year (BCD)
_CONTROL = 0x0E    # bit 7 EOSC: 1 stops the oscillator on battery
_STATUS = 0x0F     # bit 7 OSF: the oscillator stopped (time lost)


def _from_bcd(value):
    return (value >> 4) * 10 + (value & 0x0F)


def _to_bcd(value):
    return (value // 10) << 4 | value % 10


class DS3231:
    """Read and set the time of a DS3231."""

    def __init__(self, i2c):
        self.i2c = i2c

    def read(self):
        """(year, month, day, hour, minute, second)."""
        regs = self.i2c.readfrom_mem(ADDR, _TIME, 7)
        hour_reg = regs[2]
        if hour_reg & 0x40:                # 12-hour mode (not set by us)
            hour = (_from_bcd(hour_reg & 0x1F) % 12 +
                    (12 if hour_reg & 0x20 else 0))
        else:
            hour = _from_bcd(hour_reg & 0x3F)
        year = 2000 + _from_bcd(regs[6]) + (100 if regs[5] & 0x80 else 0)
        return (year, _from_bcd(regs[5] & 0x1F), _from_bcd(regs[4] & 0x3F),
                hour, _from_bcd(regs[1] & 0x7F), _from_bcd(regs[0] & 0x7F))

    def write(self, date_time, weekday):
        """Set the time t = (year, month, day, hour, minute, second);
        weekday 0 = Monday. Also restarts a stopped clock."""
        year, month, day, hour, minute, second = date_time
        self.i2c.writeto_mem(ADDR, _TIME, bytes((
            _to_bcd(second), _to_bcd(minute), _to_bcd(hour), weekday + 1,
            _to_bcd(day), _to_bcd(month), _to_bcd(year % 100))))
        control = self.i2c.readfrom_mem(ADDR, _CONTROL, 1)[0]
        self.i2c.writeto_mem(ADDR, _CONTROL, bytes((control & 0x7F,)))
        status = self.i2c.readfrom_mem(ADDR, _STATUS, 1)[0]
        self.i2c.writeto_mem(ADDR, _STATUS, bytes((status & 0x7F,)))

    def lost(self):
        """True when the clock stopped at some point (new module, flat
        battery): the time it shows is wrong until it is set."""
        return bool(self.i2c.readfrom_mem(ADDR, _STATUS, 1)[0] & 0x80)
