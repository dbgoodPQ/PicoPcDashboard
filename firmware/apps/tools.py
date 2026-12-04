"""Phase 6: Tools - a sub menu of small standalone tools.

Tools ring: rotate = pick, click = open, long press = back to main menu
In a tool:  long press = back to the Tools ring

Dice: rotate = number of dice (1-4), click = roll
Coin: click = flip (heads / tails counts for this session)
Pick: rotate = N (2-99), click = random number 1..N
Calc: a pocket calculator (apps/calc.py, loaded only when opened)
"""

import math
import random
import time
from array import array
from apps.menu import MenuApp
from core.app import App
from core.lazy import LazyApp
from core.events import ROTATE, CLICK
from core import ui, icons

CX = ui.CX
CY = ui.CY
TOOLS_COLOR = ui.PURPLE


def _now():
    return time.ticks_ms()


def _since(t):
    return time.ticks_diff(time.ticks_ms(), t)


# ---------------------------------------------------------------- dice
DICE_ROLL_MS = 600
DICE_SHUFFLE_MS = 70

# pip positions on a -1..1 grid for faces 1..6
PIPS = (
    None,
    ((0, 0),),
    ((-1, -1), (1, 1)),
    ((-1, -1), (0, 0), (1, 1)),
    ((-1, -1), (1, -1), (-1, 1), (1, 1)),
    ((-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)),
    ((-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)),
)


def dice_icon(fb, x, y, c, bg=0):
    """Draw the dice tool icon."""
    icons.dice(fb, x, y, c)


class DiceTool(App):
    """Roll 1-3 dice."""

    name = "Dice"
    color = ui.WHITE
    icon = staticmethod(dice_icon)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.count = 2
        self.faces = [1, 1]
        self.rolled = False
        self.roll_start = None
        self._shuffle_at = 0

    def on_event(self, evt, val):
        if evt == ROTATE and self.roll_start is None:
            self.count = max(1, min(4, self.count + val))
            self.faces = [1] * self.count
            self.rolled = False
        elif evt == CLICK and self.roll_start is None:
            self.roll_start = _now()
            self._shuffle_at = 0
        else:
            super().on_event(evt, val)

    def update(self, dt_ms):
        if self.roll_start is None:
            return
        el = _since(self.roll_start)
        if el >= self._shuffle_at:
            self.faces = [random.randint(1, 6) for _ in range(self.count)]
            self._shuffle_at = el + DICE_SHUFFLE_MS
        if el >= DICE_ROLL_MS:
            self.roll_start = None
            self.rolled = True

    def frame_key(self):
        return (self.count, tuple(self.faces), self.rolled,
                self.roll_start is not None)

    def draw(self, fb):
        rolling = self.roll_start is not None
        n = self.count
        if n == 1:
            size, pos = 70, ((0, 0),)
        elif n == 2:
            size, pos = 58, ((-36, 0), (36, 0))
        else:
            size = 48
            pos = ((-30, -30), (30, -30), (-30, 30), (30, 30))[:n]
            if n == 3:
                pos = ((-30, -30), (30, -30), (0, 30))
        oy = -8
        for (dx, dy), f in zip(pos, self.faces):
            self._die(fb, CX + dx, CY + oy + dy, size, f,
                      ui.GREY if rolling else ui.WHITE)

        ui.text(fb, "%d %s" % (n, "die" if n == 1 else "dice"), CX, 30,
                ui.GREY)
        if self.rolled and n > 1:
            ui.text(fb, "total %d" % sum(self.faces), CX, 188, ui.YELLOW, 2)
        elif not rolling:
            ui.text(fb, "click: roll", CX, 196, ui.GREY)

    @staticmethod
    def _die(fb, x, y, size, face, color):
        h = size // 2
        fb.fill_rect(x - h, y - h, size, size, color)
        r = max(3, size // 12)
        off = size * 27 // 100
        for px, py in PIPS[face]:
            fb.ellipse(x + px * off, y + py * off, r, r, ui.BLACK, True)


# ---------------------------------------------------------------- coin
COIN_FLIP_MS = 1100
COIN_R = 62
HEADS_C = ui.YELLOW
TAILS_C = ui.rgb(190, 190, 200)


def coin_icon(fb, x, y, c, bg=0):
    """Draw the coin tool icon."""
    fb.ellipse(x, y, 10, 10, c, False)
    fb.ellipse(x, y, 7, 7, c, False)
    fb.ellipse(x, y, 3, 3, c, True)


class CoinTool(App):
    """Flip a coin."""

    name = "Coin"
    color = ui.YELLOW
    icon = staticmethod(coin_icon)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.result = None   # 0 = heads, 1 = tails
        self.heads = 0
        self.tails = 0
        self.flip_start = None

    def on_event(self, evt, val):
        if evt == CLICK and self.flip_start is None:
            self.flip_start = _now()
            self.result = random.getrandbits(1)
        elif evt != ROTATE:
            super().on_event(evt, val)

    def update(self, dt_ms):
        if (self.flip_start is not None and
                _since(self.flip_start) >= COIN_FLIP_MS):
            self.flip_start = None
            if self.result == 0:
                self.heads += 1
            else:
                self.tails += 1

    def frame_key(self):
        if self.flip_start is not None:
            return None  # spinning: redraw every frame
        return (self.result, self.heads, self.tails)

    def draw(self, fb):
        y = CY - 10
        if self.flip_start is not None:
            # spin: width follows |cos|, slowing down towards the end
            p = min(1.0, _since(self.flip_start) / COIN_FLIP_MS)
            turns = 5 * (1 - (1 - p) * (1 - p))  # half-turns, ease-out
            rx = max(2, int(COIN_R * abs(math.cos(turns * math.pi))))
            side = int(turns + 0.5) & 1  # face flips each time the edge passes
            fb.ellipse(CX, y, rx, COIN_R, HEADS_C if side == 0 else TAILS_C,
                       True)
            return

        if self.result is None:
            fb.ellipse(CX, y, COIN_R, COIN_R, ui.DARK, True)
            fb.ellipse(CX, y, COIN_R, COIN_R, ui.GREY)
            ui.text(fb, "?", CX, y, ui.GREY, 5)
            ui.text(fb, "click: flip", CX, 196, ui.GREY)
            return

        heads = self.result == 0
        c = HEADS_C if heads else TAILS_C
        fb.ellipse(CX, y, COIN_R, COIN_R, c, True)
        fb.ellipse(CX, y, COIN_R - 6, COIN_R - 6, ui.BLACK)
        if heads:
            self._face(fb, CX, y)
        else:
            self._star(fb, CX, y, c)
        ui.text(fb, "H %d   T %d" % (self.heads, self.tails), CX, 196, ui.GREY)

    @staticmethod
    def _face(fb, x, y):
        fb.ellipse(x - 17, y - 13, 6, 7, ui.BLACK, True)
        fb.ellipse(x + 17, y - 13, 6, 7, ui.BLACK, True)
        ui.arc(fb, x, y - 2, 32, 5, 25, 155, ui.BLACK)  # smile

    @staticmethod
    def _star(fb, x, y, bg):
        # outline = black star with a smaller coin-coloured star on top
        for r_out, r_in, col in ((38, 16, ui.BLACK), (31, 11, bg)):
            pts = array("h")
            for i in range(10):
                r = r_out if i % 2 == 0 else r_in
                a = (-90 + i * 36) * math.pi / 180
                pts.append(int(r * math.cos(a)))
                pts.append(int(r * math.sin(a)))
            fb.poly(x, y + 3, pts, col, True)


# ---------------------------------------------------------------- pick
PICK_COLOR = ui.CYAN
PICK_STEPS = 18           # number changes before it stops
PICK_FIRST_MS = 35        # delay between changes grows from this ...
PICK_LAST_MS = 260        # ... to this


def pick_icon(fb, x, y, c, bg=0):
    """Draw the pick tool icon."""
    fb.ellipse(x, y, 10, 10, c, False)
    ui.text(fb, "?", x, y, c)


class PickTool(App):
    """Pick a random number in a range."""

    name = "Pick"
    color = PICK_COLOR
    icon = staticmethod(pick_icon)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.n = 10
        self.value = None
        self.step = None      # None = not spinning
        self._next_at = 0

    def on_event(self, evt, val):
        if self.step is not None:
            return  # ignore input while spinning (long press included)
        if evt == ROTATE:
            self.n = max(2, min(99, self.n + val))
            self.value = None
        elif evt == CLICK:
            self.step = 0
            self._next_at = _now()
        else:
            super().on_event(evt, val)

    def update(self, dt_ms):
        if self.step is None or time.ticks_diff(_now(), self._next_at) < 0:
            return
        new = random.randint(1, self.n)
        # the shuffle never shows the same number twice in a row; the last
        # step (the result) draws freely, so every result is 1 in N (with
        # N = 2 the shuffle alone would always land on the previous result)
        if self.step < PICK_STEPS - 1:
            while new == self.value:
                new = random.randint(1, self.n)
        self.value = new
        self.step += 1
        if self.step >= PICK_STEPS:
            self.step = None
            return
        f = self.step / PICK_STEPS
        delay = int(PICK_FIRST_MS + (PICK_LAST_MS - PICK_FIRST_MS) * f * f)
        self._next_at = time.ticks_add(_now(), delay)

    def frame_key(self):
        return (self.n, self.value, self.step is None)

    def draw(self, fb):
        spinning = self.step is not None
        ui.arc(fb, CX, CY, 118, 8, 0, 360, ui.DARK, 6)
        if self.value is not None:
            a = -90 + 360 * (self.value - 1) / self.n
            ui.arc(fb, CX, CY, 118, 8, a - 6, a + 6,
                   ui.GREY if spinning else PICK_COLOR)
        ui.text(fb, "1 - %d" % self.n, CX, 56, PICK_COLOR, 2)
        if self.value is None:
            ui.text(fb, "?", CX, CY, ui.GREY, 6)
            ui.text(fb, "turn: set max", CX, 172, ui.GREY)
            ui.text(fb, "click: pick", CX, 186, ui.GREY)
        else:
            ui.text(fb, "%d" % self.value, CX, CY,
                    ui.GREY if spinning else ui.WHITE, 6)
            if not spinning:
                ui.text(fb, "click: again", CX, 180, ui.GREY)


# ---------------------------------------------------------------- sub menu
class ToolsApp(MenuApp):
    """The Tools sub menu."""

    name = "Tools"
    color = TOOLS_COLOR
    icon = staticmethod(icons.wrench)

    def __init__(self, ctx):
        super().__init__(ctx, [DiceTool(ctx), CoinTool(ctx), PickTool(ctx),
                               LazyApp(ctx, "apps.calc", "CalcTool", "Calc",
                                       ui.CYAN, icons.calc)],
                         root=False)
