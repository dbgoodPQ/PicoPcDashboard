"""Base class for every screen/app, plus the app stack manager."""

from core.events import LONG
from core import ui


class App:
    """A screen. Subclasses override the hooks below; the AppManager calls them
    for the app on top of the stack."""

    name = "App"
    color = ui.WHITE
    icon = None  # function(fb, x, y, color) from core.icons
    fps = None   # frames per second while on top (None = config.FPS)

    def __init__(self, ctx):
        self.ctx = ctx

    def available(self):
        """False => greyed out in the menu and can't be opened."""
        return True

    def enter(self):
        """Called when the app becomes the top of the stack."""

    def exit(self):
        """Called when another app covers this one or it is popped."""

    def on_event(self, evt, val):
        """Handle one input event (core.events). Default: long press = back."""
        if evt == LONG:
            self.ctx.apps.pop()

    def update(self, dt_ms):
        """Advance the app by dt_ms milliseconds (every loop)."""

    def frame_key(self):
        """Value describing what draw() would show. When it is the same as
        last frame, the redraw is skipped (static screens then cost ~0 ms).
        None = always redraw (animations)."""
        return None

    def draw(self, fb):
        """Draw the whole screen into fb (called after fb.fill(0))."""


class AppManager:
    """The stack of open apps: only the top one gets events, updates and
    frames."""

    def __init__(self):
        self.stack = []
        self._last_app = None   # app drawn last frame (for frame_key skipping)
        self._last_key = None
        self.alerts = 0         # bring_to_front calls (wake the screen)

    @property
    def top(self):
        """The app on top of the stack (None when empty)."""
        return self.stack[-1] if self.stack else None

    def push(self, app):
        """Open `app` on top of the current one."""
        if self.stack:
            self.stack[-1].exit()
        self.stack.append(app)
        app.enter()

    def pop(self):
        """Close the top app (the root menu is never popped)."""
        if len(self.stack) > 1:
            self.stack.pop().exit()
            self.stack[-1].enter()

    def replace(self, app):
        """Close the top app and open `app` in its place: back from `app`
        returns to the app that was below (the menu opening an app)."""
        if self.stack:
            self.stack.pop().exit()
        self.stack.append(app)
        app.enter()

    def bring_to_front(self, app):
        """Show `app` now (e.g. a timer alert); back returns to here."""
        self.alerts += 1
        if self.top is app:
            return
        if app in self.stack:
            self.stack.remove(app)
        self.push(app)

    def refresh(self):
        """Redraw the top app in full, as when coming back to it (games
        pause)."""
        self._last_app = None
        if self.stack:
            self.stack[-1].enter()

    def on_event(self, evt, val):
        """Send an input event to the top app."""
        if self.stack:
            self.stack[-1].on_event(evt, val)

    def update(self, dt_ms):
        """Update the top app."""
        if self.stack:
            self.stack[-1].update(dt_ms)

    def draw(self, fb):
        """Draw the top app into fb."""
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
            self._last_app = None
            return
        key = top.frame_key()
        if key is not None and top is self._last_app and key == self._last_key:
            return  # nothing visible changed
        self._last_app = top
        self._last_key = key
        fb = display.fb
        fb.fill(0)
        top.draw(fb)
        display.show()


class Context:
    """Shared objects handed to every app."""

    def __init__(self, display, encoder, settings, apps):
        self.display = display
        self.encoder = encoder
        self.settings = settings
        self.apps = apps
        self.background = []   # objects with tick(), called every loop
        self.clock = None      # core.rtc.Clock (wall-clock time)
        self.pomodoro = None   # PomodoroTimer (mini countdown elsewhere)
        self.countdown = None  # Countdown timer   } shown in the menu while
        self.stopwatch = None  # Stopwatch         } they run in the background

    def apply_settings(self):
        """Apply settings that live outside the apps (knob direction)."""
        self.encoder.reverse = bool(self.settings.get("enc_reverse"))
