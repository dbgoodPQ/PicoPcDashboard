# Base class for every screen/app, plus the app stack manager.

from core.events import LONG
from core import ui


class App:
    name = "App"
    color = ui.WHITE
    icon = None  # function(fb, x, y, color) from core.icons

    def __init__(self, ctx):
        self.ctx = ctx

    def enter(self):
        pass

    def exit(self):
        pass

    def on_event(self, evt, val):
        # Default: long press goes back
        if evt == LONG:
            self.ctx.apps.pop()

    def update(self, dt_ms):
        pass

    def draw(self, fb):
        pass


class AppManager:
    def __init__(self):
        self.stack = []

    @property
    def top(self):
        return self.stack[-1] if self.stack else None

    def push(self, app):
        if self.stack:
            self.stack[-1].exit()
        self.stack.append(app)
        app.enter()

    def pop(self):
        if len(self.stack) > 1:
            self.stack.pop().exit()
            self.stack[-1].enter()

    def on_event(self, evt, val):
        if self.stack:
            self.stack[-1].on_event(evt, val)

    def update(self, dt_ms):
        if self.stack:
            self.stack[-1].update(dt_ms)

    def draw(self, fb):
        if self.stack:
            self.stack[-1].draw(fb)


class Context:
    """Shared objects handed to every app."""

    def __init__(self, display, encoder, link, settings, apps):
        self.display = display
        self.encoder = encoder
        self.link = link
        self.settings = settings
        self.apps = apps

    def apply_settings(self):
        self.display.brightness(self.settings.get("brightness"))
        self.encoder.reverse = bool(self.settings.get("enc_reverse"))
