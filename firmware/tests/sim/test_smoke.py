"""Builds the real app tree (main.build) and clicks through every screen:
the clock home screen and its navigation, menu redraw skipping, lazy
loading/unloading, tools, settings score reset, the menu timer line, glyph
cache bounds, and a random walk over all screens looking for exceptions.
Run: python firmware/tests/sim/test_smoke.py
"""

import random
import sys

import _stubs
from _stubs import check, advance

_stubs.temp_settings_file()
import main                                  # noqa: E402  (after the stubs)
from core.events import ROTATE, CLICK, LONG  # noqa: E402
from core import ui                          # noqa: E402

disp = _stubs.Display()
main.display = disp
ctx = main.build()
apps = ctx.apps
clock = apps.top
menu = clock.menu


def frames(n=1, dt=33):
    for _ in range(n):
        advance(dt)
        for task in ctx.background:
            task.tick()
        apps.update(dt)
        apps.render(disp)


def ev(evt, val=0):
    apps.on_event(evt, val)
    frames()


def open_item(name):
    if apps.top is clock:
        ev(CLICK)                     # the clock opens the main menu
    m = apps.top
    names = [i.name for i in m.items]
    m.sel = names.index(name)
    ev(CLICK)
    check(apps.top.name == name, "opened " + name)


print("clock")
check(clock.name == "Clock", "boots to the clock")
frames()
before = disp.full
frames(10)
check(disp.full == before, "the clock is redrawn only when the time changes")
frames(31)
check(disp.full == before + 1, "...once a second")
ev(LONG)
check(apps.top is clock, "long press on the clock does nothing")
ev(CLICK)
check(apps.top is menu, "click: the main menu")
ev(LONG)
check(apps.top is clock, "long press in the main menu: back to the clock")
ev(CLICK)

print("menu")
frames()
before = disp.full
frames(10)
check(disp.full == before, "idle menu is not redrawn")

print("lazy games")
open_item("Games")
check("apps.pong" not in sys.modules, "Pong not loaded before it is opened")
open_item("Pong")
check("apps.pong" in sys.modules, "Pong loaded when opened")
pong = apps.top
ctx.settings.set("pong_level", 1)
ev(ROTATE, 1)
ev(ROTATE, 1)
check(ctx.settings.get("pong_level") == 2 and pong.state == 0,
      "start screen: the knob picks the level (stops at Hard)")
ev(ROTATE, -1)
check(ctx.settings.get("pong_level") == 1, "...and back to Normal")
paddle = pong.player_angle
ev(CLICK)
ev(ROTATE, 1)
check(pong.state == 1 and pong.player_angle != paddle,   # 1 = PLAY
      "click starts; in a game the knob moves the paddle")
frames(30)
ev(LONG)                                      # pause, back to the Games ring
check(apps.top.name == "Games", "long press returns to the Games ring")
open_item("Pong")
check(apps.top is pong, "paused Pong resumes inside the Games ring")
ev(LONG)
for name in ("Snake", "Defender", "Orbit OffRoad"):
    open_item(name)
    ev(CLICK)
    if name == "Orbit OffRoad":
        ev(CLICK)                     # planet -> difficulty -> race
        frames(60)
        ev(LONG)                      # pause
        ev(LONG)                      # quit the race -> planets
    frames(60)
    ev(LONG)
check("apps.offroad.physics" in sys.modules,
      "OffRoad package loaded while in Games")
ev(LONG)                                # back to the clock
check(apps.top is clock, "long press from the Games ring: the clock")
for mod in ("apps.pong", "apps.snake", "apps.defender", "apps.offroad",
            "apps.offroad.game", "apps.offroad.physics",
            "apps.offroad.tracks", "apps.mines",
            "apps.asteroids", "apps.skyshield"):
    check(mod not in sys.modules, mod + " unloaded at the clock")

print("tools")
open_item("Tools")
tools = apps.top
for i in range(len(tools.items)):
    tools.sel = i
    ev(CLICK)
    ev(CLICK)
    frames(80)
    ev(LONG)
ev(LONG)
check("apps.tools" not in sys.modules, "Tools unloaded at the clock")

print("settings: reset scores")
ctx.settings.set("snake_best", 12)
open_item("Settings")
sett = apps.top
from apps.settings_app import ITEMS          # noqa: E402
check(all(it[1] != "pong_level" for it in ITEMS),
      "Pong level is chosen in the game, not in Settings")
sett.sel = len(ITEMS) - 1
frames()
ev(CLICK)
ev(ROTATE, 1)
ev(CLICK)
check(ctx.settings.get("snake_best") == 0, "Scores reset to 0")
ev(LONG)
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
    ev(LONG)
    check(apps.top is time_menu, name + ": long press back to Time")

print("menu timer line")
ctx.countdown.start()
ctx.stopwatch.start()
frames(5)
line = time_menu._timer_line()
check(line is not None, "running timers shown in the Time menu: %r"
      % (line[0],))
ev(LONG)
check(apps.top is clock, "long press: Time -> clock")
line = menu._timer_line()
check(line is not None, "running timers shown in the main menu: %r"
      % (line[0],))
import apps.menu as menu_mod                  # noqa: E402
check(clock.frame_key()[1] == menu_mod.timer_line(ctx) is not None,
      "...and on the clock")
ctx.countdown.reset()
ctx.stopwatch.reset()

print("timer alert from the clock")
ctx.countdown.total_s = 1
ctx.countdown.start()
frames(40)
check(apps.top.name == "Timer", "the Timer alert pops up over the clock")
ev(LONG)
check(apps.top is clock, "long press after the alert: back to the clock")

print("glyph cache")
for i in range(3000):
    ui.text(disp.fb, "%d" % i, 120, 120, ui.WHITE, 1 + i % 6)
check(ui._glyph_bytes <= ui._GLYPH_POOL, "glyph cache stays within its pool")

print("random walk")
random.seed(1)
for f in range(20000):
    if f % 5 == 0:
        r = random.random()
        apps.on_event(*((ROTATE, random.choice((1, -1))) if r < 0.62 else
                        (CLICK, 0) if r < 0.9 else (LONG, 0)))
    frames()
check(True, "20000 random frames without an exception")

print("source files")
# MicroPython does not skip a UTF-8 byte-order mark: a file starting with
# one fails on the Pico ("name '﻿' isn't defined") while CPython runs it
import os                                     # noqa: E402
here = os.path.abspath(__file__)
fw = os.path.dirname(os.path.dirname(os.path.dirname(here)))
bom = []
n = 0
for root, dirs, files in os.walk(fw):
    dirs[:] = [d for d in dirs if d not in ("tests", "__pycache__")]
    for f in files:
        if f.endswith(".py"):
            n += 1
            with open(os.path.join(root, f), "rb") as fh:
                if fh.read(3) == b"\xef\xbb\xbf":
                    bom.append(os.path.relpath(os.path.join(root, f), fw))
check(not bom, "no firmware file starts with a byte-order mark (%d checked) %s"
      % (n, " ".join(bom)))
print("SMOKE OK")
