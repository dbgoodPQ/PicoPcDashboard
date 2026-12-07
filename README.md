# Pico PC Dashboard

A Raspberry Pi Pico with a round 1.28" GC9A01 screen and a rotary encoder that sits next to your PC.
It plays small games and runs timers and small tools. Everything is controlled with the knob.

- **Firmware:** MicroPython on the Pico (`firmware/`)
- **PC agent (optional):** Python script that records what the Pico prints over USB (crash and debug log, `host/`)

## Roadmap

| Phase | Content | Status |
|---|---|---|
| 0 | Skeleton, display driver, encoder, USB link, menu, settings | ✅ tested on hardware |
| 1 | PC stats: CPU + RAM gauges | ✅ tested on hardware |
| 2 | Ring Pong vs computer (Easy/Normal/Hard), partial screen updates | ✅ tested on hardware |
| 3 | Pomodoro timer (background timer, alert, mini countdown on stats) | ✅ tested on hardware |
| 4 | More PC stats: GPU load, temperature, disk + network graphs, battery | ✅ tested on hardware |
| 5 | Stopwatch + countdown timer (background, alert at zero) | ✅ tested on hardware |
| 6 | Tools sub menu: dice, coin flip, random number picker | ✅ tested on hardware |
| 7 | Games sub menu (Pong moved in) + Ring Snake with bonus food and best score | ✅ tested on hardware |
| 8 | Core Defender: Breakout-style game around the centre | ✅ tested on hardware |
| 9 | Review: redraw only on change, bounded memory (no more MemoryError), crash log + restart, running timers in the menu, score reset, precompiled .mpy firmware | ✅ tested on hardware |
| 9b | Review 2: games/tools load only when opened, frozen firmware build (91 KB free RAM, was ~30 KB), PC Stats partial redraw (2-5x faster), PC-side tests, agent fixes | ✅ tested on hardware |
| 10a | Orbit OffRoad: truck racing around a planet (cruise control, speed-scaled jumps with jump buffer, lean to land), rock spikes, Easy/Normal/Hard, Desert planet, 5 laps, record per difficulty | ✅ tested on hardware |
| 10b-1 | Orbit OffRoad: planet select, Moon (low gravity) + Ice (low grip), medals (difficulty bonus) + unlocks per difficulty, pause / quit race, nose-dive off ledges | ✅ tested on hardware |
| 10b-2 | Orbit OffRoad: ramp / jump nose-up kick (lean to land), mud (slows you), boost pads, lava pits, Jungle + Volcano (heavy gravity) planets | ✅ tested on hardware |
| 10b-2b | Orbit OffRoad: a signature hill per planet (tabletop, kickers, step-down, whoops, lava gap), momentum carries you off crests, speed cap | ✅ tested on hardware |
| 11a | Orbit OffRoad: gas pedal (engine power, hills cost speed), brakes, sand / mud drag, late engine on ice, harder landings, engine heat (overheat = stall), speed / gas / heat HUD | ✅ tested on hardware |
| 11b | Orbit OffRoad: random layouts each race (1-3 jump hills, 1-3 cracked-ground traps: a speed limit, slow down or jump), stronger low gas | ✅ tested on hardware |
| 11c | Orbit OffRoad: race against 3 ghost trucks (same physics, no collisions, mistakes; 3 laps, staggered grid, places instead of medals, a win unlocks the next planet and difficulty), faster drawing | ✅ tested on hardware |
| 11d | Code style: the firmware follows PEP 8 (79-column lines, lowercase module aliases, one statement per line, docstrings), checked with flake8 + pep8-naming | ✅ tested on hardware |
| 11e | New menu icons: a solid cog for Settings, a wrench for Tools, a tomato for Pomodoro | ✅ tested on hardware |
| 11f | PC Stats: Claude plan usage page (5-hour + weekly rings with reset times, from a Claude Code status line script) | ✅ tested on hardware |
| 11g | Pong: smaller paddles, level picked on its start screen, a CPU that misreads fast balls and rushes late (levels tuned on recorded games: Easy ~4 %, Normal ~5 %, Hard ~3 % CPU misses), 60 fps with cheap paddle drawing (`App.fps`) | ✅ tested on hardware |
| 11h | Snake: 60 fps (smooth at speed), wall drawn along the real edge of the playable cells, bonus timer pauses with the game, spin guard (a quick third same-way turn can't curl it into itself), gentler start (5 moves/s) | ✅ tested on hardware |
| 11i | Core Defender tuned on recorded play: a life won back on each level cleared (up to 3), faster paddle (16° per knob click) | ✅ tested on hardware |
| 11j | Tools odds verified (on the Pico and in a new sim test: dice 1-4, coin, pick); fix: Pick 1-2 always repeated the previous result | ✅ tested on hardware |
| 11k | Time sub menu: Pomodoro, Stopwatch and Timer grouped under a new clock icon (main menu: PC Stats, Games, Time, Tools, Settings) | ✅ tested on hardware |
| 11l | Orbit OffRoad tuned on recorded play: gas levels are speeds (turning the knob down brakes to it, harder the more you turn, full gas never brakes), speed bar shows set gas and braking, crack restart at gas 2 with a TOO FAST warning, 5 laps, faster ghosts on Normal / Hard, OPTIONS page (HEAT off by default; WHEEL COLOR, AUTO-LEVEL, TOO FAST on, on every difficulty) | ✅ tested on hardware |
| 12a | Round Mines: minesweeper on the round screen (76 square cells inside the circle), Easy / Normal / Hard = 8 / 12 / 16 bombs, rotate = next closed cell in reading order, click = mark then open, blank cells open all around, safe first open, best time per level | ✅ tested on hardware |
| 12b | Asteroid Ring: ship in the centre aimed with the knob (10° per click), click fires (4 shots at most), rocks drift in from the edge and split big → medium → small, waves with more and faster rocks, 3 lives (+1 every 5 waves), shockwave and safe time after a hit, best score | ✅ tested on hardware |
| 12c | Sky Shield: defend 4 domed cities from falling missiles; the knob moves a crosshair along 4 arcs (past an end: down to the middle of the next arc, the lowest wraps to the top) from high in the sky to just above the cities, click sends an interceptor that bursts there, chain reactions score more, 15 interceptors per wave, split missiles from wave 4, shields on the cities and launcher (once per game), cities damaged then destroyed, launcher out for 5 s once damaged, at most 3 + wave missiles falling at once (8 max), end of wave bonus, a city back every 8000 points | ✅ tested on hardware |
| 13a | Screen saver: the screen goes black after 5, 10, 15 or 30 idle minutes (Settings > Screen off, default Never); a knob turn or press wakes it (that input only wakes), timer alerts wake it by themselves, games come back paused | ✅ tested on hardware |
| 13b | Calculator in Tools: a 4 x 5 keypad (rotate = move, click = press), keys follow the round edge, + - x /, = filling the bottom, < (backspace), C, MC / MR / M+, pocket-calculator order (left to right, = repeats), exact decimal maths up to 10 digits, Error on divide by zero or overflow | ✅ tested on hardware |
| 13c | Pomodoro settings moved into the Pomodoro app: the ready screen picks START / SETUP (replaces the one-session +/- min), SETUP edits Focus, Break, Long break, Long after and Auto next | ✅ tested on hardware |
| 14 | PC Stats removed: the Pico is standalone (main menu: Games, Time, Tools, Settings), the serial link is gone from the firmware, the agent only records what the Pico prints (crash / debug log) | ✅ tested on hardware |
| 15 | Real-time clock: ZS-042 module (DS3231) on I2C0 (GP4 / GP5), the clock is the home screen (24 h HH:MM, seconds, date, running timer line), click = main menu, apps opened from the main menu return to the clock, Settings > Set time (hour, minute, day, month, year), every deploy copies the PC's time (`deploy.ps1 -SetTime` for only that) | ✅ tested on hardware |
| later | more games / tools, ghost lap for Orbit OffRoad, ... | |

## Features

Home screen: a 24-hour clock (time from the ZS-042 module, seconds, date,
a running timer). Click = main menu; leaving an app opened from the main
menu, or a long press in the main menu, returns to the clock.

Main menu (ring of icons, turn to pick, click to open):

| Item | What it does |
|---|---|
| Games | sub menu: Pong vs CPU (level picked on its start screen), Ring Snake, Core Defender, Orbit OffRoad, Round Mines, Asteroid Ring, Sky Shield (best scores / times saved) |
| Time | sub menu: Pomodoro (focus / break timer; turn = START / SETUP, its lengths and Auto next are set in SETUP), Stopwatch (start / pause / reset), Timer (countdown: set minutes, then seconds; alert at zero from any screen); all keep running in the background |
| Tools | sub menu: dice, coin flip, random number picker, calculator |
| Settings | set time, knob direction, screen off (screen saver), reset best scores |

Timers running in the background are shown in the centre of the menu and on
the clock.

## Controls

Rotate = move / change · Click = select · Long press = back

Long press goes back one level: game or tool -> its sub menu -> main menu.
Games pause when you leave them.

Orbit OffRoad: on the ground, rotate = gas pedal 0-6 (clockwise more gas,
anticlockwise less; it stays where you leave it) and click = jump; in the
air, rotate = lean the truck (match the ground's slope to land: perfect
landings keep your speed, ok / rough ones lose some, bad ones crash and cost
time). Each gas level is a speed (and an engine power): turn the gas down and
the truck brakes to that speed, harder the more you turn (0 = stop), and
holds it down hills. Full gas never brakes: downhills speed you up. Hills
slow you down unless you give more gas, sand and mud drag. The HUD shows
your speed (bright bar), the gas you set (dim green), braking (orange) and a
red TOO FAST before cracks. Ramps and jumps kick the nose up (more when faster or steeper):
lean forward to land. During the 3-2-1 countdown you can set the gas.
Cracked ground (soil with zigzag lines) breaks under a fast truck or a
landing: slow down or jump it. Lava pits must be jumped (touching lava is a
crash); mud (dark
brown) slows you down unless you hop over it; boost pads (cyan) give a burst
of extra power. Rolling slowly off a ramp edge tips the truck nose-down: lean
back or crash. Planets: Desert (tabletop: clear it flat out), Moon (low
gravity, two big kickers), Ice (low grip, step-down onto a downhill, cleaner
landings), Jungle (whoops, mud), Volcano (heavy gravity, lava pits, a ramp
over a lava gap). The hills and traps are placed at random each race. Pick a
planet (rotate, click), then the difficulty (Easy / Normal / Hard; long press
= back to the planets). You race 3 ghost trucks (same physics, no collisions;
they make mistakes) over 5 laps, starting at the back of the grid; the HUD
shows your lap, time and place. A win opens the next planet at that
difficulty and the next difficulty on that planet (a new player starts with
Desert Easy); your best place and time are saved. OPTIONS (rotate past the
last planet; click a line to switch it): HEAT (off by default: gas 5-6 heats
the engine, overheated it stalls for 2 s; a thin bar shows the heat),
WHEEL COLOR (the wheels show in the air how the landing would go),
AUTO-LEVEL (the truck turns toward the landing slope in the air: Easy
most, Hard least) and TOO FAST (the crack warning), all three on by
default on every difficulty. Long press in a race pauses it (click =
resume, long press again = quit to the planets); long press on the planets
leaves the game.

Round Mines: square cells inside the round screen (rows of 4 to 10, 76
cells). Pick the level (rotate: Easy 8 / Normal 12 / Hard 16 bombs, click =
start). Rotate = move the cursor to the next closed cell (clockwise: left to
right, then top to bottom; open cells are skipped, it wraps round). Click a
closed cell = mark it as a bomb (flag), click a marked cell = open it. A
cell with no bomb around opens all the cells around it (and on, through the
blank cells). The first cell you open is never a bomb. Open every safe cell
to win (your best time per level is saved); open a bomb and it's lost. The
HUD beside the top rows shows the bombs left and the time.

Asteroid Ring: your ship sits in the centre; rotate = aim (10° per click),
click = fire (up to 4 shots on screen). Rocks drift in from the edge,
aimed close to the ship. A hit splits a big rock into 2 medium ones (20
points), a medium one into 2 small (50), a small one is gone (100). Each
wave has one more big rock (up to 6) and is a little faster; clear the
screen for the next one. A rock on the ship costs a life (3, +1 every 5
waves): a shockwave clears the rocks close by and the ship is safe for 2 s.
The HUD shows the score (top) and lives (bottom); the best score is saved.

Sky Shield: missiles fall from the top toward your 4 domed cities and the
amber launcher turret between them. Rotate = move the crosshair (about 10 px per
click) along 4 arcs around the launcher, from high in the sky down to just
above the cities: clockwise goes right and counter-clockwise left along
the arc; past either end the crosshair steps down to the middle of the
next arc, and past an end of the lowest arc back up to the top arc (faint dots
show the arc you are on; each wave starts in the middle of the top arc). Click = an interceptor flies to the crosshair and bursts there. A missile caught in a burst is destroyed and bursts too: each
link of a chain scores more (25, 50, 75...). 15 interceptors per wave (the
ticks under the launcher), 3 in the air at most. Each wave has 2 more
missiles (up to 20) and is faster; from wave 4 some split high in the sky.
Each city and the launcher start the game with a shield dome that takes
the first hit (it doesn't come back). The next hit damages a city (a low,
dark dome that still stands) and the one after destroys it. A damaged
launcher still fires; every hit after that puts it out for 5 s (it keeps
its ammo). Every 8000 points a destroyed city is rebuilt (with a shield),
else a damaged one is repaired, else a shield comes back. At most 3 + the
wave number missiles (up to 8) fall at once. End of wave bonus: 5 per
interceptor left, 100 per intact city, 50 per damaged one. All cities
destroyed = game over; the best score is saved.

## Hardware

- Raspberry Pi Pico (RP2040)
- GC9A01 1.28" 240x240 round SPI display
- KY-040 style rotary encoder module with push button

See [docs/wiring.md](docs/wiring.md).

## 1. Flash MicroPython (one time)

1. Download the latest **Raspberry Pi Pico** (RPI_PICO) `.uf2` from https://micropython.org/download/RPI_PICO/ (v1.22 or newer).
2. Hold the **BOOTSEL** button on the Pico while plugging it into USB.
3. A drive called `RPI-RP2` appears. Copy the `.uf2` file onto it.
4. The Pico reboots into MicroPython and shows up as a COM port.

## 2. Install the PC tools

```powershell
cd host
python -m pip install -r requirements.txt
```

## 3. Test the hardware (recommended first time)

```powershell
cd firmware
mpremote cp -r core drivers : + cp config.py :
mpremote run tests/test_display.py   # colours + orientation + frame time
mpremote run tests/test_encoder.py   # one click = one step? (Ctrl-C to stop)
```

Fix any issues in `firmware/config.py` (`DISPLAY_BGR`, `DISPLAY_ROTATION`, `ENC_STEPS_PER_DETENT`).
The test scripts stay on the PC; `deploy.ps1` does not copy `tests/` to the Pico.

## 4. Deploy the firmware

```powershell
python -m pip install mpremote mpy-cross==1.29.0.post2   # once; must match the Pico's MicroPython
.\tools\deploy.ps1          # or: .\tools\deploy.ps1 -Port COM5
```

`deploy.ps1` precompiles `core/`, `drivers/` and `apps/` to `.mpy` (into `build/`)
before copying. Compiling all that source on the Pico at boot needs too much
free RAM. `main.py` and `config.py` stay plain `.py`.

### Frozen firmware (most free RAM)

```powershell
.\tools\deploy.ps1 -Frozen
```

Builds a MicroPython v1.29 firmware with `core/`, `drivers/` and `apps/` frozen in
(compiled into the firmware and run straight from flash), flashes it, and copies
only `main.py` and `config.py`. Needs **Docker Desktop** running; the first build
downloads the MicroPython source and toolchain and takes a few minutes
(`tools\build_firmware.ps1` builds without flashing; output `build\picodash-firmware.uf2`).

Every deploy also copies the PC's local time to the clock module;
`.\tools\deploy.ps1 -SetTime` does only that (e.g. after a daylight saving
change).

Files on the Pico are imported before frozen code, so a normal `deploy.ps1`
on top of a frozen firmware overrides it while you iterate; `-Frozen` removes
those files again. Settings and best scores (`settings.json`) are kept.

The Pico restarts into the menu. It needs no PC: any USB power will do.

If the firmware ever crashes it shows the error, writes it to `error.log` on the
Pico and restarts on a click (or after 15 s). Read the log with
`mpremote cat :error.log`.

Set `DEBUG_PERF = True` in `config.py` to print the frame time per screen and
the free memory over USB every 2 s (for development).

## 5. Run the PC agent (optional, for debugging)

```powershell
python host\agent.py        # --port COMx to force a port
```

The agent sends nothing to the Pico: it records what the Pico prints (its boot
message, a crash traceback, temporary debug lines) in
`%LOCALAPPDATA%\PicoPcDashboard\agent.log`, as `pico: ...` lines.

> Only one program can use the Pico's COM port at a time. Stop the agent (Ctrl-C) before deploying or using Thonny/mpremote.

### Claude usage in the Claude Code status line (optional)

`host/claude_statusline.py` shows how much of your Claude plan's limits you have
used (claude.ai Pro / Max / Ultra) at the bottom of Claude Code, as
`5h 23% | week 41%`. Add to `~/.claude/settings.json`:

```json
"statusLine": {
  "type": "command",
  "command": "python C:/path/to/PicoPcDashboard/host/claude_statusline.py"
}
```

## 6. Autostart the agent with Windows (optional)

```powershell
.\tools\autostart-install.ps1     # creates a Task Scheduler task, runs at sign-in, no console window
.\tools\autostart-uninstall.ps1   # removes it
```

- Log file: `%LOCALAPPDATA%\PicoPcDashboard\agent.log` (what the Pico prints, e.g. its
  boot message or a crash traceback, as `pico: ...` lines)
- Only one agent runs at a time; a second copy exits immediately.
- `tools\deploy.ps1` stops the task before copying firmware and restarts it afterwards.
- To use mpremote/Thonny manually: `Stop-ScheduledTask "PicoPcDashboard Agent"`, then `Start-ScheduledTask "PicoPcDashboard Agent"` when done.

## Project layout

```
firmware/
  main.py            entry point / main loop
  config.py          pins + defaults
  drivers/           gc9a01.py (display), encoder.py, ds3231.py (clock)
  core/              app framework, ui helpers, settings, icons, screen saver,
                     rtc (wall-clock time)
  apps/              clock (home), set time, menu, settings, timers (pomodoro, stopwatch,
                     countdown), games (pong, snake, defender), tools (dice,
                     coin, pick)
  apps/offroad/      Orbit OffRoad: game.py (screens, drawing), physics.py
                     (truck + tuning values), tracks.py (planets, layouts),
                     ai.py (ghost drivers)
  tests/             on-device tests (mpremote run, not deployed):
                     test_display, test_encoder, stress
  tests/sim/         logic tests that run on the PC with plain Python
host/agent.py        records what the Pico prints (crash / debug log)
host/claude_statusline.py  Claude Code status line: plan usage
docs/                wiring, firmware architecture, adr/ (design decisions)
tools/deploy.ps1     compile (.mpy) and copy firmware to the Pico (-Frozen: flash a build)
tools/build_firmware.ps1  build MicroPython with the code frozen in (Docker)
tools/firmware/      Dockerfile, build script and freeze manifest
tools/autostart-*.ps1  start the agent at Windows sign-in
```

## Tests

```powershell
python firmware\tests\sim\run_all.py        # PC only, a few seconds
```

Runs the firmware under CPython with stubbed hardware: a smoke test that builds
the real app tree and clicks through every screen (plus 20 000 random knob
events), Core Defender game logic, and the encoder decoder with contact bounce.

On the Pico (stop the agent first, see above):

```powershell
cd firmware
mpremote run tests\stress.py              # 5 min random walk: MemoryErrors, free RAM
```

## Adding an app

The steps are in [docs/firmware-architecture.md, section 10](docs/firmware-architecture.md#10-adding-an-app):
subclass `App` (or `GameApp`), declare a catalogue entry in `apps/catalogue.py` and put it in a
menu, so its code is loaded only when opened and freed again when you return to the main menu.
The same document shows how the firmware boots, runs and opens apps (class and sequence
diagrams); [docs/adr/](docs/adr/) records the design choices. Rules of thumb:

- Keep its icon in `core/icons.py` so the menu can draw it without loading the app.
- Return a value from `frame_key()` that describes what `draw()` shows; the screen is then only
  redrawn when it changes (return `None` while animating).
- Fast-moving screens (games) implement `render(display)` themselves and push only the changed
  rectangles with `display.show_rect()`.
- Icons are `icon(fb, x, y, colour, bg)`: draw cut-outs with `bg`, never with black.
- RAM is tight: avoid allocating in every frame, and allocate long-lived buffers once at
  start-up.
- Run `python firmware\tests\sim\run_all.py` before deploying.
- Follow PEP 8 (79-column lines). Check with `pip install flake8 pep8-naming`, then
  `python -m flake8` in `firmware/` (settings in `firmware/.flake8`).
