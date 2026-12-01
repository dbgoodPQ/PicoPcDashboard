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
