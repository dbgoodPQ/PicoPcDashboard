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
e = Encoder(CLK, DT, SW, steps_per_detent=2)
A, B = pins[CLK], pins[DT]

# Gray sequence for one direction starting at 00: 00 -> 01 -> 11 -> 10 -> 00
SEQ = [(0, 1), (1, 1), (1, 0), (0, 0)]
idx = 3                                 # 00 = SEQ[3]


def setp(a, b):
    A.v, B.v = a, b
    e._irq(None)


def click(direction, bounce=False):
    global idx
    for _ in range(2):
        idx = (idx + direction) % 4
        a, b = SEQ[idx]
        if bounce and random.random() < 0.5:
            pa, pb = SEQ[(idx - direction) % 4]
            setp(a, b)
            setp(pa, pb)
            setp(a, b)                  # chatter on the edge
        else:
            setp(a, b)


random.seed(3)
wrong = n = 0
first = None
for _ in range(300):
    mv = random.choice((1, -1)) * random.randint(1, 3)
    d = 1 if mv > 0 else -1
    for _ in range(abs(mv)):
        click(d, bounce=True)
        got = e._take_detents()
        if first is None:
            first = (d, got)            # learn this wiring's sign
        n += 1
        if got != d * first[0] * first[1]:
            wrong += 1
check(first[1] in (1, -1), "a detent gives one step")
check(wrong == 0, "%d bouncy clicks, %d wrong" % (n, wrong))

a, b = SEQ[idx]
na, nb = SEQ[(idx + 1) % 4]
setp(na, nb)
setp(a, b)                              # stray bounce out and back at rest
click(-1)
r1 = e._take_detents()
click(1)
r2 = e._take_detents()
check(abs(r1) == 1 and r2 == -r1,
      "after a stray bounce: %d then %d" % (r1, r2))
print("ENCODER OK")
