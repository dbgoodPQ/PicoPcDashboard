"""Pomodoro: the ready screen picks START / SETUP, SETUP edits and saves
the Pomodoro settings and goes back with long press, new lengths are used,
Auto next starts the break by itself, Settings has no Pomodoro items."""

import sys

import _stubs
from _stubs import check

_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
from core.settings import Settings           # noqa: E402
from core.app import AppManager, App         # noqa: E402
from core.events import CLICK, ROTATE, LONG  # noqa: E402
import apps.pomodoro as pomo                 # noqa: E402

MIN = pomo.MINUTE_MS


class Ctx:
    pass


class Root(App):
    pass


ctx = Ctx()
ctx.settings = Settings(config.DEFAULT_SETTINGS)
ctx.apply_settings = lambda: None
ctx.apps = AppManager()
ctx.apps.push(Root(ctx))
disp = _stubs.Display()
p = pomo.PomodoroApp(ctx)
ctx.apps.push(p)


def ev(e, v=0):
    ctx.apps.on_event(e, v)
    ctx.apps.render(disp)


print("ready screen")
p.render(disp)
check(p.choice == 0, "START is picked first")
ev(ROTATE, 1)
check(p.choice == 1 and p.timer.state == pomo.IDLE,
      "turning picks SETUP (no more +/- min)")
ev(ROTATE, 1)
check(p.choice == 0, "...and back to START")
ev(CLICK)
check(p.timer.state == pomo.RUNNING, "click on START starts")
p.timer.reset()

print("setup")
ev(ROTATE, 1)
ev(CLICK)
s = ctx.apps.top
check(s is not p and s.title == "POMODORO" and
      [it[1] for it in s.items] == ["pomo_focus", "pomo_short", "pomo_long",
                                    "pomo_rounds", "pomo_auto"],
      "click on SETUP opens the Pomodoro settings")
ev(CLICK)                      # edit Focus
ev(ROTATE, -2)                 # 25 -> 15
ev(CLICK)
ev(ROTATE, 4)                  # to Auto next
ev(CLICK)
ev(ROTATE, 1)                  # on
ev(CLICK)
check(ctx.settings.get("pomo_focus") == 15 and ctx.settings.get("pomo_auto"),
      "Focus set to 15 min, Auto next on")
ev(LONG)
check(ctx.apps.top is p and p.choice == 0, "long press: back to the ready "
      "screen (START picked)")
check("apps.settings_app" not in sys.modules, "...the settings screen is "
      "freed")
check(p.timer.remaining_ms() == 15 * MIN, "the ready screen shows 15:00")
saved = Settings(config.DEFAULT_SETTINGS)
check(saved.get("pomo_focus") == 15, "...and it is saved")

print("running")
ev(CLICK)
_stubs.advance(15 * MIN + 10)
fired = p.timer.tick()
check(fired and p.timer.phase == pomo.BREAK and
      p.timer.state == pomo.RUNNING,
      "Auto next: after 15 min the break starts by itself")
ctx.settings.set("pomo_auto", False)
_stubs.advance(ctx.settings.get("pomo_short") * MIN + 10)
p.timer.tick()
check(p.timer.state == pomo.DONE and p.timer.phase == pomo.FOCUS,
      "Auto next off: it waits at the end of the break")
m = p.timer.minutes()
ev(ROTATE, 3)
check(p.timer.minutes() == m, "turning on the alert changes nothing")
ev(CLICK)
check(p.timer.state == pomo.RUNNING, "click starts the next focus")

print("main settings")
import apps.settings_app as sa               # noqa: E402
check(not any(it[1] and it[1].startswith("pomo") for it in sa.ITEMS),
      "Settings no longer lists the Pomodoro items")
print("POMODORO OK")
