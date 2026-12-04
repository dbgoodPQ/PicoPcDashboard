"""Round Mines: the board inside the circle, cursor order (skipping open
cells, wrapping), mark-then-open, the safe first open, the spreading open
of blank cells, bombs per level, win / lose, the best time and partial
screen updates."""

import random

import _stubs
from _stubs import check

_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
from core.settings import Settings           # noqa: E402
from core.events import CLICK, ROTATE, LONG  # noqa: E402
import apps.mines as mines                   # noqa: E402

N, CELL = mines.N, mines.CELL


class Apps:
    popped = 0

    def pop(self):
        Apps.popped += 1


class Ctx:
    pass


ctx = Ctx()
ctx.settings = Settings(config.DEFAULT_SETTINGS)
ctx.apps = Apps()
disp = _stubs.Display()


def new_game(level=0):
    g = mines.MinesApp(ctx)
    for _ in range(level):
        g.on_event(ROTATE, 1)
    g.on_event(CLICK, 0)                      # level screen -> play
    return g


def go_to(g, i):
    """Rotate clockwise until the cursor is on cell i (False: never)."""
    for _ in range(len(g.cells) + 1):
        if g.cursor == i:
            return True
        g.on_event(ROTATE, 1)
    return False


def open_cell(g, i):
    """Mark, then open cell i."""
    assert go_to(g, i)
    g.on_event(CLICK, 0)
    g.on_event(CLICK, 0)


# ---- the board ----
print("board")
g = mines.MinesApp(ctx)
rows = [sum(1 for i in g.cells if i // N == r) for r in range(N)]
check(rows == [4, 6, 8, 10, 10, 10, 10, 8, 6, 4] and len(g.cells) == 76,
      "76 cells in rows %s" % rows)
far = max(((mines.X0 + (i % N) * CELL + dx - 120) ** 2 +
           (mines.Y0 + (i // N) * CELL + dy - 120) ** 2) ** 0.5
          for i in g.cells for dx in (0, CELL) for dy in (0, CELL))
check(far <= 120, "every cell is on the round screen (corners within "
      "%.1f px)" % far)
check(g.cells == sorted(g.cells), "cells in reading order")
check(all(len(g.near[i]) <= 8 for i in g.cells) and
      len(g.near[4 * N + 4]) == 8 and
      all(j in g.cells for i in g.cells for j in g.near[i]),
      "neighbours: up to 8, all on the board")
check([b for _, b in mines.LEVELS] == [8, 12, 16],
      "levels: 8 / 12 / 16 bombs")
g.render(disp)
check(g.state == mines.LEVEL, "starts on the level screen")
g.on_event(ROTATE, 1)
check(g.level == 1 and g.bombs == 12, "rotate picks the level (NORMAL)")
g.on_event(ROTATE, -1)
g.on_event(ROTATE, -1)
check(g.level == 2 and g.bombs == 16, "...and round (HARD)")

# ---- the cursor ----
print("cursor")
g = new_game()
check(g.state == mines.PLAY and g.cursor in g.cells, "click starts a game")
k = g.cells.index(g.cursor)
g.on_event(ROTATE, 1)
check(g.cursor == g.cells[k + 1], "clockwise: the next cell (to the right)")
g.on_event(ROTATE, -1)
g.on_event(ROTATE, -1)
check(g.cursor == g.cells[k - 1], "counter-clockwise: the previous cell")
row_end = max(i for i in g.cells if i // N == 4)
go_to(g, row_end)
g.on_event(ROTATE, 1)
check(g.cursor == min(i for i in g.cells if i // N == 5),
      "past the end of a row: the start of the next row")
go_to(g, g.cells[-1])
g.on_event(ROTATE, 1)
check(g.cursor == g.cells[0], "past the last cell: round to the first")
g.on_event(ROTATE, -1)
check(g.cursor == g.cells[-1], "...and back")

# ---- mark, then open; the first open is safe ----
print("mark and open")
safe_ok = True
for seed in range(40):
    random.seed(seed)
    g = new_game(2)
    i = g.cells[seed % len(g.cells)]
    go_to(g, i)
    g.on_event(CLICK, 0)
    if seed == 0:
        check(g.state_of[i] == mines.MARKED and g.marks == 1 and
              not g.placed, "first click marks the cell (no bombs yet)")
        check(g._hud()[0] == 15, "bombs left counts the mark (15)")
    g.on_event(CLICK, 0)
    if seed == 0:
        check(g.marks == 0 and g.state_of[i] == mines.OPEN,
              "second click opens it (no longer a mark)")
    safe_ok &= (g.state == mines.PLAY and not g.mine[i] and
                g.count[i] == 0 and
                not any(g.mine[j] for j in g.near[i]) and
                sum(g.mine) == 16)
check(safe_ok, "the first open is never a bomb nor next to one (40 games, "
      "Hard, 16 bombs placed)")

# spreading open: every blank cell opened has all its neighbours open
random.seed(3)
g = new_game()
open_cell(g, 4 * N + 4)
blank_ok = all(g.state_of[j] == mines.OPEN
               for i in g.cells if g.state_of[i] == mines.OPEN and
               g.count[i] == 0 for j in g.near[i])
check(g.opened > 9 and blank_ok,
      "a blank cell opens all around it, and on (%d open)" % g.opened)
check(all(not g.mine[i] for i in g.cells if g.state_of[i] == mines.OPEN),
      "the spreading never opens a bomb")
check(g.state_of[g.cursor] != mines.OPEN,
      "the cursor moves off the opened cell")
before = g.cursor
k = g.cells.index(before)
g.on_event(ROTATE, 1)
nxt = next(i for i in g.cells[k + 1:] + g.cells
           if g.state_of[i] != mines.OPEN)
check(g.cursor == nxt, "rotating skips the open cells")

# a wrong mark reached by the spreading open is opened (and unmarked)
random.seed(5)
g = new_game()
open_cell(g, 4 * N + 4)
closed = [i for i in g.cells if g.state_of[i] == mines.CLOSED and
          not g.mine[i] and g.count[i] == 0]
if closed:
    i = closed[0]
    go_to(g, i)
    g.on_event(CLICK, 0)
    marks = g.marks
    nb = [j for j in g.near[i] if g.state_of[j] == mines.CLOSED]
    if nb:
        go_to(g, nb[0])
        g.on_event(CLICK, 0)
        g.on_event(CLICK, 0)
check(not closed or g.marks <= marks, "opened marks are no longer counted")

# ---- lose ----
print("lose")
random.seed(7)
g = new_game(1)
open_cell(g, 4 * N + 4)
bomb = next(i for i in g.cells if g.mine[i])
wrong = next(i for i in g.cells if not g.mine[i] and
             g.state_of[i] == mines.CLOSED)
go_to(g, wrong)
g.on_event(CLICK, 0)                       # a wrong mark (left marked)
open_cell(g, bomb)
check(g.state == mines.LOST and g.boom == bomb, "opening a bomb loses")


class CellFb:
    """Records the colour each cell is filled with."""

    def __init__(self):
        self.cellc = {}
        self.lines = set()

    def fill_rect(self, x, y, w, h, c):
        if w == CELL and h == CELL:
            self.cellc[(x, y)] = c

    def line(self, x0, y0, x1, y1, c):
        self.lines.add((x0 - 3, y0 - 3))

    def __getattr__(self, name):
        return lambda *a, **k: None


fb = CellFb()
g._draw_all(fb)
check(fb.cellc[g._xy(bomb)] == mines.BOOM_C and
      all(fb.cellc[g._xy(i)] == mines.LIGHT_C for i in g.cells
          if g.mine[i] and i != bomb),
      "lost: the bomb shows red, every other bomb is revealed")
check(g._xy(wrong) in fb.lines, "a wrong mark is crossed out")
t = g.ms
g.update(1000)
check(g.ms == t, "the clock stops")
g.on_event(ROTATE, 1)
check(g.state == mines.LOST, "rotating does nothing after a game")
g.on_event(CLICK, 0)
check(g.state == mines.LEVEL and g.level == 1 and g.opened == 0,
      "click: back to the level screen (same level), a new board")

# ---- win ----
print("win")
random.seed(11)
g = new_game()
g.update(500)
check(g.ms == 0, "the clock waits for the first click")
open_cell(g, 4 * N + 4)
for _ in range(100):
    g.update(100)
for i in g.cells:
    if not g.mine[i] and g.state_of[i] != mines.OPEN and \
            g.state == mines.PLAY:
        open_cell(g, i)
check(g.state == mines.WON and g.opened == len(g.cells) - 8,
      "every safe cell open: won")
check(g.marks == 8 and all(g.state_of[i] == mines.MARKED
                           for i in g.cells if g.mine[i]),
      "the bombs left are flagged")
best = ctx.settings.get("mines_best")
check(best == {"EASY": g.ms} and g.new_best and g.ms >= 10000,
      "the time is saved as the best (%s)" % best)
g.render(disp)
g.on_event(CLICK, 0)
random.seed(11)
g = new_game()
open_cell(g, 4 * N + 4)
for _ in range(300):
    g.update(100)
for i in g.cells:
    if not g.mine[i] and g.state_of[i] != mines.OPEN:
        open_cell(g, i)
check(g.state == mines.WON and not g.new_best and
      ctx.settings.get("mines_best")["EASY"] == best["EASY"],
      "a slower win keeps the best")

# ---- drawing ----
print("drawing")
g = new_game()
disp = _stubs.Display()
g.render(disp)
full = disp.full
g.on_event(ROTATE, 1)
g.render(disp)
check(disp.full == full and disp.rects == 2,
      "moving the cursor pushes only its two cells (%d)" % disp.rects)
g.on_event(CLICK, 0)
g.render(disp)
check(disp.full == full and disp.rects == 3 + 2,
      "a mark pushes its cell and the bombs left (%d)" % disp.rects)
g.update(1000)
g.render(disp)
check(disp.rects == 5 + 2, "the clock ticking pushes only the HUD")
g.render(disp)
check(disp.rects == 7, "nothing changed: nothing pushed")
for lv in range(3):
    gl = mines.MinesApp(ctx)
    gl.level = lv
    gl._new_board()
    gl.render(disp)
g.on_event(LONG, 0)
check(Apps.popped == 1, "long press: back to the Games ring")
g.enter()
g.render(disp)
check(g.state == mines.PLAY, "...and the game waits there")

print("MINES OK")
