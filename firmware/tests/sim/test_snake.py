"""Ring Snake: the spin guard (no curling into itself on a quick spin),
the wall drawn along the real edge of the playable cells, the bonus only
running out during play (not while paused), the speed curve, and 60 fps
so every move lasts the same number of frames."""

import _stubs
from _stubs import check

_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
from core.settings import Settings           # noqa: E402
from core.events import CLICK, ROTATE        # noqa: E402
import apps.snake as snake                   # noqa: E402

G, CELL = snake.GRID, snake.CELL


class Ctx:
    pass


def new_game():
    ctx = Ctx()
    ctx.settings = Settings(config.DEFAULT_SETTINGS)
    return snake.SnakeApp(ctx)


g = new_game()
ok = g.arena


def playable(x, y):
    return 0 <= x < G and 0 <= y < G and ok[y * G + x]


# ---- the wall ----
wall = set()
r = g.walls
for i in range(0, len(r), 4):
    x, y, w, h = r[i:i + 4]
    for py in range(y, y + h):
        for px in range(x, x + w):
            wall.add((px, py))
check(all(not playable(px // CELL, py // CELL) for px, py in wall),
      "the wall never covers a playable cell")
gaps = 0
for y in range(G):
    for x in range(G):
        if not playable(x, y):
            continue
        x0, y0 = x * CELL, y * CELL
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if playable(x + dx, y + dy):
                continue
            for k in range(CELL):            # the pixels right outside
                px = x0 + (CELL if dx > 0 else -1 if dx < 0 else k)
                py = y0 + (CELL if dy > 0 else -1 if dy < 0 else k)
                gaps += (px, py) not in wall
check(gaps == 0, "every edge of the arena is drawn as wall (%d gaps)" % gaps)

# the snake dies moving into the cell right past the drawn wall
g = new_game()
g.on_event(CLICK, 0)
y = G // 2
x = max(x for x in range(G) if playable(x, y))
g.body = [y * G + x - 1, y * G + x]
g.dir = 0                                    # right, into the wall
g._move()
check(g.state == snake.OVER, "hitting the drawn wall ends the game")

# ---- the bonus pauses with the game ----
g = new_game()
g.on_event(CLICK, 0)                         # start
g.bonus = g._random_free()
g.bonus_left = snake.BONUS_LIFE_MS
g._acc = -10 ** 9                            # keep the snake still
g.on_event(CLICK, 0)                         # pause
for _ in range(300):                         # 30 s paused
    g.update(100)
check(g.bonus is not None, "the bonus stays while the game is paused")
g.on_event(CLICK, 0)                         # resume
for _ in range(49):
    g.update(100)
check(g.bonus is not None, "the bonus is still there just before 5 s")
g.update(100)
g.update(100)
check(g.bonus is None, "the bonus vanishes after 5 s of play")

# ---- the spin guard ----


def spin(clicks, length=8):
    """A snake `length` long heading right in the middle; `clicks` knob
    clicks (all one way), one just before each move, then it moves on.
    (turns made, game over?)"""
    g = new_game()
    g.on_event(CLICK, 0)
    y = G // 2
    for c in g.body:
        g.occ[c] = 0
    g.body = [y * G + G // 2 - length + 1 + i for i in range(length)]
    for c in g.body:
        g.occ[c] = 1
    g.food = None
    made = 0
    for i in range(6):
        if g.state != snake.PLAY:
            break
        if i < clicks:
            g.on_event(ROTATE, -1)
        d = g.dir
        g._move()
        made += g.dir != d
    return made, g.state == snake.OVER


check(spin(1) == (1, False), "one click: one turn")
check(spin(2) == (2, False), "two quick clicks: a U-turn")
made, dead = spin(3)
check(made == 2 and not dead,
      "three quick clicks: the third is ignored, no curl (turns %d)" % made)
g = new_game()
g.on_event(CLICK, 0)
g._applied = [-1, 0]
g.turns = [-1]
d = g.dir
g._move()
check(g.dir != d, "a turn after a straight move is never blocked")

# ---- speed ----
g.score = 0
s0 = g._step_ms()
g.score = 100
check(s0 == snake.STEP_START_MS and g._step_ms() == snake.STEP_MIN_MS,
      "speed: %d ms per move at the start, %d at most" % (
          s0, snake.STEP_MIN_MS))
frame = 1000 // snake.SnakeApp.fps
check(snake.STEP_MIN_MS // frame >= 4,
      "at full speed a move lasts %d frames" % (snake.STEP_MIN_MS // frame))
print("SNAKE OK")
