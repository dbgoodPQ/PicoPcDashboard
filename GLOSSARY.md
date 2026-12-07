# Glossary

Domain terms used in the firmware code, commits and design discussions.
How these fit together: [docs/firmware-architecture.md](docs/firmware-architecture.md).

**Score book**: the one module (`core/scores.py`) that owns every game's
record: the best score (higher is better: Snake, Defender, Asteroids, Sky
Shield) or the best time per level (lower is better: Mines). Games call
`submit()` when a game ends and `best()` to show the record. Orbit OffRoad
keeps its own records (unlocks, best places and times); the score book only
clears its places and times on "reset all". _Avoid_: high score table, best
keys.

**Record**: a game's best score or best time, as kept by the score book.

**Game session**: what every game does the same way around its own play
(`core/game.py`, the `GameApp` base class): pausing when another screen
covers the game or the screen wakes, resuming in the state it was paused
in, the PAUSED screen's controls (click resumes, long press leaves, turning
does nothing) and the shared band, PAUSED and GAME OVER screens. A game
handles its own input in `on_game_event()`. _Avoid_: game loop, game
manager.

**Live state**: a game state that pauses when the game is covered (a game's
`LIVE_STATES`), e.g. Defender's SERVE and PLAY, OffRoad's COUNT and RACE.

**Timer**: Pomodoro, Timer (the countdown) and Stopwatch: the apps that keep
running in the background (`ctx.timers`, `core/timers.py`). Each one has a
`tick()` (called every loop; at zero it brings its alert to the front) and a
`status_line()`. "The Timer" with a capital is the countdown app. _Avoid_:
background task.

**Status line**: the running timer's short text on the menus and the clock,
e.g. `FOCUS 12:34`, `TIMER 05:00`, `WATCH 1h05`; grey while paused, each
timer in turn when several run (`core.timers.status_line`).

**Substep**: one small physics step of an Orbit OffRoad truck; a frame is
driven in several (`Truck.advance(dt_s, substeps)`: 4 for you, 2 for the
ghosts), which add up the lap progress and report the frame's last event
(a landing grade or OVERHEAT). `Truck.step()` is one raw substep.

**Catalogue entry**: one lazily loaded menu entry (`apps/catalogue.py`):
module, app class, name, colour and icon, declared once. The menus show it
before the app's code is loaded (`core.lazy.LazyApp`); the app class takes
its name, colour and icon from it. _Avoid_: menu item metadata.

**Forget (a module)**: drop a module's code from RAM (`core.lazy.forget`):
out of `sys.modules` and out of its parent package, which otherwise keeps
it alive.

**Simulated device**: the tests' way to run the dashboard
(`tests/sim/device.py`): the real app tree and main loop step on the
simulated clock, driven by turns, clicks and holds, its screen counted or
really drawn. _Avoid_: fake context, test harness.
