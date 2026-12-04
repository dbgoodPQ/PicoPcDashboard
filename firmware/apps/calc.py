"""Calculator (Tools): a keypad on the round screen.

Rotate = move the highlight (clockwise: left to right, row by row down,
         then the = key filling the bottom; wraps around), click = press
         the key, long press = back to Tools.

Works like a pocket calculator: left to right (2 + 3 x 4 = 20), pressing
another operator shows the result so far, two operators in a row keep the
last one, = again repeats the last operation (5 + 2 = = = -> 7, 9, 11).
C clears everything but the memory; < deletes the last digit typed. M+
adds the number shown to the memory, MR recalls it, MC clears it; "M"
shows while it isn't 0.

The maths is exact decimal (whole numbers and a decimal point): the Pico's
floats only keep about 7 digits. +, - and x are exact; / is rounded to
what fits. Up to DIGITS digits; a result that doesn't fit, or a division
by zero, shows Error until C.
"""

import math
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui

CX = ui.CX
DIGITS = 10
DIV_SCALE = 12                 # decimals worked out for / before rounding

KEYS = ("MC", "MR", "M+", "C",
        "7", "8", "9", "/",
        "4", "5", "6", "x",
        "1", "2", "3", "-",
        "0", ".", "<", "+",
        "=")                   # (the bottom of the circle)
COLS = 4
KEY_H, GAP = 26, 2
EDGE_R = 118                   # the outer keys reach out to this radius
MID_W = 50                     # the two middle columns (same every row)
GRID_Y = 78
DISPLAY_Y = 60
SEP_Y = 71                     # line between the result and the keypad
TOP_Y = 46                     # line above the result (dark grey above it)
MARK_Y = 34                    # "M" and the pending operator (in the top)

KEY_C = ui.rgb(45, 45, 55)     # key face
OP_C = ui.ORANGE
EQ_C = ui.GREEN
CLEAR_C = ui.RED
MEM_C = ui.CYAN
OPS = "+-x/"


# ---- exact decimals: (n, s) = n / 10**s, s >= 0 ----
def _norm(n, s):
    while s and n % 10 == 0:
        n //= 10
        s -= 1
    return (n, s)


def _align(a, b):
    (n1, s1), (n2, s2) = a, b
    s = max(s1, s2)
    return n1 * 10 ** (s - s1), n2 * 10 ** (s - s2), s


def _round_div(p, q):
    """p / q rounded half away from zero (q > 0)."""
    if p < 0:
        return -((-p * 2 + q) // (2 * q))
    return (p * 2 + q) // (2 * q)


def parse(t):
    """'12.5' -> (125, 1)."""
    neg = t.startswith("-")
    if neg:
        t = t[1:]
    if "." in t:
        i, f = t.split(".")
    else:
        i, f = t, ""
    n = int((i or "0") + f)
    return _norm(-n if neg else n, len(f))


def fmt(a):
    """(125, 1) -> '12.5'."""
    n, s = a
    t = str(abs(n))
    if s:
        t = "0" * max(0, s + 1 - len(t)) + t
        t = t[:-s] + "." + t[-s:]
    return ("-" if n < 0 else "") + t


def fit(a):
    """a rounded to DIGITS digits in all, or None when the whole part is
    too long."""
    n, s = a
    whole = len(str(abs(n) // 10 ** s))
    if whole > DIGITS:
        return None
    keep = DIGITS - whole
    if s > keep:
        n = _round_div(n, 10 ** (s - keep))
        s = keep
    n, s = _norm(n, s)
    if len(str(abs(n) // 10 ** s)) > DIGITS:   # (rounded up: 9.99 -> 10)
        return None
    return (n, s)


def apply(a, op, b):
    """a op b, fitted; None = Error."""
    if op == "/":
        if b[0] == 0:
            return None
        (n1, s1), (n2, s2) = a, b
        p = n1 * 10 ** (s2 + DIV_SCALE)
        q = n2 * 10 ** s1
        if q < 0:
            p, q = -p, -q
        return fit(_norm(_round_div(p, q), DIV_SCALE))
    if op == "x":
        return fit(_norm(a[0] * b[0], a[1] + b[1]))
    n1, n2, s = _align(a, b)
    return fit(_norm(n1 + n2 if op == "+" else n1 - n2, s))


ROW_N = len(KEYS) // COLS             # (= is under the rows)
# column edges: the middle two are fixed; the outer ones run to the circle
MID_L = CX - GAP // 2 - MID_W          # left of the 2nd column
MID_R = CX + GAP // 2 + MID_W          # right end of the 3rd column
OUT_L = MID_L - GAP                    # right end of the 1st column
OUT_R = MID_R + GAP                    # left of the 4th column


def edge(y):
    """Half the width of the circle (radius EDGE_R) on pixel line y."""
    d = y + 0.5 - ui.CY
    return math.sqrt(max(0.0, EDGE_R * EDGE_R - d * d))


def span(c, y):
    """(x0, x1) covered by column c on pixel line y (x1 not included)."""
    if c == 0:
        return int(math.ceil(CX - edge(y))), OUT_L
    if c == 1:
        return MID_L, CX - GAP // 2
    if c == 2:
        return CX + GAP // 2, MID_R
    return OUT_R, int(CX + edge(y))


def row_y(r):
    return GRID_Y + r * (KEY_H + GAP)


def label_x(c, r):
    """Where a key's label is centred: the middle of what shows of the key
    on its middle line."""
    x0, x1 = span(c, row_y(r) + KEY_H // 2)
    return (x0 + x1) // 2


SEP_HALF = int(edge(SEP_Y))
TOP_HALF = int(edge(TOP_Y))
BOTTOM_Y = GRID_Y + ROW_N * (KEY_H + GAP)   # the = key, below the rows
EQ_Y = (BOTTOM_Y + ui.CY + EDGE_R) // 2     # its label


def fill_cap(fb, y0, y1, c):
    """Fill pixel lines y0..y1-1 across the circle."""
    for y in range(y0, y1):
        h = edge(y)
        x0 = int(math.ceil(CX - h))
        x1 = int(CX + h)
        if x1 > x0:
            fb.hline(x0, y, x1 - x0, c)


ZERO = (0, 0)


class CalcTool(App):
    """Pocket calculator with a memory."""

    name = "Calc"
    color = ui.CYAN

    def __init__(self, ctx):
        super().__init__(ctx)
        self.sel = 4               # on "7"
        self.mem = ZERO
        self.clear()

    def clear(self):
        self.acc = None            # left operand
        self.op = None             # pending operator
        self.cur = None            # right operand (typed or recalled)
        self.entry = None          # the text being typed
        self.shown = ZERO          # last result
        self.last = None           # (op, b) for a repeated =
        self.error = False

    # ---- input ----
    def on_event(self, evt, val):
        if evt == ROTATE:
            self.sel = (self.sel + val) % len(KEYS)
        elif evt == CLICK:
            self.press(KEYS[self.sel])
        elif evt == LONG:
            self.ctx.apps.pop()

    def press(self, k):
        if k == "C":
            self.clear()
        elif self.error:
            return                 # only C clears an Error
        elif k in "0123456789.":
            self._digit(k)
        elif k in OPS:
            self._op(k)
        elif k == "=":
            self._equals()
        elif k == "<":
            self._back()
        elif k == "M+":
            r = apply(self.mem, "+", self.value())
            if r is None:
                self.error = True
            else:
                self.mem = r
            self.entry = None      # the next digit starts a new number
        elif k == "MR":
            self.cur = self.mem
            self.entry = None
        elif k == "MC":
            self.mem = ZERO

    def _digit(self, k):
        e = self.entry
        if e is None:
            e = "0." if k == "." else k
        elif k == "." and "." in e:
            return
        elif sum(1 for ch in e if ch.isdigit()) >= DIGITS:
            return
        elif e == "0" and k != ".":
            e = k
        else:
            e += k
        self.entry = e
        self.cur = parse(e)

    def _back(self):
        """Delete the last character typed (only while typing)."""
        if self.entry is None:
            return
        e = self.entry[:-1]
        if e in ("", "-"):
            e = "0"
        self.entry = e
        self.cur = parse(e)

    def _result(self, r):
        if r is None:
            self.error = True
            return ZERO
        return r

    def _op(self, k):
        if self.cur is not None:
            if self.acc is not None and self.op:
                self.acc = self._result(apply(self.acc, self.op, self.cur))
            else:
                self.acc = self.cur
            self.cur = None
            self.entry = None
        elif self.acc is None:
            self.acc = self.shown          # go on from the last result
        self.op = k
        self.shown = self.acc
        self.last = None

    def _equals(self):
        if self.op and self.acc is not None:
            b = self.cur if self.cur is not None else self.acc
            self.shown = self._result(apply(self.acc, self.op, b))
            self.last = (self.op, b)
            self.acc = self.op = None
        elif self.cur is not None:
            self.shown = self.cur
        elif self.last:
            self.shown = self._result(apply(self.shown, *self.last))
        self.cur = None
        self.entry = None

    def value(self):
        """The number on the display."""
        return self.cur if self.cur is not None else self.shown

    def display(self):
        if self.error:
            return "Error"
        if self.entry is not None:
            return self.entry
        return fmt(self.value())

    # ---- drawing ----
    def frame_key(self):
        return (self.sel, self.display(), self.mem != ZERO, self.op)

    def _key_color(self, k):
        if k in OPS:
            return OP_C
        if k == "=":
            return EQ_C
        if k == "C":
            return CLEAR_C
        if k[0] == "M":
            return MEM_C
        return ui.WHITE

    def draw(self, fb):
        fill_cap(fb, ui.CY - EDGE_R, TOP_Y, KEY_C)
        eq = len(KEYS) - 1               # the = key: the bottom cap
        fill_cap(fb, BOTTOM_Y, ui.CY + EDGE_R,
                 EQ_C if self.sel == eq else KEY_C)
        ui.text(fb, "=", CX, EQ_Y, 0 if self.sel == eq else EQ_C, 2)
        d = self.display()
        ui.text(fb, d, CX, DISPLAY_Y, ui.RED if self.error else ui.WHITE,
                2 if len(d) <= 12 else 1)
        if self.mem != ZERO:
            ui.text(fb, "M", CX - 20, MARK_Y, MEM_C)
        if self.op:
            ui.text(fb, self.op, CX + 20, MARK_Y, OP_C)
        fb.hline(CX - TOP_HALF, TOP_Y, 2 * TOP_HALF + 1, ui.GREY)
        fb.hline(CX - SEP_HALF, SEP_Y, 2 * SEP_HALF + 1, ui.GREY)
        for i in range(ROW_N * COLS):
            k = KEYS[i]
            r, c = divmod(i, COLS)
            y = row_y(r)
            col = self._key_color(k)
            face = col if i == self.sel else KEY_C
            if c in (1, 2):
                x0, x1 = span(c, y)
                fb.fill_rect(x0, y, x1 - x0, KEY_H, face)
            else:                       # follows the round edge
                for yy in range(y, y + KEY_H):
                    x0, x1 = span(c, yy)
                    if x1 > x0:
                        fb.hline(x0, yy, x1 - x0, face)
            ui.text(fb, k, label_x(c, r), y + KEY_H // 2,
                    0 if i == self.sel else col, 2)
