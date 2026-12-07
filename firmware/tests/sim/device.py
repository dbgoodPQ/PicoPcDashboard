"""The simulated device: the real app tree (main.build) and the real main
loop step (main.step: timers, knob, screen saver, update, draw) on the
simulated clock, driven like a person does: turn, click, hold, wait.

    from device import Device
    device = Device()                  # boots to the clock
    device.open("Games", "Snake")      # through the menus, by name
    device.click()
    device.run(2000)
    check(device.top.name == "Snake", ...)

The knob is a queue in place of the encoder driver (test_encoder.py tests
the real one); it honours the reverse-direction setting like the driver.
The screen counts full and partial pushes (_stubs.Display), or with
Device(pixels=True) really draws (_stubs.PixelDisplay; create the device
before anything imports core.ui).
"""

import _stubs
from _stubs import advance, check

FRAME_MS = 33          # ~30 fps, like the real loop


class Knob:
    """Stands in for drivers.encoder.Encoder: poll() hands out the queued
    events once."""

    def __init__(self):
        self.reverse = False
        self.queue = []

    def poll(self):
        from core.events import ROTATE
        events = [(ROTATE, -val) if evt == ROTATE and self.reverse
                  else (evt, val) for evt, val in self.queue]
        self.queue = []
        return events


class Device:
    """See the module docstring."""

    def __init__(self, pixels=False):
        if pixels:
            _stubs.use_pixels()
        _stubs.temp_settings_file()
        import main
        self._main = main
        self.display = (_stubs.PixelDisplay() if pixels
                        else _stubs.Display())
        main.display = self.display
        self.ctx = ctx = main.build()
        ctx.encoder = Knob()
        ctx.apply_settings()
        self.apps = ctx.apps
        self.clock = ctx.apps.top          # the home screen
        self._started = None

    @property
    def top(self):
        """The app on screen."""
        return self.apps.top

    # ---- like a person
    # (each input, like on the Pico, is read by the next frame: 33 ms)
    def turn(self, clicks):
        """Turn the knob (+ clockwise)."""
        from core.events import ROTATE
        self._press(ROTATE, clicks)

    def click(self):
        from core.events import CLICK
        self._press(CLICK, 0)

    def hold(self):
        """A long press."""
        from core.events import LONG
        self._press(LONG, 0)

    def _press(self, evt, val):
        self.ctx.encoder.queue.append((evt, val))
        self.run(FRAME_MS)

    def run(self, ms, step=FRAME_MS):
        """Let exactly `ms` pass, one main loop step every `step` ms (the
        last one shorter if needed)."""
        while ms > 0:
            dt = min(step, ms)
            advance(dt)
            self._main.step(self.ctx, dt)
            ms -= dt

    def open(self, *names):
        """From the clock (or the menu on screen) into each named menu
        entry in turn: turn to it, click."""
        if self.top is self.clock:
            self.click()                   # the clock opens the main menu
        for name in names:
            menu = self.top
            items = [item.name for item in menu.items]
            if name not in items:
                raise AssertionError("%s has no %s (only %s)"
                                     % (menu.name, name, ", ".join(items)))
            delta = (items.index(name) - menu.selected) % len(items)
            if delta > len(items) // 2:
                delta -= len(items)
            if delta:
                self.turn(delta)
            self.click()
            check(self.top.name == name, "opened " + name)

    def start(self, app_class):
        """An app opened on the real app stack (for a test that sets up its
        own situation); returns it. It takes the place of the app the last
        start() opened, if that one is still on screen (one game at a time
        above the menu, however many a test makes)."""
        app = app_class(self.ctx)
        if self._started is not None and self.top is self._started:
            self.apps.replace(app)
        else:
            self.apps.push(app)
        self._started = app
        return app
