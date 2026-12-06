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

GRID, CELL = mines.GRID, mines.CELL


class Apps:
    popped = 0

    def pop(self):
        Apps.popped += 1


class Ctx:
    pass


ctx = Ctx()
ctx.settings = Settings(config.DEFAULT_SETTINGS)
ctx.apps = Apps()
display = _stubs.Display()


def new_game(level=0):
    game = mines.MinesApp(ctx)
    for _ in range(level):
        game.on_event(ROTATE, 1)
    game.on_event(CLICK, 0)                      # level screen -> play
    return game


def go_to(game, cell):
    """Rotate clockwise until the cursor is on cell (False: never)."""
    for _ in range(len(game.cells) + 1):
        if game.cursor == cell:
            return True
        game.on_event(ROTATE, 1)
    return False


def open_cell(game, cell):
    """Mark, then open cell."""
    assert go_to(game, cell)
    game.on_event(CLICK, 0)
    game.on_event(CLICK, 0)


# ---- the board ----
print("board")
game = mines.MinesApp(ctx)
rows = [sum(1 for cell in game.cells if cell // GRID == row)
        for row in range(GRID)]
check(rows == [4, 6, 8, 10, 10, 10, 10, 8, 6, 4] and len(game.cells) == 76,
      "76 cells in rows %s" % rows)
far = max(((mines.BOARD_X + (cell % GRID) * CELL + dx - 120) ** 2 +
           (mines.BOARD_Y + (cell // GRID) * CELL + dy - 120) ** 2) ** 0.5
          for cell in game.cells for dx in (0, CELL) for dy in (0, CELL))
check(far <= 120, "every cell is on the round screen (corners within "
      "%.1f px)" % far)
check(game.cells == sorted(game.cells), "cells in reading order")
check(all(len(game.neighbours[cell]) <= 8 for cell in game.cells) and
      len(game.neighbours[4 * GRID + 4]) == 8 and
      all(neighbour in game.cells
          for cell in game.cells for neighbour in game.neighbours[cell]),
      "neighbours: up to 8, all on the board")
check([bombs for _, bombs in mines.LEVELS] == [8, 12, 16],
      "levels: 8 / 12 / 16 bombs")
game.render(display)
check(game.state == mines.LEVEL, "starts on the level screen")
game.on_event(ROTATE, 1)
check(game.level == 1 and game.bombs == 12, "rotate picks the level (NORMAL)")
game.on_event(ROTATE, -1)
game.on_event(ROTATE, -1)
check(game.level == 2 and game.bombs == 16, "...and round (HARD)")

# ---- the cursor ----
print("cursor")
game = new_game()
check(game.state == mines.PLAY and game.cursor in game.cells,
      "click starts a game")
index = game.cells.index(game.cursor)
game.on_event(ROTATE, 1)
check(game.cursor == game.cells[index + 1],
      "clockwise: the next cell (to the right)")
game.on_event(ROTATE, -1)
game.on_event(ROTATE, -1)
check(game.cursor == game.cells[index - 1],
      "counter-clockwise: the previous cell")
row_end = max(cell for cell in game.cells if cell // GRID == 4)
go_to(game, row_end)
game.on_event(ROTATE, 1)
check(game.cursor == min(cell for cell in game.cells if cell // GRID == 5),
      "past the end of a row: the start of the next row")
go_to(game, game.cells[-1])
game.on_event(ROTATE, 1)
check(game.cursor == game.cells[0], "past the last cell: round to the first")
game.on_event(ROTATE, -1)
check(game.cursor == game.cells[-1], "...and back")

# ---- mark, then open; the first open is safe ----
print("mark and open")
safe_ok = True
for seed in range(40):
    random.seed(seed)
    game = new_game(2)
    cell = game.cells[seed % len(game.cells)]
    go_to(game, cell)
    game.on_event(CLICK, 0)
    if seed == 0:
        check(game.cell_state[cell] == mines.MARKED and game.marks == 1 and
              not game.placed, "first click marks the cell (no bombs yet)")
        check(game._hud_values()[0] == 15, "bombs left counts the mark (15)")
    game.on_event(CLICK, 0)
    if seed == 0:
        check(game.marks == 0 and game.cell_state[cell] == mines.OPEN,
              "second click opens it (no longer a mark)")
    safe_ok &= (game.state == mines.PLAY and not game.has_mine[cell] and
                game.mines_around[cell] == 0 and
                not any(game.has_mine[neighbour]
                        for neighbour in game.neighbours[cell]) and
                sum(game.has_mine) == 16)
check(safe_ok, "the first open is never a bomb nor next to one (40 games, "
      "Hard, 16 bombs placed)")

# spreading open: every blank cell opened has all its neighbours open
random.seed(3)
game = new_game()
open_cell(game, 4 * GRID + 4)
blank_ok = all(game.cell_state[neighbour] == mines.OPEN
               for cell in game.cells
               if game.cell_state[cell] == mines.OPEN and
               game.mines_around[cell] == 0
               for neighbour in game.neighbours[cell])
check(game.opened > 9 and blank_ok,
      "a blank cell opens all around it, and on (%d open)" % game.opened)
check(all(not game.has_mine[cell] for cell in game.cells
          if game.cell_state[cell] == mines.OPEN),
      "the spreading never opens a bomb")
check(game.cell_state[game.cursor] != mines.OPEN,
      "the cursor moves off the opened cell")
before = game.cursor
index = game.cells.index(before)
game.on_event(ROTATE, 1)
expected = next(cell for cell in game.cells[index + 1:] + game.cells
                if game.cell_state[cell] != mines.OPEN)
check(game.cursor == expected, "rotating skips the open cells")

# a wrong mark reached by the spreading open is opened (and unmarked)
random.seed(5)
game = new_game()
open_cell(game, 4 * GRID + 4)
closed = [cell for cell in game.cells
          if game.cell_state[cell] == mines.CLOSED and
          not game.has_mine[cell] and game.mines_around[cell] == 0]
if closed:
    cell = closed[0]
    go_to(game, cell)
    game.on_event(CLICK, 0)
    marks = game.marks
    closed_neighbours = [neighbour for neighbour in game.neighbours[cell]
                         if game.cell_state[neighbour] == mines.CLOSED]
    if closed_neighbours:
        go_to(game, closed_neighbours[0])
        game.on_event(CLICK, 0)
        game.on_event(CLICK, 0)
check(not closed or game.marks <= marks, "opened marks are no longer counted")

# ---- lose ----
print("lose")
random.seed(7)
game = new_game(1)
open_cell(game, 4 * GRID + 4)
bomb = next(cell for cell in game.cells if game.has_mine[cell])
wrong = next(cell for cell in game.cells if not game.has_mine[cell] and
             game.cell_state[cell] == mines.CLOSED)
go_to(game, wrong)
game.on_event(CLICK, 0)                       # a wrong mark (left marked)
open_cell(game, bomb)
check(game.state == mines.LOST and game.boom == bomb, "opening a bomb loses")


class CellFb:
    """Records the colour each cell is filled with."""

    def __init__(self):
        self.cell_colors = {}
        self.lines = set()

    def fill_rect(self, x, y, w, h, color):
        if w == CELL and h == CELL:
            self.cell_colors[(x, y)] = color

    def line(self, x0, y0, x1, y1, color):
        self.lines.add((x0 - 3, y0 - 3))

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


fb = CellFb()
game._draw_all(fb)
check(fb.cell_colors[game._cell_xy(bomb)] == mines.BOOM_COLOR and
      all(fb.cell_colors[game._cell_xy(cell)] == mines.LIGHT_COLOR
          for cell in game.cells if game.has_mine[cell] and cell != bomb),
      "lost: the bomb shows red, every other bomb is revealed")
check(game._cell_xy(wrong) in fb.lines, "a wrong mark is crossed out")
elapsed_before = game.elapsed_ms
game.update(1000)
check(game.elapsed_ms == elapsed_before, "the clock stops")
game.on_event(ROTATE, 1)
check(game.state == mines.LOST, "rotating does nothing after a game")
game.on_event(CLICK, 0)
check(game.state == mines.LEVEL and game.level == 1 and game.opened == 0,
      "click: back to the level screen (same level), a new board")

# ---- win ----
print("win")
random.seed(11)
game = new_game()
game.update(500)
check(game.elapsed_ms == 0, "the clock waits for the first click")
open_cell(game, 4 * GRID + 4)
for _ in range(100):
    game.update(100)
for cell in game.cells:
    if not game.has_mine[cell] and game.cell_state[cell] != mines.OPEN and \
            game.state == mines.PLAY:
        open_cell(game, cell)
check(game.state == mines.WON and game.opened == len(game.cells) - 8,
      "every safe cell open: won")
check(game.marks == 8 and all(game.cell_state[cell] == mines.MARKED
                              for cell in game.cells if game.has_mine[cell]),
      "the bombs left are flagged")
best = ctx.settings.get("mines_best")
check(best == {"EASY": game.elapsed_ms} and game.new_best and
      game.elapsed_ms >= 10000,
      "the time is saved as the best (%s)" % best)
game.render(display)
game.on_event(CLICK, 0)
random.seed(11)
game = new_game()
open_cell(game, 4 * GRID + 4)
for _ in range(300):
    game.update(100)
for cell in game.cells:
    if not game.has_mine[cell] and game.cell_state[cell] != mines.OPEN:
        open_cell(game, cell)
check(game.state == mines.WON and not game.new_best and
      ctx.settings.get("mines_best")["EASY"] == best["EASY"],
      "a slower win keeps the best")

# ---- drawing ----
print("drawing")
game = new_game()
display = _stubs.Display()
game.render(display)
full = display.full
game.on_event(ROTATE, 1)
game.render(display)
check(display.full == full and display.rects == 2,
      "moving the cursor pushes only its two cells (%d)" % display.rects)
game.on_event(CLICK, 0)
game.render(display)
check(display.full == full and display.rects == 3 + 2,
      "a mark pushes its cell and the bombs left (%d)" % display.rects)
game.update(1000)
game.render(display)
check(display.rects == 5 + 2, "the clock ticking pushes only the HUD")
game.render(display)
check(display.rects == 7, "nothing changed: nothing pushed")
for level in range(3):
    level_game = mines.MinesApp(ctx)
    level_game.level = level
    level_game._new_board()
    level_game.render(display)
game.on_event(LONG, 0)
check(Apps.popped == 1, "long press: back to the Games ring")
game.enter()
game.render(display)
check(game.state == mines.PAUSED, "...and the game waits there, paused")
paused_ms = game.elapsed_ms
game.update(5000)
check(game.elapsed_ms == paused_ms, "the clock stops while paused")
game.on_event(CLICK, 0)
check(game.state == mines.PLAY, "click resumes")

print("MINES OK")
