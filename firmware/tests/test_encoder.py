# Encoder test. Run with:  mpremote run tests/test_encoder.py   (Ctrl-C to stop)
# One click of the knob should print exactly one ROTATE +1 / -1.
# If you get 2 per click, set ENC_STEPS_PER_DETENT = 2 in config.py.

import time
import config
from drivers.encoder import Encoder
from core.events import ROTATE, CLICK, LONG

enc = Encoder(config.ENC_CLK, config.ENC_DT, config.ENC_SW,
              steps_per_detent=config.ENC_STEPS_PER_DETENT,
              long_ms=config.LONG_PRESS_MS, debounce_ms=config.DEBOUNCE_MS)
names = {ROTATE: "ROTATE", CLICK: "CLICK", LONG: "LONG"}
pos = 0
print("Turn / press the knob...")
while True:
    for evt, val in enc.poll():
        if evt == ROTATE:
            pos += val
            print("ROTATE", val, "pos =", pos)
        else:
            print(names[evt])
    time.sleep_ms(5)
