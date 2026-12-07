"""Screen saver, in the real main loop on the simulated device: blanks
after the idle time from Settings, Never never blanks, input resets the
idle time, the waking input doesn't reach the app, a timer alert wakes the
screen, the app redraws in full after waking, and the Settings item steps
through 5 / 10 / 15 / 30 / Never."""

from _stubs import check
from device import Device

import config                                # noqa: E402
from core.app import App                     # noqa: E402
from core.events import CLICK, ROTATE        # noqa: E402

MIN = 60000
FRAME = 33


class Probe(App):
    """Counts what the app sees."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.events = []
        self.updates = self.draws = self.enters = 0

    def enter(self):
        self.enters += 1

    def on_event(self, evt, val):
        self.events.append(evt)

    def update(self, dt):
        self.updates += 1

    def frame_key(self):
        return 1                    # a static screen

    def draw(self, fb):
        self.draws += 1


def new_device(minutes, probe=True):
    """A device with the saver set to `minutes`, a Probe app on screen."""
    device = Device()
    device.ctx.settings.set("saver_min", minutes)
    return device, device.start(Probe) if probe else None


def start_timer(device, seconds):
    """The real Timer, started with this length (from the menus)."""
    device.open("Time", "Timer")
    device.top.timer.total_s = seconds
    device.click()
    return device.top


print("screen saver")
check(config.DEFAULT_SETTINGS["saver_min"] == 0, "default: Never")
device, app = new_device(0)
saver = device.ctx.saver
device.run(40 * MIN, step=1000)
check(not saver.screen_off, "Never: the screen stays on (40 min idle)")

device, app = new_device(5)
saver = device.ctx.saver
device.run(4 * MIN)
device.turn(1)
device.run(4 * MIN)
check(not saver.screen_off and app.events == [ROTATE],
      "a knob turn resets the idle time")
device.run(1 * MIN + 100)
check(saver.screen_off, "5 min without input: the screen goes off")
full, updates_before, draws_before = (device.display.full, app.updates,
                                      app.draws)
device.run(10 * MIN)
check(device.display.full == full and app.updates == updates_before and
      app.draws == draws_before,
      "while off: nothing is updated or drawn")
enters_before = app.enters
device.click()
check(not saver.screen_off and app.events == [ROTATE],
      "a click wakes it, and the app doesn't get that click")
check(app.enters == enters_before + 1, "...the app is told it is shown again "
      "(games pause)")
device.run(FRAME * 2)
check(app.draws > draws_before, "...and it is drawn again in full")
device.click()
check(app.events == [ROTATE, CLICK], "after that, input goes to the app")

device, _ = new_device(10, probe=False)
saver = device.ctx.saver
start_timer(device, 11 * 60)
device.hold()
device.hold()
device.run(10 * MIN + 100)
check(saver.screen_off, "10 min setting: off after 10 min")
device.run(1 * MIN)
check(not saver.screen_off and device.top.name == "Timer",
      "a timer alert wakes the screen and shows itself")

device, _ = new_device(5, probe=False)
saver = device.ctx.saver
start_timer(device, 6 * 60)
device.run(5 * MIN + 100)
check(saver.screen_off, "(off, with the Timer open)")
device.run(1 * MIN)
check(not saver.screen_off, "...also when its screen was already open")

print("settings item")
device, _ = new_device(5, probe=False)
device.open("Settings")
settings_screen = device.top
keys = [key for _, key, *rest in settings_screen.items]
device.turn(keys.index("saver_min") - settings_screen.selected)
device.click()
seen = []
for _ in range(5):
    device.turn(1)
    seen.append(device.ctx.settings.get("saver_min"))
check(seen == [10, 15, 30, 0, 5], "turning steps 5 > 10 > 15 > 30 > Never "
      "> 5 (%s)" % seen)
device.turn(-1)
check(device.ctx.settings.get("saver_min") == 0, "...and back")
print("SAVER OK")
