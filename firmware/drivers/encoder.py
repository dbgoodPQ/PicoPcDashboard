"""Rotary encoder (KY-040 style) with push button.
Rotation is decoded in *hard* IRQs with a quadrature state table
(bounce-tolerant). Each time the knob reaches a rest state (a detent) the
counted steps are rounded to whole clicks and the remainder is cleared, so a
stray bounce can never leave the count half a click off (which used to make
the next click in the other direction do nothing).
Hard IRQs run immediately on each edge, even while the
CPU is busy in a long C call such as the 47 ms SPI frame transfer; soft IRQs
would be delayed and miss intermediate states.
The button is polled + debounced from the main loop.

Call poll() every loop; it returns a list of (event, value) tuples.
"""

import time
import micropython
from machine import Pin, disable_irq, enable_irq
from core.events import ROTATE, CLICK, LONG

micropython.alloc_emergency_exception_buf(100)

_SKIP = 2  # both pins changed at once: a state was missed
# index = (prev_state << 2) | new_state  ->  -1, 0, +1, or _SKIP
_TRANS = (0, -1, 1, _SKIP,
          1, 0, _SKIP, -1,
          -1, _SKIP, 0, 1,
          _SKIP, 1, -1, 0)


class Encoder:
    """KY-040 rotary encoder with push button: rotation from hard IRQs, the
    button debounced in poll()."""

    def __init__(self, clk, dt, sw, steps_per_detent=4, long_ms=600,
                 debounce_ms=20, reverse=False):
        # KY-040 modules usually have pull-ups on CLK/DT but not on SW;
        # enabling internal pull-ups on all three is harmless.
        self._a = Pin(clk, Pin.IN, Pin.PULL_UP)
        self._b = Pin(dt, Pin.IN, Pin.PULL_UP)
        self._sw = Pin(sw, Pin.IN, Pin.PULL_UP)
        self.steps = steps_per_detent
        self.long_ms = long_ms
        self.debounce_ms = debounce_ms
        self.reverse = reverse

        # rest states between clicks: 2 steps/detent rests at 00 and 11,
        # 4 steps/detent only at 11
        self._rest = (0, 3) if steps_per_detent == 2 else (3,)
        self._state = (self._a.value() << 1) | self._b.value()
        self._acc = 0   # steps since the last rest state
        self._det = 0   # whole clicks not yet handed to poll()
        self._dir = 1  # last known direction, used to recover skipped states
        trig = Pin.IRQ_RISING | Pin.IRQ_FALLING
        self._a.irq(self._irq, trig, hard=True)
        self._b.irq(self._irq, trig, hard=True)

        now = time.ticks_ms()
        self._raw = self._stable = (self._sw.value() == 0)
        self._raw_t = now
        self._press_t = now
        self._long_sent = self._stable  # ignore a button held at boot

    def _irq(self, _pin):
        # Runs in hard-IRQ context: no allocation, keep it tiny.
        s = (self._a.value() << 1) | self._b.value()
        t = _TRANS[(self._state << 2) | s]
        if t == _SKIP:
            self._acc += self._dir + self._dir
        elif t:
            self._acc += t
            self._dir = t
        self._state = s
        if s in self._rest:
            # at a detent: round to whole clicks, drop the remainder
            acc = self._acc
            half = self.steps >> 1
            if acc >= half:
                self._det += (acc + half) // self.steps
            elif acc <= -half:
                self._det -= (half - acc) // self.steps
            self._acc = 0

    def _take_detents(self):
        st = disable_irq()
        self._irq(None)  # catch up on an edge the IRQ may have missed
        d = self._det
        self._det = 0
        enable_irq(st)
        return -d if self.reverse else d

    def _poll_button(self, now, out):
        raw = self._sw.value() == 0
        if raw != self._raw:
            self._raw = raw
            self._raw_t = now
        elif (raw != self._stable and
              time.ticks_diff(now, self._raw_t) >= self.debounce_ms):
            self._stable = raw
            if raw:
                self._press_t = now
                self._long_sent = False
            elif not self._long_sent:
                out.append((CLICK, 0))
        if (self._stable and not self._long_sent
                and time.ticks_diff(now, self._press_t) >= self.long_ms):
            self._long_sent = True
            out.append((LONG, 0))

    def poll(self):
        """Events since the last call: (ROTATE, +-clicks), (CLICK, 0), (LONG,
        0)."""
        out = []
        d = self._take_detents()
        if d:
            out.append((ROTATE, d))
        self._poll_button(time.ticks_ms(), out)
        return out
