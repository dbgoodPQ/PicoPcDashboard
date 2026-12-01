# Drawing helpers for the round 240x240 screen.

import math
import framebuf
from array import array

W = H = 240
CX = CY = 120
_D2R = 0.017453292519943


def rgb(r, g, b):
    """RGB888 -> byte-swapped RGB565 for the GC9A01 framebuffer."""
    c = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
    return ((c & 0xFF) << 8) | (c >> 8)


BLACK = 0
WHITE = rgb(255, 255, 255)
GREY = rgb(120, 120, 120)
DARK = rgb(35, 35, 40)
CYAN = rgb(0, 200, 255)
PURPLE = rgb(180, 90, 255)
GREEN = rgb(40, 220, 120)
ORANGE = rgb(255, 150, 0)
RED = rgb(255, 50, 50)
YELLOW = rgb(255, 220, 0)

# ---------- text ----------
_gbuf = bytearray(8)
_gfb = framebuf.FrameBuffer(_gbuf, 8, 8, framebuf.MONO_HLSB)


def text(fb, s, cx, cy, color, scale=1):
    """Draw text centred on (cx, cy) using the built-in 8x8 font, scaled."""
    x0 = cx - (len(s) * 8 * scale) // 2
    y0 = cy - 4 * scale
    if scale == 1:
        fb.text(s, x0, y0, color)
        return
    for i, ch in enumerate(s):
        _gfb.fill(0)
        _gfb.text(ch, 0, 0, 1)
        bx = x0 + i * 8 * scale
        for gy in range(8):
            row = _gbuf[gy]
            if not row:
                continue
            gx = 0
            while gx < 8:
                if row & (0x80 >> gx):
                    start = gx
                    while gx < 8 and row & (0x80 >> gx):
                        gx += 1
                    fb.fill_rect(bx + start * scale, y0 + gy * scale,
                                 (gx - start) * scale, scale, color)
                else:
                    gx += 1


# ---------- shapes ----------
_quad = array("h", [0] * 8)


def polar(cx, cy, r, deg):
    a = deg * _D2R
    return int(cx + r * math.cos(a) + 0.5), int(cy + r * math.sin(a) + 0.5)


def arc(fb, cx, cy, r_out, thick, a0, a1, color, step=3):
    """Filled arc band. Angles in degrees, 0 = right, clockwise."""
    if a1 <= a0:
        return
    r_in = r_out - thick
    a = a0
    ca = math.cos(a * _D2R)
    sa = math.sin(a * _D2R)
    q = _quad
    while a < a1:
        b = a + step
        if b > a1:
            b = a1
        cb = math.cos(b * _D2R)
        sb = math.sin(b * _D2R)
        q[0] = int(cx + r_out * ca + 0.5); q[1] = int(cy + r_out * sa + 0.5)
        q[2] = int(cx + r_out * cb + 0.5); q[3] = int(cy + r_out * sb + 0.5)
        q[4] = int(cx + r_in * cb + 0.5);  q[5] = int(cy + r_in * sb + 0.5)
        q[6] = int(cx + r_in * ca + 0.5);  q[7] = int(cy + r_in * sa + 0.5)
        fb.poly(0, 0, q, color, True)
        a = b
        ca, sa = cb, sb


def circle(fb, x, y, r, color, fill=True):
    fb.ellipse(x, y, r, r, color, fill)


def _cap(fb, r_out, thick, deg, color):
    x, y = polar(CX, CY, r_out - thick / 2, deg)
    fb.ellipse(x, y, thick // 2, thick // 2, color, True)


GAUGE_START = 135
GAUGE_SWEEP = 270


def gauge(fb, r_out, thick, pct, color, track=DARK):
    """270-degree gauge with rounded ends, open at the bottom."""
    a0 = GAUGE_START
    a_end = GAUGE_START + GAUGE_SWEEP
    arc(fb, CX, CY, r_out, thick, a0, a_end, track)
    _cap(fb, r_out, thick, a0, track)
    _cap(fb, r_out, thick, a_end, track)
    pct = max(0.0, min(100.0, pct))
    if pct > 0.5:
        a1 = a0 + GAUGE_SWEEP * pct / 100
        arc(fb, CX, CY, r_out, thick, a0, a1, color)
        _cap(fb, r_out, thick, a0, color)
        _cap(fb, r_out, thick, a1, color)


def page_dots(fb, count, index, y=222, color=WHITE, dim=GREY):
    if count < 2:
        return
    gap = 12
    x0 = CX - (count - 1) * gap // 2
    for i in range(count):
        if i == index:
            fb.ellipse(x0 + i * gap, y, 3, 3, color, True)
        else:
            fb.ellipse(x0 + i * gap, y, 2, 2, dim, True)


def level_color(pct, base):
    if pct >= 90:
        return RED
    if pct >= 75:
        return ORANGE
    return base
