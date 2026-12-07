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
from apps.catalogue import CALC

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
MID_WIDTH = 50                 # the two middle columns (same every row)
GRID_Y = 78
DISPLAY_Y = 60
SEP_Y = 71                     # line between the result and the keypad
TOP_Y = 46                     # line above the result (dark grey above it)
MARK_Y = 34                    # "M" and the pending operator (in the top)

KEY_COLOR = ui.rgb(45, 45, 55)  # key face
OP_COLOR = ui.ORANGE
EQUALS_COLOR = ui.GREEN
CLEAR_COLOR = ui.RED
MEMORY_COLOR = ui.CYAN
OPERATORS = "+-x/"


# ---- exact decimals: (num, scale) = num / 10**scale, scale >= 0 ----
def _normalize(num, scale):
    while scale and num % 10 == 0:
        num //= 10
        scale -= 1
    return (num, scale)


def _align(a, b):
    (num_a, scale_a), (num_b, scale_b) = a, b
    scale = max(scale_a, scale_b)
    return (num_a * 10 ** (scale - scale_a), num_b * 10 ** (scale - scale_b),
            scale)


def _round_div(numerator, denominator):
    """numerator / denominator rounded half away from zero (denominator >
    0)."""
    if numerator < 0:
        return -((-numerator * 2 + denominator) // (2 * denominator))
    return (numerator * 2 + denominator) // (2 * denominator)


def parse_number(text):
    """'12.5' -> (125, 1)."""
    neg = text.startswith("-")
    if neg:
        text = text[1:]
    if "." in text:
        whole, frac = text.split(".")
    else:
        whole, frac = text, ""
    num = int((whole or "0") + frac)
    return _normalize(-num if neg else num, len(frac))


def format_number(number):
    """(125, 1) -> '12.5'."""
    num, scale = number
    text = str(abs(num))
    if scale:
        text = "0" * max(0, scale + 1 - len(text)) + text
        text = text[:-scale] + "." + text[-scale:]
    return ("-" if num < 0 else "") + text


def fit_digits(number):
    """number rounded to DIGITS digits in all, or None when the whole part is
    too long."""
    num, scale = number
    whole = len(str(abs(num) // 10 ** scale))
    if whole > DIGITS:
        return None
    keep = DIGITS - whole
    if scale > keep:
        num = _round_div(num, 10 ** (scale - keep))
        scale = keep
    num, scale = _normalize(num, scale)
    if len(str(abs(num) // 10 ** scale)) > DIGITS:   # (rounded up: 9.99 -> 10)
        return None
    return (num, scale)


def calculate(left, operator, right):
    """left operator right, fitted; None = Error."""
    if operator == "/":
        if right[0] == 0:
            return None
        (num_a, scale_a), (num_b, scale_b) = left, right
        numerator = num_a * 10 ** (scale_b + DIV_SCALE)
        denominator = num_b * 10 ** scale_a
        if denominator < 0:
            numerator, denominator = -numerator, -denominator
        quotient = _round_div(numerator, denominator)
        return fit_digits(_normalize(quotient, DIV_SCALE))
    if operator == "x":
        return fit_digits(_normalize(left[0] * right[0], left[1] + right[1]))
    num_a, num_b, scale = _align(left, right)
    total = num_a + num_b if operator == "+" else num_a - num_b
    return fit_digits(_normalize(total, scale))


ROWS = len(KEYS) // COLS             # (= is under the rows)
# column edges: the middle two are fixed; the outer ones run to the circle
MID_LEFT = CX - GAP // 2 - MID_WIDTH     # left of the 2nd column
MID_RIGHT = CX + GAP // 2 + MID_WIDTH    # right end of the 3rd column
OUTER_LEFT_END = MID_LEFT - GAP          # right end of the 1st column
OUTER_RIGHT_START = MID_RIGHT + GAP      # left of the 4th column


def half_width(y):
    """Half the width of the circle (radius EDGE_R) on pixel line y."""
    dy = y + 0.5 - ui.CY
    return math.sqrt(max(0.0, EDGE_R * EDGE_R - dy * dy))


def column_span(col, y):
    """(x0, x1) covered by column col on pixel line y (x1 not included)."""
    if col == 0:
        return int(math.ceil(CX - half_width(y))), OUTER_LEFT_END
    if col == 1:
        return MID_LEFT, CX - GAP // 2
    if col == 2:
        return CX + GAP // 2, MID_RIGHT
    return OUTER_RIGHT_START, int(CX + half_width(y))


def row_y(row):
    return GRID_Y + row * (KEY_H + GAP)


def label_x(col, row):
    """Where a key's label is centred: the middle of what shows of the key
    on its middle line."""
    x0, x1 = column_span(col, row_y(row) + KEY_H // 2)
    return (x0 + x1) // 2


SEP_HALF = int(half_width(SEP_Y))
TOP_HALF = int(half_width(TOP_Y))
BOTTOM_Y = GRID_Y + ROWS * (KEY_H + GAP)   # the = key, below the rows
EQUALS_Y = (BOTTOM_Y + ui.CY + EDGE_R) // 2     # its label


def fill_cap(fb, y0, y1, color):
    """Fill pixel lines y0..y1-1 across the circle."""
    for y in range(y0, y1):
        half = half_width(y)
        x0 = int(math.ceil(CX - half))
        x1 = int(CX + half)
        if x1 > x0:
            fb.hline(x0, y, x1 - x0, color)


ZERO = (0, 0)


class CalcTool(App):
    """Pocket calculator with a memory."""

    name = CALC.name
    color = CALC.color
    icon = staticmethod(CALC.icon)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.selected = 4          # on "7"
        self.memory = ZERO
        self.clear()

    def clear(self):
        self.left = None           # left operand
        self.pending_op = None     # pending operator
        self.right = None          # right operand (typed or recalled)
        self.entry = None          # the text being typed
        self.shown = ZERO          # last result
        self.repeat = None         # (operator, right) for a repeated =
        self.error = False

    # ---- input ----
    def on_event(self, evt, val):
        if evt == ROTATE:
            self.selected = (self.selected + val) % len(KEYS)
        elif evt == CLICK:
            self.press(KEYS[self.selected])
        elif evt == LONG:
            self.ctx.apps.pop()

    def press(self, key):
        if key == "C":
            self.clear()
        elif self.error:
            return                 # only C clears an Error
        elif key in "0123456789.":
            self._digit(key)
        elif key in OPERATORS:
            self._operator(key)
        elif key == "=":
            self._equals()
        elif key == "<":
            self._back()
        elif key == "M+":
            total = calculate(self.memory, "+", self.value())
            if total is None:
                self.error = True
            else:
                self.memory = total
            self.entry = None      # the next digit starts a new number
        elif key == "MR":
            self.right = self.memory
            self.entry = None
        elif key == "MC":
            self.memory = ZERO

    def _digit(self, key):
        text = self.entry
        if text is None:
            text = "0." if key == "." else key
        elif key == "." and "." in text:
            return
        elif sum(1 for ch in text if ch.isdigit()) >= DIGITS:
            return
        elif text == "0" and key != ".":
            text = key
        else:
            text += key
        self.entry = text
        self.right = parse_number(text)

    def _back(self):
        """Delete the last character typed (only while typing)."""
        if self.entry is None:
            return
        text = self.entry[:-1]
        if text in ("", "-"):
            text = "0"
        self.entry = text
        self.right = parse_number(text)

    def _result(self, result):
        if result is None:
            self.error = True
            return ZERO
        return result

    def _operator(self, key):
        if self.right is not None:
            if self.left is not None and self.pending_op:
                self.left = self._result(
                    calculate(self.left, self.pending_op, self.right))
            else:
                self.left = self.right
            self.right = None
            self.entry = None
        elif self.left is None:
            self.left = self.shown          # go on from the last result
        self.pending_op = key
        self.shown = self.left
        self.repeat = None

    def _equals(self):
        if self.pending_op and self.left is not None:
            right_value = self.right if self.right is not None else self.left
            self.shown = self._result(
                calculate(self.left, self.pending_op, right_value))
            self.repeat = (self.pending_op, right_value)
            self.left = self.pending_op = None
        elif self.right is not None:
            self.shown = self.right
        elif self.repeat:
            self.shown = self._result(calculate(self.shown, *self.repeat))
        self.right = None
        self.entry = None

    def value(self):
        """The number on the display."""
        return self.right if self.right is not None else self.shown

    def display(self):
        if self.error:
            return "Error"
        if self.entry is not None:
            return self.entry
        return format_number(self.value())

    # ---- drawing ----
    def frame_key(self):
        return (self.selected, self.display(), self.memory != ZERO,
                self.pending_op)

    def _key_color(self, key):
        if key in OPERATORS:
            return OP_COLOR
        if key == "=":
            return EQUALS_COLOR
        if key == "C":
            return CLEAR_COLOR
        if key[0] == "M":
            return MEMORY_COLOR
        return ui.WHITE

    def draw(self, fb):
        fill_cap(fb, ui.CY - EDGE_R, TOP_Y, KEY_COLOR)
        equals_index = len(KEYS) - 1               # the = key: the bottom cap
        fill_cap(fb, BOTTOM_Y, ui.CY + EDGE_R,
                 EQUALS_COLOR if self.selected == equals_index else KEY_COLOR)
        ui.text(fb, "=", CX, EQUALS_Y,
                0 if self.selected == equals_index else EQUALS_COLOR, 2)
        text = self.display()
        ui.text(fb, text, CX, DISPLAY_Y, ui.RED if self.error else ui.WHITE,
                2 if len(text) <= 12 else 1)
        if self.memory != ZERO:
            ui.text(fb, "M", CX - 20, MARK_Y, MEMORY_COLOR)
        if self.pending_op:
            ui.text(fb, self.pending_op, CX + 20, MARK_Y, OP_COLOR)
        fb.hline(CX - TOP_HALF, TOP_Y, 2 * TOP_HALF + 1, ui.GREY)
        fb.hline(CX - SEP_HALF, SEP_Y, 2 * SEP_HALF + 1, ui.GREY)
        for i in range(ROWS * COLS):
            key = KEYS[i]
            row, col = divmod(i, COLS)
            y = row_y(row)
            key_color = self._key_color(key)
            face = key_color if i == self.selected else KEY_COLOR
            if col in (1, 2):
                x0, x1 = column_span(col, y)
                fb.fill_rect(x0, y, x1 - x0, KEY_H, face)
            else:                       # follows the round edge
                for line_y in range(y, y + KEY_H):
                    x0, x1 = column_span(col, line_y)
                    if x1 > x0:
                        fb.hline(x0, line_y, x1 - x0, face)
            ui.text(fb, key, label_x(col, row), y + KEY_H // 2,
                    0 if i == self.selected else key_color, 2)
