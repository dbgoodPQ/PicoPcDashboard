"""On-device check of the PC Stats partial redraw: feed random values, let
each page update itself with partial redraws, then redraw it in full and
compare the two images row by row. Also times partial vs full frames.
Run (agent stopped): mpremote run tests/test_stats_redraw.py
"""

import gc
import json
import math
import os
import random
import time

import main

main.init_display()
ctx = main.build()
display = main.display
stats = ctx.apps.top.items[0]
mv = memoryview(display.buffer)
ROW = 480


def feed(**kw):
    d = {"cpu": 30, "ram": 50, "gpu": 10, "cores": 12, "temp": 44,
         "disk_r": 100, "disk_w": 10, "net_rx": 50, "net_tx": 5,
         "bat": 80, "plug": True, "ram_used": 6.1, "ram_total": 11.4}
    d.update(kw)
    ctx.link._handle(json.dumps(d))


def frame():
    ctx.link.last_rx = time.ticks_ms()        # stay "connected"
    stats.update(33)
    t = time.ticks_us()
    stats.render(display)
    return time.ticks_diff(time.ticks_us(), t)


TMP = "_partial.bin"
SAMPLES = True      # print some differing pixels (position, colours)


def save_frame():
    with open(TMP, "wb") as f:
        f.write(mv)


def compare_frame():
    """(pixels differing, bounding box of differences) vs the saved frame."""
    n = 0
    x0 = y0 = 999
    x1 = y1 = -1
    row = bytearray(ROW)
    with open(TMP, "rb") as f:
        for y in range(240):
            f.readinto(row)
            cur = mv[y * ROW:(y + 1) * ROW]
            if row == cur:
                continue
            for x in range(240):
                i = 2 * x
                if row[i] != cur[i] or row[i + 1] != cur[i + 1]:
                    n += 1
                    if SAMPLES and n % 25 == 1:
                        dx, dy = x - 120, y - 120
                        print("   px (%d,%d) r=%.1f a=%d partial=%04x "
                              "full=%04x"
                              % (x, y, math.sqrt(dx * dx + dy * dy),
                                 math.degrees(math.atan2(dy, dx)) % 360,
                                 row[i] << 8 | row[i + 1],
                                 cur[i] << 8 | cur[i + 1]))
                    x0 = min(x0, x)
                    x1 = max(x1, x)
                    y0 = min(y0, y)
                    y1 = max(y1, y)
    return n, (x0, y0, x1, y1)


random.seed(5)
feed()
ctx.apps.push(stats)
pages = stats._pages()
total_bad = 0
for page in pages:
    stats.page_id = page
    stats._layout = None
    full_us = frame()
    part = []
    for i in range(12):                       # 12 samples with random values
        feed(cpu=random.randint(0, 100), ram=random.randint(0, 100),
             gpu=random.randint(0, 100), bat=random.randint(0, 100),
             disk_r=random.randint(0, 9000), net_rx=random.randint(0, 900),
             temp=random.randint(35, 80))
        for _ in range(20):                   # let the easing run
            part.append(frame())
    feed(cpu=42, ram=63, gpu=17, bat=71)      # settle on exact values
    for _ in range(40):
        frame()
    save_frame()
    stats._layout = None                      # same state, drawn in full
    frame()
    bad, box = compare_frame()
    total_bad += bad
    part.sort()
    print("%-4s full %3d ms | partial median %2d ms max %3d ms | "
          "pixels differing: %d %s"
          % (page, full_us // 1000, part[len(part) // 2] // 1000,
             part[-1] // 1000, bad, box if bad else ""))
    gc.collect()
os.remove(TMP)
print("RESULT pixels differing in total:", total_bad)
