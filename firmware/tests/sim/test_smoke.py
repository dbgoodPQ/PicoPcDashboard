"""On the simulated device (the real app tree and main loop step) clicks
through every screen:
the clock home screen and its navigation, menu redraw skipping, lazy
loading/unloading, tools, settings score reset, the menu timer line, glyph
cache bounds, and a random walk over all screens looking for exceptions.
Run: python firmware/tests/sim/test_smoke.py
"""

import random
import sys

from _stubs import check
from device import Device

device = Device()
from core import ui                          # noqa: E402  (after the device)

ctx = device.ctx
apps = device.apps
display = device.display
clock = device.clock
menu = clock.menu
turn, click, hold, open_item = (device.turn, device.click, device.hold,
                                device.open)


def frames(n=1):
    device.run(33 * n)


print("clock")
check(clock.name == "Clock", "boots to the clock")
frames()
before = display.full
frames(10)
check(display.full == before,
      "the clock is redrawn only when the time changes")
frames(31)
check(display.full == before + 1, "...once a second")
hold()
check(apps.top is clock, "long press on the clock does nothing")
click()
check(apps.top is menu, "click: the main menu")
hold()
check(apps.top is clock, "long press in the main menu: back to the clock")
click()

print("menu")
frames()
before = display.full
frames(10)
check(display.full == before, "idle menu is not redrawn")

print("lazy games")
open_item("Games")
check("apps.pong" not in sys.modules, "Pong not loaded before it is opened")
open_item("Pong")
check("apps.pong" in sys.modules, "Pong loaded when opened")
pong = apps.top
ctx.settings.set("pong_level", 1)
turn(1)
turn(1)
check(ctx.settings.get("pong_level") == 2 and pong.state == 0,
      "start screen: the knob picks the level (stops at Hard)")
turn(-1)
check(ctx.settings.get("pong_level") == 1, "...and back to Normal")
paddle = pong.player_angle
click()
turn(1)
check(pong.state == 1 and pong.player_angle != paddle,   # 1 = PLAY
      "click starts; in a game the knob moves the paddle")
frames(30)
hold()                                      # pause, back to the Games ring
check(apps.top.name == "Games", "long press returns to the Games ring")
open_item("Pong")
check(apps.top is pong, "paused Pong resumes inside the Games ring")
hold()
for name in ("Snake", "Defender", "Orbit OffRoad"):
    open_item(name)
    click()
    if name == "Orbit OffRoad":
        click()                     # planet -> difficulty -> race
        frames(60)
        hold()                      # pause
        hold()                      # quit the race -> planets
    frames(60)
    hold()
check("apps.offroad.physics" in sys.modules,
      "OffRoad package loaded while in Games")
hold()                                # back to the clock
check(apps.top is clock, "long press from the Games ring: the clock")
for mod in ("apps.pong", "apps.snake", "apps.defender", "apps.offroad",
            "apps.offroad.game", "apps.offroad.physics",
            "apps.offroad.tracks", "apps.mines",
            "apps.asteroids", "apps.skyshield"):
    check(mod not in sys.modules, mod + " unloaded at the clock")

print("tools")
open_item("Tools")
tools = apps.top
for item in tools.items:
    open_item(item.name)
    click()
    frames(80)
    hold()
hold()
check("apps.tools" not in sys.modules, "Tools unloaded at the clock")

print("settings: reset scores")
ctx.settings.set("snake_best", 12)
open_item("Settings")
settings_screen = apps.top
from apps.settings_app import ITEMS          # noqa: E402
check(all(item[1] != "pong_level" for item in ITEMS),
      "Pong level is chosen in the game, not in Settings")
settings_screen.selected = len(ITEMS) - 1
frames()
click()
turn(1)
click()
check(ctx.settings.get("snake_best") == 0, "Scores reset to 0")
settings_screen.selected = 0                   # Set time
frames()
click()
check(apps.top.name == "Set time", "Set time opens")
hold()
apps_package = sys.modules["apps"]
check(apps.top is settings_screen and "apps.settime" not in sys.modules and
      not hasattr(apps_package, "settime"),
      "back from Set time: its module is freed (not kept by the package)")
hold()
check("apps.settings_app" not in sys.modules,
      "Settings unloaded at the clock")

print("time sub menu")
check([i.name for i in menu.items] ==
      ["Games", "Time", "Tools", "Settings"],
      "main menu: Games, Time, Tools, Settings")
open_item("Time")
time_menu = apps.top
check([i.name for i in time_menu.items] == ["Pomodoro", "Stopwatch", "Timer"],
      "Time holds Pomodoro, Stopwatch, Timer")
for name in ("Pomodoro", "Stopwatch", "Timer"):
    open_item(name)
    frames(10)
    hold()
    check(apps.top is time_menu, name + ": long press back to Time")

print("menu timer line")
from core.timers import status_line           # noqa: E402
pomodoro_app, countdown_app, stopwatch_app = ctx.timers
countdown_app.timer.start()
stopwatch_app.stopwatch.start()
frames(5)
line = status_line(ctx)
check(time_menu.frame_key()[-1] == line, "the Time menu draws the line")
check(line is not None, "running timers shown in the Time menu: %r"
      % (line[0],))
hold()
check(apps.top is clock, "long press: Time -> clock")
line = status_line(ctx)
check(line is not None and menu.frame_key()[-1] == line,
      "running timers shown in the main menu: %r" % (line[0],))
check(clock.frame_key()[1] == status_line(ctx) is not None,
      "...and on the clock")
countdown_app.timer.reset()
stopwatch_app.stopwatch.reset()

print("timer alert from the clock")
countdown_app.timer.total_s = 1
countdown_app.timer.start()
frames(40)
check(apps.top.name == "Timer", "the Timer alert pops up over the clock")
hold()
check(apps.top is clock, "long press after the alert: back to the clock")

print("glyph cache")
for i in range(3000):
    ui.text(display.fb, "%d" % i, 120, 120, ui.WHITE, 1 + i % 6)
check(ui._glyph_bytes <= ui._GLYPH_POOL, "glyph cache stays within its pool")

print("random walk")
random.seed(1)
for frame in range(20000):
    if frame % 5 == 0:
        roll = random.random()
        if roll < 0.62:
            turn(random.choice((1, -1)))
        elif roll < 0.9:
            click()
        else:
            hold()
    else:
        frames()
check(True, "20000 random frames without an exception")

print("source files")
# MicroPython does not skip a UTF-8 byte-order mark: a file starting with
# one fails on the Pico ("name '﻿' isn't defined") while CPython runs it
import os                                     # noqa: E402
here = os.path.abspath(__file__)
fw = os.path.dirname(os.path.dirname(os.path.dirname(here)))
bom = []
checked = 0
for root, dirs, files in os.walk(fw):
    dirs[:] = [dirname for dirname in dirs
               if dirname not in ("tests", "__pycache__")]
    for filename in files:
        if filename.endswith(".py"):
            checked += 1
            with open(os.path.join(root, filename), "rb") as file:
                if file.read(3) == b"\xef\xbb\xbf":
                    path = os.path.join(root, filename)
                    bom.append(os.path.relpath(path, fw))
check(not bom, "no firmware file starts with a byte-order mark (%d checked) %s"
      % (checked, " ".join(bom)))
print("SMOKE OK")
