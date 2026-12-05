"""Clock: DS3231 driver (BCD registers on a fake I2C bus), core.rtc with and
without the module, date helpers, the clock face and the Set time screen.
Run: python firmware/tests/sim/test_clock.py
"""

import _stubs
from _stubs import check, advance

_stubs.temp_settings_file()
import config                                  # noqa: E402
from core.app import AppManager                # noqa: E402
from core.events import ROTATE, CLICK, LONG    # noqa: E402
from core.settings import Settings            # noqa: E402
from core import rtc                           # noqa: E402
from drivers import ds3231                     # noqa: E402

I2C = _stubs.I2C


def module(regs=None):
    """Connect a DS3231 whose registers start as `regs`."""
    mem = bytearray(256)
    for k, v in (regs or {}).items():
        mem[k] = v
    I2C.devices = {ds3231.ADDR: mem}
    return mem


print("date helpers")
check([rtc.DAYS[rtc.weekday(*d)] for d in
       ((2026, 12, 4), (2000, 1, 1), (2024, 2, 29), (2027, 3, 1))]
      == ["Fri", "Sat", "Thu", "Mon"], "weekdays")
check([rtc.days_in_month(y, m) for y, m in
       ((2024, 2), (2026, 2), (2100, 2), (2000, 2), (2026, 4), (2026, 12))]
      == [29, 28, 28, 29, 30, 31], "days in a month (leap years)")

print("driver")
mem = module({0: 0x52, 1: 0x37, 2: 0x14, 3: 5, 4: 0x04, 5: 0x12, 6: 0x26})
d = ds3231.DS3231(I2C())
check(d.read() == (2026, 12, 4, 14, 37, 52), "reads BCD: %s" % (d.read(),))
mem[2] = 0x40 | 0x20 | 0x02                    # 12-hour mode, 2 PM
check(d.read()[3] == 14, "12-hour mode register read as 24 h")
mem[2] = 0x40 | 0x12                           # 12 AM
check(d.read()[3] == 0, "12 AM = 0 h")
mem[0x0E] = 0x80                               # oscillator off on battery
mem[0x0F] = 0x88                               # time lost + 32 kHz on
check(d.lost(), "oscillator-stopped flag = time lost")
d.write((2031, 7, 9, 8, 5, 0), rtc.weekday(2031, 7, 9))
check(bytes(mem[0:7]) == bytes((0x00, 0x05, 0x08, 3, 0x09, 0x07, 0x31)),
      "writes BCD, 24 h, weekday 1-7: %s" % bytes(mem[0:7]).hex())
check(mem[0x0E] == 0 and mem[0x0F] == 0x08 and not d.lost(),
      "write keeps the oscillator on battery and clears only the flag")
check(d.read() == (2031, 7, 9, 8, 5, 0), "reads back what was written")

print("rtc with a module")
module({0: 0x00, 1: 0x30, 2: 0x09, 3: 1, 4: 0x15, 5: 0x06, 6: 0x26})
c = rtc.Clock()
check(c.ds is not None and c.hint() is None, "module found, time valid")
check(c.now() == (2026, 6, 15, 9, 30, 0), "boot copies the module's time "
      "into the Pico: %s" % (c.now(),))
advance(61000)
check(c.now() == (2026, 6, 15, 9, 31, 1), "then the Pico's RTC runs")
c.set((2027, 1, 2, 3, 4, 5))
check(c.now() == (2027, 1, 2, 3, 4, 5) and
      c.ds.read() == (2027, 1, 2, 3, 4, 5), "set: Pico and module")

print("rtc with a module that lost the time")
module({0x0F: 0x80, 6: 0x00, 5: 1, 4: 1})
pico_before = rtc.Clock().rtc.datetime()
c = rtc.Clock()
check(c.lost and c.hint() == "set the time", "hint: set the time")
check(c.rtc.datetime()[:3] == pico_before[:3],
      "a lost time is not copied to the Pico")
c.set((2026, 12, 4, 20, 0, 0))
check(not c.lost and c.hint() is None, "setting it clears the hint")

print("rtc without a module")
I2C.devices = {}
c = rtc.Clock()
check(c.ds is None and c.hint() == "no clock module", "hint: no module")
c.set((2026, 12, 4, 21, 15, 0))
check(c.now()[:5] == (2026, 12, 4, 21, 15), "the Pico's RTC still works")
rtc.set_now(2026, 12, 4, 22, 0, 0)
check(c.now()[3] == 22, "set_now (deploy) sets the Pico too")


class Ctx:
    pass


ctx = Ctx()
ctx.settings = Settings(config.DEFAULT_SETTINGS)
ctx.apps = AppManager()
ctx.pomodoro = ctx.countdown = ctx.stopwatch = None
ctx.background = []
ctx.clock = c


class Home:
    name = "Home"

    def enter(self):
        pass

    def exit(self):
        pass

    def on_event(self, evt, val):
        pass


print("clock face")
from apps.clock import ClockApp               # noqa: E402
from apps.menu import MenuApp                 # noqa: E402
menu = MenuApp(ctx, [])
face = ClockApp(ctx, menu)
ctx.apps.push(face)
k = face.frame_key()
face.draw(_stubs.FrameBuffer())
advance(1000)
check(face.frame_key() != k, "frame key changes every second")
face.on_event(CLICK, 0)
check(ctx.apps.top is menu, "click opens the menu")
ctx.apps.pop()

print("set time")
from apps.settime import SetTimeApp           # noqa: E402
c.set((2024, 1, 31, 23, 59, 30))
st = SetTimeApp(ctx)
ctx.apps.push(st)
check(st.v == [23, 59, 31, 1, 2024], "starts from the current time")


def turn(n):
    st.on_event(ROTATE, n)


turn(1)
check(st.v[0] == 0, "hour wraps 23 -> 0")
st.on_event(CLICK, 0)
turn(-60)
check(st.v[1] == 59, "minutes wrap")
st.on_event(CLICK, 0)
turn(1)
check(st.v[2] == 1, "day wraps 31 -> 1 in January")
turn(-1)
st.on_event(CLICK, 0)
turn(1)
check(st.v[3] == 2 and st.v[2] == 29, "Feb 2024: day 31 clamped to 29")
st.on_event(CLICK, 0)
turn(1)
check(st.v[4] == 2025 and st.v[2] == 28, "2025: Feb 29 -> 28")
turn(-10)
check(st.v[4] == 2024, "year stops at 2024")
st.draw(_stubs.FrameBuffer())
st.on_event(CLICK, 0)
check(ctx.apps.top is face, "last click saves and closes")
check(c.now()[:5] == (2024, 2, 28, 0, 59) and c.now()[5] == 0,
      "saved, seconds at 0: %s" % (c.now(),))

st = SetTimeApp(ctx)
ctx.apps.push(st)
turn(5)
st.on_event(LONG, 0)
check(ctx.apps.top is face and c.now()[3] == 0, "long press cancels")

print("settings: Set time item")
from apps.settings_app import SettingsApp      # noqa: E402
sett = SettingsApp(ctx)
ctx.apps.push(sett)
check(sett.items[sett.sel][0] == "Set time", "first item: Set time")
sett.draw(_stubs.FrameBuffer())
sett.on_event(CLICK, 0)
check(ctx.apps.top.name == "Set time", "click opens Set time")
ctx.apps.top.on_event(LONG, 0)
check(ctx.apps.top is sett, "cancel: back to Settings")

print("CLOCK OK")
