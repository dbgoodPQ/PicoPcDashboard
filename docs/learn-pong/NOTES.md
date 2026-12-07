# Teaching notes

## Learner preferences
- Wants a plan first and an explicit "go" before any change to project code.
- If something is unknown, ask rather than guess.
- Python OK; math rusty: give a picture and a one-line formula before any equation, and work a real number from `pong.py`.
- Course lives in `docs/learn-pong/` and is committed with the repo.
- Don't write files with PowerShell (BOM breaks MicroPython); irrelevant for HTML but keep the habit.

## Planned lesson arc (revise as records come in)
1. Game loop and dt  ← lesson 0001
2. Game states (READY / PLAY / POINT / PAUSED / OVER)
3. Angles on a circle: degrees → x, y (cos/sin), lookup tables
4. Velocity as a vector; sub-steps
5. Collision: when does the ball reach the ring (`_exit`, quadratic)
6. Aiming the bounce (chord / `delta`)
7. A fair CPU opponent (reaction, misjudge, anticipation, `LEVELS`)
8. Drawing fast: dirty rectangles (`_object_rects`, `_prev_rects`, `show_rect`)
9. Tuning by simulation (`tests/sim/test_pong.py`)

## Working notes
- MicroPython `framebuf` docs list `rect(..., f)` for filled rectangles, not `fill_rect`; the project's display object provides `fill_rect`. Check before claiming in lesson 8.
- Pong uses a *variable* dt with a 50 ms cap + 2 sub-steps; Nystrom and Fiedler favour a fixed step. Good discussion point for lesson 4.
