# Firmware architecture

How the Pico PC Dashboard firmware is built, how it boots, how it runs a
frame and how it starts and closes apps. The design choices behind it are
recorded as ADRs in [`docs/adr/`](adr/); the terms are in
[`GLOSSARY.md`](../GLOSSARY.md).

Diagrams are [Mermaid](https://mermaid.js.org/): GitHub and VS Code render
them.

## 1. Overview

| Part | Hardware | Code |
|---|---|---|
| MCU | Raspberry Pi Pico (RP2040), overclocked to 250 MHz | `config.CPU_FREQ` |
| Screen | GC9A01 1.28" round, 240x240, RGB565, SPI1 | `drivers/gc9a01.py` |
| Input | KY-040 rotary encoder with push button | `drivers/encoder.py` |
| Clock | ZS-042 module (DS3231) on I2C0 | `drivers/ds3231.py`, `core/rtc.py` |

Runtime: MicroPython 1.29. `core/`, `drivers/` and `apps/` are frozen into
the firmware image ([ADR 0001](adr/0001-frozen-firmware.md)); after a
release deploy (`deploy.ps1 -Frozen`) only `main.py` and `config.py` are
code files on the Pico's flash, together with `settings.json` and
`error.log`. A development deploy also copies `core/`, `drivers/` and
`apps/` as `.mpy` files, which are imported before the frozen ones
([section 8](#8-build-and-deploy)).

### Layers

```mermaid
flowchart TB
    subgraph files["Flash filesystem (editable)"]
        main["main.py<br/>boot, main loop, crash handler"]
        config["config.py<br/>pins, FPS, defaults"]
        json[("settings.json")]
        log[("error.log")]
    end
    subgraph frozen["Frozen in the firmware image"]
        subgraph apps["apps/"]
            menus["menu, games, timers, tools<br/>(menus)"]
            clock["clock (home screen)"]
            games["pong, snake, defender, offroad/,<br/>mines, asteroids, skyshield"]
            timeapps["pomodoro, countdown, stopwatch"]
            others["settings_app, settime, calc, tools"]
            cat["catalogue (catalogue entries)"]
        end
        subgraph core["core/"]
            app["app: App, AppManager, Context"]
            lazy["lazy: LazyApp"]
            game["game: GameApp"]
            svc["timers, saver, settings, rtc, scores"]
            ui["ui, icons, events"]
        end
        subgraph drivers["drivers/"]
            gc9a01["gc9a01"]
            enc["encoder"]
            ds["ds3231"]
        end
    end
    main --> config
    main --> core
    main --> apps
    apps --> core
    core --> drivers
    svc --> json
    main --> log
```

Dependencies go downwards: apps use `core`, `core` uses `drivers`,
`drivers` use `machine`, `framebuf` and `micropython`. One exception: the
encoder imports the event constants (`ROTATE`, `CLICK`, `LONG`) from
`core.events`, so it can return events apps understand. Apps never talk to each other
directly; they go through the shared `Context`.

## 2. Class diagram

```mermaid
classDiagram
    direction TB

    class Context {
        display: GC9A01
        encoder: Encoder
        settings: Settings
        apps: AppManager
        clock: Clock
        saver: ScreenSaver
        timers: list
        apply_settings()
    }

    class AppManager {
        stack: list~App~
        alerts: int
        top: App
        push(app)
        pop()
        replace(app)
        bring_to_front(app)
        refresh()
        on_event(evt, val)
        update(dt_ms)
        render(display)
    }

    class App {
        <<base>>
        name, color, icon
        fps
        ctx: Context
        available() bool
        enter()
        exit()
        on_event(evt, val)
        update(dt_ms)
        frame_key()
        draw(fb)
    }

    class MenuApp {
        items: list
        selected: int
        root: bool
    }
    class GamesApp
    class TimersApp
    class ToolsApp
    class ClockApp {
        menu: MenuApp
    }
    class SettingsApp
    class SetTimeApp

    class GameApp {
        <<base>>
        LIVE_STATES
        state
        pause()
        resume()
        on_game_event(evt, val)
        render(display)
    }
    class PongApp
    class SnakeApp
    class DefenderApp
    class OffRoadApp
    class MinesApp
    class AsteroidsApp
    class SkyShieldApp

    class PomodoroApp {
        tick()
        status_line()
    }
    class CountdownApp {
        tick()
        status_line()
    }
    class StopwatchApp {
        tick()
        status_line()
    }
    class PomodoroTimer
    class TimerCountdown
    class Countdown {
        <<core.timers>>
        state
        start()
        pause()
        reset()
        tick() bool
    }

    class LazyApp {
        module, class_name
        name, color, icon
        app: App
        load() App
        unload()
    }
    class Entry {
        <<catalogue entry>>
        module, class_name
        name, color, icon
    }

    class ScreenSaver {
        screen_off: bool
        filter(events, dt) list
        sleep()
        wake()
    }
    class Settings {
        get(key)
        set(key, value)
        save()
    }
    class Clock {
        now()
        set(date_time)
        hint()
    }
    class GC9A01 {
        fb: FrameBuffer
        show()
        show_rect(x, y, w, h)
    }
    class Encoder {
        reverse: bool
        poll() list
    }
    class DS3231

    App <|-- MenuApp
    MenuApp <|-- GamesApp
    MenuApp <|-- TimersApp
    MenuApp <|-- ToolsApp
    App <|-- ClockApp
    App <|-- SettingsApp
    App <|-- SetTimeApp
    App <|-- GameApp
    GameApp <|-- PongApp
    GameApp <|-- SnakeApp
    GameApp <|-- DefenderApp
    GameApp <|-- OffRoadApp
    GameApp <|-- MinesApp
    GameApp <|-- AsteroidsApp
    GameApp <|-- SkyShieldApp
    App <|-- PomodoroApp
    App <|-- CountdownApp
    App <|-- StopwatchApp
    Countdown <|-- PomodoroTimer
    Countdown <|-- TimerCountdown
    PomodoroApp *-- PomodoroTimer : timer
    CountdownApp *-- TimerCountdown : timer

    Context o-- AppManager
    Context o-- GC9A01
    Context o-- Encoder
    Context o-- Settings
    Context o-- Clock
    Context o-- ScreenSaver
    Context o-- "3" App : timers
    AppManager o-- "*" App : stack
    App --> Context : ctx
    Clock o-- "0..1" DS3231
    ClockApp --> MenuApp : main menu
    MenuApp o-- "*" LazyApp : items
    MenuApp o-- "*" App : items
    LazyApp ..> Entry : built from
    LazyApp o-- "0..1" App : loaded app
```

Notes:

- **`LazyApp` is not an `App`.** It has the same `name`/`color`/`icon`/
  `available()` the menu needs to draw an entry, plus `load()`. The menu
  calls `load()` when it exists (duck typing) and opens what it returns.
- **Timers are screens that keep running when closed.** Main keeps them in
  `ctx.timers` and calls `tick()` on each one every frame, whether or not
  it is on the stack. Their `status_line()` is not called by main:
  `core.timers.status_line(ctx)` collects it when the clock or a menu
  draws.
- **Catalogue entries.** `Entry` (`apps/catalogue.py`) is the class behind
  each catalogue entry; the app class takes its `name`, `color` and `icon`
  from its entry (e.g. `from apps.catalogue import PONG as ENTRY`).
- **`render(display)` is optional.** An app that defines it (every game,
  Stopwatch) draws and pushes the screen itself, usually only the changed
  rectangles. Other apps only implement `draw(fb)` and `frame_key()`.

### The menu tree at runtime

```mermaid
flowchart LR
    clock["ClockApp<br/>(stack bottom)"] --> menu["MenuApp root"]
    menu --> games["GamesApp"]
    menu --> time["TimersApp"]
    menu --> tools["LazyApp: Tools"]
    menu --> settings["LazyApp: Settings"]
    games --> g["LazyApp x7<br/>Pong, Snake, Defender,<br/>OffRoad, Mines, Asteroids, Sky Shield"]
    time --> t["PomodoroApp, StopwatchApp,<br/>CountdownApp (always loaded)"]
    tools -. "load()" .-> toolsapp["ToolsApp"]
    toolsapp --> tl["DiceTool, CoinTool, PickTool,<br/>LazyApp: Calc"]
    settings -. "load()" .-> sapp["SettingsApp"]
    sapp -. "push() on click" .-> st["SetTimeApp"]
```

Solid boxes are created at boot; boxes behind a dotted arrow exist only
while opened. `SetTimeApp` is not a `LazyApp`: Settings imports and creates
it when "Set time" is clicked and forgets `apps.settime` when it is shown
again.

The Time menu lists Pomodoro, Stopwatch, Countdown, but `ctx.timers` is
Pomodoro, Countdown, Stopwatch; the status line cycles through running
timers in `ctx.timers` order.

## 3. Boot sequence

On power-up MicroPython runs `main.py`. The order matters because of memory:
the display's 240 x 240 x 2 = 115 200 byte framebuffer needs one contiguous
block, so it is created first while the heap is empty. Each module is then
imported with `_load()`, which runs `gc.collect()` after the import to keep
the heap tidy.

```mermaid
sequenceDiagram
    autonumber
    participant MP as MicroPython
    participant M as main.py
    participant D as GC9A01
    participant S as Settings
    participant E as Encoder
    participant AM as AppManager
    participant C as Clock
    participant DS as DS3231

    MP->>M: run main.py
    M->>M: machine.freq(250 MHz)
    M->>D: init_display(): GC9A01(...)
    Note right of D: allocates the 115 KB framebuffer<br/>(first, while the heap is empty)
    M->>M: gc.collect()
    M->>M: run()
    Note over M: run() starts by calling build()
    loop each class
        M->>M: _load(module, name) + gc.collect()
    end
    M->>M: from apps import catalogue (plain import)
    M->>S: Settings(DEFAULT_SETTINGS)
    S->>S: merge settings.json over the defaults
    M->>E: Encoder(pins) (hard IRQs on CLK and DT)
    M->>AM: AppManager()
    M->>M: ctx = Context(display, encoder, settings, apps)
    M->>M: ctx.apply_settings() (knob direction)
    M->>C: ctx.clock = Clock()
    C->>DS: I2C scan, lost()?, read()
    C->>C: copy the time into the Pico's RTC
    M->>M: ctx.saver = _load(ScreenSaver)(ctx)
    M->>M: create PomodoroApp, CountdownApp, StopwatchApp<br/>ctx.timers = [...]
    M->>M: items = [GamesApp, TimersApp,<br/>LazyApp(TOOLS), LazyApp(SETTINGS)]
    M->>AM: push(ClockApp(ctx, MenuApp(ctx, items)))
    AM->>AM: ClockApp.enter() (unload_all, gc)
    M->>M: back in run(): main loop
```

If anything raises during boot or later, see
[section 6](#6-errors-and-recovery).

## 4. The main loop

`run()` is one cooperative loop: no threads, no asyncio
([ADR 0004](adr/0004-single-cooperative-loop.md)). Each frame `step(ctx, dt)`
does the work, then the loop sleeps for the rest of the frame.

```mermaid
sequenceDiagram
    autonumber
    participant L as run()
    participant T as ctx.timers
    participant E as Encoder
    participant SS as ScreenSaver
    participant AM as AppManager
    participant A as top App
    participant D as GC9A01

    loop every frame (1000 / fps ms)
        L->>L: dt = now - last
        Note over L,D: step(ctx, dt)
        L->>T: tick() on each timer
        opt a timer reached zero
            T->>AM: bring_to_front(timer app)
        end
        L->>E: poll()
        E-->>L: [(ROTATE, n), (CLICK, 0), (LONG, 0)]
        L->>SS: filter(events, dt)
        SS-->>L: events (or [] when the screen is off / waking)
        alt screen off
            L->>L: skip update and draw
        else screen on
            loop each event
                L->>AM: on_event(evt, val)
                AM->>A: on_event(evt, val)
            end
            L->>AM: update(dt)
            AM->>A: update(dt)
            L->>AM: render(display)
            alt top app has render(display)
                AM->>A: render(display)
                A->>D: show_rect(...) for changed parts, or show()
            else frame_key() unchanged
                AM-->>L: skip (nothing changed)
            else
                AM->>D: fb.fill(0)
                AM->>A: draw(fb)
                AM->>D: show() (~46 ms full push)
            end
        end
        L->>L: spare = frame_ms - busy
        opt spare > 12 ms
            L->>L: gc.collect()
        end
        L->>L: sleep_ms(spare)
    end
```

Key points:

- **Only the top app runs.** `AppManager` forwards events, `update()` and
  `render()` to `stack[-1]` only. Apps lower in the stack are frozen in
  place, except the timer apps, whose `tick()` main calls directly.
- **Frame rate.** 30 fps by default (`config.FPS`); an app may ask for more
  with its `fps` attribute (Pong and Snake use 60).
- **Drawing is skipped when nothing changed.** An app's `frame_key()`
  describes what `draw()` would show (the clock returns the time, the menu
  its selection). If it equals last frame's key, no drawing and no SPI push
  happen, so static screens cost almost nothing
  ([ADR 0006](adr/0006-framebuffer-and-redraw.md)). A `frame_key()` of
  `None` (the default) means "redraw every frame".
- **Partial updates.** A full `show()` takes ~46 ms over SPI, too slow for
  60 fps. Games implement `render(display)`: they erase and redraw their
  moving objects in the framebuffer and push only the changed rectangles
  with `show_rect()`.
- **Garbage collection in spare time.** When at least 12 ms of the frame
  are left, `gc.collect()` runs, so garbage never piles up and a collection
  never lands in the middle of a busy frame.
- **`MemoryError` in a frame** drops `ui`'s glyph cache
  (`ui.clear_caches()`), collects and skips that frame instead of crashing.
- **`config.DEBUG_PERF`** prints the frame time and free memory over USB
  every 2 s.

### Input

```mermaid
sequenceDiagram
    participant HW as KY-040 pins
    participant IRQ as Encoder._irq (hard IRQ)
    participant P as Encoder.poll() (main loop)

    HW->>IRQ: CLK / DT edge
    IRQ->>IRQ: quadrature table: step -1 / 0 / +1
    IRQ->>IRQ: at a detent: round steps into _pending_clicks
    Note over IRQ: no allocation in IRQ context
    P->>P: _take_detents(): disable_irq
    P->>IRQ: _irq(None): catch up on an edge the IRQ may have missed
    P->>P: take _pending_clicks, enable_irq
    P-->>P: (ROTATE, clicks) (negated when reversed)
    P->>HW: read SW pin
    P->>P: debounce 20 ms: release => (CLICK, 0)<br/>held 600 ms => (LONG, 0) once
```

Rotation is decoded in hard IRQs because the main loop can be blocked for
~46 ms in an SPI transfer and would miss edges. The button is slow enough
to poll ([ADR 0005](adr/0005-encoder-irq-button-poll.md)). Apps receive three
events (`core/events.py`): `ROTATE` (value = detents, + clockwise),
`CLICK`, and `LONG`, which by convention means "back".

## 5. How apps are started and closed

Navigation is a stack of apps ([ADR 0003](adr/0003-app-stack-navigation.md)).

| `AppManager` call | Effect | Used by |
|---|---|---|
| `push(app)` | `top.exit()`, push `app`, `app.enter()` | clock → main menu, sub menu → app |
| `pop()` | pop and `exit()` the top, `enter()` the new top; never pops the last app | long press = back |
| `replace(app)` | pop and `exit()` the top, push `app`, `app.enter()` | the root menu opening an app (back then returns to the clock) |
| `bring_to_front(app)` | count an alert; if `app` is already on top, nothing else; otherwise move it to the top (push it if absent) | timer alerts |
| `refresh()` | force a full redraw and call `enter()` on the top again | screen saver wake |

### Opening a game from the clock

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant AM as AppManager
    participant CA as ClockApp
    participant MM as MenuApp (root)
    participant GA as GamesApp
    participant LA as LazyApp(PONG)
    participant P as PongApp

    Note over AM: stack = [Clock]
    U->>AM: CLICK
    AM->>CA: on_event(CLICK)
    CA->>AM: push(menu)
    AM->>CA: exit()
    AM->>MM: enter() → unload_all(items), gc.collect()
    Note over AM: stack = [Clock, Menu]
    U->>AM: ROTATE / CLICK on "Games"
    MM->>MM: item has no load(): app = GamesApp
    MM->>AM: replace(GamesApp) (root menu)
    AM->>MM: exit()
    AM->>GA: enter()
    Note over AM: stack = [Clock, Games]
    U->>AM: CLICK on "Pong"
    GA->>LA: load()
    LA->>LA: gc.collect()<br/>__import__("apps.pong")
    LA->>P: PongApp(ctx)
    LA-->>GA: app
    GA->>AM: push(app) (sub menu)
    AM->>GA: exit()
    AM->>P: enter()
    Note over AM: stack = [Clock, Games, Pong]
```

### Leaving and freeing the memory

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant AM as AppManager
    participant P as PongApp
    participant GA as GamesApp
    participant CA as ClockApp
    participant LA as LazyApp(PONG)

    Note over AM: stack = [Clock, Games, Pong]
    U->>AM: LONG
    AM->>P: on_event(LONG)
    Note over P: on_game_event(LONG) leaves straight away,<br/>even mid-play (on the PAUSED screen:<br/>on_paused_long())
    P->>AM: pop()
    AM->>P: exit()
    AM->>GA: enter()
    Note over AM: stack = [Clock, Games]<br/>Pong stays loaded: if it was in a Live state,<br/>it comes back paused when reopened
    U->>AM: LONG
    GA->>AM: pop()
    AM->>GA: exit()
    AM->>CA: enter()
    CA->>CA: unload_all(menu.items)
    CA->>LA: unload() (found inside GamesApp.items)
    LA->>LA: app = None<br/>forget("apps.pong"): drop it from sys.modules<br/>and from the apps package
    CA->>CA: gc.collect()
    Note over AM: stack = [Clock]<br/>Pong's code and state are freed
```

Games and tools cost no RAM until they are opened, and are freed again as
soon as you are back at the clock or the root menu
([ADR 0002](adr/0002-lazy-loading-apps.md)). An app in its own package
(`apps.offroad.game`) drops the whole package (`apps.offroad.*`).

### A timer alert

```mermaid
sequenceDiagram
    autonumber
    participant L as main loop
    participant CD as CountdownApp
    participant AM as AppManager
    participant SS as ScreenSaver
    participant G as top app (e.g. SnakeApp)

    L->>CD: tick()
    CD->>CD: timer.tick() == True (reached zero)
    CD->>AM: bring_to_front(self)
    AM->>AM: alerts += 1
    AM->>G: exit()
    AM->>CD: enter()
    Note over G: a game in a live state pauses<br/>when it is entered again
    L->>SS: filter(events, dt)
    opt screen was off
        SS->>SS: apps.alerts changed → wake()
        SS->>AM: refresh()
    end
    L->>AM: render → the alert screen
```

### Game session states

Every game derives from `GameApp` (`core/game.py`), which runs the game
session (pausing, the PAUSED screen) the same way for all of them. "Before
play" and "after play" below stand for each game's own states (Pong's
`READY`, the shared GAME OVER screen, ...); only the Live states are shared
vocabulary.

```mermaid
stateDiagram-v2
    [*] --> BeforePlay: app created
    BeforePlay --> Live: click
    Live --> AfterPlay: game ends
    AfterPlay --> Live: click (again)
    Live --> PAUSED: enter() when shown again, or the game pauses itself
    PAUSED --> Live: click, resume()
    PAUSED --> [*]: long press, on_paused_long(), pop()
    Live --> [*]: long press, pop() (pauses on its next enter())
    BeforePlay --> [*]: long press, pop()
    AfterPlay --> [*]: long press, pop()
    note right of Live
        a Live state: one of the game's
        LIVE_STATES (e.g. SERVE, PLAY, RACE)
    end note
```

`PAUSED` is `-1`, shared by every game. `enter()` pauses only if the current
state is in `LIVE_STATES`, so a game covered by a timer alert or woken from
the screen saver always comes back paused.

## 6. Errors and recovery

```mermaid
flowchart TD
    A[Exception escapes init_display or run] --> B{KeyboardInterrupt?}
    B -- yes --> R[drop to the REPL<br/>Ctrl-C from mpremote / Thonny]
    B -- no --> C[print_exception over USB]
    C --> D["log_error: append to error.log<br/>(reset when over 4 KB)"]
    D --> E{display created?}
    E -- yes --> F[show_error: ERROR + message on screen]
    E -- no --> G
    F --> G[wait_and_restart: click or 15 s]
    G --> H[machine.reset]
```

A `MemoryError` inside one frame is caught in the loop (section 4); only
errors that escape it reach this handler
([ADR 0009](adr/0009-crash-log-and-restart.md)).

Every `deploy.ps1` deletes `error.log` after copying (the new firmware
boots once with the old `main.py`, and a crash there is not one of the new
version), so read the log before deploying.

## 7. Persistence and time

- **Settings** (`core/settings.py`): one dict, defaults in
  `config.DEFAULT_SETTINGS`, overridden by `settings.json`. `set()` changes
  RAM only; apps call `save()` when a value really changes. Unknown keys in
  the file are ignored, so adding a setting needs only a default
  ([ADR 0010](adr/0010-settings-json.md)).
- **Records** (`core/scores.py`, the "score book"): best scores and times,
  stored in the settings.
- **Time** (`core/rtc.py`): at boot the DS3231's time is copied into the
  Pico's RTC; screens read the Pico's RTC, so there is no I2C traffic per
  frame. `Clock.set()` writes both. Without the module the clock still runs
  and shows "no clock module" ([ADR 0008](adr/0008-rtc-copied-at-boot.md)).

## 8. Build and deploy

| Command | What lands on the Pico | Use |
|---|---|---|
| `tools/deploy.ps1` | `core/`, `drivers/`, `apps/` compiled to `.mpy` on the PC, plus `main.py`, `config.py` | development |
| `tools/deploy.ps1 -Frozen` | a MicroPython `.uf2` built in Docker with `core/`, `drivers/`, `apps/` frozen in (`tools/firmware/manifest.py`), plus `main.py`, `config.py` | release |

Files on the filesystem are imported before frozen modules, so a
development deploy on top of a frozen firmware overrides it. `-Frozen`
deletes those files again. Every deploy also copies the PC's time to the
clock module (`core.rtc.set_now`).

## 9. Testing

`firmware/tests/sim/` runs the firmware under CPython. `_stubs.py` replaces
`machine`, `framebuf`, `micropython` and the clock. `device.py` builds the
real app tree with `main.build()` and drives the real `main.step()` with a
queued knob (`device.open("Games", "Snake")`, `click()`, `run(ms)`).
`Device(pixels=True)` really draws, so a partial redraw can be checked
pixel by pixel against a full one. Run them all with
`python firmware/tests/sim/run_all.py`.

On the Pico itself (with `mpremote run`, the PC agent stopped):

- `tests/stress.py`: about 5 minutes of random knob input through every
  screen, counting `MemoryError`s and checking 1 KB / 4 KB blocks can still
  be allocated; `settings.json` is restored afterwards.
- `tests/test_display.py` and `tests/test_encoder.py`: hardware bring-up
  checks for the screen and the knob.

## 10. Adding an app

1. Write the class in `apps/<name>.py`: subclass `App`, or `GameApp` for a
   game (set `LIVE_STATES`, handle input in `on_game_event()`).
   - Static screen: implement `draw(fb)` and `frame_key()`.
   - Animated screen: implement `render(display)` with `show_rect()` for
     partial updates, and draw in full when `_needs_full_redraw` is set.
   - Long press should go back (`self.ctx.apps.pop()`), which is the
     default.
2. Add a catalogue entry (`Entry`) in `apps/catalogue.py` (module, class
   name, name, colour, icon from `core/icons.py`) and put it in a menu
   tuple (`GAMES`) or a menu's items. It is then loaded only when opened.
   In the app class, take the name, colour and icon from it:
   `from apps.catalogue import MYAPP as ENTRY`, then `name = ENTRY.name`,
   `color = ENTRY.color`, `icon = staticmethod(ENTRY.icon)`.
3. If it keeps a record, use the score book (`core/scores.py`) and add a
   row to `scores.GAMES` and `scores.ORDER`. If it needs a setting, add a
   default to `config.DEFAULT_SETTINGS`: `Settings.get()` raises
   `KeyError` for a key with no default.
4. If it must keep running in the background, it cannot be lazy: create it
   in `main.build()`, add it to `ctx.timers` and give it `tick()` and
   `status_line()`.
5. Add a test in `firmware/tests/sim/` using `Device`.

## Architecture decision records

| ADR | Decision |
|---|---|
| [0001](adr/0001-frozen-firmware.md) | Freeze `core/`, `drivers/`, `apps/` into the firmware image |
| [0002](adr/0002-lazy-loading-apps.md) | Load games and tools only when opened, unload them afterwards |
| [0003](adr/0003-app-stack-navigation.md) | Navigate with a stack of apps |
| [0004](adr/0004-single-cooperative-loop.md) | One cooperative main loop, no threads or asyncio |
| [0005](adr/0005-encoder-irq-button-poll.md) | Knob rotation in hard IRQs, button polled |
| [0006](adr/0006-framebuffer-and-redraw.md) | One full framebuffer; skip unchanged frames; partial updates in games |
| [0007](adr/0007-timers-always-loaded.md) | Timer apps always loaded and ticked by the main loop |
| [0008](adr/0008-rtc-copied-at-boot.md) | Copy the DS3231 time into the Pico's RTC at boot |
| [0009](adr/0009-crash-log-and-restart.md) | Log crashes to flash and restart |
| [0010](adr/0010-settings-json.md) | Settings as one JSON file merged over defaults |
