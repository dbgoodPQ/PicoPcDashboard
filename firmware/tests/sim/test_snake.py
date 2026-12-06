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

GRID, CELL = snake.GRID, snake.CELL


class Ctx:
    pass


def new_game():
    ctx = Ctx()
    ctx.settings = Settings(config.DEFAULT_SETTINGS)
    return snake.SnakeApp(ctx)


game = new_game()
playable_cells = game.arena


def playable(x, y):
    return 0 <= x < GRID and 0 <= y < GRID and playable_cells[y * GRID + x]


# ---- the wall ----
wall = set()
walls = game.walls
for i in range(0, len(walls), 4):
    x, y, w, h = walls[i:i + 4]
    for py in range(y, y + h):
        for px in range(x, x + w):
            wall.add((px, py))
check(all(not playable(px // CELL, py // CELL) for px, py in wall),
      "the wall never covers a playable cell")
gaps = 0
for y in range(GRID):
    for x in range(GRID):
        if not playable(x, y):
            continue
        x0, y0 = x * CELL, y * CELL
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if playable(x + dx, y + dy):
                continue
            for offset in range(CELL):            # the pixels right outside
                px = x0 + (CELL if dx > 0 else -1 if dx < 0 else offset)
                py = y0 + (CELL if dy > 0 else -1 if dy < 0 else offset)
                gaps += (px, py) not in wall
check(gaps == 0, "every edge of the arena is drawn as wall (%d gaps)" % gaps)

# the snake dies moving into the cell right past the drawn wall
game = new_game()
game.on_event(CLICK, 0)
y = GRID // 2
x = max(x for x in range(GRID) if playable(x, y))
game.body = [y * GRID + x - 1, y * GRID + x]
game.heading = 0                                    # right, into the wall
game._move()
check(game.state == snake.OVER, "hitting the drawn wall ends the game")

# ---- the bonus pauses with the game ----
game = new_game()
game.on_event(CLICK, 0)                         # start
game.bonus = game._random_free()
game.bonus_left = snake.BONUS_LIFE_MS
game._move_timer = -10 ** 9                            # keep the snake still
game.on_event(CLICK, 0)                         # pause
for _ in range(300):                         # 30 s paused
    game.update(100)
check(game.bonus is not None, "the bonus stays while the game is paused")
game.on_event(CLICK, 0)                         # resume
for _ in range(49):
    game.update(100)
check(game.bonus is not None, "the bonus is still there just before 5 s")
game.update(100)
game.update(100)
check(game.bonus is None, "the bonus vanishes after 5 s of play")

# ---- the spin guard ----


def spin(clicks, length=8):
    """A snake `length` long heading right in the middle; `clicks` knob
    clicks (all one way), one just before each move, then it moves on.
    (turns made, game over?)"""
    game = new_game()
    game.on_event(CLICK, 0)
    y = GRID // 2
    for cell in game.body:
        game.occupied[cell] = 0
    game.body = [y * GRID + GRID // 2 - length + 1 + i for i in range(length)]
    for cell in game.body:
        game.occupied[cell] = 1
    game.food = None
    made = 0
    for i in range(6):
        if game.state != snake.PLAY:
            break
        if i < clicks:
            game.on_event(ROTATE, -1)
        heading_before = game.heading
        game._move()
        made += game.heading != heading_before
    return made, game.state == snake.OVER


check(spin(1) == (1, False), "one click: one turn")
check(spin(2) == (2, False), "two quick clicks: a U-turn")
made, dead = spin(3)
check(made == 2 and not dead,
      "three quick clicks: the third is ignored, no curl (turns %d)" % made)
game = new_game()
game.on_event(CLICK, 0)
game._recent_turns = [-1, 0]
game.turns = [-1]
heading_before = game.heading
game._move()
check(game.heading != heading_before,
      "a turn after a straight move is never blocked")

# ---- speed ----
game.score = 0
start_ms = game._step_ms()
game.score = 100
check(start_ms == snake.STEP_START_MS and game._step_ms() == snake.STEP_MIN_MS,
      "speed: %d ms per move at the start, %d at most" % (
          start_ms, snake.STEP_MIN_MS))
frame = 1000 // snake.SnakeApp.fps
check(snake.STEP_MIN_MS // frame >= 4,
      "at full speed a move lasts %d frames" % (snake.STEP_MIN_MS // frame))
print("SNAKE OK")
