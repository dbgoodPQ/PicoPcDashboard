"""Stand-ins for the MicroPython-only modules so the firmware can run under
plain CPython (no Pico needed). Import this first in every sim test.
Drawing calls are accepted and ignored: these tests check logic, not pixels.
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
fbmod = types.ModuleType("framebuf")


class FrameBuffer:
    def __init__(self, *a):
        pass

    def __getattr__(self, name):
        return lambda *a, **k: None


fbmod.FrameBuffer = FrameBuffer
fbmod.MONO_HLSB = fbmod.RGB565 = 0
sys.modules["framebuf"] = fbmod

# ---- machine / micropython (encoder driver) ----
pins = {}


class Pin:
    IN = OUT = PULL_UP = IRQ_RISING = IRQ_FALLING = 0
    start = {}   # pin number -> level when created (default 1, pulled up)

    def __init__(self, n, *a, **k):
        self.n = n
        self.v = Pin.start.get(n, 1)
        pins[n] = self

    def value(self, v=None):
        if v is None:
            return self.v
        self.v = v

    def irq(self, *a, **k):
        pass


machine = types.ModuleType("machine")
machine.Pin = Pin
machine.freq = lambda f=None: None
machine.reset = lambda: None
machine.disable_irq = lambda: 0
machine.enable_irq = lambda state: None
sys.modules["machine"] = machine


# ---- select.poll (missing on Windows): stdin never has data ----
class _Poll:
    def register(self, *a):
        pass

    def poll(self, *a):
        return []


selectmod = types.ModuleType("select")
selectmod.poll = _Poll
selectmod.POLLIN = 1
sys.modules["select"] = selectmod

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


class Link:
    """PC link with fixed sample data; bump() simulates a new sample."""

    def __init__(self, data=None, connected=True):
        self.data = dict(data or {"cpu": 10, "ram": 50, "gpu": 3, "disk_r": 5,
                                  "disk_w": 1, "net_rx": 2, "net_tx": 1,
                                  "bat": 80, "plug": True})
        self.rx_count = 1
        self._connected = connected

    def connected(self):
        return self._connected

    def get(self, k, d=None):
        return self.data.get(k, d)

    def bump(self, **values):
        self.data.update(values)
        self.rx_count += 1


def temp_settings_file():
    """Point core.settings at a throwaway file (tests never touch real
    data)."""
    import core.settings as cs
    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    os.remove(path)
    cs.FILE = path
    return path


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("  ok  ", msg)
