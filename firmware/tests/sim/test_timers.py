"""Timer and Stopwatch screens, and the status line (core.timers), driven
by knob events through the real AppManager on the simulated clock: Timer
edit / start / pause / resume / reset / alert at zero / length saved,
Stopwatch start / pause / resume / reset, the status line idle, with one
timer, with several in turn, grey when paused.
Run: python firmware/tests/sim/test_timers.py
"""

import _stubs
from _stubs import check, advance

_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
from core.settings import Settings           # noqa: E402
from core.app import AppManager, App         # noqa: E402
from core.events import CLICK, ROTATE, LONG  # noqa: E402
from core import timers, ui                  # noqa: E402
from core.timers import IDLE, RUNNING, PAUSED, DONE   # noqa: E402
from apps.countdown import CountdownApp      # noqa: E402
from apps.stopwatch import StopwatchApp      # noqa: E402
from apps.pomodoro import PomodoroApp        # noqa: E402


class Ctx:
    pass


class Home(App):
    name = "Home"


ctx = Ctx()
ctx.settings = Settings(config.DEFAULT_SETTINGS)
ctx.apply_settings = lambda: None
ctx.apps = AppManager()
home = Home(ctx)
ctx.apps.push(home)
display = _stubs.Display()
pomodoro_app = PomodoroApp(ctx)
countdown_app = CountdownApp(ctx)
stopwatch_app = StopwatchApp(ctx)
ctx.timers = [pomodoro_app, countdown_app, stopwatch_app]


def run(ms, step=100):
    """Run the main loop's timer part and drawing for `ms`."""
    for _ in range(ms // step):
        advance(step)
        for timer_app in ctx.timers:
            timer_app.tick()
        ctx.apps.render(display)


def ev(evt, val=0):
    ctx.apps.on_event(evt, val)
    ctx.apps.render(display)


print("status line: nothing running")
check(timers.status_line(ctx) is None, "no line while every timer is idle")

print("timer: edit the length")
timer = countdown_app.timer
ctx.apps.push(countdown_app)
check(timer.state == IDLE and timer.total_s == 300, "ready with 05:00")
ev(ROTATE, -3)                         # minutes: 5 -> 2
ev(CLICK)                              # -> seconds
ev(ROTATE, 30)                         # seconds: 0 -> 30
ev(CLICK)                              # set
check(timer.total_s == 150 and timer.state == IDLE, "set to 02:30")
check(Settings(config.DEFAULT_SETTINGS).get("timer_s") == 150,
      "and the length is saved")
ev(ROTATE, 1)
ev(LONG)
check(timer.total_s == 150 and not countdown_app.editing,
      "leaving mid-edit throws the edit away")
ctx.apps.push(countdown_app)

print("timer: start, pause, resume")
ev(CLICK)
check(timer.state == RUNNING, "click starts")
run(10000)
check(timer.remaining_ms() == 140000, "10 s later: 02:20 left")
check(timers.status_line(ctx) == ("TIMER 02:20", ui.ORANGE),
      "status line: TIMER 02:20 in orange")
ev(CLICK)
check(timer.state == PAUSED, "click pauses")
run(5000)
check(timer.remaining_ms() == 140000, "paused: the time stands still")
check(timers.status_line(ctx) == ("TIMER 02:20", ui.GREY),
      "status line: grey while paused")
ev(ROTATE, 1)
check(countdown_app.pause_menu.chosen() == "RESET", "turn: RESET")
ev(ROTATE, 1)
check(countdown_app.pause_menu.chosen() == "RESUME", "turn: RESUME again")
ev(CLICK)
check(timer.state == RUNNING and timer.remaining_ms() == 140000,
      "RESUME carries on from 02:20")

print("timer: alert at zero, from anywhere")
ev(LONG)
check(ctx.apps.top is home, "long press: back, the timer keeps running")
run(140000)
check(timer.state == DONE and ctx.apps.top is countdown_app,
      "at zero its alert comes to the front")
check(timers.status_line(ctx) is None, "done: no status line")
ev(CLICK)
check(timer.state == IDLE and timer.remaining_ms() == 150000,
      "click: ready again with 02:30")

print("timer: reset from pause")
ev(CLICK)
run(1000)
ev(CLICK)
ev(ROTATE, 1)
ev(CLICK)
check(timer.state == IDLE, "PAUSED, RESET: back to ready")
ev(LONG)

print("stopwatch")
watch = stopwatch_app.stopwatch
ctx.apps.push(stopwatch_app)
ev(CLICK)
run(65000)
check(watch.elapsed_ms() == 65000, "counts up: 01:05")
check(timers.status_line(ctx) == ("WATCH 01:05", ui.YELLOW),
      "status line: WATCH 01:05 in yellow")
ev(CLICK)
run(3000)
check(watch.elapsed_ms() == 65000, "paused: stands still")
ev(CLICK)
run(1000)
check(watch.state == RUNNING and watch.elapsed_ms() == 66000,
      "RESUME carries on")
run(3600000, 1000)
check(timers.status_line(ctx)[0] == "WATCH 1h01",
      "past an hour: WATCH 1h01")
ev(CLICK)
ev(ROTATE, 1)
ev(CLICK)
check(watch.state == IDLE and watch.elapsed_ms() == 0, "RESET: back to 0")
ev(LONG)

print("status line: several timers, each in turn")
ctx.apps.push(countdown_app)
ev(CLICK)
ev(LONG)
ctx.apps.push(stopwatch_app)
ev(CLICK)
ev(LONG)
ctx.apps.push(pomodoro_app)
ev(CLICK)                              # START
ev(LONG)
seen = []
for _ in range(6):
    seen.append(timers.status_line(ctx)[0].split()[0])
    run(2000)
check(seen[:3] in (["FOCUS", "TIMER", "WATCH"], ["TIMER", "WATCH", "FOCUS"],
                   ["WATCH", "FOCUS", "TIMER"]),
      "every 2 s the next one, Pomodoro / Timer / Stopwatch: %s" % seen)
check(seen[:3] == seen[3:], "...round and round")
print("all timer checks passed")
