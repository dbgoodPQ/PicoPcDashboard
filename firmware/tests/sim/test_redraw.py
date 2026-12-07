"""Partial redraws match full ones, pixel by pixel, on the screen itself.

The 7 games and the Stopwatch draw only what changed each frame. Here each
one plays with random knob input on a framebuffer that really draws
(pixels.py, MicroPython's own drawing code), and at checkpoints the panel
(what show() / show_rect() pushed) is compared with a fresh full redraw.
Any difference fails and is saved as a PNG: partial | full | differences.

Two differences are by design and left out of the comparison:
- Sky Shield: a trail reaches the screen a piece at a time and can sit a
  pixel off the same line drawn whole: pixels within 1 of a trail;
- Orbit OffRoad: each ghost is redrawn every other frame only (frame time),
  so on screen it can be a frame behind: each ghost's old and new box. And
  the ground repaired behind a truck is drawn in smaller polygons than the
  whole planet, which round the soil's edges a pixel differently: pixels
  within 1 of the soil / core edge and of the surface.
Run: python firmware/tests/sim/test_redraw.py [app ...]
"""

import os
import random
import sys
import tempfile

import _stubs
from _stubs import check, advance

_stubs.use_pixels()
_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
import pixels                                # noqa: E402
from core.settings import Settings           # noqa: E402
from core.app import AppManager, App         # noqa: E402
from core.events import CLICK, ROTATE        # noqa: E402

FRAME_MS = 33
FRAMES = 450                 # 15 s of play per app
CHECK_EVERY = 10             # frames between comparisons

W = H = _stubs.PixelDisplay.WIDTH


def mask_rects(rects):
    """A mask (1 = left out) of these (x, y, w, h)."""
    mask = pixels.FrameBuffer(bytearray(W * H * 2), W, H, pixels.RGB565)
    for x, y, w, h in rects:
        mask.fill_rect(x, y, w, h, 1)
    return mask


def skyshield_trails(app):
    """Every pixel within 1 of a trail, as the full redraw draws them."""
    from apps.skyshield import LAUNCH_X, LAUNCH_TOP
    lines = [(m.start_x, m.start_y, int(m.x), int(m.y))
             for m in app.missiles]
    lines += [(LAUNCH_X, LAUNCH_TOP, int(s.x), int(s.y)) for s in app.shots]
    mask = mask_rects(())
    for x0, y0, x1, y1 in lines:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                mask.line(x0 + dx, y0 + dy, x1 + dx, y1 + dy, 1)
    return mask


def offroad_ghosts_and_edge(app):
    """Each ghost's box as last drawn, and as it is now; the soil's two
    edges."""
    ghosts = len(app.ghosts)
    rects = list(getattr(app, "_prev_rects", [])[:ghosts])
    rects += [app._truck_rect(ghost.truck) for ghost in app.ghosts]
    mask = mask_rects(rects)
    for edge_x, edge_y in ((app._inner_x, app._inner_y),
                           (app._top_x, app._top_y)):
        for deg in range(360):
            there = (deg + 1) % 360
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    mask.line(edge_x[deg] + dx, edge_y[deg] + dy,
                              edge_x[there] + dx, edge_y[there] + dy, 1)
    return mask


APPS = (
    # (label, module, class, clicks to start, what to leave out)
    ("snake", "apps.snake", "SnakeApp", 1, None),
    ("pong", "apps.pong", "PongApp", 1, None),
    ("defender", "apps.defender", "DefenderApp", 2, None),
    ("asteroids", "apps.asteroids", "AsteroidsApp", 1, None),
    ("skyshield", "apps.skyshield", "SkyShieldApp", 1, skyshield_trails),
    ("mines", "apps.mines", "MinesApp", 1, None),
    ("offroad", "apps.offroad.game", "OffRoadApp", 2,
     offroad_ghosts_and_edge),
    ("stopwatch", "apps.stopwatch", "StopwatchApp", 1, None),
)


class Ctx:
    pass


class Home(App):
    name = "Home"


def save_difference(label, frame, partial, full, mask):
    """partial | full | differences (magenta; left out: dim) side by
    side."""
    path = os.path.join(tempfile.gettempdir(),
                        "redraw-%s-frame%d.png" % (label, frame))
    wanted = memoryview(full).cast("H")
    shown = memoryview(partial).cast("H")

    def pixel(x, y):
        panel, px = divmod(x, W)
        i = y * W + px
        if panel == 0:
            return pixels.to_rgb(shown[i])
        if panel == 1:
            return pixels.to_rgb(wanted[i])
        if shown[i] != wanted[i]:
            return (90, 0, 90) if mask and mask.buf[i] else (255, 0, 255)
        r, g, b = pixels.to_rgb(wanted[i])
        return (r // 4, g // 4, b // 4)
    pixels.save_png(path, 3 * W, H, pixel)
    return path


def differences(partial, full, mask):
    """(count, (x0, y0, x1, y1)) of the pixels that differ (outside the
    mask)."""
    a = memoryview(partial).cast("H")
    b = memoryview(full).cast("H")
    count = 0
    x0 = y0 = W
    x1 = y1 = -1
    for i in range(W * H):
        if a[i] != b[i] and not (mask and mask.buf[i]):
            count += 1
            y, x = divmod(i, W)
            x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
    return count, (x0, y0, x1, y1)


def full_redraw(app):
    redraw = getattr(app, "redraw", None)
    if redraw:
        redraw()             # a game: without pausing
    else:
        app.enter()          # the Stopwatch: forgets what it drew


def run(label, module_name, class_name, start_clicks, leave_out):
    print(label)
    random.seed(label)
    ctx = Ctx()
    ctx.settings = Settings(config.DEFAULT_SETTINGS)
    ctx.apply_settings = lambda: None
    ctx.apps = AppManager()
    ctx.apps.push(Home(ctx))
    module = __import__(module_name, None, None, (class_name,))
    app = getattr(module, class_name)(ctx)
    ctx.apps.push(app)
    shown = _stubs.PixelDisplay()
    ctx.apps.render(shown)
    for _ in range(start_clicks):
        ctx.apps.on_event(CLICK, 0)
    checked = failed = 0
    for frame in range(1, FRAMES + 1):
        roll = random.random()
        if roll < 0.3:
            ctx.apps.on_event(ROTATE, random.choice((-2, -1, 1, 2)))
        elif roll < 0.34:
            ctx.apps.on_event(CLICK, 0)
        advance(FRAME_MS)
        ctx.apps.update(FRAME_MS)
        ctx.apps.render(shown)
        if frame % CHECK_EVERY:
            continue
        if ctx.apps.top is not app:          # (it left: back in)
            ctx.apps.push(app)
        mask = leave_out(app) if leave_out else None
        full_redraw(app)
        fresh = _stubs.PixelDisplay()
        ctx.apps.render(fresh)
        checked += 1
        count = 0
        if shown.panel != fresh.panel:
            count, box = differences(shown.panel, fresh.panel, mask)
        if count:
            path = save_difference(label, frame, shown.panel, fresh.panel,
                                   mask)
            print("  DIFF  frame %d: %d pixels in %r -> %s"
                  % (frame, count, box, path))
            failed += 1
        shown.buffer[:] = fresh.buffer       # go on from the full picture
        shown.panel[:] = fresh.panel
    check(not failed, "%s: partial redraws match full ones at %d of %d "
          "checkpoints" % (label, checked - failed, checked))


wanted = sys.argv[1:]
results = []
for spec in APPS:
    if wanted and spec[0] not in wanted:
        continue
    try:
        run(*spec)
        results.append((spec[0], True))
    except AssertionError as e:
        print("  FAIL", e)
        results.append((spec[0], False))
bad = [label for label, ok in results if not ok]
print("REDRAW OK" if not bad else "REDRAW DIFFERS: " + ", ".join(bad))
sys.exit(1 if bad else 0)
