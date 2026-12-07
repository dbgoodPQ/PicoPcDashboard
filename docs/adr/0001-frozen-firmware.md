# 0001. Freeze core/, drivers/ and apps/ into the firmware image

Status: accepted (phase 9b)

## Context

The RP2040 has 264 KB of RAM, part of which MicroPython leaves as the
heap. The display framebuffer alone takes 115 KB. Imported `.py` or `.mpy`
modules load their bytecode into the heap: with every app loaded only about
30 KB stayed free, and the firmware hit `MemoryError`s. Compiling `.py`
source on the Pico at boot needs even more RAM and could fail before
anything was drawn.

## Decision

Build a custom MicroPython `.uf2` (Docker, `tools/build_firmware.ps1`,
`tools/firmware/manifest.py`) with the `core`, `drivers` and `apps`
packages frozen in. Frozen bytecode runs from flash. `main.py` and
`config.py` stay plain files so pins and behaviour can be changed without
rebuilding.

For development, `tools/deploy.ps1` compiles to `.mpy` on the PC with
`mpy-cross` and copies the files. Filesystem modules are imported before
frozen ones, so they override a frozen build while iterating.

## Alternatives considered

_Draft, taken from the context above: to be confirmed._

- **`.py` source on the flash, compiled at boot**: needs the most RAM and
  could fail before anything was drawn.
- **`.mpy` files on the flash only**: no compile on the Pico, but their
  bytecode still loads into the heap (about 30 KB free with every app).

## Consequences

- About 91 KB of free heap instead of about 30 KB.
- A release needs Docker and takes a few minutes the first time.
- `mpy-cross` must match the MicroPython version on the Pico (1.29).
- A stale `.mpy` left on the filesystem silently overrides frozen code;
  `deploy.ps1 -Frozen` removes those files.
