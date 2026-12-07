"""GC9A01 display driver under stubbed SPI / PWM: it starts up (init
commands, a full black frame, backlight on when wired), show() sends the whole
framebuffer, show_rect() only the rectangle's rows, clipped to the screen.
(The other sim tests use a fake Display, so only this one runs the real
driver: a broken name in it would leave the Pico's screen black.)
Run: python firmware/tests/sim/test_gc9a01.py
"""

import _stubs                                # noqa: F401  (stubs)
from _stubs import check

import config                                # noqa: E402  (after the stubs)
from drivers.gc9a01 import GC9A01, WIDTH, HEIGHT    # noqa: E402

print("start-up")
display = GC9A01(config.DISPLAY_SPI_ID, config.DISPLAY_SCK,
                 config.DISPLAY_MOSI, config.DISPLAY_CS, config.DISPLAY_DC,
                 config.DISPLAY_RST, bl=config.DISPLAY_BL,
                 baudrate=config.DISPLAY_BAUD,
                 rotation=config.DISPLAY_ROTATION, bgr=config.DISPLAY_BGR,
                 miso=config.DISPLAY_MISO)
writes = display.spi.writes
check(writes[0] != b"" and len(writes) > 20, "init commands sent")
check(writes[-1] == bytes(WIDTH * HEIGHT * 2), "a black frame pushed")

print("show")
writes.clear()
display.show()
check(writes[-2] == b"\x2C" and len(writes[-1]) == WIDTH * HEIGHT * 2,
      "show() sends the whole framebuffer")

print("show_rect")
writes.clear()
display.show_rect(10, 20, 30, 4)
check(writes[1] == bytes((0, 10, 0, 39)) and
      writes[3] == bytes((0, 20, 0, 23)), "the window is the rectangle")
check([len(w) for w in writes[5:]] == [60] * 4, "only its 4 rows, 30 px each")
writes.clear()
display.show_rect(-5, 230, 20, 20)
check(writes[1] == bytes((0, 0, 0, 14)) and
      writes[3] == bytes((0, 230, 0, 239)), "clipped to the screen")
writes.clear()
display.show_rect(300, 0, 10, 10)
check(writes == [], "off screen: nothing sent")

print("backlight")
lit = GC9A01(config.DISPLAY_SPI_ID, config.DISPLAY_SCK, config.DISPLAY_MOSI,
             config.DISPLAY_CS, config.DISPLAY_DC, config.DISPLAY_RST, bl=21)
check(lit._backlight.duty == 65535, "on at start-up (100 %)")
lit.brightness(50)
check(lit._backlight.duty == 50 * 65535 // 100, "brightness 50 %")
print("GC9A01 OK")
