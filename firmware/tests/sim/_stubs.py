"""Stand-ins for the MicroPython-only modules so the firmware can run under
plain CPython (no Pico needed). Import this first in every sim test.
Drawing calls are accepted and ignored, unless a test opts into real pixels
(use_pixels(), tests/sim/pixels.py).
"""

import os
import sys
import tempfile
import time
import types

FW = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if FW not in sys.path:
    sys.path.insert(0, FW)

# ---- time: MicroPython tick helpers, driven by a fake clock ----
_clock = [0]


def advance(ms):
    _clock[0] += ms


time.ticks_ms = lambda: _clock[0]
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b
time.sleep_ms = lambda ms: advance(ms)

# ---- framebuf ----
framebuf_mod = types.ModuleType("framebuf")


class FrameBuffer:
    def __init__(self, *args):
        pass

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


framebuf_mod.FrameBuffer = FrameBuffer
framebuf_mod.MONO_HLSB = framebuf_mod.RGB565 = 0
sys.modules["framebuf"] = framebuf_mod

# ---- machine / micropython (encoder driver) ----
pins = {}


class Pin:
    IN = OUT = PULL_UP = IRQ_RISING = IRQ_FALLING = 0
    start = {}   # pin number -> level when created (default 1, pulled up)

    def __init__(self, number, *args, **kwargs):
        self.number = number
        self.level = Pin.start.get(number, 1)
        pins[number] = self

    def value(self, level=None):
        if level is None:
            return self.level
        self.level = level

    def __call__(self, level=None):
        return self.value(level)

    def irq(self, *args, **kwargs):
        pass


class SPI:
    """Records every write (display driver)."""

    def __init__(self, *args, **kwargs):
        self.writes = []

    def write(self, data):
        self.writes.append(bytes(data))


class PWM:
    def __init__(self, pin):
        self.duty = None

    def freq(self, hz):
        pass

    def duty_u16(self, duty):
        self.duty = duty


class I2C:
    """I2C bus; `devices` maps an address to its 256 registers (none = no
    module connected)."""
    devices = {}

    def __init__(self, *args, **kwargs):
        pass

    def scan(self):
        return list(I2C.devices)

    def readfrom_mem(self, addr, reg, n):
        if addr not in I2C.devices:
            raise OSError(5)
        return bytes(I2C.devices[addr][reg:reg + n])

    def writeto_mem(self, addr, reg, data):
        if addr not in I2C.devices:
            raise OSError(5)
        I2C.devices[addr][reg:reg + len(data)] = data


class RTC:
    """The Pico's RTC, running on the fake clock (starts 2021-01-01 like a
    Pico that was never set)."""
    base = 1609459200          # seconds at fake clock 0

    def datetime(self, date_time=None):
        import calendar
        if date_time is None:
            utc = time.gmtime(RTC.base + _clock[0] // 1000)
            return (utc[0], utc[1], utc[2], utc[6], utc[3], utc[4], utc[5], 0)
        year, month, day, _, hour, minute, second = date_time[:7]
        RTC.base = (calendar.timegm((year, month, day, hour, minute, second,
                                     0, 0, 0)) - _clock[0] // 1000)


machine = types.ModuleType("machine")
machine.Pin = Pin
machine.I2C = I2C
machine.SPI = SPI
machine.PWM = PWM
machine.RTC = RTC
machine.freq = lambda f=None: None
machine.reset = lambda: None
machine.disable_irq = lambda: 0
machine.enable_irq = lambda state: None
sys.modules["machine"] = machine


# ---- select.poll (missing on Windows): stdin never has data ----
class _Poll:
    def register(self, *args):
        pass

    def poll(self, *args):
        return []


select_mod = types.ModuleType("select")
select_mod.poll = _Poll
select_mod.POLLIN = 1
sys.modules["select"] = select_mod

micropython = types.ModuleType("micropython")
micropython.alloc_emergency_exception_buf = lambda n: None
micropython.const = lambda v: v
sys.modules["micropython"] = micropython


# ---- fakes for the app context ----
class Display:
    """Counts full and partial pushes instead of talking to a panel."""

    def __init__(self):
        self.fb = FrameBuffer()
        self.full = 0
        self.rects = 0

    def show(self):
        self.full += 1

    def show_rect(self, x, y, w, h):
        self.rects += 1


def use_pixels():
    """Switch framebuf to the real drawing of tests/sim/pixels.py (call it
    before core.ui is imported)."""
    import pixels
    framebuf_mod.FrameBuffer = pixels.FrameBuffer
    framebuf_mod.MONO_HLSB = pixels.MONO_HLSB
    framebuf_mod.RGB565 = pixels.RGB565


class PixelDisplay:
    """A 240x240 display that keeps two pictures: `fb`, what the app drew,
    and `panel`, what reached the screen through show() / show_rect() (with
    the driver's clipping). Needs use_pixels()."""

    WIDTH = HEIGHT = 240

    def __init__(self):
        import pixels
        size = self.WIDTH * self.HEIGHT
        self.buffer = bytearray(size * 2)
        self.fb = pixels.FrameBuffer(self.buffer, self.WIDTH, self.HEIGHT,
                                     pixels.RGB565)
        self.panel = bytearray(size * 2)
        self.full = 0
        self.rects = 0

    def show(self):
        self.full += 1
        self.panel[:] = self.buffer

    def show_rect(self, x, y, w, h):
        self.rects += 1
        if x < 0:
            w += x
            x = 0
        if y < 0:
            h += y
            y = 0
        w = min(w, self.WIDTH - x)
        h = min(h, self.HEIGHT - y)
        if w <= 0 or h <= 0:
            return
        for row in range(y, y + h):
            start = (row * self.WIDTH + x) * 2
            self.panel[start:start + w * 2] = self.buffer[start:start + w * 2]


def temp_settings_file():
    """Point core.settings at a throwaway file (tests never touch real
    data)."""
    import core.settings as settings_mod
    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    os.remove(path)
    settings_mod.FILE = path
    return path


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("  ok  ", msg)
