# Pico PC Dashboard - entry point (runs automatically on boot).

import gc
import sys
import time
import machine
import config

machine.freq(config.CPU_FREQ)

from drivers.gc9a01 import GC9A01

# Create the display first so its 115 KB framebuffer gets a contiguous block.
display = GC9A01(config.DISPLAY_SPI_ID, config.DISPLAY_SCK, config.DISPLAY_MOSI,
                 config.DISPLAY_CS, config.DISPLAY_DC, config.DISPLAY_RST,
                 bl=config.DISPLAY_BL, baudrate=config.DISPLAY_BAUD,
                 rotation=config.DISPLAY_ROTATION, bgr=config.DISPLAY_BGR,
                 miso=config.DISPLAY_MISO)
gc.collect()

from drivers.encoder import Encoder
from core.serial_link import SerialLink
from core.settings import Settings
from core.app import AppManager, Context
from core import ui
from apps.menu import MenuApp
from apps.stats import StatsApp
from apps.settings_app import SettingsApp
from apps.games import GamesApp
from apps.pomodoro import PomodoroApp
from apps.stopwatch import StopwatchApp
from apps.countdown import CountdownApp
from apps.tools import ToolsApp


def build():
    settings = Settings(config.DEFAULT_SETTINGS)
    encoder = Encoder(config.ENC_CLK, config.ENC_DT, config.ENC_SW,
                      steps_per_detent=config.ENC_STEPS_PER_DETENT,
                      long_ms=config.LONG_PRESS_MS,
                      debounce_ms=config.DEBOUNCE_MS)
    link = SerialLink(config.LINK_TIMEOUT_MS)
    apps = AppManager()
    ctx = Context(display, encoder, link, settings, apps)
    ctx.apply_settings()

    pomodoro = PomodoroApp(ctx)
    ctx.pomodoro = pomodoro.timer
    ctx.background.append(pomodoro)
    countdown = CountdownApp(ctx)
    ctx.background.append(countdown)  # alert when it reaches zero

    stats = StatsApp(ctx)
    ctx.background.append(stats)  # records disk / network history

    items = [
        stats,
        GamesApp(ctx),
        pomodoro,
        StopwatchApp(ctx),
        countdown,
        ToolsApp(ctx),
        SettingsApp(ctx),
    ]
    apps.push(MenuApp(ctx, items))  # always boot to the menu, PC or not
    return ctx


def run():
    ctx = build()
    gc.collect()
    print("pico-dash ready, free mem", gc.mem_free())
    frame_ms = 1000 // config.FPS
    last = time.ticks_ms()
    while True:
        now = time.ticks_ms()
        dt = time.ticks_diff(now, last)
        last = now

        ctx.link.poll()
        for task in ctx.background:
            task.tick()
        for evt, val in ctx.encoder.poll():
            ctx.apps.on_event(evt, val)
        ctx.apps.update(dt)

        ctx.apps.render(display)

        spare = frame_ms - time.ticks_diff(time.ticks_ms(), now)
        if spare > 0:
            time.sleep_ms(spare)


def show_error(e):
    fb = display.fb
    fb.fill(0)
    ui.text(fb, "ERROR", ui.CX, 60, ui.RED, 2)
    msg = "%s" % e
    for i in range(0, min(len(msg), 108), 18):
        ui.text(fb, msg[i:i + 18], ui.CX, 90 + (i // 18) * 12, ui.WHITE)
    display.show()


try:
    run()
except KeyboardInterrupt:
    pass  # Ctrl-C from mpremote/Thonny -> drop to REPL
except Exception as e:
    sys.print_exception(e)
    show_error(e)
