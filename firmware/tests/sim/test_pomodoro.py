"""Pomodoro: the ready screen picks START / SETUP, SETUP edits and saves
the Pomodoro settings and goes back with long press, new lengths are used,
Auto next starts the break by itself, Settings has no Pomodoro items."""

import sys

from _stubs import check
from device import Device

device = Device()
import config                                # noqa: E402  (after the device)
from core.settings import Settings           # noqa: E402
import apps.pomodoro as pomodoro             # noqa: E402

MIN = pomodoro.MINUTE_MS
ctx = device.ctx
device.open("Time", "Pomodoro")
app = device.top

print("ready screen")
check(app.choice == 0, "START is picked first")
device.turn(1)
check(app.choice == 1 and app.timer.state == pomodoro.IDLE,
      "turning picks SETUP (no more +/- min)")
device.turn(1)
check(app.choice == 0, "...and back to START")
device.click()
check(app.timer.state == pomodoro.RUNNING, "click on START starts")
app.timer.reset()

print("setup")
device.turn(1)
device.click()
setup_screen = ctx.apps.top
check(setup_screen is not app and setup_screen.title == "POMODORO" and
      [item[1] for item in setup_screen.items] ==
      ["pomo_focus", "pomo_short", "pomo_long", "pomo_rounds", "pomo_auto"],
      "click on SETUP opens the Pomodoro settings")
device.click()                      # edit Focus
device.turn(-2)                 # 25 -> 15
device.click()
device.turn(4)                  # to Auto next
device.click()
device.turn(1)                  # on
device.click()
check(ctx.settings.get("pomo_focus") == 15 and ctx.settings.get("pomo_auto"),
      "Focus set to 15 min, Auto next on")
device.hold()
check(ctx.apps.top is app and app.choice == 0, "long press: back to the ready "
      "screen (START picked)")
check("apps.settings_app" not in sys.modules and
      not hasattr(sys.modules["apps"], "settings_app"),
      "...the settings screen is freed")
check(app.timer.remaining_ms() == 15 * MIN, "the ready screen shows 15:00")
saved = Settings(config.DEFAULT_SETTINGS)
check(saved.get("pomo_focus") == 15, "...and it is saved")

print("running")
device.click()
device.run(15 * MIN + 1000, step=1000)
check(app.timer.phase == pomodoro.BREAK and
      app.timer.state == pomodoro.RUNNING,
      "Auto next: after 15 min the break starts by itself")
ctx.settings.set("pomo_auto", False)
device.run(ctx.settings.get("pomo_short") * MIN + 1000, step=1000)
check(app.timer.state == pomodoro.DONE and app.timer.phase == pomodoro.FOCUS,
      "Auto next off: it waits at the end of the break")
minutes = app.timer.minutes()
device.turn(3)
check(app.timer.minutes() == minutes, "turning on the alert changes nothing")
device.click()
check(app.timer.state == pomodoro.RUNNING, "click starts the next focus")

print("main settings")
import apps.settings_app as settings_module               # noqa: E402
check(not any(item[1] and item[1].startswith("pomo")
              for item in settings_module.ITEMS),
      "Settings no longer lists the Pomodoro items")
print("POMODORO OK")
