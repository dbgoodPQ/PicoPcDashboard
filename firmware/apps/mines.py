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
N = 10                      # 10 x 10 grid...
X0 = Y0 = CX - N * CELL // 2
FIT_R = 108                 # ...keeping the cells inside this radius

LEVELS = (("EASY", 8), ("NORMAL", 12), ("HARD", 16))
LEVEL_C = (ui.GREEN, ui.YELLOW, ui.RED)

LEVEL, PLAY, WON, LOST = range(4)
CLOSED, MARKED, OPEN = range(3)

CLOSED_C = ui.rgb(95, 100, 115)
LIGHT_C = ui.rgb(150, 155, 170)     # raised edge
SHADE_C = ui.rgb(55, 58, 68)
OPEN_C = ui.rgb(28, 28, 34)
CURSOR_C = ui.YELLOW
FLAG_C = ui.RED
BOOM_C = ui.rgb(200, 0, 0)
NUM_C = (0, ui.rgb(90, 150, 255), ui.GREEN, ui.RED, ui.PURPLE,
         ui.ORANGE, ui.CYAN, ui.WHITE, ui.GREY)

HUD_Y = Y0 + CELL // 2 + 2          # beside the top row
LEFT_X, RIGHT_X = 60, 180
LOST_Y = Y0 + N * CELL + 9          # under the bottom row
HUD_W = 36


def _build_cells():
    """The cells that fit inside the circle, in reading order."""
    cells = []
    r2 = FIT_R * FIT_R
    for r in range(N):
        for c in range(N):
            x, y = X0 + c * CELL - CX, Y0 + r * CELL - CY
            if all((x + dx) ** 2 + (y + dy) ** 2 <= r2
                   for dx in (0, CELL) for dy in (0, CELL)):
                cells.append(r * N + c)
    return cells


def fmt_time(ms):
    s = ms // 1000
    return "%d:%02d" % (s // 60, s % 60)


class MinesApp(App):
    """Round Mines: mark, then open; clear every safe cell."""

    name = NAME
    color = COLOR
    icon = staticmethod(icons.mine)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.cells = _build_cells()
        ok = bytearray(N * N)
        for i in self.cells:
            ok[i] = 1
        self.ok = ok
        # each cell's neighbours on the board
        self.near = {}
        for i in self.cells:
            r, c = divmod(i, N)
            self.near[i] = tuple(
                (r + dr) * N + c + dc
                for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                if (dr or dc) and 0 <= r + dr < N and 0 <= c + dc < N and
                ok[(r + dr) * N + c + dc])
        self.mine = bytearray(N * N)
        self.state_of = bytearray(N * N)
        self.count = bytearray(N * N)
        self.level = 0
        self.state = LEVEL
        self._new_board()

    # ---------- game state ----------
    def _new_board(self):
        for i in range(N * N):
            self.mine[i] = self.state_of[i] = self.count[i] = 0
        self.bombs = LEVELS[self.level][1]
        self.placed = False
        self.marks = 0
        self.opened = 0
        self.ms = 0
        self.started = False
        self.boom = None
        self.new_best = False
        self.cursor = 4 * N + 4               # near the middle
        self._dirty = []
        self._hud_key = None
        self._full = True

    def _best(self, level=None):
        best = self.ctx.settings.get("mines_best") or {}
        return best.get(LEVELS[self.level if level is None else level][0], 0)

    def _place(self, safe):
        """Bombs anywhere but `safe` and its neighbours (first open)."""
        keep = set(self.near[safe]) | {safe}
        free = [i for i in self.cells if i not in keep]
        for _ in range(self.bombs):
            i = free.pop(random.randrange(len(free)))
            self.mine[i] = 1
        for i in self.cells:
            self.count[i] = sum(self.mine[j] for j in self.near[i])
        self.placed = True

    def _open(self, i):
        """Open cell i (and spread through blank cells). False = a bomb."""
        if not self.placed:
            self._place(i)
        if self.mine[i]:
            self.boom = i
            return False
        todo = [i]
        while todo:
            j = todo.pop()
            if self.state_of[j] == OPEN:
                continue
            if self.state_of[j] == MARKED:   # (a wrong mark: not a bomb)
                self.marks -= 1
            self.state_of[j] = OPEN
            self.opened += 1
            self._dirty.append(j)
            if self.count[j] == 0:
                todo.extend(k for k in self.near[j]
                            if self.state_of[k] != OPEN)
        return True

    def _move(self, step):
        """Cursor to the next (step 1) / previous (-1) closed cell."""
        cells = self.cells
        k = cells.index(self.cursor)
        for _ in range(len(cells)):
            k = (k + step) % len(cells)
            if self.state_of[cells[k]] != OPEN:
                break
        self._dirty.append(self.cursor)
        self.cursor = cells[k]
        self._dirty.append(self.cursor)

    def _click(self):
        i = self.cursor
        self.started = True
        if self.state_of[i] == CLOSED:
            self.state_of[i] = MARKED
            self.marks += 1
            self._dirty.append(i)
            return
        if self.state_of[i] != MARKED:
            return
        self.state_of[i] = CLOSED           # (the mark goes: it opens)
        self.marks -= 1
        if not self._open(i):
            self.state = LOST
            self._full = True
            return
        if self.opened == len(self.cells) - self.bombs:
            self._win()
            return
        if self.state_of[self.cursor] == OPEN:
            self._move(1)

    def _win(self):
        self.state = WON
        for i in self.cells:
            if self.mine[i] and self.state_of[i] != MARKED:
                self.state_of[i] = MARKED
                self.marks += 1
        best = dict(self.ctx.settings.get("mines_best") or {})
        key = LEVELS[self.level][0]
        old = best.get(key, 0)
        self.new_best = not old or self.ms < old
        if self.new_best:
            best[key] = self.ms
            self.ctx.settings.set("mines_best", best)
            self.ctx.settings.save()
        self._full = True

    # ---------- input ----------
    def enter(self):
        self._full = True

    def on_event(self, evt, val):
        st = self.state
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            step = 1 if val > 0 else -1
            if st == LEVEL:
                self.level = (self.level + step) % len(LEVELS)
                self._new_board()
            elif st == PLAY:
                for _ in range(min(abs(val), 3)):
                    self._move(step)
        elif evt == CLICK:
            if st == LEVEL:
                self._new_board()
                self.state = PLAY
            elif st == PLAY:
                self._click()
            else:
                self.state = LEVEL
                self._new_board()

    def update(self, dt):
        if self.state == PLAY and self.started:
            self.ms = min(self.ms + dt, 999000)

    # ---------- drawing ----------
    def _xy(self, i):
        r, c = divmod(i, N)
        return X0 + c * CELL, Y0 + r * CELL

    def _draw_cell(self, fb, i):
        x, y = self._xy(i)
        st = self.state_of[i]
        over = self.state in (WON, LOST)
        if st == OPEN:
            fb.fill_rect(x, y, CELL, CELL, OPEN_C)
            fb.rect(x, y, CELL, CELL, 0)
            n = self.count[i]
            if n:
                ui.text(fb, "%d" % n, x + CELL // 2, y + CELL // 2, NUM_C[n])
        elif self.state == LOST and (self.mine[i] or i == self.boom):
            fb.fill_rect(x, y, CELL, CELL, BOOM_C if i == self.boom
                         else LIGHT_C)
            fb.rect(x, y, CELL, CELL, 0)
            _bomb(fb, x + CELL // 2, y + CELL // 2)
        else:
            fb.fill_rect(x, y, CELL, CELL, CLOSED_C)
            fb.hline(x + 1, y + 1, CELL - 2, LIGHT_C)
            fb.vline(x + 1, y + 1, CELL - 2, LIGHT_C)
            fb.hline(x + 1, y + CELL - 2, CELL - 2, SHADE_C)
            fb.vline(x + CELL - 2, y + 1, CELL - 2, SHADE_C)
            fb.rect(x, y, CELL, CELL, 0)
            if st == MARKED:
                _flag(fb, x + CELL // 2, y + CELL // 2)
                if self.state == LOST and not self.mine[i]:
                    fb.line(x + 3, y + 3, x + CELL - 4, y + CELL - 4,
                            ui.WHITE)
                    fb.line(x + 3, y + CELL - 4, x + CELL - 4, y + 3,
                            ui.WHITE)
        if i == self.cursor and not over:
            fb.rect(x, y, CELL, CELL, CURSOR_C)
            fb.rect(x + 1, y + 1, CELL - 2, CELL - 2, CURSOR_C)

    def _hud(self):
        return (self.bombs - self.marks, min(self.ms // 1000, 999))

    def _draw_hud(self, fb, key):
        left, secs = key
        for x in (LEFT_X, RIGHT_X):
            fb.fill_rect(x - HUD_W // 2, HUD_Y - 5, HUD_W, 10, 0)
        ui.text(fb, "%d" % left, LEFT_X, HUD_Y, FLAG_C)
        ui.text(fb, "%d" % secs, RIGHT_X, HUD_Y, ui.GREY)

    def _band(self, fb, h):
        fb.fill_rect(20, CY - h // 2, 200, h, 0)

    def _draw_all(self, fb):
        fb.fill(0)
        for i in self.cells:
            self._draw_cell(fb, i)
        st = self.state
        if st == LEVEL:
            self._band(fb, 84)
            ui.text(fb, "ROUND MINES", CX, CY - 32, COLOR)
            ui.text(fb, "< %s >" % LEVELS[self.level][0], CX, CY - 14,
                    LEVEL_C[self.level], 2)
            ui.text(fb, "%d bombs" % self.bombs, CX, CY + 6, ui.GREY)
            best = self._best()
            ui.text(fb, "best %s" % fmt_time(best) if best else "best -",
                    CX, CY + 18, ui.GREY)
            ui.text(fb, "click: start", CX, CY + 32, ui.GREY)
            return
        self._hud_key = self._hud()
        self._draw_hud(fb, self._hud_key)
        if st == WON:
            self._band(fb, 44)
            ui.text(fb, "CLEARED %s" % fmt_time(self.ms), CX, CY - 12,
                    ui.GREEN)
            ui.text(fb, "NEW BEST!" if self.new_best else
                    "best %s" % fmt_time(self._best()), CX, CY,
                    ui.YELLOW if self.new_best else ui.GREY)
            ui.text(fb, "click: again", CX, CY + 12, ui.GREY)
        elif st == LOST:
            # (under the board: it stays readable)
            ui.text(fb, "BOOM!", CX, LOST_Y, ui.RED)

    def render(self, display):
        fb = display.fb
        if self._full:
            self._full = False
            self._dirty = []
            self._draw_all(fb)
            display.show()
            return
        if self.state != PLAY:
            return
        if self._dirty:
            done = set()
            for i in self._dirty:
                if i not in done:
                    done.add(i)
                    self._draw_cell(fb, i)
            for i in done:
                x, y = self._xy(i)
                display.show_rect(x, y, CELL, CELL)
            self._dirty = []
        key = self._hud()
        if key != self._hud_key:
            self._hud_key = key
            self._draw_hud(fb, key)
            for x in (LEFT_X, RIGHT_X):
                display.show_rect(x - HUD_W // 2, HUD_Y - 5, HUD_W, 10)


def _flag(fb, x, y):
    fb.vline(x - 2, y - 6, 13, ui.WHITE)
    fb.fill_rect(x - 5, y + 5, 8, 2, ui.WHITE)
    for k in range(6):                          # red pennant
        fb.vline(x - 1 + k, y - 6 + k // 2, 7 - k, FLAG_C)


def _bomb(fb, x, y):
    fb.ellipse(x, y, 5, 5, 0, True)
    fb.hline(x - 7, y, 15, 0)
    fb.vline(x, y - 7, 15, 0)
    fb.line(x - 5, y - 5, x + 5, y + 5, 0)
    fb.line(x - 5, y + 5, x + 5, y - 5, 0)
    fb.fill_rect(x - 2, y - 2, 2, 2, ui.WHITE)  # shine
