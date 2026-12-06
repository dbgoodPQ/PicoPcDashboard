"""Phase 12a: Round Mines - minesweeper on the round screen.

The board: square cells, only those that fit inside the circle (76 cells
in rows of 4-6-8-10-10-10-10-8-6-4). Levels: Easy 8, Normal 12, Hard 16
bombs.

Level screen:  rotate = Easy / Normal / Hard, click = start,
               long press = back to the Games ring
Game:          rotate = move the cursor to the next closed cell (clockwise:
               left to right, then top to bottom; open cells are skipped,
               it wraps round). Click a closed cell = mark it as a bomb
               (flag), click a marked cell = open it. Opening a cell with no
               bomb around opens every cell around it (and on, through all
               the blank cells it reaches). The first cell you open is
               never a bomb (nor are its neighbours).
               Long press = back to the Games ring (the game waits).
Win:           every safe cell open (the time is your score: best per
               level is saved). Lose: open a bomb.
After a game:  click = back to the level screen (a lost board stays
               shown with every bomb, BOOM! under it).
HUD (in the gaps beside the top rows): bombs left (bombs - marks), time.

Rendering: a change redraws and pushes only the cells it touched (and
the HUD when its numbers change).
"""

import random
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons

CX = ui.CX
CY = ui.CY

NAME = "Round Mines"
COLOR = ui.rgb(230, 60, 60)

CELL = 20
GRID = 10                      # 10 x 10 grid...
BOARD_X = BOARD_Y = CX - GRID * CELL // 2
FIT_R = 108                 # ...keeping the cells inside this radius

LEVELS = (("EASY", 8), ("NORMAL", 12), ("HARD", 16))
LEVEL_COLORS = (ui.GREEN, ui.YELLOW, ui.RED)

LEVEL, PLAY, WON, LOST = range(4)
CLOSED, MARKED, OPEN = range(3)

CLOSED_COLOR = ui.rgb(95, 100, 115)
LIGHT_COLOR = ui.rgb(150, 155, 170)     # raised edge
SHADE_COLOR = ui.rgb(55, 58, 68)
OPEN_COLOR = ui.rgb(28, 28, 34)
CURSOR_COLOR = ui.YELLOW
FLAG_COLOR = ui.RED
BOOM_COLOR = ui.rgb(200, 0, 0)
NUMBER_COLORS = (0, ui.rgb(90, 150, 255), ui.GREEN, ui.RED, ui.PURPLE,
                 ui.ORANGE, ui.CYAN, ui.WHITE, ui.GREY)

HUD_Y = BOARD_Y + CELL // 2 + 2          # beside the top row
LEFT_X, RIGHT_X = 60, 180
LOST_Y = BOARD_Y + GRID * CELL + 9          # under the bottom row
HUD_W = 36


def _build_cells():
    """The cells that fit inside the circle, in reading order."""
    cells = []
    limit_sq = FIT_R * FIT_R
    for row in range(GRID):
        for col in range(GRID):
            x, y = BOARD_X + col * CELL - CX, BOARD_Y + row * CELL - CY
            if all((x + dx) ** 2 + (y + dy) ** 2 <= limit_sq
                   for dx in (0, CELL) for dy in (0, CELL)):
                cells.append(row * GRID + col)
    return cells


def format_time(ms):
    secs = ms // 1000
    return "%d:%02d" % (secs // 60, secs % 60)


class MinesApp(App):
    """Round Mines: mark, then open; clear every safe cell."""

    name = NAME
    color = COLOR
    icon = staticmethod(icons.mine)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.cells = _build_cells()
        on_board = bytearray(GRID * GRID)
        for cell in self.cells:
            on_board[cell] = 1
        self.on_board = on_board
        # each cell's neighbours on the board
        self.neighbours = {}
        for cell in self.cells:
            row, col = divmod(cell, GRID)
            near = []
            for d_row in (-1, 0, 1):
                for d_col in (-1, 0, 1):
                    r, c = row + d_row, col + d_col
                    if ((d_row or d_col) and 0 <= r < GRID and 0 <= c < GRID
                            and on_board[r * GRID + c]):
                        near.append(r * GRID + c)
            self.neighbours[cell] = tuple(near)
        self.has_mine = bytearray(GRID * GRID)
        self.cell_state = bytearray(GRID * GRID)
        self.mines_around = bytearray(GRID * GRID)
        self.level = 0
        self.state = LEVEL
        self._new_board()

    # ---------- game state ----------
    def _new_board(self):
        for cell in range(GRID * GRID):
            self.has_mine[cell] = 0
            self.cell_state[cell] = CLOSED
            self.mines_around[cell] = 0
        self.bombs = LEVELS[self.level][1]
        self.placed = False
        self.marks = 0
        self.opened = 0
        self.elapsed_ms = 0
        self.started = False
        self.boom = None
        self.new_best = False
        self.cursor = 4 * GRID + 4               # near the middle
        self._dirty = []
        self._hud_key = None
        self._needs_full_redraw = True

    def _best_time(self, level=None):
        best = self.ctx.settings.get("mines_best") or {}
        return best.get(LEVELS[self.level if level is None else level][0], 0)

    def _place_bombs(self, safe):
        """Bombs anywhere but `safe` and its neighbours (first open)."""
        keep = set(self.neighbours[safe]) | {safe}
        free = [cell for cell in self.cells if cell not in keep]
        for _ in range(self.bombs):
            cell = free.pop(random.randrange(len(free)))
            self.has_mine[cell] = 1
        for cell in self.cells:
            self.mines_around[cell] = sum(self.has_mine[neighbour] for
                                          neighbour in self.neighbours[cell])
        self.placed = True

    def _open_cell(self, cell):
        """Open cell (and spread through blank cells). False = a bomb."""
        if not self.placed:
            self._place_bombs(cell)
        if self.has_mine[cell]:
            self.boom = cell
            return False
        todo = [cell]
        while todo:
            current = todo.pop()
            if self.cell_state[current] == OPEN:
                continue
            if self.cell_state[current] == MARKED:  # (a wrong mark)
                self.marks -= 1
            self.cell_state[current] = OPEN
            self.opened += 1
            self._dirty.append(current)
            if self.mines_around[current] == 0:
                todo.extend(neighbour for neighbour in self.neighbours[current]
                            if self.cell_state[neighbour] != OPEN)
        return True

    def _move(self, step):
        """Cursor to the next (step 1) / previous (-1) closed cell."""
        cells = self.cells
        index = cells.index(self.cursor)
        for _ in range(len(cells)):
            index = (index + step) % len(cells)
            if self.cell_state[cells[index]] != OPEN:
                break
        self._dirty.append(self.cursor)
        self.cursor = cells[index]
        self._dirty.append(self.cursor)

    def _click(self):
        cell = self.cursor
        self.started = True
        if self.cell_state[cell] == CLOSED:
            self.cell_state[cell] = MARKED
            self.marks += 1
            self._dirty.append(cell)
            return
        if self.cell_state[cell] != MARKED:
            return
        self.cell_state[cell] = CLOSED           # (the mark goes: it opens)
        self.marks -= 1
        if not self._open_cell(cell):
            self.state = LOST
            self._needs_full_redraw = True
            return
        if self.opened == len(self.cells) - self.bombs:
            self._win()
            return
        if self.cell_state[self.cursor] == OPEN:
            self._move(1)

    def _win(self):
        self.state = WON
        for cell in self.cells:
            if self.has_mine[cell] and self.cell_state[cell] != MARKED:
                self.cell_state[cell] = MARKED
                self.marks += 1
        best = dict(self.ctx.settings.get("mines_best") or {})
        key = LEVELS[self.level][0]
        old_best = best.get(key, 0)
        self.new_best = not old_best or self.elapsed_ms < old_best
        if self.new_best:
            best[key] = self.elapsed_ms
            self.ctx.settings.set("mines_best", best)
            self.ctx.settings.save()
        self._needs_full_redraw = True

    # ---------- input ----------
    def enter(self):
        self._needs_full_redraw = True

    def on_event(self, evt, val):
        state = self.state
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            step = 1 if val > 0 else -1
            if state == LEVEL:
                self.level = (self.level + step) % len(LEVELS)
                self._new_board()
            elif state == PLAY:
                for _ in range(min(abs(val), 3)):
                    self._move(step)
        elif evt == CLICK:
            if state == LEVEL:
                self._new_board()
                self.state = PLAY
            elif state == PLAY:
                self._click()
            else:
                self.state = LEVEL
                self._new_board()

    def update(self, dt):
        if self.state == PLAY and self.started:
            self.elapsed_ms = min(self.elapsed_ms + dt, 999000)

    # ---------- drawing ----------
    def _cell_xy(self, cell):
        row, col = divmod(cell, GRID)
        return BOARD_X + col * CELL, BOARD_Y + row * CELL

    def _draw_cell(self, fb, cell):
        x, y = self._cell_xy(cell)
        status = self.cell_state[cell]
        over = self.state in (WON, LOST)
        if status == OPEN:
            fb.fill_rect(x, y, CELL, CELL, OPEN_COLOR)
            fb.rect(x, y, CELL, CELL, 0)
            around = self.mines_around[cell]
            if around:
                ui.text(fb, "%d" % around, x + CELL // 2, y + CELL // 2,
                        NUMBER_COLORS[around])
        elif self.state == LOST and (self.has_mine[cell] or cell == self.boom):
            fb.fill_rect(x, y, CELL, CELL, BOOM_COLOR if cell == self.boom
                         else LIGHT_COLOR)
            fb.rect(x, y, CELL, CELL, 0)
            _draw_bomb(fb, x + CELL // 2, y + CELL // 2)
        else:
            fb.fill_rect(x, y, CELL, CELL, CLOSED_COLOR)
            fb.hline(x + 1, y + 1, CELL - 2, LIGHT_COLOR)
            fb.vline(x + 1, y + 1, CELL - 2, LIGHT_COLOR)
            fb.hline(x + 1, y + CELL - 2, CELL - 2, SHADE_COLOR)
            fb.vline(x + CELL - 2, y + 1, CELL - 2, SHADE_COLOR)
            fb.rect(x, y, CELL, CELL, 0)
            if status == MARKED:
                _draw_flag(fb, x + CELL // 2, y + CELL // 2)
                if self.state == LOST and not self.has_mine[cell]:
                    fb.line(x + 3, y + 3, x + CELL - 4, y + CELL - 4,
                            ui.WHITE)
                    fb.line(x + 3, y + CELL - 4, x + CELL - 4, y + 3,
                            ui.WHITE)
        if cell == self.cursor and not over:
            fb.rect(x, y, CELL, CELL, CURSOR_COLOR)
            fb.rect(x + 1, y + 1, CELL - 2, CELL - 2, CURSOR_COLOR)

    def _hud_values(self):
        return (self.bombs - self.marks, min(self.elapsed_ms // 1000, 999))

    def _draw_hud(self, fb, key):
        left, secs = key
        for x in (LEFT_X, RIGHT_X):
            fb.fill_rect(x - HUD_W // 2, HUD_Y - 5, HUD_W, 10, 0)
        ui.text(fb, "%d" % left, LEFT_X, HUD_Y, FLAG_COLOR)
        ui.text(fb, "%d" % secs, RIGHT_X, HUD_Y, ui.GREY)

    def _draw_band(self, fb, height):
        fb.fill_rect(20, CY - height // 2, 200, height, 0)

    def _draw_all(self, fb):
        fb.fill(0)
        for cell in self.cells:
            self._draw_cell(fb, cell)
        state = self.state
        if state == LEVEL:
            self._draw_band(fb, 84)
            ui.text(fb, "ROUND MINES", CX, CY - 32, COLOR)
            ui.text(fb, "< %s >" % LEVELS[self.level][0], CX, CY - 14,
                    LEVEL_COLORS[self.level], 2)
            ui.text(fb, "%d bombs" % self.bombs, CX, CY + 6, ui.GREY)
            best = self._best_time()
            ui.text(fb, "best %s" % format_time(best) if best else "best -",
                    CX, CY + 18, ui.GREY)
            ui.text(fb, "click: start", CX, CY + 32, ui.GREY)
            return
        self._hud_key = self._hud_values()
        self._draw_hud(fb, self._hud_key)
        if state == WON:
            self._draw_band(fb, 44)
            ui.text(fb, "CLEARED %s" % format_time(self.elapsed_ms), CX,
                    CY - 12, ui.GREEN)
            ui.text(fb, "NEW BEST!" if self.new_best else
                    "best %s" % format_time(self._best_time()), CX, CY,
                    ui.YELLOW if self.new_best else ui.GREY)
            ui.text(fb, "click: again", CX, CY + 12, ui.GREY)
        elif state == LOST:
            # (under the board: it stays readable)
            ui.text(fb, "BOOM!", CX, LOST_Y, ui.RED)

    def render(self, display):
        fb = display.fb
        if self._needs_full_redraw:
            self._needs_full_redraw = False
            self._dirty = []
            self._draw_all(fb)
            display.show()
            return
        if self.state != PLAY:
            return
        if self._dirty:
            drawn = set()
            for cell in self._dirty:
                if cell not in drawn:
                    drawn.add(cell)
                    self._draw_cell(fb, cell)
            for cell in drawn:
                x, y = self._cell_xy(cell)
                display.show_rect(x, y, CELL, CELL)
            self._dirty = []
        key = self._hud_values()
        if key != self._hud_key:
            self._hud_key = key
            self._draw_hud(fb, key)
            for x in (LEFT_X, RIGHT_X):
                display.show_rect(x - HUD_W // 2, HUD_Y - 5, HUD_W, 10)


def _draw_flag(fb, x, y):
    fb.vline(x - 2, y - 6, 13, ui.WHITE)
    fb.fill_rect(x - 5, y + 5, 8, 2, ui.WHITE)
    for step in range(6):                          # red pennant
        fb.vline(x - 1 + step, y - 6 + step // 2, 7 - step, FLAG_COLOR)


def _draw_bomb(fb, x, y):
    fb.ellipse(x, y, 5, 5, 0, True)
    fb.hline(x - 7, y, 15, 0)
    fb.vline(x, y - 7, 15, 0)
    fb.line(x - 5, y - 5, x + 5, y + 5, 0)
    fb.line(x - 5, y + 5, x + 5, y - 5, 0)
    fb.fill_rect(x - 2, y - 2, 2, 2, ui.WHITE)  # shine
