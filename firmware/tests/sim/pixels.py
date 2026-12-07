"""A FrameBuffer that really draws, for tests that compare pixels.

A Python port of MicroPython v1.29's extmod/modframebuf.c (the drawing the
Pico does): RGB565 and MONO_HLSB buffers; fill, fill_rect, pixel, hline,
vline, rect, line, ellipse, poly, blit (key and palette) and text with the
built-in 8x8 font (extmod/font_petme128_8x8.h). It draws into the buffer it
is given, like the real one, so core.ui's glyph cache works unchanged.
Opt in with _stubs.use_pixels() before core.ui is imported.

Ported from MicroPython (http://micropython.org/), under its MIT licence:

  The MIT License (MIT)
  Copyright (c) 2013-2026 Damien P. George

  Permission is hereby granted, free of charge, to any person obtaining a
  copy of this software and associated documentation files (the
  "Software"), to deal in the Software without restriction, including
  without limitation the rights to use, copy, modify, merge, publish,
  distribute, sublicense, and/or sell copies of the Software, and to
  permit persons to whom the Software is furnished to do so, subject to
  the following conditions:

  The above copyright notice and this permission notice shall be included
  in all copies or substantial portions of the Software.

  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
  OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
  MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
  IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
  CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT
  OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR
  THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""

from array import array

MONO_HLSB = 3      # the values of framebuf's constants
RGB565 = 1
ELLIPSE_FILL = 0x10
ELLIPSE_ALL = 0x0F


def _cdiv(a, b):
    """C integer division (rounds toward zero)."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


class FrameBuffer:
    """framebuf.FrameBuffer for RGB565 and MONO_HLSB buffers."""

    def __init__(self, buf, width, height, fmt, stride=None):
        self.width = width
        self.height = height
        self.format = fmt
        stride = width if stride is None else stride
        if fmt == MONO_HLSB:
            stride = (stride + 7) & ~7
            self.buf = memoryview(buf)
        elif fmt == RGB565:
            self.buf = memoryview(buf).cast("B").cast("H")
        else:
            raise ValueError("format %r not ported" % fmt)
        self.stride = stride

    # ---- per format
    def _set(self, x, y, col):
        if self.format == RGB565:
            self.buf[x + y * self.stride] = col & 0xFFFF
        else:
            index = (x + y * self.stride) >> 3
            offset = 7 - (x & 7)
            self.buf[index] = ((self.buf[index] & ~(1 << offset)) |
                               ((col != 0) << offset))

    def _get(self, x, y):
        if self.format == RGB565:
            return self.buf[x + y * self.stride]
        index = (x + y * self.stride) >> 3
        return (self.buf[index] >> (7 - (x & 7))) & 1

    def _fill_rect(self, x, y, w, h, col):
        if self.format == RGB565:
            row = array("H", [col & 0xFFFF]) * w
            for yy in range(y, y + h):
                start = x + yy * self.stride
                self.buf[start:start + w] = row
        else:
            for yy in range(y, y + h):
                for xx in range(x, x + w):
                    self._set(xx, yy, col)

    # ---- shared helpers (modframebuf.c)
    def _set_checked(self, x, y, col, mask=1):
        if mask and 0 <= x < self.width and 0 <= y < self.height:
            self._set(x, y, col)

    def _clip_fill(self, x, y, w, h, col):
        if (h < 1 or w < 1 or x + w <= 0 or y + h <= 0 or
                y >= self.height or x >= self.width):
            return
        x_end = min(self.width, x + w)
        y_end = min(self.height, y + h)
        x = max(x, 0)
        y = max(y, 0)
        self._fill_rect(x, y, x_end - x, y_end - y, col)

    # ---- the FrameBuffer methods
    def fill(self, col):
        self._fill_rect(0, 0, self.width, self.height, col)

    def fill_rect(self, x, y, w, h, col):
        self._clip_fill(x, y, w, h, col)

    def pixel(self, x, y, col=None):
        if 0 <= x < self.width and 0 <= y < self.height:
            if col is None:
                return self._get(x, y)
            self._set(x, y, col)
        return None

    def hline(self, x, y, w, col):
        self._clip_fill(x, y, w, 1, col)

    def vline(self, x, y, h, col):
        self._clip_fill(x, y, 1, h, col)

    def rect(self, x, y, w, h, col, fill=False):
        if fill:
            self._clip_fill(x, y, w, h, col)
        else:
            self._clip_fill(x, y, w, 1, col)
            self._clip_fill(x, y + h - 1, w, 1, col)
            self._clip_fill(x, y, 1, h, col)
            self._clip_fill(x + w - 1, y, 1, h, col)

    def line(self, x1, y1, x2, y2, col):
        self._line(x1, y1, x2, y2, col)

    def _line(self, x1, y1, x2, y2, col):
        dx = x2 - x1
        if dx > 0:
            sx = 1
        else:
            dx, sx = -dx, -1
        dy = y2 - y1
        if dy > 0:
            sy = 1
        else:
            dy, sy = -dy, -1
        steep = dy > dx
        if steep:
            x1, y1 = y1, x1
            dx, dy = dy, dx
            sx, sy = sy, sx
        e = 2 * dy - dx
        for _ in range(dx):
            if steep:
                if 0 <= y1 < self.width and 0 <= x1 < self.height:
                    self._set(y1, x1, col)
            elif 0 <= x1 < self.width and 0 <= y1 < self.height:
                self._set(x1, y1, col)
            while e >= 0:
                y1 += sy
                e -= 2 * dx
            x1 += sx
            e += 2 * dy
        self._set_checked(x2, y2, col)

    def _ellipse_points(self, cx, cy, x, y, col, mask):
        if mask & ELLIPSE_FILL:
            if mask & 1:
                self._clip_fill(cx, cy - y, x + 1, 1, col)
            if mask & 2:
                self._clip_fill(cx - x, cy - y, x + 1, 1, col)
            if mask & 4:
                self._clip_fill(cx - x, cy + y, x + 1, 1, col)
            if mask & 8:
                self._clip_fill(cx, cy + y, x + 1, 1, col)
        else:
            self._set_checked(cx + x, cy - y, col, mask & 1)
            self._set_checked(cx - x, cy - y, col, mask & 2)
            self._set_checked(cx - x, cy + y, col, mask & 4)
            self._set_checked(cx + x, cy + y, col, mask & 8)

    def ellipse(self, cx, cy, xr, yr, col, fill=False, quadrants=None):
        mask = ELLIPSE_FILL if fill else 0
        mask |= ELLIPSE_ALL if quadrants is None else quadrants & ELLIPSE_ALL
        if xr == 0 and yr == 0:
            self._set_checked(cx, cy, col, mask & ELLIPSE_ALL)
            return
        two_a2 = 2 * xr * xr
        two_b2 = 2 * yr * yr
        x, y = xr, 0
        x_change = yr * yr * (1 - 2 * xr)
        y_change = xr * xr
        error = 0
        stop_x = two_b2 * xr
        stop_y = 0
        while stop_x >= stop_y:
            self._ellipse_points(cx, cy, x, y, col, mask)
            y += 1
            stop_y += two_a2
            error += y_change
            y_change += two_a2
            if 2 * error + x_change > 0:
                x -= 1
                stop_x -= two_b2
                error += x_change
                x_change += two_b2
        x, y = 0, yr
        x_change = yr * yr
        y_change = xr * xr * (1 - 2 * yr)
        error = 0
        stop_x = 0
        stop_y = two_a2 * yr
        while stop_x <= stop_y:
            self._ellipse_points(cx, cy, x, y, col, mask)
            x += 1
            stop_x += two_b2
            error += x_change
            x_change += two_b2
            if 2 * error + y_change > 0:
                y -= 1
                stop_y -= two_a2
                error += y_change
                y_change += two_a2

    def poly(self, x, y, coords, col, fill=False):
        n_poly = len(coords) // 2
        if n_poly == 0:
            return
        if not fill:
            px1, py1 = coords[0], coords[1]
            i = n_poly * 2 - 1
            while i >= 0:
                py2 = coords[i]
                px2 = coords[i - 1]
                i -= 2
                self._line(x + px1, y + py1, x + px2, y + py2, col)
                px1, py1 = px2, py2
            return
        ys = [coords[i * 2 + 1] for i in range(n_poly)]
        for row in range(min(ys), max(ys) + 1):
            nodes = []
            px1, py1 = coords[0], coords[1]
            i = n_poly * 2 - 1
            while i >= 0:
                py2 = coords[i]
                px2 = coords[i - 1]
                i -= 2
                if py1 != py2 and ((py1 > row >= py2) or
                                   (py1 <= row < py2)):
                    node = _cdiv(32 * px1 + _cdiv(32 * (px2 - px1) *
                                                  (row - py1), py2 - py1)
                                 + 16, 32)
                    nodes.append(node)
                elif row == max(py1, py2):
                    if py1 < py2:
                        self._set_checked(x + px2, y + py2, col)
                    elif py2 < py1:
                        self._set_checked(x + px1, y + py1, col)
                    else:
                        self._line(x + px1, y + py1, x + px2, y + py2, col)
                px1, py1 = px2, py2
            if not nodes:
                continue
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._clip_fill(x + nodes[i], y + row,
                                nodes[i + 1] - nodes[i] + 1, 1, col)

    def blit(self, source, x, y, key=-1, palette=None):
        if (x >= self.width or y >= self.height or -x >= source.width or
                -y >= source.height):
            return
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = max(0, -x), max(0, -y)
        x0_end = min(self.width, x + source.width)
        y0_end = min(self.height, y + source.height)
        while y0 < y0_end:
            source_x = x1
            for target_x in range(x0, x0_end):
                col = source._get(source_x, y1)
                if palette is not None:
                    col = palette._get(col, 0)
                if col != key:
                    self._set(target_x, y0, col)
                source_x += 1
            y1 += 1
            y0 += 1

    def text(self, s, x0, y0, col=1):
        for ch in s:
            code = ord(ch)
            if code < 32 or code > 127:
                code = 127
            columns = FONT[code - 32]
            for j in range(8):
                if 0 <= x0 < self.width:
                    bits = columns[j]
                    yy = y0
                    while bits:
                        if bits & 1 and 0 <= yy < self.height:
                            self._set(x0, yy, col)
                        bits >>= 1
                        yy += 1
                x0 += 1


# extmod/font_petme128_8x8.h: per character (32..127) 8 columns of 8
# pixels, LSB at the top
FONT = (
    b"\x00\x00\x00\x00\x00\x00\x00\x00",  # ' '
    b"\x00\x00\x00\x4f\x4f\x00\x00\x00",  # '!'
    b"\x00\x07\x07\x00\x00\x07\x07\x00",  # '"'
    b"\x14\x7f\x7f\x14\x14\x7f\x7f\x14",  # '#'
    b"\x00\x24\x2e\x6b\x6b\x3a\x12\x00",  # '$'
    b"\x00\x63\x33\x18\x0c\x66\x63\x00",  # '%'
    b"\x00\x32\x7f\x4d\x4d\x77\x72\x50",  # '&'
    b"\x00\x00\x00\x04\x06\x03\x01\x00",  # "'"
    b"\x00\x00\x1c\x3e\x63\x41\x00\x00",  # '('
    b"\x00\x00\x41\x63\x3e\x1c\x00\x00",  # ')'
    b"\x08\x2a\x3e\x1c\x1c\x3e\x2a\x08",  # '*'
    b"\x00\x08\x08\x3e\x3e\x08\x08\x00",  # '+'
    b"\x00\x00\x80\xe0\x60\x00\x00\x00",  # ','
    b"\x00\x08\x08\x08\x08\x08\x08\x00",  # '-'
    b"\x00\x00\x00\x60\x60\x00\x00\x00",  # '.'
    b"\x00\x40\x60\x30\x18\x0c\x06\x02",  # '/'
    b"\x00\x3e\x7f\x49\x45\x7f\x3e\x00",  # '0'
    b"\x00\x40\x44\x7f\x7f\x40\x40\x00",  # '1'
    b"\x00\x62\x73\x51\x49\x4f\x46\x00",  # '2'
    b"\x00\x22\x63\x49\x49\x7f\x36\x00",  # '3'
    b"\x00\x18\x18\x14\x16\x7f\x7f\x10",  # '4'
    b"\x00\x27\x67\x45\x45\x7d\x39\x00",  # '5'
    b"\x00\x3e\x7f\x49\x49\x7b\x32\x00",  # '6'
    b"\x00\x03\x03\x79\x7d\x07\x03\x00",  # '7'
    b"\x00\x36\x7f\x49\x49\x7f\x36\x00",  # '8'
    b"\x00\x26\x6f\x49\x49\x7f\x3e\x00",  # '9'
    b"\x00\x00\x00\x24\x24\x00\x00\x00",  # ':'
    b"\x00\x00\x80\xe4\x64\x00\x00\x00",  # ';'
    b"\x00\x08\x1c\x36\x63\x41\x41\x00",  # '<'
    b"\x00\x14\x14\x14\x14\x14\x14\x00",  # '='
    b"\x00\x41\x41\x63\x36\x1c\x08\x00",  # '>'
    b"\x00\x02\x03\x51\x59\x0f\x06\x00",  # '?'
    b"\x00\x3e\x7f\x41\x4d\x4f\x2e\x00",  # '@'
    b"\x00\x7c\x7e\x0b\x0b\x7e\x7c\x00",  # 'A'
    b"\x00\x7f\x7f\x49\x49\x7f\x36\x00",  # 'B'
    b"\x00\x3e\x7f\x41\x41\x63\x22\x00",  # 'C'
    b"\x00\x7f\x7f\x41\x63\x3e\x1c\x00",  # 'D'
    b"\x00\x7f\x7f\x49\x49\x41\x41\x00",  # 'E'
    b"\x00\x7f\x7f\x09\x09\x01\x01\x00",  # 'F'
    b"\x00\x3e\x7f\x41\x49\x7b\x3a\x00",  # 'G'
    b"\x00\x7f\x7f\x08\x08\x7f\x7f\x00",  # 'H'
    b"\x00\x00\x41\x7f\x7f\x41\x00\x00",  # 'I'
    b"\x00\x20\x60\x41\x7f\x3f\x01\x00",  # 'J'
    b"\x00\x7f\x7f\x1c\x36\x63\x41\x00",  # 'K'
    b"\x00\x7f\x7f\x40\x40\x40\x40\x00",  # 'L'
    b"\x00\x7f\x7f\x06\x0c\x06\x7f\x7f",  # 'M'
    b"\x00\x7f\x7f\x0e\x1c\x7f\x7f\x00",  # 'N'
    b"\x00\x3e\x7f\x41\x41\x7f\x3e\x00",  # 'O'
    b"\x00\x7f\x7f\x09\x09\x0f\x06\x00",  # 'P'
    b"\x00\x1e\x3f\x21\x61\x7f\x5e\x00",  # 'Q'
    b"\x00\x7f\x7f\x19\x39\x6f\x46\x00",  # 'R'
    b"\x00\x26\x6f\x49\x49\x7b\x32\x00",  # 'S'
    b"\x00\x01\x01\x7f\x7f\x01\x01\x00",  # 'T'
    b"\x00\x3f\x7f\x40\x40\x7f\x3f\x00",  # 'U'
    b"\x00\x1f\x3f\x60\x60\x3f\x1f\x00",  # 'V'
    b"\x00\x7f\x7f\x30\x18\x30\x7f\x7f",  # 'W'
    b"\x00\x63\x77\x1c\x1c\x77\x63\x00",  # 'X'
    b"\x00\x07\x0f\x78\x78\x0f\x07\x00",  # 'Y'
    b"\x00\x61\x71\x59\x4d\x47\x43\x00",  # 'Z'
    b"\x00\x00\x7f\x7f\x41\x41\x00\x00",  # '['
    b"\x00\x02\x06\x0c\x18\x30\x60\x40",  # '\\'
    b"\x00\x00\x41\x41\x7f\x7f\x00\x00",  # ']'
    b"\x00\x08\x0c\x06\x06\x0c\x08\x00",  # '^'
    b"\xc0\xc0\xc0\xc0\xc0\xc0\xc0\xc0",  # '_'
    b"\x00\x00\x01\x03\x06\x04\x00\x00",  # '`'
    b"\x00\x20\x74\x54\x54\x7c\x78\x00",  # 'a'
    b"\x00\x7f\x7f\x44\x44\x7c\x38\x00",  # 'b'
    b"\x00\x38\x7c\x44\x44\x6c\x28\x00",  # 'c'
    b"\x00\x38\x7c\x44\x44\x7f\x7f\x00",  # 'd'
    b"\x00\x38\x7c\x54\x54\x5c\x58\x00",  # 'e'
    b"\x00\x08\x7e\x7f\x09\x03\x02\x00",  # 'f'
    b"\x00\x98\xbc\xa4\xa4\xfc\x7c\x00",  # 'g'
    b"\x00\x7f\x7f\x04\x04\x7c\x78\x00",  # 'h'
    b"\x00\x00\x00\x7d\x7d\x00\x00\x00",  # 'i'
    b"\x00\x40\xc0\x80\x80\xfd\x7d\x00",  # 'j'
    b"\x00\x7f\x7f\x30\x38\x6c\x44\x00",  # 'k'
    b"\x00\x00\x41\x7f\x7f\x40\x00\x00",  # 'l'
    b"\x00\x7c\x7c\x18\x30\x18\x7c\x7c",  # 'm'
    b"\x00\x7c\x7c\x04\x04\x7c\x78\x00",  # 'n'
    b"\x00\x38\x7c\x44\x44\x7c\x38\x00",  # 'o'
    b"\x00\xfc\xfc\x24\x24\x3c\x18\x00",  # 'p'
    b"\x00\x18\x3c\x24\x24\xfc\xfc\x00",  # 'q'
    b"\x00\x7c\x7c\x04\x04\x0c\x08\x00",  # 'r'
    b"\x00\x48\x5c\x54\x54\x74\x20\x00",  # 's'
    b"\x04\x04\x3f\x7f\x44\x64\x20\x00",  # 't'
    b"\x00\x3c\x7c\x40\x40\x7c\x3c\x00",  # 'u'
    b"\x00\x1c\x3c\x60\x60\x3c\x1c\x00",  # 'v'
    b"\x00\x1c\x7c\x30\x18\x30\x7c\x1c",  # 'w'
    b"\x00\x44\x6c\x38\x38\x6c\x44\x00",  # 'x'
    b"\x00\x9c\xbc\xa0\xa0\xfc\x7c\x00",  # 'y'
    b"\x00\x44\x64\x74\x5c\x4c\x44\x00",  # 'z'
    b"\x00\x08\x08\x3e\x77\x41\x41\x00",  # '{'
    b"\x00\x00\x00\xff\xff\x00\x00\x00",  # '|'
    b"\x00\x41\x41\x77\x3e\x08\x08\x00",  # '}'
    b"\x00\x02\x03\x01\x03\x02\x03\x01",  # '~'
    b"\xaa\x55\xaa\x55\xaa\x55\xaa\x55",  # '\x7f'
)


# ---- pictures, for failing tests
def to_rgb(value):
    """A framebuffer pixel (byte-swapped RGB565, see core.ui.rgb) as
    (r, g, b)."""
    rgb565 = ((value & 0xFF) << 8) | (value >> 8)
    return ((rgb565 >> 8) & 0xF8, (rgb565 >> 3) & 0xFC, (rgb565 << 3) & 0xF8)


def save_png(path, width, height, pixel_rgb):
    """Write a PNG; pixel_rgb(x, y) -> (r, g, b)."""
    import struct
    import zlib
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            rows.extend(pixel_rgb(x, y))

    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2,
                                           0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(bytes(rows))))
        f.write(chunk(b"IEND", b""))
