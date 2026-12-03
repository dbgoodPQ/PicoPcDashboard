"""Small primitive-drawn icons (~24x24) centred on (x, y).
c = icon colour, bg = colour behind the icon (used for cut-outs).
"""


def stats(fb, x, y, c, bg=0):
    """Draw the stats icon."""
    fb.fill_rect(x - 9, y + 1, 5, 8, c)
    fb.fill_rect(x - 2, y - 5, 5, 14, c)
    fb.fill_rect(x + 5, y - 9, 5, 18, c)


def pong(fb, x, y, c, bg=0):
    """Draw the pong icon."""
    fb.fill_rect(x - 11, y - 7, 3, 12, c)
    fb.fill_rect(x + 8, y - 4, 3, 12, c)
    fb.ellipse(x, y - 2, 2, 2, c, True)


def timer(fb, x, y, c, bg=0):
    """Draw the timer icon."""
    fb.ellipse(x, y, 10, 10, c, False)
    fb.ellipse(x, y, 9, 9, c, False)
    fb.vline(x, y - 7, 8, c)
    fb.line(x, y, x + 5, y + 3, c)


def gear(fb, x, y, c, bg=0):
    """Draw the gear icon."""
    fb.ellipse(x, y, 7, 7, c, False)
    fb.ellipse(x, y, 6, 6, c, False)
    fb.ellipse(x, y, 2, 2, c, True)
    for dx, dy in ((0, -10), (0, 10), (-10, 0), (10, 0),
                   (-7, -7), (7, -7), (-7, 7), (7, 7)):
        fb.fill_rect(x + dx - 1, y + dy - 1, 3, 3, c)


def stopwatch(fb, x, y, c, bg=0):
    """Draw the stopwatch icon."""
    fb.ellipse(x, y + 2, 9, 9, c, False)
    fb.ellipse(x, y + 2, 8, 8, c, False)
    fb.fill_rect(x - 3, y - 11, 7, 3, c)   # crown button
    fb.vline(x, y - 8, 2, c)
    fb.vline(x, y - 3, 6, c)               # hand
    fb.line(x + 8, y - 7, x + 10, y - 9, c)  # side button


def hourglass(fb, x, y, c, bg=0):
    """Draw the hourglass icon."""
    fb.hline(x - 8, y - 10, 17, c)
    fb.hline(x - 8, y + 10, 17, c)
    fb.line(x - 6, y - 9, x + 6, y + 9, c)
    fb.line(x + 6, y - 9, x - 6, y + 9, c)
    fb.hline(x - 4, y - 6, 9, c)           # sand on top
    fb.hline(x - 2, y - 4, 5, c)
    fb.fill_rect(x - 4, y + 6, 9, 3, c)     # sand at the bottom


def dice(fb, x, y, c, bg=0):
    """Draw the dice icon."""
    fb.rect(x - 10, y - 10, 21, 21, c)
    fb.rect(x - 9, y - 9, 19, 19, c)
    for dx, dy in ((-5, -5), (0, 0), (5, 5), (5, -5), (-5, 5)):
        fb.fill_rect(x + dx - 1, y + dy - 1, 3, 3, c)


def gamepad(fb, x, y, c, bg=0):
    """Draw the gamepad icon."""
    # filled pad; d-pad and buttons are cut out in the background colour
    fb.ellipse(x - 7, y + 1, 6, 7, c, True)
    fb.ellipse(x + 7, y + 1, 6, 7, c, True)
    fb.fill_rect(x - 7, y - 6, 15, 12, c)
    fb.fill_rect(x - 10, y - 1, 6, 2, bg)   # d-pad
    fb.fill_rect(x - 8, y - 3, 2, 6, bg)
    fb.fill_rect(x + 6, y - 3, 2, 2, bg)    # buttons
    fb.fill_rect(x + 9, y, 2, 2, bg)


def snake(fb, x, y, c, bg=0):
    """Draw the snake icon."""
    for sx, sy in ((-10, 6), (-6, 6), (-2, 6), (-2, 2), (-2, -2),
                   (2, -2), (6, -2), (6, -6)):
        fb.fill_rect(x + sx, y + sy, 4, 4, c)
    fb.fill_rect(x + 9, y - 7, 3, 3, c)     # head


def truck(fb, x, y, c, bg=0):
    """Draw the truck icon."""
    # filled pickup truck; windows and wheel hubs cut out in bg
    fb.fill_rect(x - 11, y - 2, 22, 7, c)        # body
    fb.fill_rect(x - 2, y - 9, 10, 8, c)         # cabin
    fb.fill_rect(x + 1, y - 7, 5, 4, bg)         # window
    fb.ellipse(x - 6, y + 6, 4, 4, c, True)      # wheels
    fb.ellipse(x + 6, y + 6, 4, 4, c, True)
    fb.ellipse(x - 6, y + 6, 1, 1, bg, True)     # hubs
    fb.ellipse(x + 6, y + 6, 1, 1, bg, True)
    fb.hline(x - 11, y + 1, 9, bg)               # bed rail


def defender(fb, x, y, c, bg=0):
    """Draw the defender icon."""
    from core.ui import arc
    fb.ellipse(x, y + 3, 3, 3, c, True)                   # core
    arc(fb, x, y + 3, 8, 2, 55, 125, c, 5)                # paddle (bottom)
    for a0, a1 in ((-160, -115), (-108, -72), (-65, -20)):
        arc(fb, x, y + 3, 13, 3, a0, a1, c, 5)            # blocks (top)
