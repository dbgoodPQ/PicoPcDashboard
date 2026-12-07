"""Minimal GC9A01 (240x240 round) driver with a full RGB565 framebuffer.
Draw into `display.fb` (a framebuf.FrameBuffer), then call `display.show()`.

Note: the panel expects big-endian RGB565, framebuf stores little-endian.
Use core.ui.rgb() to build colours - it returns byte-swapped values.
"""

import time
import framebuf
from machine import Pin, SPI, PWM

WIDTH = 240
HEIGHT = 240

# (command, data, delay_ms)
_INIT = (
    (0xEF, b"", 0),
    (0xEB, b"\x14", 0),
    (0xFE, b"", 0),
    (0xEF, b"", 0),
    (0xEB, b"\x14", 0),
    (0x84, b"\x40", 0),
    (0x85, b"\xFF", 0),
    (0x86, b"\xFF", 0),
    (0x87, b"\xFF", 0),
    (0x88, b"\x0A", 0),
    (0x89, b"\x21", 0),
    (0x8A, b"\x00", 0),
    (0x8B, b"\x80", 0),
    (0x8C, b"\x01", 0),
    (0x8D, b"\x01", 0),
    (0x8E, b"\xFF", 0),
    (0x8F, b"\xFF", 0),
    (0xB6, b"\x00\x20", 0),
    (0x3A, b"\x05", 0),  # 16-bit colour
    (0x90, b"\x08\x08\x08\x08", 0),
    (0xBD, b"\x06", 0),
    (0xBC, b"\x00", 0),
    (0xFF, b"\x60\x01\x04", 0),
    (0xC3, b"\x13", 0),
    (0xC4, b"\x13", 0),
    (0xC9, b"\x22", 0),
    (0xBE, b"\x11", 0),
    (0xE1, b"\x10\x0E", 0),
    (0xDF, b"\x21\x0C\x02", 0),
    (0xF0, b"\x45\x09\x08\x08\x26\x2A", 0),
    (0xF1, b"\x43\x70\x72\x36\x37\x6F", 0),
    (0xF2, b"\x45\x09\x08\x08\x26\x2A", 0),
    (0xF3, b"\x43\x70\x72\x36\x37\x6F", 0),
    (0xED, b"\x1B\x0B", 0),
    (0xAE, b"\x77", 0),
    (0xCD, b"\x63", 0),
    (0x70, b"\x07\x07\x04\x0E\x0F\x09\x07\x08\x03", 0),
    (0xE8, b"\x34", 0),
    (0x62, b"\x18\x0D\x71\xED\x70\x70\x18\x0F\x71\xEF\x70\x70", 0),
    (0x63, b"\x18\x11\x71\xF1\x70\x70\x18\x13\x71\xF3\x70\x70", 0),
    (0x64, b"\x28\x29\xF1\x01\xF1\x00\x07", 0),
    (0x66, b"\x3C\x00\xCD\x67\x45\x45\x10\x00\x00\x00", 0),
    (0x67, b"\x00\x3C\x00\x00\x00\x01\x54\x10\x32\x98", 0),
    (0x74, b"\x10\x85\x80\x00\x00\x4E\x00", 0),
    (0x98, b"\x3E\x07", 0),
    (0x35, b"", 0),    # tearing effect on
    (0x21, b"", 0),    # inversion on (required by this panel)
    (0x11, b"", 120),  # sleep out
    (0x29, b"", 20),   # display on
)

# MADCTL values per rotation (MY=0x80, MX=0x40, MV=0x20); the BGR bit is
# added separately.
# Rotation 0 = no mirroring (verified on hardware: 0x40 mirrored the text).
_ROTATIONS = (0x00, 0x60, 0xC0, 0xA0)
_BGR = 0x08


class GC9A01:
    """GC9A01 240x240 round display on SPI, with a full RGB565 framebuffer in
    `fb`."""

    def __init__(self, spi_id, sck, mosi, cs, dc, rst, bl=None,
                 baudrate=40_000_000, rotation=0, bgr=True, miso=None):
        # The SPI peripheral always claims a MISO pin; its default (GP8 on
        # SPI1) collides with DC, so park it on an unused pin instead.
        spi_pins = {"miso": Pin(miso)} if miso is not None else {}
        self.spi = SPI(spi_id, baudrate=baudrate, polarity=0, phase=0,
                       sck=Pin(sck), mosi=Pin(mosi), **spi_pins)
        self.cs = Pin(cs, Pin.OUT, value=1)
        self.dc = Pin(dc, Pin.OUT, value=0)
        self.rst = Pin(rst, Pin.OUT, value=1)
        self._backlight = None
        if bl is not None:
            self._backlight = PWM(Pin(bl))
            self._backlight.freq(1000)
            self._backlight.duty_u16(0)

        # Allocate the big buffer first, while the heap is still unfragmented
        self.buffer = bytearray(WIDTH * HEIGHT * 2)
        self._buffer_view = memoryview(self.buffer)
        self.fb = framebuf.FrameBuffer(self.buffer, WIDTH, HEIGHT,
                                       framebuf.RGB565)

        self._full_window = b"\x00\x00\x00\xEF"  # 0..239
        self._reset()
        for cmd, data, delay in _INIT:
            self._command(cmd, data)
            if delay:
                time.sleep_ms(delay)
        self.rotation(rotation, bgr)
        self.fb.fill(0)
        self.show()
        self.brightness(100)

    def _command(self, cmd, data=b""):
        self.cs(0)
        self.dc(0)
        self.spi.write(bytes((cmd,)))
        if data:
            self.dc(1)
            self.spi.write(data)
        self.cs(1)

    def _reset(self):
        self.rst(1)
        time.sleep_ms(10)
        self.rst(0)
        time.sleep_ms(10)
        self.rst(1)
        time.sleep_ms(120)

    def rotation(self, index, bgr=True):
        """Set the panel rotation (0..3, 90 degree steps)."""
        madctl = _ROTATIONS[index & 3] | (_BGR if bgr else 0)
        self._command(0x36, bytes((madctl,)))

    def brightness(self, percent):
        """Set the backlight (0..100 %) when it has a PWM pin."""
        if self._backlight is None:
            return
        percent = max(0, min(100, int(percent)))
        self._backlight.duty_u16(percent * 65535 // 100)

    def show(self):
        """Push the whole framebuffer to the panel (~46 ms: the SPI clock is
        capped at 24 MHz on this build, see config.DISPLAY_BAUD)."""
        self._command(0x2A, self._full_window)
        self._command(0x2B, self._full_window)
        self.cs(0)
        self.dc(0)
        self.spi.write(b"\x2C")
        self.dc(1)
        self.spi.write(self.buffer)
        self.cs(1)

    def show_rect(self, x, y, w, h):
        """Push only a rectangle of the framebuffer (fast partial update)."""
        if x < 0:
            w += x
            x = 0
        if y < 0:
            h += y
            y = 0
        if x + w > WIDTH:
            w = WIDTH - x
        if y + h > HEIGHT:
            h = HEIGHT - y
        if w <= 0 or h <= 0:
            return
        x1 = x + w - 1
        y1 = y + h - 1
        self._command(0x2A, bytes((0, x, 0, x1)))  # all coords < 256
        self._command(0x2B, bytes((0, y, 0, y1)))
        self.cs(0)
        self.dc(0)
        self.spi.write(b"\x2C")
        self.dc(1)
        view = self._buffer_view
        row_bytes = WIDTH * 2
        if w == WIDTH:
            self.spi.write(view[y * row_bytes:(y1 + 1) * row_bytes])
        else:
            start = (y * WIDTH + x) * 2
            span_bytes = w * 2
            for _ in range(h):
                self.spi.write(view[start:start + span_bytes])
                start += row_bytes
        self.cs(1)
