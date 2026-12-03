"""Display bring-up test. Run with:  mpremote run tests/test_display.py
(drivers/ and core/ must already be copied to the Pico; tests/ is not)
"""

import time
import config
from drivers.gc9a01 import GC9A01
from core import ui

d = GC9A01(config.DISPLAY_SPI_ID, config.DISPLAY_SCK, config.DISPLAY_MOSI,
           config.DISPLAY_CS, config.DISPLAY_DC, config.DISPLAY_RST,
           bl=config.DISPLAY_BL, baudrate=config.DISPLAY_BAUD,
           rotation=config.DISPLAY_ROTATION, bgr=config.DISPLAY_BGR,
           miso=config.DISPLAY_MISO)
fb = d.fb

for name, c in (("RED", ui.rgb(255, 0, 0)), ("GREEN", ui.rgb(0, 255, 0)),
                ("BLUE", ui.rgb(0, 0, 255))):
    fb.fill(c)
    ui.text(fb, name, ui.CX, ui.CY, ui.WHITE, 3)
    d.show()
    print("Showing", name, "- check the colour matches the word")
    time.sleep(1)

fb.fill(0)
ui.gauge(fb, 118, 14, 65, ui.CYAN)
ui.text(fb, "TOP", ui.CX, 30, ui.WHITE, 2)
ui.text(fb, "Hello!", ui.CX, ui.CY, ui.WHITE, 3)
t = time.ticks_ms()
d.show()
print("show() took", time.ticks_diff(time.ticks_ms(), t), "ms")
print("'TOP' should be at the top. If not, change DISPLAY_ROTATION.")
