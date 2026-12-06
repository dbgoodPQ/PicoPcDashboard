"""Screen saver: blanks after the idle time from Settings, Never never
blanks, input resets the idle time, the waking input doesn't reach the app,
a timer alert wakes the screen, the app redraws in full after waking, and
the Settings item steps through 5 / 10 / 15 / 30 / Never."""

import _stubs
from _stubs import check

_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
import main                                  # noqa: E402
from core.settings import Settings           # noqa: E402
from core.app import App, AppManager         # noqa: E402
from core.events import CLICK, ROTATE        # noqa: E402
from core.saver import ScreenSaver           # noqa: E402
import apps.settings_app as settings_module               # noqa: E402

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


class FakeEncoder:
    def __init__(self):
        self.queue = []

    def poll(self):
        events, self.queue = self.queue, []
        return events


class Ctx:
    pass


def new_ctx(minutes):
    ctx = Ctx()
    ctx.settings = Settings(config.DEFAULT_SETTINGS)
    ctx.settings.set("saver_min", minutes)
    ctx.display = _stubs.Display()
    ctx.encoder = FakeEncoder()
    ctx.background = []
    ctx.apps = AppManager()
    ctx.saver = ScreenSaver(ctx)
    app = Probe(ctx)
    ctx.apps.push(app)
    main.display = ctx.display
    return ctx, app


def run(ctx, ms):
    for _ in range(int(ms / FRAME)):
        main.step(ctx, FRAME)


print("screen saver")
check(config.DEFAULT_SETTINGS["saver_min"] == 0, "default: Never")
ctx, app = new_ctx(0)
run(ctx, 40 * MIN)
check(not ctx.saver.screen_off, "Never: the screen stays on (40 min idle)")

ctx, app = new_ctx(5)
run(ctx, 4 * MIN)
ctx.encoder.queue = [(ROTATE, 1)]
run(ctx, 4 * MIN)
check(not ctx.saver.screen_off and app.events == [ROTATE],
      "a knob turn resets the idle time")
run(ctx, 1 * MIN + 100)
check(ctx.saver.screen_off, "5 min without input: the screen goes off")
full, updates_before, draws_before = ctx.display.full, app.updates, app.draws
run(ctx, 10 * MIN)
check(ctx.display.full == full and app.updates == updates_before and
      app.draws == draws_before,
      "while off: nothing is updated or drawn")
enters_before = app.enters
ctx.encoder.queue = [(CLICK, 0)]
run(ctx, FRAME)
check(not ctx.saver.screen_off and app.events == [ROTATE],
      "a click wakes it, and the app doesn't get that click")
check(app.enters == enters_before + 1, "...the app is told it is shown again "
      "(games pause)")
run(ctx, FRAME * 2)
check(app.draws > draws_before, "...and it is drawn again in full")
ctx.encoder.queue = [(CLICK, 0)]
run(ctx, FRAME)
check(app.events == [ROTATE, CLICK], "after that, input goes to the app")

ctx, app = new_ctx(10)
run(ctx, 10 * MIN + 100)
check(ctx.saver.screen_off, "10 min setting: off after 10 min")
alert = Probe(ctx)


class Alert:
    def tick(self):
        ctx.apps.bring_to_front(alert)


ctx.background.append(Alert())
run(ctx, FRAME * 2)
check(not ctx.saver.screen_off and ctx.apps.top is alert and alert.draws > 0,
      "a timer alert wakes the screen and shows itself")

ctx, app = new_ctx(5)
run(ctx, 5 * MIN + 100)


class SameAlert:
    def tick(self):
        ctx.apps.bring_to_front(app)       # (already on top)


ctx.background.append(SameAlert())
run(ctx, FRAME)
check(not ctx.saver.screen_off, "...also when its screen was already open")

print("settings item")
ctx, app = new_ctx(0)
ctx.apply_settings = lambda: None
settings_screen = settings_module.SettingsApp(ctx)
settings_screen.selected = [key for _, key, *rest in
                            settings_module.ITEMS].index("saver_min")
ctx.settings.set("saver_min", 5)
settings_screen.on_event(CLICK, 0)
seen = []
for _ in range(5):
    settings_screen.on_event(ROTATE, 1)
    seen.append(ctx.settings.get("saver_min"))
check(seen == [10, 15, 30, 0, 5], "turning steps 5 > 10 > 15 > 30 > Never "
      "> 5 (%s)" % seen)
settings_screen.on_event(ROTATE, -1)
check(ctx.settings.get("saver_min") == 0, "...and back")
settings_screen.draw(_stubs.FrameBuffer())
print("SAVER OK")
