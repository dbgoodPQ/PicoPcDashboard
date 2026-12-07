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
import apps.pomodoro as pomodoro                 # noqa: E402

MIN = pomodoro.MINUTE_MS


class Ctx:
    pass


class Root(App):
    pass


ctx = Ctx()
ctx.settings = Settings(config.DEFAULT_SETTINGS)
ctx.apply_settings = lambda: None
ctx.apps = AppManager()
ctx.apps.push(Root(ctx))
display = _stubs.Display()
app = pomodoro.PomodoroApp(ctx)
ctx.apps.push(app)


def ev(evt, val=0):
    ctx.apps.on_event(evt, val)
    ctx.apps.render(display)


print("ready screen")
ctx.apps.render(display)
check(app.choice == 0, "START is picked first")
ev(ROTATE, 1)
check(app.choice == 1 and app.timer.state == pomodoro.IDLE,
      "turning picks SETUP (no more +/- min)")
ev(ROTATE, 1)
check(app.choice == 0, "...and back to START")
ev(CLICK)
check(app.timer.state == pomodoro.RUNNING, "click on START starts")
app.timer.reset()

print("setup")
ev(ROTATE, 1)
ev(CLICK)
setup_screen = ctx.apps.top
check(setup_screen is not app and setup_screen.title == "POMODORO" and
      [item[1] for item in setup_screen.items] ==
      ["pomo_focus", "pomo_short", "pomo_long", "pomo_rounds", "pomo_auto"],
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
check(ctx.apps.top is app and app.choice == 0, "long press: back to the ready "
      "screen (START picked)")
check("apps.settings_app" not in sys.modules and
      not hasattr(sys.modules["apps"], "settings_app"),
      "...the settings screen is freed")
check(app.timer.remaining_ms() == 15 * MIN, "the ready screen shows 15:00")
saved = Settings(config.DEFAULT_SETTINGS)
check(saved.get("pomo_focus") == 15, "...and it is saved")

print("running")
ev(CLICK)
_stubs.advance(15 * MIN + 10)
fired = app.timer.tick()
check(fired and app.timer.phase == pomodoro.BREAK and
      app.timer.state == pomodoro.RUNNING,
      "Auto next: after 15 min the break starts by itself")
ctx.settings.set("pomo_auto", False)
_stubs.advance(ctx.settings.get("pomo_short") * MIN + 10)
app.timer.tick()
check(app.timer.state == pomodoro.DONE and app.timer.phase == pomodoro.FOCUS,
      "Auto next off: it waits at the end of the break")
minutes = app.timer.minutes()
ev(ROTATE, 3)
check(app.timer.minutes() == minutes, "turning on the alert changes nothing")
ev(CLICK)
check(app.timer.state == pomodoro.RUNNING, "click starts the next focus")

print("main settings")
import apps.settings_app as settings_module               # noqa: E402
check(not any(item[1] and item[1].startswith("pomo")
              for item in settings_module.ITEMS),
      "Settings no longer lists the Pomodoro items")
print("POMODORO OK")
