# Mission: Game programming, learned through Ring Pong

## Why
Learn the general techniques behind real-time games (loop, state, motion,
collision, opponents, fast drawing, tuning) well enough to design and write
new games, using the Ring Pong game in this repo (`firmware/apps/pong.py`)
as the worked example.

## Success looks like
- Explain every part of `pong.py` in your own words: why it is there, not just what it does.
- Change Pong's behaviour on purpose (speed, physics, CPU difficulty) and predict the result before flashing.
- Write a small new game for the Pico dashboard from scratch, reusing the same patterns.
- Recognise the same patterns in other games and engines (game loop, dt, state machine, collision, AI).

## Constraints
- Python is comfortable; math (trig, vectors) is rusty: introduce it gently, visually, only when a lesson needs it.
- Plan first, wait for a go before changing project code.
- Short lessons, one tangible win each.

## Out of scope
- Big engines (Unity, Godot) and 3D, for now.
- Low-level display driver / SPI internals beyond what fast drawing needs.
