# 0005. Knob rotation in hard IRQs, button polled

Status: accepted (phase 0)

## Context

A full frame push blocks the CPU in one SPI C call for about 46 ms. A quick
knob turn produces quadrature edges much faster than that. Polling the pins
from the loop missed states, and soft IRQs are deferred until that call
returns, so they missed them too. Mechanical bounce also left the count
half a detent off, making the next turn in the other direction do nothing.

## Decision

`drivers/encoder.py` decodes CLK/DT in **hard** IRQs with a 16-entry
quadrature transition table. A missed state (both pins changed) is counted
as two steps in the last direction. At each rest state (detent) the steps
are rounded to whole clicks and the remainder is cleared. The IRQ handler
allocates nothing. `poll()` takes the pending clicks with IRQs disabled.

The push button is slow, so it is polled in `poll()` with a 20 ms debounce:
release gives `CLICK`, holding 600 ms gives `LONG` once (and no click on
release). A button held at boot is ignored.

## Alternatives considered

_Draft, taken from the context above: to be confirmed._

- **Poll CLK/DT from the main loop**: missed states during the ~46 ms
  frame push.
- **Soft IRQs**: deferred until the SPI call returns, so they missed
  states too.

## Consequences

- No lost or half clicks, even during the slowest frames.
- Hard IRQ code is restricted: no allocation, no exceptions with messages
  (an emergency exception buffer is allocated).
- `steps_per_detent` (2 for this module) must match the hardware.
- Apps only see three events (`core/events.py`): `ROTATE`, `CLICK`, `LONG`.
