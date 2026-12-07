"""Timer and Stopwatch screens, and the status line (core.timers), on the
simulated device: Timer edit / start / pause / resume / reset / alert at
zero / length saved, Stopwatch start / pause / resume / reset, the status
line idle, with one timer, with several in turn, grey when paused.
Run: python firmware/tests/sim/test_timers.py
"""

from _stubs import check
from device import Device

device = Device()
import config                                # noqa: E402  (after the device)
from core.settings import Settings           # noqa: E402
from core import timers, ui                  # noqa: E402
from core.timers import IDLE, RUNNING, PAUSED, DONE   # noqa: E402

ctx = device.ctx
pomodoro_app, countdown_app, stopwatch_app = ctx.timers
turn, click, hold, run = device.turn, device.click, device.hold, device.run

print("status line: nothing running")
check(timers.status_line(ctx) is None, "no line while every timer is idle")

print("timer: edit the length")
timer = countdown_app.timer
device.open("Time", "Timer")
check(timer.state == IDLE and timer.total_s == 300, "ready with 05:00")
turn(-3)                               # minutes: 5 -> 2
click()                                # -> seconds
turn(30)                               # seconds: 0 -> 30
click()                                # set
check(timer.total_s == 150 and timer.state == IDLE, "set to 02:30")
check(Settings(config.DEFAULT_SETTINGS).get("timer_s") == 150,
      "and the length is saved")
turn(1)
hold()
check(timer.total_s == 150 and not countdown_app.editing,
      "leaving mid-edit throws the edit away")
device.open("Timer")

print("timer: start, pause, resume")
click()
check(timer.state == RUNNING, "click starts")
run(10000)
check(timer.remaining_ms() == 140000, "10 s later: 02:20 left")
check(timers.status_line(ctx) == ("TIMER 02:20", ui.ORANGE),
      "status line: TIMER 02:20 in orange")
click()
left = timer.remaining_ms()
check(timer.state == PAUSED, "click pauses")
run(5000)
check(timer.remaining_ms() == left, "paused: the time stands still")
check(timers.status_line(ctx) == ("TIMER 02:20", ui.GREY),
      "status line: grey while paused")
turn(1)
check(countdown_app.pause_menu.chosen() == "RESET", "turn: RESET")
turn(1)
check(countdown_app.pause_menu.chosen() == "RESUME", "turn: RESUME again")
click()
check(timer.state == RUNNING and timer.remaining_ms() == left,
      "RESUME carries on from 02:20")

print("timer: alert at zero, from anywhere")
hold()
check(device.top is not countdown_app,
      "long press: back, the timer keeps running")
run(140000)
check(timer.state == DONE and device.top is countdown_app,
      "at zero its alert comes to the front")
check(timers.status_line(ctx) is None, "done: no status line")
click()
check(timer.state == IDLE and timer.remaining_ms() == 150000,
      "click: ready again with 02:30")

print("timer: reset from pause")
click()
run(1000)
click()
turn(1)
click()
check(timer.state == IDLE, "PAUSED, RESET: back to ready")
hold()

print("stopwatch")
watch = stopwatch_app.stopwatch
device.open("Stopwatch")
click()
run(65000)
check(watch.elapsed_ms() == 65000, "counts up: 01:05")
check(timers.status_line(ctx) == ("WATCH 01:05", ui.YELLOW),
      "status line: WATCH 01:05 in yellow")
click()
stopped = watch.elapsed_ms()
run(3000)
check(watch.elapsed_ms() == stopped, "paused: stands still")
click()
run(1000)
check(watch.state == RUNNING and watch.elapsed_ms() == stopped + 1000,
      "RESUME carries on")
run(3600000, step=1000)
check(timers.status_line(ctx)[0] == "WATCH 1h01",
      "past an hour: WATCH 1h01")
click()
turn(1)
click()
check(watch.state == IDLE and watch.elapsed_ms() == 0, "RESET: back to 0")
hold()

print("status line: several timers, each in turn")
for name in ("Timer", "Stopwatch", "Pomodoro"):
    device.open(name)
    click()                            # (Pomodoro: START)
    hold()
seen = []
for _ in range(6):
    seen.append(timers.status_line(ctx)[0].split()[0])
    run(2000)
check(seen[:3] in (["FOCUS", "TIMER", "WATCH"], ["TIMER", "WATCH", "FOCUS"],
                   ["WATCH", "FOCUS", "TIMER"]),
      "every 2 s the next one, Pomodoro / Timer / Stopwatch: %s" % seen)
check(seen[:3] == seen[3:], "...round and round")
print("all timer checks passed")
