"""On-device stress test: random knob input wanders through every screen for
~5 minutes while fake PC data arrives, counting MemoryErrors and checking
that 1 KB / 4 KB blocks can still be allocated.
Run (agent stopped): mpremote run tests/stress.py
settings.json is restored afterwards (the walk may reset best scores).
"""
import gc
import json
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
        self.q = []

    def poll(self):
        q, self.q = self.q, []
        return q


def fake_stats():
    """One line of PC stats as the agent sends it (random loads)."""
    return json.dumps({
        "cpu": random.randint(0, 100), "ram": 55,
        "gpu": random.randint(0, 40), "cores": 12, "temp": 44,
        "disk_r": random.randint(0, 9000), "disk_w": 30,
        "net_rx": random.randint(0, 900), "net_tx": 5, "bat": 90,
        "plug": True, "ram_used": 6.1, "ram_total": 11.4})


def random_event():
    r = random.random()
    if r < 0.62:
        return ROTATE, random.choice((1, -1))
    return (CLICK, 0) if r < 0.9 else (LONG, 0)


enc = FakeEncoder()
ctx.encoder = enc
FRAMES = 9000
mem_errors = 0
min_free = 10 ** 9
fails = {1024: 0, 4096: 0}
visits = {}
last = time.ticks_ms()
t_data = 0
frame_ms = 1000 // 30
for f in range(FRAMES):
    now = time.ticks_ms()
    dt = time.ticks_diff(now, last)
    last = now
    if time.ticks_diff(now, t_data) >= 1000:
        t_data = now
        ctx.link._handle(fake_stats())
    if f % 6 == 0:
        enc.q.append(random_event())
    try:
        main.step(ctx, dt)
    except MemoryError:
        mem_errors += 1
        ui.clear_caches()
        gc.collect()
    name = ctx.apps.top.name
    visits[name] = visits.get(name, 0) + 1
    if f % 150 == 0:
        gc.collect()
        fr = gc.mem_free()
        min_free = min(min_free, fr)
        for size in fails:
            try:
                b = bytearray(size)
                del b
            except MemoryError:
                fails[size] += 1
        if f % 1500 == 0:
            print("frame", f, "free", fr, "app", name)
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
