# Small primitive-drawn icons (~24x24) centred on (x, y).

def stats(fb, x, y, c):
    fb.fill_rect(x - 9, y + 1, 5, 8, c)
    fb.fill_rect(x - 2, y - 5, 5, 14, c)
    fb.fill_rect(x + 5, y - 9, 5, 18, c)


def pong(fb, x, y, c):
    fb.fill_rect(x - 11, y - 7, 3, 12, c)
    fb.fill_rect(x + 8, y - 4, 3, 12, c)
    fb.ellipse(x, y - 2, 2, 2, c, True)


def timer(fb, x, y, c):
    fb.ellipse(x, y, 10, 10, c, False)
    fb.ellipse(x, y, 9, 9, c, False)
    fb.vline(x, y - 7, 8, c)
    fb.line(x, y, x + 5, y + 3, c)


def gear(fb, x, y, c):
    fb.ellipse(x, y, 7, 7, c, False)
    fb.ellipse(x, y, 6, 6, c, False)
    fb.ellipse(x, y, 2, 2, c, True)
    for dx, dy in ((0, -10), (0, 10), (-10, 0), (10, 0),
                   (-7, -7), (7, -7), (-7, 7), (7, 7)):
        fb.fill_rect(x + dx - 1, y + dy - 1, 3, 3, c)


def stopwatch(fb, x, y, c):
    fb.ellipse(x, y + 2, 9, 9, c, False)
    fb.ellipse(x, y + 2, 8, 8, c, False)
    fb.fill_rect(x - 3, y - 11, 7, 3, c)   # crown button
    fb.vline(x, y - 8, 2, c)
    fb.vline(x, y - 3, 6, c)               # hand
    fb.line(x + 8, y - 7, x + 10, y - 9, c)  # side button


def hourglass(fb, x, y, c):
    fb.hline(x - 8, y - 10, 17, c)
    fb.hline(x - 8, y + 10, 17, c)
    fb.line(x - 6, y - 9, x + 6, y + 9, c)
    fb.line(x + 6, y - 9, x - 6, y + 9, c)
    fb.hline(x - 4, y - 6, 9, c)           # sand on top
    fb.hline(x - 2, y - 4, 5, c)
    fb.fill_rect(x - 4, y + 6, 9, 3, c)     # sand at the bottom


def dice(fb, x, y, c):
    fb.rect(x - 10, y - 10, 21, 21, c)
    fb.rect(x - 9, y - 9, 19, 19, c)
    for dx, dy in ((-5, -5), (0, 0), (5, 5), (5, -5), (-5, 5)):
        fb.fill_rect(x + dx - 1, y + dy - 1, 3, 3, c)


def gamepad(fb, x, y, c):
    fb.ellipse(x - 7, y + 1, 6, 7, c, True)
    fb.ellipse(x + 7, y + 1, 6, 7, c, True)
    fb.fill_rect(x - 7, y - 6, 15, 12, c)
    fb.fill_rect(x - 10, y - 1, 6, 2, 0)    # d-pad
    fb.fill_rect(x - 8, y - 3, 2, 6, 0)
    fb.fill_rect(x + 6, y - 3, 2, 2, 0)     # buttons
    fb.fill_rect(x + 9, y, 2, 2, 0)


def snake(fb, x, y, c):
    for sx, sy in ((-10, 6), (-6, 6), (-2, 6), (-2, 2), (-2, -2),
                   (2, -2), (6, -2), (6, -6)):
        fb.fill_rect(x + sx, y + sy, 4, 4, c)
    fb.fill_rect(x + 9, y - 7, 3, 3, c)     # head


def defender(fb, x, y, c):
    fb.ellipse(x, y + 2, 3, 3, c, True)                   # core
    fb.ellipse(x, y + 2, 7, 7, c, False, 0b1100)          # paddle (bottom)
    fb.ellipse(x, y + 2, 11, 11, c, False, 0b0011)        # block ring (top)
    fb.ellipse(x, y + 2, 12, 12, c, False, 0b0011)
    fb.vline(x, y - 11, 3, 0)                             # gaps between blocks
    fb.line(x - 8, y - 7, x - 10, y - 9, 0)
    fb.line(x + 8, y - 7, x + 10, y - 9, 0)
