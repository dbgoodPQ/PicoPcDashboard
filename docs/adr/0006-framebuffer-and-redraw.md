# 0006. One full framebuffer; skip unchanged frames; partial updates in games

Status: accepted (phases 0, 2 and 9)

## Context

The GC9A01 has no readable memory over SPI, and drawing straight to it
pixel by pixel is slow and flickers. This MicroPython build caps SPI at
24 MHz, so pushing all 115 200 bytes takes about 46 ms: fine at 15-20 fps,
too slow for smooth 60 fps games, and a waste on static screens.

## Decision

- The driver owns one RGB565 `framebuf.FrameBuffer` for the whole screen
  (byte-swapped colours via `core.ui.rgb()`). It is allocated first at boot
  because it needs one contiguous 115 KB block.
- Plain apps implement `draw(fb)`; `AppManager.render` clears, draws and
  calls `show()`. If the app's `frame_key()` returns the same value as last
  frame, the frame is skipped entirely.
- Animated apps (games, Stopwatch) implement `render(display)` themselves:
  erase the moving objects' previous rectangles, redraw, and push only the
  changed rectangles with `show_rect()`. They draw in full when
  `_needs_full_redraw` is set (after `enter()`, pause, etc.).

## Alternatives considered

_Draft, taken from the context above: to be confirmed._

- **Draw straight to the display**: slow pixel by pixel and flickers.
- **Push the full framebuffer every frame**: about 46 ms a frame, too
  slow for 60 fps and wasted on static screens.

## Consequences

- Static screens cost about 0 ms per frame; Pong and Snake reach 60 fps.
- Every app with `render()` has to track its dirty rectangles correctly;
  `tests/sim/test_redraw.py` checks partial redraws pixel by pixel against
  full ones.
- 115 KB of RAM is permanently taken by the framebuffer.
