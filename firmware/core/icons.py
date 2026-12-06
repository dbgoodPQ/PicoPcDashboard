"""Small primitive-drawn icons (~24x24) centred on (x, y).
color = icon colour, bg = colour behind the icon (used for cut-outs).
"""

import math
from array import array


def _shape(pts, deg=0, dx=0, dy=0):
    """Polygon pts (x, y pairs) turned by deg (clockwise) and moved by
    (dx, dy), as an array for fb.poly. Rounded the same way on both sides
    of 0 so turned copies stay symmetric. Built once at import."""
    angle = math.radians(deg)
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    out = array("h")
    for point_x, point_y in pts:
        for coord in (dx + point_x * cos_a - point_y * sin_a,
                      dy + point_x * sin_a + point_y * cos_a):
            out.append(int(coord + 0.5) if coord >= 0 else -int(-coord + 0.5))
    return out


_TOOTH = ((-2, -11), (2, -11), (2, -5), (-2, -5))
_GEAR_TEETH = tuple(_shape(_TOOTH, k * 45) for k in range(8))
# wrench on the diagonal: open-end head top right, ring end bottom left
_WRENCH_HANDLE = _shape(((-2, 0), (2, 0), (2, 15), (-2, 15)), 45, 4, -4)
_WRENCH_JAW = _shape(((-2, -8), (2, -8), (2, 0), (-2, 0)), 45, 5, -5)
# tomato: a fan of 5 leaves, cut into the top of the fruit
_TOMATO_LEAVES = tuple(_shape(((0, 0), (-1, -3), (0, -8), (1, -3)), d)
                       for d in (120, 150, 180, 210, 240))


def pong(fb, x, y, color, bg=0):
    """Draw the pong icon."""
    fb.fill_rect(x - 11, y - 7, 3, 12, color)
    fb.fill_rect(x + 8, y - 4, 3, 12, color)
    fb.ellipse(x, y - 2, 2, 2, color, True)


def tomato(fb, x, y, color, bg=0):
    """Draw the tomato icon (Pomodoro)."""
    fb.ellipse(x, y + 2, 11, 9, color, True)
    for leaf in _TOMATO_LEAVES:
        fb.poly(x, y - 5, leaf, bg, True)
    fb.fill_rect(x - 1, y - 11, 3, 5, color)      # stem
    fb.fill_rect(x - 1, y - 11, 4, 2, color)


def gear(fb, x, y, color, bg=0):
    """Draw the gear icon (settings): a solid cog with 8 teeth."""
    fb.ellipse(x, y, 7, 7, color, True)
    for tooth in _GEAR_TEETH:
        fb.poly(x, y, tooth, color, True)
    fb.ellipse(x, y, 3, 3, bg, True)          # the hole


def wrench(fb, x, y, color, bg=0):
    """Draw the wrench icon (tools)."""
    fb.poly(x, y, _WRENCH_HANDLE, color, True)
    fb.ellipse(x + 5, y - 5, 6, 6, color, True)   # head
    fb.poly(x, y, _WRENCH_JAW, bg, True)      # its open jaw
    fb.ellipse(x - 7, y + 7, 4, 4, color, True)   # ring end
    fb.ellipse(x - 7, y + 7, 1, 1, bg, True)


def stopwatch(fb, x, y, color, bg=0):
    """Draw the stopwatch icon."""
    fb.ellipse(x, y + 2, 9, 9, color, False)
    fb.ellipse(x, y + 2, 8, 8, color, False)
    fb.fill_rect(x - 3, y - 11, 7, 3, color)   # crown button
    fb.vline(x, y - 8, 2, color)
    fb.vline(x, y - 3, 6, color)               # hand
    fb.line(x + 8, y - 7, x + 10, y - 9, color)  # side button


def clock(fb, x, y, color, bg=0):
    """Draw the clock icon (Time): a solid face, hands and marks cut out."""
    fb.ellipse(x, y, 11, 11, color, True)
    fb.fill_rect(x - 1, y - 8, 2, 9, bg)      # minute hand (to 12)
    fb.fill_rect(x - 1, y - 1, 6, 2, bg)      # hour hand (to 3)
    for dx, dy in ((0, -10), (9, 0), (0, 9), (-10, 0)):
        fb.fill_rect(x + dx, y + dy, 1 + (dx != 0), 1 + (dy != 0), bg)


def hourglass(fb, x, y, color, bg=0):
    """Draw the hourglass icon."""
    fb.hline(x - 8, y - 10, 17, color)
    fb.hline(x - 8, y + 10, 17, color)
    fb.line(x - 6, y - 9, x + 6, y + 9, color)
    fb.line(x + 6, y - 9, x - 6, y + 9, color)
    fb.hline(x - 4, y - 6, 9, color)           # sand on top
    fb.hline(x - 2, y - 4, 5, color)
    fb.fill_rect(x - 4, y + 6, 9, 3, color)     # sand at the bottom


def dice(fb, x, y, color, bg=0):
    """Draw the dice icon."""
    fb.rect(x - 10, y - 10, 21, 21, color)
    fb.rect(x - 9, y - 9, 19, 19, color)
    for dx, dy in ((-5, -5), (0, 0), (5, 5), (5, -5), (-5, 5)):
        fb.fill_rect(x + dx - 1, y + dy - 1, 3, 3, color)


def calc(fb, x, y, color, bg=0):
    """Draw the calculator icon: a solid body, screen and keys cut out."""
    fb.fill_rect(x - 8, y - 11, 17, 23, color)
    fb.fill_rect(x - 5, y - 8, 11, 5, bg)        # screen
    for row in range(3):
        for col in range(3):
            fb.fill_rect(x - 5 + col * 4, y + row * 4, 3, 2, bg)


def mine(fb, x, y, color, bg=0):
    """Draw the mine (bomb) icon."""
    # filled ball with spikes; a shine cut out in the background colour
    fb.ellipse(x, y, 7, 7, color, True)
    fb.fill_rect(x - 11, y - 1, 23, 3, color)
    fb.fill_rect(x - 1, y - 11, 3, 23, color)
    for k in range(-8, 9):                  # diagonal spikes
        if abs(k) > 4:
            fb.fill_rect(x + k - 1, y + k - 1, 2, 2, color)
            fb.fill_rect(x + k - 1, y - k - 1, 2, 2, color)
    fb.fill_rect(x - 4, y - 4, 3, 3, bg)    # shine


_ROCK = array("h", (-10, -3, -5, -10, 3, -9, 10, -4, 9, 5, 2, 10, -6, 9,
                    -11, 4))


def rock(fb, x, y, color, bg=0):
    """Draw the asteroid icon."""
    # a filled lumpy rock with craters cut out, a small one beside it
    fb.poly(x - 1, y + 1, _ROCK, color, True)
    fb.ellipse(x - 3, y - 2, 2, 2, bg, True)
    fb.ellipse(x + 3, y + 4, 2, 2, bg, True)
    fb.fill_rect(x + 8, y - 12, 4, 4, color)


def shield(fb, x, y, color, bg=0):
    """Draw the Sky Shield icon: a dome city under a falling trail."""
    fb.ellipse(x, y + 8, 10, 9, color, True, 3)            # dome
    fb.fill_rect(x - 4, y + 3, 2, 2, bg)                # windows
    fb.fill_rect(x + 2, y + 3, 2, 2, bg)
    fb.fill_rect(x - 12, y + 9, 25, 2, color)               # ground
    for k in range(8):                                  # falling trail
        fb.fill_rect(x - 11 + k, y - 12 + k, 2, 2, color)
    fb.ellipse(x - 2, y - 4, 3, 3, color, True)             # burst


def gamepad(fb, x, y, color, bg=0):
    """Draw the gamepad icon."""
    # filled pad; d-pad and buttons are cut out in the background colour
    fb.ellipse(x - 7, y + 1, 6, 7, color, True)
    fb.ellipse(x + 7, y + 1, 6, 7, color, True)
    fb.fill_rect(x - 7, y - 6, 15, 12, color)
    fb.fill_rect(x - 10, y - 1, 6, 2, bg)   # d-pad
    fb.fill_rect(x - 8, y - 3, 2, 6, bg)
    fb.fill_rect(x + 6, y - 3, 2, 2, bg)    # buttons
    fb.fill_rect(x + 9, y, 2, 2, bg)


def snake(fb, x, y, color, bg=0):
    """Draw the snake icon."""
    for seg_x, seg_y in ((-10, 6), (-6, 6), (-2, 6), (-2, 2), (-2, -2),
                         (2, -2), (6, -2), (6, -6)):
        fb.fill_rect(x + seg_x, y + seg_y, 4, 4, color)
    fb.fill_rect(x + 9, y - 7, 3, 3, color)     # head


def truck(fb, x, y, color, bg=0):
    """Draw the truck icon."""
    # filled pickup truck; windows and wheel hubs cut out in bg
    fb.fill_rect(x - 11, y - 2, 22, 7, color)        # body
    fb.fill_rect(x - 2, y - 9, 10, 8, color)         # cabin
    fb.fill_rect(x + 1, y - 7, 5, 4, bg)         # window
    fb.ellipse(x - 6, y + 6, 4, 4, color, True)      # wheels
    fb.ellipse(x + 6, y + 6, 4, 4, color, True)
    fb.ellipse(x - 6, y + 6, 1, 1, bg, True)     # hubs
    fb.ellipse(x + 6, y + 6, 1, 1, bg, True)
    fb.hline(x - 11, y + 1, 9, bg)               # bed rail


def defender(fb, x, y, color, bg=0):
    """Draw the defender icon."""
    from core.ui import arc
    fb.ellipse(x, y + 3, 3, 3, color, True)                   # core
    arc(fb, x, y + 3, 8, 2, 55, 125, color, 5)                # paddle (bottom)
    for a0, a1 in ((-160, -115), (-108, -72), (-65, -20)):
        arc(fb, x, y + 3, 13, 3, a0, a1, color, 5)            # blocks (top)
