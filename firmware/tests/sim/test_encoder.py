"""KY-040 decoder: every detent counts exactly once, even with contact
bounce, and a stray bounce at rest never shifts later clicks by half a
step (the "click does nothing" bug).
Run: python firmware/tests/sim/test_encoder.py
"""

import random

import _stubs
from _stubs import check, pins

from drivers.encoder import Encoder    # noqa: E402

CLK, DT, SW = 14, 15, 13
_stubs.Pin.start = {CLK: 0, DT: 0}     # pins rest at 00
enc = Encoder(CLK, DT, SW, steps_per_detent=2)
clk_pin, dt_pin = pins[CLK], pins[DT]

# Gray sequence for one direction starting at 00: 00 -> 01 -> 11 -> 10 -> 00
GRAY_SEQUENCE = [(0, 1), (1, 1), (1, 0), (0, 0)]
seq_index = 3                                 # 00 = GRAY_SEQUENCE[3]


def set_pins(a, b):
    clk_pin.level, dt_pin.level = a, b
    enc._irq(None)


def click(direction, bounce=False):
    global seq_index
    for _ in range(2):
        seq_index = (seq_index + direction) % 4
        a, b = GRAY_SEQUENCE[seq_index]
        if bounce and random.random() < 0.5:
            prev_a, prev_b = GRAY_SEQUENCE[(seq_index - direction) % 4]
            set_pins(a, b)
            set_pins(prev_a, prev_b)
            set_pins(a, b)                  # chatter on the edge
        else:
            set_pins(a, b)


random.seed(3)
wrong = clicks = 0
first = None
for _ in range(300):
    move = random.choice((1, -1)) * random.randint(1, 3)
    step_dir = 1 if move > 0 else -1
    for _ in range(abs(move)):
        click(step_dir, bounce=True)
        got = enc._take_detents()
        if first is None:
            first = (step_dir, got)            # learn this wiring's sign
        clicks += 1
        if got != step_dir * first[0] * first[1]:
            wrong += 1
check(first[1] in (1, -1), "a detent gives one step")
check(wrong == 0, "%d bouncy clicks, %d wrong" % (clicks, wrong))

a, b = GRAY_SEQUENCE[seq_index]
next_a, next_b = GRAY_SEQUENCE[(seq_index + 1) % 4]
set_pins(next_a, next_b)
set_pins(a, b)                              # stray bounce out and back at rest
click(-1)
first_read = enc._take_detents()
click(1)
second_read = enc._take_detents()
check(abs(first_read) == 1 and second_read == -first_read,
      "after a stray bounce: %d then %d" % (first_read, second_read))
print("ENCODER OK")
