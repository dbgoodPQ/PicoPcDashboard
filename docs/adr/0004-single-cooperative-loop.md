# 0004. One cooperative main loop, no threads or asyncio

Status: accepted (phase 0)

## Context

The firmware has to read input, keep timers running, animate games at up to
60 fps and push frames over SPI. MicroPython on the RP2040 offers `_thread`
(second core, experimental in MicroPython) and `asyncio`
(extra RAM and per-task overhead).

## Decision

`main.run()` is a single loop. Each frame `step(ctx, dt)` ticks the timers,
polls the encoder, filters through the screen saver, then calls
`on_event`/`update`/`render` on the top app. The loop then sleeps for the
rest of the frame (`1000 / fps` ms, `config.FPS` = 30 or the app's own
`fps`) and runs `gc.collect()` in that spare time when at least 12 ms
remain. Apps receive `dt` in ms and must not block.

## Alternatives considered

_Draft, taken from the context above: to be confirmed._

- **`_thread` on the second core**: experimental in MicroPython, and
  shared state would need locking.
- **`asyncio`**: extra RAM and per-task overhead on a heap that is
  already tight.

## Consequences

- Simple and deterministic; the whole frame can be driven from tests
  (`tests/sim/device.py` calls the real `main.step()`).
- No locking, except around the encoder counter shared with its IRQ.
- A slow `update()` or `draw()` delays everything, including input; the
  rotation is safe because it is counted in IRQs
  ([0005](0005-encoder-irq-button-poll.md)).
- Timers measure time with `ticks_ms()` end times, not by adding `dt`, so a
  slow frame never makes them drift.
- The second core is unused.
