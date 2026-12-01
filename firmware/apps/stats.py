# Phase 1: PC stats (CPU + RAM) from the host agent.
# Rotate = change page, long press = back.

import time
from core.app import App
from core.events import ROTATE
from core import ui, icons

PAGES = ("Overview", "CPU", "RAM")


class StatsApp(App):
    name = "PC Stats"
    color = ui.CYAN
    icon = staticmethod(icons.stats)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.page = 0
        self.cpu = 0.0
        self.ram = 0.0

    def on_event(self, evt, val):
        if evt == ROTATE:
            self.page = (self.page + val) % len(PAGES)
        else:
            super().on_event(evt, val)

    def update(self, dt_ms):
        link = self.ctx.link
        # ease displayed values toward the latest readings
        k = min(1.0, dt_ms / 150)
        self.cpu += (float(link.get("cpu", 0)) - self.cpu) * k
        self.ram += (float(link.get("ram", 0)) - self.ram) * k

    def draw(self, fb):
        if not self.ctx.link.connected():
            self._draw_waiting(fb)
            return
        if self.page == 0:
            self._draw_overview(fb)
        elif self.page == 1:
            self._draw_single(fb, "CPU", self.cpu, ui.CYAN, self._cpu_sub())
        else:
            self._draw_single(fb, "RAM", self.ram, ui.PURPLE, self._ram_sub())
        ui.page_dots(fb, len(PAGES), self.page)
        self._draw_pomodoro(fb)

    def _draw_pomodoro(self, fb):
        p = self.ctx.pomodoro
        if p is None or not p.active():
            return
        secs = (p.remaining_ms() + 999) // 1000
        ui.text(fb, "%s %02d:%02d" % (p.label(), secs // 60, secs % 60),
                ui.CX, 196, p.color())

    # ---------- pages ----------
    def _draw_overview(self, fb):
        ui.gauge(fb, 118, 12, self.cpu, ui.level_color(self.cpu, ui.CYAN))
        ui.gauge(fb, 102, 12, self.ram, ui.level_color(self.ram, ui.PURPLE))
        ui.text(fb, "CPU", ui.CX, ui.CY - 42, ui.CYAN)
        ui.text(fb, "%d%%" % round(self.cpu), ui.CX, ui.CY - 20, ui.WHITE, 3)
        ui.text(fb, "RAM", ui.CX, ui.CY + 12, ui.PURPLE)
        ui.text(fb, "%d%%" % round(self.ram), ui.CX, ui.CY + 34, ui.WHITE, 3)

    def _draw_single(self, fb, label, value, color, sub):
        ui.gauge(fb, 118, 18, value, ui.level_color(value, color))
        ui.text(fb, label, ui.CX, ui.CY - 44, color, 2)
        ui.text(fb, "%d%%" % round(value), ui.CX, ui.CY, ui.WHITE, 5)
        if sub:
            ui.text(fb, sub, ui.CX, ui.CY + 40, ui.GREY)

    def _cpu_sub(self):
        cores = self.ctx.link.get("cores")
        return "%d cores" % cores if cores else ""

    def _ram_sub(self):
        used = self.ctx.link.get("ram_used")
        total = self.ctx.link.get("ram_total")
        if used is None or total is None:
            return ""
        return "%.1f / %.0f GB" % (used, total)

    def _draw_waiting(self, fb):
        a = (time.ticks_ms() // 3) % 360
        ui.arc(fb, ui.CX, ui.CY, 118, 8, 0, 360, ui.DARK, 6)
        ui.arc(fb, ui.CX, ui.CY, 118, 8, a, a + 70, ui.CYAN)
        ui.text(fb, "Waiting", ui.CX, ui.CY - 14, ui.WHITE, 2)
        ui.text(fb, "for PC...", ui.CX, ui.CY + 8, ui.WHITE, 2)
        ui.text(fb, "run host/agent.py", ui.CX, ui.CY + 36, ui.GREY)
