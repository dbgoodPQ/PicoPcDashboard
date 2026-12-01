# Base class for every screen/app, plus the app stack manager.

from core.events import LONG
from core import ui


class App:
    name = "App"
    color = ui.WHITE
    icon = None  # function(fb, x, y, color) from core.icons

    def __init__(self, ctx):
        self.ctx = ctx

    def available(self):
        """False => greyed out in the menu and can't be opened."""
        return True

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

    def bring_to_front(self, app):
        """Show `app` now (e.g. a timer alert); back returns to where we were."""
        if self.top is app:
            return
        if app in self.stack:
            self.stack.remove(app)
        self.push(app)

    def on_event(self, evt, val):
        if self.stack:
            self.stack[-1].on_event(evt, val)

    def update(self, dt_ms):
        if self.stack:
            self.stack[-1].update(dt_ms)

    def draw(self, fb):
        if self.stack:
            self.stack[-1].draw(fb)

    def render(self, display):
        """Draw and push a frame. Apps with their own render(display) method
        handle presentation themselves (e.g. partial updates in games);
        others get a full-screen redraw via draw(fb)."""
        top = self.top
        if top is None:
            return
        custom = getattr(top, "render", None)
        if custom:
            custom(display)
        else:
            fb = display.fb
            fb.fill(0)
            top.draw(fb)
            display.show()


class Context:
    """Shared objects handed to every app."""

    def __init__(self, display, encoder, link, settings, apps):
        self.display = display
        self.encoder = encoder
        self.link = link
        self.settings = settings
        self.apps = apps
        self.background = []   # objects with tick(), called every loop
        self.pomodoro = None   # PomodoroTimer, for the mini countdown elsewhere

    def apply_settings(self):
        self.encoder.reverse = bool(self.settings.get("enc_reverse"))
