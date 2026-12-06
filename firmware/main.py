"""Pico PC Dashboard - entry point (runs automatically on boot)."""

import gc
import sys
import time
import machine
import config

machine.freq(config.CPU_FREQ)

display = None


def init_display():
    """Create the display first: its 115 KB framebuffer needs one block."""
    global display
    from drivers.gc9a01 import GC9A01
    display = GC9A01(config.DISPLAY_SPI_ID, config.DISPLAY_SCK,
                     config.DISPLAY_MOSI, config.DISPLAY_CS, config.DISPLAY_DC,
                     config.DISPLAY_RST,
                     bl=config.DISPLAY_BL, baudrate=config.DISPLAY_BAUD,
                     rotation=config.DISPLAY_ROTATION, bgr=config.DISPLAY_BGR,
                     miso=config.DISPLAY_MISO)
    gc.collect()


def _load(module, name):
    """from module import name, then collect (keeps the boot heap tidy)."""
    obj = getattr(__import__(module, None, None, (name,)), name)
    gc.collect()
    return obj


def build():
    """Create the encoder, settings, clock, app stack and menus; return the
    shared Context."""
    Encoder = _load("drivers.encoder", "Encoder")
    Settings = _load("core.settings", "Settings")
    AppManager = _load("core.app", "AppManager")
    Context = _load("core.app", "Context")
    MenuApp = _load("apps.menu", "MenuApp")
    ClockApp = _load("apps.clock", "ClockApp")
    Clock = _load("core.rtc", "Clock")
    GamesApp = _load("apps.games", "GamesApp")
    PomodoroApp = _load("apps.pomodoro", "PomodoroApp")
    StopwatchApp = _load("apps.stopwatch", "StopwatchApp")
    CountdownApp = _load("apps.countdown", "CountdownApp")
    TimersApp = _load("apps.timers", "TimersApp")
    LazyApp = _load("core.lazy", "LazyApp")
    from core import ui, icons

    settings = Settings(config.DEFAULT_SETTINGS)
    encoder = Encoder(config.ENC_CLK, config.ENC_DT, config.ENC_SW,
                      steps_per_detent=config.ENC_STEPS_PER_DETENT,
                      long_ms=config.LONG_PRESS_MS,
                      debounce_ms=config.DEBOUNCE_MS)
    apps = AppManager()
    ctx = Context(display, encoder, settings, apps)
    ctx.apply_settings()
    ctx.clock = Clock()     # reads the DS3231 module into the Pico's RTC
    ctx.saver = _load("core.saver", "ScreenSaver")(ctx)

    pomodoro_app = PomodoroApp(ctx)
    ctx.pomodoro = pomodoro_app.timer
    ctx.background.append(pomodoro_app)
    countdown_app = CountdownApp(ctx)
    ctx.countdown = countdown_app.timer
    ctx.background.append(countdown_app)  # alert when it reaches zero
    stopwatch_app = StopwatchApp(ctx)
    ctx.stopwatch = stopwatch_app.stopwatch

    # The timers run in the background, so they stay loaded.
    # Games (inside GamesApp), Tools and Settings load only when opened.
    items = [
        GamesApp(ctx),
        TimersApp(ctx, [pomodoro_app, stopwatch_app, countdown_app]),
        LazyApp(ctx, "apps.tools", "ToolsApp", "Tools", ui.PURPLE,
                icons.wrench),
        LazyApp(ctx, "apps.settings_app", "SettingsApp", "Settings", ui.GREY,
                icons.gear),
    ]
    apps.push(ClockApp(ctx, MenuApp(ctx, items)))   # boot to the clock
    return ctx


GC_MIN_SPARE_MS = 12   # collect garbage when this much frame time is left


def run():
    """The main loop: input, background timers, update and draw at ~30 fps
    (or the top app's own fps)."""
    from core import ui
    ctx = build()
    gc.collect()
    print("pico-dash ready, free mem", gc.mem_free())
    perf = getattr(config, "DEBUG_PERF", False)
    perf_frames = perf_busy_total = perf_busy_max = 0
    perf_since = time.ticks_ms()
    last = time.ticks_ms()
    while True:
        now = time.ticks_ms()
        dt = time.ticks_diff(now, last)
        last = now

        try:
            step(ctx, dt)
        except MemoryError:
            # Heap too fragmented for one allocation: drop caches, collect
            # and skip this frame instead of crashing.
            ui.clear_caches()
            gc.collect()

        busy = time.ticks_diff(time.ticks_ms(), now)
        frame_ms = 1000 // (ctx.apps.top.fps or config.FPS)
        if perf:
            perf_frames += 1
            perf_busy_total += busy
            perf_busy_max = max(perf_busy_max, busy)
            if time.ticks_diff(now, perf_since) >= 2000:
                gc.collect()
                print("perf app=%s avg=%dms max=%dms free=%d" % (
                    ctx.apps.top.name, perf_busy_total // perf_frames,
                    perf_busy_max, gc.mem_free()))
                perf_frames = perf_busy_total = perf_busy_max = 0
                perf_since = now

        spare = frame_ms - busy
        if spare > GC_MIN_SPARE_MS:
            # tidy the heap while idle so garbage never piles up between
            # long-lived allocations (less fragmentation)
            gc.collect()
            spare = frame_ms - time.ticks_diff(time.ticks_ms(), now)
        if spare > 0:
            time.sleep_ms(spare)


def step(ctx, dt):
    """One frame: input, background tasks, simulation, drawing (not while
    the screen saver has the screen off)."""
    for task in ctx.background:
        task.tick()
    events = ctx.saver.filter(ctx.encoder.poll(), dt)
    if ctx.saver.screen_off:
        return
    for evt, val in events:
        ctx.apps.on_event(evt, val)
    ctx.apps.update(dt)
    ctx.apps.render(display)


ERROR_LOG = "error.log"
ERROR_LOG_MAX = 4096
RESTART_AFTER_MS = 15000


def log_error(e):
    """Append the traceback to error.log (kept small) for later inspection."""
    try:
        import io
        import os
        buf = io.StringIO()
        sys.print_exception(e, buf)
        try:
            if os.stat(ERROR_LOG)[6] > ERROR_LOG_MAX:
                os.remove(ERROR_LOG)
        except OSError:
            pass
        with open(ERROR_LOG, "a") as f:
            f.write("--- uptime %d s\n" % (time.ticks_ms() // 1000))
            f.write(buf.getvalue())
    except Exception:
        pass


def show_error(e):
    """Show a crash message on the screen (when the display works)."""
    if display is None:  # failed before the screen was set up
        return
    from core import ui
    fb = display.fb
    fb.fill(0)
    ui.text(fb, "ERROR", ui.CX, 50, ui.RED, 2)
    msg = "%s" % e
    for i in range(0, min(len(msg), 90), 18):
        ui.text(fb, msg[i:i + 18], ui.CX, 80 + (i // 18) * 12, ui.WHITE)
    ui.text(fb, "click: restart", ui.CX, 170, ui.GREY)
    ui.text(fb, "(auto in 15 s)", ui.CX, 184, ui.GREY)
    display.show()


def wait_and_restart():
    """Restart after a click on the knob, or by itself after RESTART_AFTER_MS.
    """
    button = machine.Pin(config.ENC_SW, machine.Pin.IN, machine.Pin.PULL_UP)
    started = time.ticks_ms()
    while button.value() == 0:  # still held from before: wait for release
        time.sleep_ms(10)
    while time.ticks_diff(time.ticks_ms(), started) < RESTART_AFTER_MS:
        if button.value() == 0:
            break
        time.sleep_ms(20)
    machine.reset()


if __name__ == "__main__":  # importable (e.g. by a test) without starting
    try:
        init_display()
        run()
    except KeyboardInterrupt:
        pass  # Ctrl-C from mpremote/Thonny -> drop to REPL
    except Exception as e:  # includes MemoryError while loading the apps
        sys.print_exception(e)
        log_error(e)
        try:
            show_error(e)
        except Exception:
            pass
        wait_and_restart()
