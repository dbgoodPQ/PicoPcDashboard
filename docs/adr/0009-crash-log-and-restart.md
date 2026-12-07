# 0009. Log crashes to flash and restart

Status: accepted (phase 9)

## Context

The dashboard runs unattended, usually with no serial console attached. An
uncaught exception would leave a frozen screen until someone power-cycles it,
and the traceback would be lost.

## Decision

`main.py` wraps `init_display()` and `run()`:

- `KeyboardInterrupt` (Ctrl-C from mpremote/Thonny) drops to the REPL.
- Any other exception is printed over USB, appended to `error.log` with the
  uptime (the file is reset when over 4 KB), shown on screen (if the
  display exists), and the Pico resets after a click or 15 s.
- Inside the loop, a `MemoryError` in a single frame clears `core.ui`'s
  glyph cache, collects and skips the frame rather than crashing.

The optional PC agent (`host/agent.py`) records whatever the Pico prints.

## Consequences

- The device recovers by itself; crashes leave a trace on flash.
- A bug that crashes at boot loops through restart every 15 s; Ctrl-C over
  USB still reaches the REPL.
