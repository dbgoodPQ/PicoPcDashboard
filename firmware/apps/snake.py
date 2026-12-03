"""Phase 7: Ring Snake.

Grid snake in a round arena. Turning the knob one click clockwise turns
the snake right, counter-clockwise turns it left (relative to its heading).
A quick spin can't curl the snake into itself: a third turn the same way
on three moves in a row (always fatal once it is 5 long) is ignored.
Eat food to grow; every 5th food spawns a blinking bonus worth 3 points
that vanishes after a few seconds. Hitting the wall or yourself ends it.

Click = start / pause / resume / play again
Long press = back to the Games ring (game pauses)

Rendering uses partial updates: each move pushes only the cells that
changed (new head, old head, old tail, food) plus the score. It runs at
60 fps so every move lasts the same number of frames (smooth at speed).
The wall is drawn along the real edge of the playable cells.
"""

import random
from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui, icons

CX = ui.CX
CY = ui.CY

CELL = 8
GRID = 240 // CELL                 # 30 x 30 cells cover the screen
ARENA_R = 100                      # every cell corner lies inside this radius
WALL_W = 2                         # wall thickness (px), outside the cells

START_LEN = 4
STEP_START_MS = 200                # 5 moves/s
STEP_MIN_MS = 83                   # ~12 moves/s
STEP_FASTER_MS = 3                 # per point scored
BONUS_EVERY = 5
BONUS_POINTS = 3
BONUS_LIFE_MS = 5000
BONUS_BLINK_MS = 250
MAX_QUEUED_TURNS = 2

HEAD_C = ui.rgb(200, 255, 120)
BODY_C = ui.rgb(120, 220, 40)
FOOD_C = ui.RED
BONUS_C = ui.YELLOW
WALL_C = ui.rgb(70, 70, 70)
SNAKE_COLOR = ui.rgb(150, 230, 50)

DX = (1, 0, -1, 0)                 # right, down, left, up
DY = (0, 1, 0, -1)

READY, PLAY, PAUSED, OVER = range(4)

SCORE_Y = 10
SCORE_RECT = (CX - 24, SCORE_Y - 5, 48, 10)


def _wall_rects(ok):
    """Wall strips, 4 bytes each (x, y, w, h): drawn only in blocked cells,
    along every side and corner they share with a playable cell."""
    rects = bytearray()
    w, e = WALL_W, CELL - WALL_W
    for y in range(GRID):
        for x in range(GRID):
            if ok[y * GRID + x]:
                continue
            px, py = x * CELL, y * CELL
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1),
                           (1, 1), (1, -1), (-1, 1), (-1, -1)):
                nx, ny = x + dx, y + dy
                if (nx < 0 or ny < 0 or nx >= GRID or ny >= GRID or
                        not ok[ny * GRID + nx]):
                    continue
                rects.extend(bytes((px + (e if dx > 0 else 0),
                                    py + (e if dy > 0 else 0),
                                    w if dx else CELL, w if dy else CELL)))
    return rects


def _build_arena():
    ok = bytearray(GRID * GRID)
    r2 = ARENA_R * ARENA_R
    for y in range(GRID):
        for x in range(GRID):
            inside = True
            x0, x1 = x * CELL, (x + 1) * CELL
            y0, y1 = y * CELL, (y + 1) * CELL
            for px, py in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
                if (px - CX) ** 2 + (py - CY) ** 2 > r2:
                    inside = False
                    break
            ok[y * GRID + x] = 1 if inside else 0
    return ok


class SnakeApp(App):
    """Ring Snake: the knob turns the snake left / right."""

    name = "Snake"
    color = SNAKE_COLOR
    icon = staticmethod(icons.snake)
    fps = 60        # an even number of frames per move at every speed

    def __init__(self, ctx):
        super().__init__(ctx)
        self.arena = _build_arena()
        self.walls = _wall_rects(self.arena)
        self.occ = bytearray(GRID * GRID)
        self._new_game()

    # ---------- game state ----------
    def _new_game(self):
        for i in range(len(self.occ)):
            self.occ[i] = 0
        y = GRID // 2
        x0 = GRID // 2 - START_LEN
        # tail .. head
        self.body = [y * GRID + x0 + i for i in range(START_LEN)]
        for c in self.body:
            self.occ[c] = 1
        self.dir = 0
        self.turns = []
        self._applied = [0, 0]      # turn made on each of the last 2 moves
        self.grow = 0
        self.score = 0
        self.eaten = 0
        self.food = None
        self.bonus = None
        self.bonus_left = 0         # ms of game time before it vanishes
        self.bonus_on = False
        self.new_best = False
        self.state = READY
        self._acc = 0
        self._dirty = []
        self._score_dirty = False
        self._full = True
        self._place_food()

    def _best(self):
        return self.ctx.settings.get("snake_best")

    def _random_free(self):
        arena, occ = self.arena, self.occ
        for _ in range(200):
            c = random.randint(0, GRID * GRID - 1)
            if arena[c] and not occ[c] and c != self.food and c != self.bonus:
                return c
        for c in range(GRID * GRID):  # nearly full arena: scan
            if arena[c] and not occ[c] and c != self.food and c != self.bonus:
                return c
        return None

    def _place_food(self):
        self.food = self._random_free()
        if self.food is not None:
            self._dirty.append(self.food)

    def _step_ms(self):
        return max(STEP_MIN_MS, STEP_START_MS - self.score * STEP_FASTER_MS)

    # ---------- input ----------
    def enter(self):
        if self.state == PLAY:
            self.state = PAUSED
        self._full = True

    def on_event(self, evt, val):
        if evt == LONG:
            self.ctx.apps.pop()
        elif evt == ROTATE:
            if self.state == PLAY:
                step = 1 if val > 0 else -1
                for _ in range(min(abs(val), MAX_QUEUED_TURNS)):
                    if len(self.turns) < MAX_QUEUED_TURNS:
                        self.turns.append(step)
        elif evt == CLICK:
            if self.state == READY:
                self.state = PLAY
                self._acc = 0
                self._full = True
            elif self.state == PLAY:
                self.state = PAUSED
                self._full = True
            elif self.state == PAUSED:
                self.state = PLAY
                self._full = True
            elif self.state == OVER:
                self._new_game()

    # ---------- simulation ----------
    def update(self, dt):
        if self.state != PLAY:
            return
        if dt > 100:
            dt = 100
        if self.bonus is not None:        # game time: stops while paused
            self.bonus_left -= dt
            if self.bonus_left <= 0:
                self._dirty.append(self.bonus)
                self.bonus = None
            else:
                on = (self.bonus_left // BONUS_BLINK_MS) & 1 == 0
                if on != self.bonus_on:
                    self.bonus_on = on
                    self._dirty.append(self.bonus)
        self._acc += dt
        step = self._step_ms()
        while self._acc >= step and self.state == PLAY:
            self._acc -= step
            self._move()

    def _move(self):
        t = self.turns.pop(0) if self.turns else 0
        if t and t == self._applied[0] == self._applied[1]:
            t = 0                   # spin guard: would curl into itself
        self._applied = [self._applied[1], t]
        self.dir = (self.dir + t) % 4
        head = self.body[-1]
        hx, hy = head % GRID, head // GRID
        nx, ny = hx + DX[self.dir], hy + DY[self.dir]
        if nx < 0 or ny < 0 or nx >= GRID or ny >= GRID:
            return self._die()
        nxt = ny * GRID + nx
        if not self.arena[nxt]:
            return self._die()

        if self.grow == 0:
            tail = self.body.pop(0)
            self.occ[tail] = 0
            self._dirty.append(tail)
        else:
            self.grow -= 1
        if self.occ[nxt]:
            return self._die()

        self.body.append(nxt)
        self.occ[nxt] = 1
        self._dirty.append(head)
        self._dirty.append(nxt)

        if nxt == self.food:
            self.score += 1
            self.grow += 1
            self.eaten += 1
            self._score_dirty = True
            self._place_food()
            if self.eaten % BONUS_EVERY == 0 and self.bonus is None:
                self.bonus = self._random_free()
                if self.bonus is not None:
                    self.bonus_left = BONUS_LIFE_MS
                    self.bonus_on = True
                    self._dirty.append(self.bonus)
        elif nxt == self.bonus:
            self.score += BONUS_POINTS
            self.grow += 1
            self.bonus = None
            self._score_dirty = True

    def _die(self):
        self.state = OVER
        if self.score > self._best():
            self.new_best = True
            self.ctx.settings.set("snake_best", self.score)
            self.ctx.settings.save()
        self._full = True

    # ---------- drawing ----------
    def _draw_cell(self, fb, c):
        x, y = (c % GRID) * CELL, (c // GRID) * CELL
        fb.fill_rect(x, y, CELL, CELL, 0)
        if self.occ[c]:
            col = HEAD_C if c == self.body[-1] else BODY_C
            fb.fill_rect(x + 1, y + 1, CELL - 2, CELL - 2, col)
        elif c == self.food:
            fb.ellipse(x + 4, y + 4, 3, 3, FOOD_C, True)
        elif c == self.bonus and self.bonus_on:
            fb.ellipse(x + 4, y + 4, 3, 3, BONUS_C, True)

    def _draw_score(self, fb):
        x, y, w, h = SCORE_RECT
        fb.fill_rect(x, y, w, h, 0)
        ui.text(fb, "%d" % self.score, CX, SCORE_Y, ui.WHITE)

    def _draw_all(self, fb):
        fb.fill(0)
        r = self.walls
        for i in range(0, len(r), 4):
            fb.fill_rect(r[i], r[i + 1], r[i + 2], r[i + 3], WALL_C)
        for c in self.body:
            self._draw_cell(fb, c)
        if self.food is not None:
            self._draw_cell(fb, self.food)
        if self.bonus is not None:
            self._draw_cell(fb, self.bonus)
        self._draw_score(fb)
        self._draw_overlay(fb)

    def _draw_overlay(self, fb):
        st = self.state
        if st == READY:
            ui.text(fb, "SNAKE", CX, CY - 40, SNAKE_COLOR, 3)
            ui.text(fb, "best %d" % self._best(), CX, CY + 24, ui.GREY)
            ui.text(fb, "turn: steer", CX, CY + 44, ui.GREY)
            ui.text(fb, "click: start", CX, CY + 58, ui.GREY)
        elif st == PAUSED:
            ui.text(fb, "PAUSED", CX, CY - 30, ui.WHITE, 2)
            ui.text(fb, "click: resume", CX, CY + 30, ui.GREY)
        elif st == OVER:
            ui.text(fb, "GAME OVER", CX, CY - 40, ui.RED, 2)
            ui.text(fb, "score %d" % self.score, CX, CY - 12, ui.WHITE, 2)
            if self.new_best:
                ui.text(fb, "NEW BEST!", CX, CY + 14, ui.YELLOW, 2)
            else:
                ui.text(fb, "best %d" % self._best(), CX, CY + 14, ui.GREY)
            ui.text(fb, "click: again", CX, CY + 40, ui.GREY)

    def render(self, display):
        fb = display.fb
        if self._full:
            self._full = False
            self._dirty = []
            self._score_dirty = False
            self._draw_all(fb)
            display.show()
            return
        if self._dirty:
            for c in self._dirty:
                self._draw_cell(fb, c)
            for c in self._dirty:
                display.show_rect((c % GRID) * CELL, (c // GRID) * CELL,
                                  CELL, CELL)
            self._dirty = []
        if self._score_dirty:
            self._score_dirty = False
            self._draw_score(fb)
            x, y, w, h = SCORE_RECT
            display.show_rect(x, y, w, h)
