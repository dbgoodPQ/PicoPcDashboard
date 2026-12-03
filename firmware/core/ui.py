"""Drawing helpers for the round 240x240 screen."""

import math
import framebuf
from array import array

W = H = 240
CX = CY = 120
_D2R = 0.017453292519943
D2R = _D2R  # degrees -> radians


def clamp(v, lo, hi):
    """v limited to lo..hi."""
    return lo if v < lo else hi if v > hi else v


def ang_diff(a, b):
    """Signed smallest angle a - b in degrees, -180..180."""
    return (a - b + 180) % 360 - 180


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

# Scaled text is drawn glyph by glyph: each (character, scale) is rendered
# once into a 1-bit buffer and cached, then drawn with a C-level blit using a
# 2-colour palette (index 0 = transparent). Caching glyphs instead of whole
# strings keeps memory bounded when numbers change every frame (the old
# per-string cache could grow to ~30 KB and fragment the heap).
# The glyph bitmaps live in one pool allocated at import (early, while the
# heap is clean), so cached glyphs never scatter through the heap.
_GLYPH_POOL = 8192      # bytes; when full the cache restarts from empty
_pool = bytearray(_GLYPH_POOL)
_pool_mv = memoryview(_pool)
_glyph_cache = {}
_glyph_bytes = 0        # bytes of the pool in use
_pal_cache = {}


def clear_caches():
    """Drop cached glyphs (e.g. to recover from a MemoryError)."""
    global _glyph_bytes
    _glyph_cache.clear()
    _glyph_bytes = 0


def _scaled_glyphs(target, s, x0, y0, scale, color):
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
                    target.fill_rect(bx + start * scale, y0 + gy * scale,
                                     (gx - start) * scale, scale, color)
                else:
                    gx += 1


def _palette(color):
    p = _pal_cache.get(color)
    if p is None:
        p = framebuf.FrameBuffer(bytearray(4), 2, 1, framebuf.RGB565)
        p.pixel(0, 0, 0)
        p.pixel(1, 0, color)
        _pal_cache[color] = p
    return p


def _glyph(ch, scale):
    global _glyph_bytes
    key = ord(ch) * 16 + scale
    m = _glyph_cache.get(key)
    if m is None:
        size = 8 * scale * scale          # ((8s + 7) // 8) * 8s bytes
        if _glyph_bytes + size > _GLYPH_POOL:
            _glyph_cache.clear()
            _glyph_bytes = 0
        mv = _pool_mv[_glyph_bytes:_glyph_bytes + size]
        for i in range(size):
            mv[i] = 0
        m = framebuf.FrameBuffer(mv, 8 * scale, 8 * scale, framebuf.MONO_HLSB)
        _scaled_glyphs(m, ch, 0, 0, scale, 1)
        _glyph_cache[key] = m
        _glyph_bytes += size
    return m


def text(fb, s, cx, cy, color, scale=1):
    """Draw text centred on (cx, cy) using the built-in 8x8 font, scaled."""
    x0 = cx - (len(s) * 8 * scale) // 2
    y0 = cy - 4 * scale
    if scale == 1:
        fb.text(s, x0, y0, color)
        return
    if color == 0:  # black can't go through the transparent-key palette
        _scaled_glyphs(fb, s, x0, y0, scale, 0)
        return
    pal = _palette(color)
    step = 8 * scale
    for ch in s:
        if ch != " ":
            fb.blit(_glyph(ch, scale), x0, y0, 0, pal)
        x0 += step


# ---------- shapes ----------
_quad = array("h", [0] * 8)


def polar(cx, cy, r, deg):
    """Screen point at radius r and angle deg (0 = right, clockwise) around
    (cx, cy)."""
    a = deg * _D2R
    return int(cx + r * math.cos(a) + 0.5), int(cy + r * math.sin(a) + 0.5)


def arc(fb, cx, cy, r_out, thick, a0, a1, color, step=3, grid=None):
    """Filled arc band. Angles in degrees, 0 = right, clockwise.
    grid: cut the slices at grid + k*step, so an arc drawn in several
    pieces has the same edge pixels as one drawn at once (partial redraws)."""
    if a1 <= a0:
        return
    r_in = r_out - thick
    a = a0
    ca = math.cos(a * _D2R)
    sa = math.sin(a * _D2R)
    q = _quad
    while a < a1:
        if grid is None:
            b = a + step
        else:
            b = grid + (int((a - grid) // step) + 1) * step
        if b > a1:
            b = a1
        cb = math.cos(b * _D2R)
        sb = math.sin(b * _D2R)
        q[0] = int(cx + r_out * ca + 0.5)
        q[1] = int(cy + r_out * sa + 0.5)
        q[2] = int(cx + r_out * cb + 0.5)
        q[3] = int(cy + r_out * sb + 0.5)
        q[4] = int(cx + r_in * cb + 0.5)
        q[5] = int(cy + r_in * sb + 0.5)
        q[6] = int(cx + r_in * ca + 0.5)
        q[7] = int(cy + r_in * sa + 0.5)
        fb.poly(0, 0, q, color, True)
        a = b
        ca, sa = cb, sb


def arc_bbox(cx, cy, r_out, thick, a0, a1):
    """Bounding rect (x, y, w, h) of an arc band, with a 1px margin."""
    r_in = r_out - thick
    angles = [a0, a1]
    q = (int(a0 // 90) + 1) * 90
    while q < a1:
        angles.append(q)
        q += 90
    xs = []
    ys = []
    for a in angles:
        c = math.cos(a * _D2R)
        s = math.sin(a * _D2R)
        xs.append(cx + r_out * c)
        xs.append(cx + r_in * c)
        ys.append(cy + r_out * s)
        ys.append(cy + r_in * s)
    x0 = int(min(xs)) - 1
    y0 = int(min(ys)) - 1
    return (x0, y0, int(max(xs)) + 3 - x0, int(max(ys)) + 3 - y0)


def union(a, b):
    """Union of two rects (x, y, w, h); either may be None."""
    if a is None:
        return b
    if b is None:
        return a
    x0 = min(a[0], b[0])
    y0 = min(a[1], b[1])
    x1 = max(a[0] + a[2], b[0] + b[2])
    y1 = max(a[1] + a[3], b[1] + b[3])
    return (x0, y0, x1 - x0, y1 - y0)


def circle(fb, x, y, r, color, fill=True):
    """Circle of radius r at (x, y), filled by default."""
    fb.ellipse(x, y, r, r, color, fill)


def _cap(fb, r_out, thick, deg, color):
    x, y = polar(CX, CY, r_out - thick / 2, deg)
    fb.ellipse(x, y, thick // 2, thick // 2, color, True)


GAUGE_START = 135
GAUGE_SWEEP = 270
GAUGE_STEP = 6   # degrees per slice: ~40% faster than 3, edge error < 0.5 px


def gauge(fb, r_out, thick, pct, color, track=DARK):
    """270-degree gauge with rounded ends, open at the bottom."""
    a0 = GAUGE_START
    a_end = GAUGE_START + GAUGE_SWEEP
    arc(fb, CX, CY, r_out, thick, a0, a_end, track, GAUGE_STEP, GAUGE_START)
    _cap(fb, r_out, thick, a0, track)
    _cap(fb, r_out, thick, a_end, track)
    pct = max(0.0, min(100.0, pct))
    if pct > 0.5:
        a1 = a0 + GAUGE_SWEEP * pct / 100
        arc(fb, CX, CY, r_out, thick, a0, a1, color, GAUGE_STEP, GAUGE_START)
        _cap(fb, r_out, thick, a0, color)
        _cap(fb, r_out, thick, a1, color)


def gauge_angle(pct):
    """End angle of a gauge showing pct (0..100)."""
    return GAUGE_START + GAUGE_SWEEP * max(0.0, min(100.0, pct)) / 100


def gauge_delta(fb, r_out, thick, old_pct, new_pct, color, track=DARK):
    """Move a gauge drawn by gauge() from old_pct to new_pct (same colour)
    by redrawing only the slice in between. Returns the dirty rect, or
    None if nothing visible changed. Callers fall back to gauge() when the
    colour changes or a value is ~0 (no value arc / start cap)."""
    a_old = gauge_angle(old_pct)
    a_new = gauge_angle(new_pct)
    if int(a_old * 2) == int(a_new * 2):   # moved < 0.5 degree
        return None
    r_mid = r_out - thick / 2
    cap = (thick / 2 + 1) / r_mid / _D2R + 1      # cap radius in degrees
    a_end = GAUGE_START + GAUGE_SWEEP
    st = GAUGE_STEP
    g0 = GAUGE_START
    # 1. clear whole slices [g, h] around both the old and new end, 1 px
    #    wider than the band (removes the old rounded cap completely)
    # 2. repaint the track one slice further on each side (the black
    #    polygons can spill ~1 px past their end lines), then the value.
    # Slices are cut on the same grid as gauge(), so the result matches a
    # full redraw pixel for pixel.
    a0, a1 = min(a_old, a_new) - cap, max(a_old, a_new) + cap
    g = max(g0 + int((a0 - g0) // st) * st, g0)        # floor
    h = min(g0 - int((g0 - a1) // st) * st, a_end)     # ceil
    arc(fb, CX, CY, r_out + 1, thick + 2, g, h, BLACK, st, g0)
    lo = max(g - st, g0)
    hi = min(h + st, a_end)
    arc(fb, CX, CY, r_out, thick, lo, hi, track, st, g0)
    if hi >= a_end:
        _cap(fb, r_out, thick, a_end, track)
    arc(fb, CX, CY, r_out, thick, lo, a_new, color, st, g0)
    if lo <= g0:
        _cap(fb, r_out, thick, g0, color)
        lo = g0 - cap
    _cap(fb, r_out, thick, a_new, color)
    return arc_bbox(CX, CY, r_out + 1, thick + 2, lo, hi + cap)


def gauge_clear(fb, r_out, thick):
    """Erase a gauge (its 270 degrees and end caps, not the gap below)."""
    r_mid = r_out - thick / 2
    cap = (thick / 2 + 1) / r_mid / _D2R + 1
    arc(fb, CX, CY, r_out + 1, thick + 2, GAUGE_START - cap,
        GAUGE_START + GAUGE_SWEEP + cap, BLACK, GAUGE_STEP)


def text_rect(s, cx, cy, scale=1):
    """Rect (x, y, w, h) covered by text(s, cx, cy, ..., scale)."""
    w = len(s) * 8 * scale
    return (cx - w // 2, cy - 4 * scale, w, 8 * scale)


def page_dots(fb, count, index, y=222, color=WHITE, dim=GREY):
    """Row of dots under the screen: `index` of `count` pages."""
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
    """Colour for a load: red from 90 %, orange from 75 %, else base."""
    if pct >= 90:
        return RED
    if pct >= 75:
        return ORANGE
    return base
