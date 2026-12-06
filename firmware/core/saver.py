"""Screen saver: after "saver_min" minutes without knob input (0 = never)
the screen goes black. Any turn or press wakes it and is used only for
that. Background tasks keep running; a timer alert (bring_to_front)
wakes the screen by itself."""


class ScreenSaver:
    def __init__(self, ctx):
        self.ctx = ctx
        self.idle_ms = 0
        self.screen_off = False
        self._alerts = 0        # apps.alerts when the screen went off

    def limit_ms(self):
        """Idle time before the screen goes off (0 = never)."""
        return self.ctx.settings.get("saver_min") * 60000

    def filter(self, events, dt):
        """Called every loop with the knob events; returns the ones for the
        apps. While the screen is off (self.off) nothing is passed on."""
        if self.screen_off:
            if events or self.ctx.apps.alerts != self._alerts:
                self.wake()
            return []
        if events:
            self.idle_ms = 0
            return events
        self.idle_ms += dt
        limit = self.limit_ms()
        if limit and self.idle_ms >= limit:
            self.sleep()
        return events

    def sleep(self):
        """Black screen; nothing is drawn until wake()."""
        self.screen_off = True
        self._alerts = self.ctx.apps.alerts
        display = self.ctx.display
        display.fb.fill(0)
        display.show()

    def wake(self):
        self.screen_off = False
        self.idle_ms = 0
        self.ctx.apps.refresh()
