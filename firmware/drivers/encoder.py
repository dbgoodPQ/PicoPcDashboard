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
_TRANSITIONS = (0, -1, 1, _SKIP,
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
        self._clk_pin = Pin(clk, Pin.IN, Pin.PULL_UP)
        self._dt_pin = Pin(dt, Pin.IN, Pin.PULL_UP)
        self._button_pin = Pin(sw, Pin.IN, Pin.PULL_UP)
        self.steps_per_detent = steps_per_detent
        self.long_ms = long_ms
        self.debounce_ms = debounce_ms
        self.reverse = reverse

        # rest states between clicks: 2 steps/detent rests at 00 and 11,
        # 4 steps/detent only at 11
        self._rest = (0, 3) if steps_per_detent == 2 else (3,)
        self._pin_state = (self._clk_pin.value() << 1) | self._dt_pin.value()
        self._step_count = 0   # steps since the last rest state
        self._pending_clicks = 0   # whole clicks not yet handed to poll()
        self._direction = 1     # last direction: recovers skipped states
        trigger = Pin.IRQ_RISING | Pin.IRQ_FALLING
        self._clk_pin.irq(self._irq, trigger, hard=True)
        self._dt_pin.irq(self._irq, trigger, hard=True)

        now = time.ticks_ms()
        self._raw_pressed = self._pressed = (self._button_pin.value() == 0)
        self._raw_since = now
        self._pressed_at = now
        self._long_sent = self._pressed  # ignore a button held at boot

    def _irq(self, _pin):
        # Runs in hard-IRQ context: no allocation, keep it tiny.
        state = (self._clk_pin.value() << 1) | self._dt_pin.value()
        move = _TRANSITIONS[(self._pin_state << 2) | state]
        if move == _SKIP:
            self._step_count += self._direction + self._direction
        elif move:
            self._step_count += move
            self._direction = move
        self._pin_state = state
        if state in self._rest:
            # at a detent: round to whole clicks, drop the remainder
            steps = self._step_count
            half = self.steps_per_detent >> 1
            if steps >= half:
                self._pending_clicks += (steps + half) // self.steps_per_detent
            elif steps <= -half:
                self._pending_clicks -= (half - steps) // self.steps_per_detent
            self._step_count = 0

    def _take_detents(self):
        irq_state = disable_irq()
        self._irq(None)  # catch up on an edge the IRQ may have missed
        clicks = self._pending_clicks
        self._pending_clicks = 0
        enable_irq(irq_state)
        return -clicks if self.reverse else clicks

    def _poll_button(self, now, out):
        raw = self._button_pin.value() == 0
        if raw != self._raw_pressed:
            self._raw_pressed = raw
            self._raw_since = now
        elif (raw != self._pressed and
              time.ticks_diff(now, self._raw_since) >= self.debounce_ms):
            self._pressed = raw
            if raw:
                self._pressed_at = now
                self._long_sent = False
            elif not self._long_sent:
                out.append((CLICK, 0))
        if (self._pressed and not self._long_sent
                and time.ticks_diff(now, self._pressed_at) >= self.long_ms):
            self._long_sent = True
            out.append((LONG, 0))

    def poll(self):
        """Events since the last call: (ROTATE, +-clicks), (CLICK, 0), (LONG,
        0)."""
        out = []
        clicks = self._take_detents()
        if clicks:
            out.append((ROTATE, clicks))
        self._poll_button(time.ticks_ms(), out)
        return out
