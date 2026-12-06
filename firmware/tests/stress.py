"""On-device stress test: random knob input wanders through every screen for
~5 minutes, counting MemoryErrors and checking
that 1 KB / 4 KB blocks can still be allocated.
Run (agent stopped): mpremote run tests/stress.py
settings.json is restored afterwards (the walk may reset best scores).
"""
import gc
import random
import time

import main
from core import ui
from core.events import CLICK, LONG, ROTATE

try:
    saved = open("settings.json").read()
except OSError:
    saved = None
main.init_display()
ctx = main.build()


class FakeEncoder:
    def __init__(self):
        self.queue = []

    def poll(self):
        events, self.queue = self.queue, []
        return events


def random_event():
    roll = random.random()
    if roll < 0.62:
        return ROTATE, random.choice((1, -1))
    return (CLICK, 0) if roll < 0.9 else (LONG, 0)


encoder = FakeEncoder()
ctx.encoder = encoder
FRAMES = 9000
mem_errors = 0
min_free = 10 ** 9
fails = {1024: 0, 4096: 0}
visits = {}
last = time.ticks_ms()
frame_ms = 1000 // 30
for frame in range(FRAMES):
    now = time.ticks_ms()
    dt = time.ticks_diff(now, last)
    last = now
    if frame % 6 == 0:
        encoder.queue.append(random_event())
    try:
        main.step(ctx, dt)
    except MemoryError:
        mem_errors += 1
        ui.clear_caches()
        gc.collect()
    name = ctx.apps.top.name
    visits[name] = visits.get(name, 0) + 1
    if frame % 150 == 0:
        gc.collect()
        free = gc.mem_free()
        min_free = min(min_free, free)
        for size in fails:
            try:
                block = bytearray(size)
                del block
            except MemoryError:
                fails[size] += 1
        if frame % 1500 == 0:
            print("frame", frame, "free", free, "app", name)
    spare = frame_ms - time.ticks_diff(time.ticks_ms(), now)
    if spare > main.GC_MIN_SPARE_MS:
        gc.collect()
        spare = frame_ms - time.ticks_diff(time.ticks_ms(), now)
    if spare > 0:
        time.sleep_ms(spare)
if saved is not None:
    open("settings.json", "w").write(saved)
print("visits:", visits)
print("RESULT mem_errors=%d min_free=%d alloc_fail_1k=%d alloc_fail_4k=%d" % (
    mem_errors, min_free, fails[1024], fails[4096]))
