"""PC stats from the host agent (phase 1 + phase 4).
Rotate = change page, long press = back.
A page only appears when the agent sends its data (e.g. no Battery page
on a desktop). Disk / network history is recorded in the background so
the graphs are already filled when you open them.
"""

from core.app import App
from core.events import ROTATE
from core import ui, icons

HIST_LEN = 60          # samples (= seconds at the agent's default rate)
GRAPH_X, GRAPH_Y = 50, 130
GRAPH_W, GRAPH_H = 140, 52

# page id -> link key that must be present for the page to be shown
PAGE_NEEDS = (
    ("ovr", None),
    ("claude", "cl5"),
    ("cpu", None),
    ("ram", None),
    ("gpu", "gpu"),
    ("disk", "disk_r"),
    ("net", "net_rx"),
    ("bat", "bat"),
)

DISK_R, DISK_W = ui.GREEN, ui.ORANGE
NET_RX, NET_TX = ui.CYAN, ui.YELLOW
CLAUDE_C = ui.rgb(217, 119, 87)   # Claude's terracotta


def fmt_left(s):
    """Time until a usage window resets: "in 45m", "in 2h14", "in 3d 4h"
    ("" when unknown)."""
    if s is None or s < 0:
        return ""
    m = (int(s) + 59) // 60
    if m < 60:
        return "in %dm" % m
    if m < 24 * 60:
        return "in %dh%02d" % (m // 60, m % 60)
    return "in %dd %dh" % (m // 1440, m % 1440 // 60)


def fmt_rate(kbs):
    """A KB/s rate as text, in KB/s or MB/s."""
    if kbs < 1000:
        return "%d KB/s" % kbs
    mbs = kbs / 1024
    if mbs < 10:
        return "%.1f MB/s" % mbs
    return "%d MB/s" % round(mbs)


class StatsApp(App):
    """PC stats pages (CPU, RAM, GPU, disk, network, battery, Claude plan
    usage) from the agent."""

    name = "PC Stats"
    color = ui.CYAN
    icon = staticmethod(icons.stats)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.page_id = "ovr"
        self.cpu = 0.0
        self.ram = 0.0
        self.gpu = 0.0
        self.bat = 0.0
        self.cl5 = 0.0              # Claude: % of the 5-hour limit used
        self.cl7 = 0.0              # ...and of the weekly one
        self._last_rx = 0
        self.hist = {k: [0] * HIST_LEN
                     for k in ("disk_r", "disk_w", "net_rx", "net_tx")}
        self._layout = None     # (page, pages) drawn in full; None = redraw
        self._gauges = {}       # r_out -> (pct, colour) as drawn
        self._texts = {}        # slot -> (text, cx, cy, colour, scale)
        self._rx_drawn = -1
        self._dirty = None
        self._fb = None

    # ---------- background: record history ----------
    def tick(self):
        link = self.ctx.link
        if link.rx_count == self._last_rx:
            return
        self._last_rx = link.rx_count
        for key, buf in self.hist.items():
            buf.pop(0)
            buf.append(int(link.get(key, 0) or 0))

    # ---------- pages ----------
    def _pages(self):
        data = self.ctx.link.data
        return [p for p, need in PAGE_NEEDS if need is None or need in data]

    def on_event(self, evt, val):
        if evt == ROTATE:
            pages = self._pages()
            i = pages.index(self.page_id) if self.page_id in pages else 0
            self.page_id = pages[(i + val) % len(pages)]
        else:
            super().on_event(evt, val)

    def available(self):
        return self.ctx.link.connected()

    def update(self, dt_ms):
        link = self.ctx.link
        if not link.connected():
            self.ctx.apps.pop()  # PC gone: back to the menu (Stats greyed out)
            return
        # ease displayed values toward the latest readings
        k = min(1.0, dt_ms / 150)
        self.cpu += (float(link.get("cpu", 0)) - self.cpu) * k
        self.ram += (float(link.get("ram", 0)) - self.ram) * k
        self.gpu += (float(link.get("gpu", 0)) - self.gpu) * k
        self.bat += (float(link.get("bat", 0)) - self.bat) * k
        self.cl5 += (float(link.get("cl5", 0)) - self.cl5) * k
        self.cl7 += (float(link.get("cl7", 0)) - self.cl7) * k

    # ---------- drawing ----------
    # The page is drawn in full only when it changes (page, available pages).
    # After that, each frame redraws just what moved: the slice of a gauge
    # between its old and new value, and text whose content changed, and
    # pushes only those rectangles to the display.

    def enter(self):
        self._layout = None     # force a full redraw

    def render(self, display):
        pages = self._pages()
        if self.page_id not in pages:
            self.page_id = pages[0]
        layout = (self.page_id, tuple(pages))
        fb = display.fb
        full = layout != self._layout
        if full:
            self._layout = layout
            self._gauges = {}
            self._texts = {}
            self._rx_drawn = -1
            fb.fill(0)
            ui.page_dots(fb, len(pages), pages.index(self.page_id))
        self._dirty = None
        self._draw_page(fb)
        if full:
            display.show()
        elif self._dirty is not None:
            d = self._dirty
            display.show_rect(d[0], d[1], d[2], d[3])

    def _mark(self, r):
        self._dirty = ui.union(self._dirty, r)

    def _txt(self, slot, s, cx, cy, color, scale=1):
        """Text that is only redrawn (and pushed) when it changed."""
        new = (s, cx, cy, color, scale)
        old = self._texts.get(slot)
        if old == new:
            return
        fb = self._fb
        if old is not None and old[0]:
            r = ui.text_rect(old[0], old[1], old[2], old[4])
            fb.fill_rect(r[0], r[1], r[2], r[3], 0)
            self._mark(r)
        if s:
            ui.text(fb, s, cx, cy, color, scale)
            self._mark(ui.text_rect(s, cx, cy, scale))
        self._texts[slot] = new

    def _gauge(self, r_out, thick, pct, color):
        """Gauge that redraws only the slice that moved."""
        fb = self._fb
        old = self._gauges.get(r_out)
        if old is not None and old[1] == color and old[0] > 0.5 and pct > 0.5:
            r = ui.gauge_delta(fb, r_out, thick, old[0], pct, color)
            if r is None:
                return          # moved less than a degree: keep old value
            self._mark(r)
        else:
            if old is not None:   # colour change / ~0: clear the gauge first
                ui.gauge_clear(fb, r_out, thick)
            ui.gauge(fb, r_out, thick, pct, color)
            self._mark((ui.CX - r_out - 1, ui.CY - r_out - 1,
                        2 * r_out + 3, 2 * r_out + 3))
        self._gauges[r_out] = (pct, color)

    def _draw_page(self, fb):
        self._fb = fb
        p = self.page_id
        if p == "ovr":
            self._draw_overview(fb)
        elif p == "cpu":
            self._draw_single(fb, "CPU", self.cpu, ui.CYAN, self._cpu_sub())
        elif p == "ram":
            self._draw_single(fb, "RAM", self.ram, ui.PURPLE, self._ram_sub())
        elif p == "gpu":
            self._draw_single(fb, "GPU", self.gpu, ui.GREEN, "3D load")
        elif p == "disk":
            self._draw_io(fb, "DISK", ui.GREEN, "R", "disk_r", DISK_R,
                          "W", "disk_w", DISK_W, 1024)
        elif p == "net":
            self._draw_io(fb, "NET", ui.CYAN, "D", "net_rx", NET_RX,
                          "U", "net_tx", NET_TX, 64)
        elif p == "bat":
            self._draw_battery(fb)
        elif p == "claude":
            self._draw_claude(fb)
        self._draw_pomodoro()

    def _draw_pomodoro(self):
        p = self.ctx.pomodoro
        if p is None or not p.active():
            self._txt("pomo", "", ui.CX, 196, 0)
            return
        secs = (p.remaining_ms() + 999) // 1000
        self._txt("pomo", "%s %02d:%02d" % (p.label(), secs // 60, secs % 60),
                  ui.CX, 196, p.color())

    def _draw_overview(self, fb):
        t = self._txt
        self._gauge(118, 12, self.cpu, ui.level_color(self.cpu, ui.CYAN))
        self._gauge(102, 12, self.ram, ui.level_color(self.ram, ui.PURPLE))
        if "gpu" not in self.ctx.link.data:
            t("cl", "CPU", ui.CX, ui.CY - 42, ui.CYAN)
            t("cv", "%d%%" % round(self.cpu), ui.CX, ui.CY - 20, ui.WHITE, 3)
            t("rl", "RAM", ui.CX, ui.CY + 12, ui.PURPLE)
            t("rv", "%d%%" % round(self.ram), ui.CX, ui.CY + 34, ui.WHITE, 3)
            return
        self._gauge(86, 12, self.gpu, ui.level_color(self.gpu, ui.GREEN))
        t("cl", "CPU", ui.CX, ui.CY - 46, ui.CYAN)
        t("cv", "%d%%" % round(self.cpu), ui.CX, ui.CY - 26, ui.WHITE, 3)
        t("rl", "RAM", ui.CX, ui.CY + 2, ui.PURPLE)
        t("rv", "%d%%" % round(self.ram), ui.CX, ui.CY + 22, ui.WHITE, 3)
        t("gv", "GPU %d%%" % round(self.gpu), ui.CX, ui.CY + 50, ui.GREEN)

    def _draw_claude(self, fb):
        """Claude plan usage: outer ring = 5-hour window, inner = week."""
        link = self.ctx.link
        t = self._txt
        self._gauge(118, 12, self.cl5, ui.level_color(self.cl5, CLAUDE_C))
        self._gauge(102, 12, self.cl7, ui.level_color(self.cl7, ui.YELLOW))
        t("t", "CLAUDE", ui.CX, ui.CY - 62, CLAUDE_C)
        t("l5", "5-HOUR", ui.CX, ui.CY - 46, CLAUDE_C)
        # (the % as sent, as in Claude Code's status line; the rings ease)
        t("v5", "%d%%" % link.get("cl5", 0), ui.CX, ui.CY - 28, ui.WHITE, 3)
        t("r5", fmt_left(link.get("cl5r", -1)), ui.CX, ui.CY - 8, ui.GREY)
        t("l7", "WEEK", ui.CX, ui.CY + 12, ui.YELLOW)
        t("v7", "%d%%" % link.get("cl7", 0), ui.CX, ui.CY + 30, ui.WHITE, 3)
        t("r7", fmt_left(link.get("cl7r", -1)), ui.CX, ui.CY + 50, ui.GREY)

    def _draw_single(self, fb, label, value, color, sub, level=None):
        c = level if level is not None else ui.level_color(value, color)
        self._gauge(118, 18, value, c)
        self._txt("l", label, ui.CX, ui.CY - 44, color, 2)
        self._txt("v", "%d%%" % round(value), ui.CX, ui.CY, ui.WHITE, 5)
        self._txt("s", sub, ui.CX, ui.CY + 40, ui.GREY)

    def _cpu_sub(self):
        link = self.ctx.link
        parts = []
        temp = link.get("temp")
        if temp is not None:
            parts.append("%dC" % round(temp))
        cores = link.get("cores")
        if cores:
            parts.append("%d cores" % cores)
        return "  ".join(parts)

    def _ram_sub(self):
        used = self.ctx.link.get("ram_used")
        total = self.ctx.link.get("ram_total")
        if used is None or total is None:
            return ""
        return "%.1f / %.0f GB" % (used, total)

    def _draw_battery(self, fb):
        pct = self.bat
        if pct <= 15:
            c = ui.RED
        elif pct <= 30:
            c = ui.ORANGE
        else:
            c = ui.GREEN
        plug = self.ctx.link.get("plug")
        if plug:
            sub = "plugged in" if pct >= 99.5 else "charging"
        else:
            sub = "on battery"
        self._draw_single(fb, "BATTERY", pct, ui.GREEN, sub, level=c)

    def _draw_io(self, fb, title, tcolor, la, ka, ca, lb, kb, cb, min_scale):
        link = self.ctx.link
        t = self._txt
        t("t", title, ui.CX, ui.CY - 74, tcolor, 2)
        t("a", "%s %s" % (la, fmt_rate(int(link.get(ka, 0) or 0))),
          ui.CX, ui.CY - 40, ca, 2)
        t("b", "%s %s" % (lb, fmt_rate(int(link.get(kb, 0) or 0))),
          ui.CX, ui.CY - 14, cb, 2)

        if link.rx_count == self._rx_drawn:
            return          # graph only changes when a new sample arrives
        self._rx_drawn = link.rx_count
        a, b = self.hist[ka], self.hist[kb]
        peak = max(min_scale, max(a), max(b))
        fb.rect(GRAPH_X, GRAPH_Y, GRAPH_W, GRAPH_H, ui.DARK, True)
        self._plot(fb, b, peak, cb)
        self._plot(fb, a, peak, ca)
        self._mark((GRAPH_X, GRAPH_Y, GRAPH_W, GRAPH_H))
        t("p", "peak " + fmt_rate(peak), ui.CX, GRAPH_Y - 8, ui.GREY)

    @staticmethod
    def _plot(fb, buf, peak, color):
        n = len(buf)
        bottom = GRAPH_Y + GRAPH_H - 1
        px = py = None
        for i in range(n):
            x = GRAPH_X + i * (GRAPH_W - 1) // (n - 1)
            y = bottom - buf[i] * (GRAPH_H - 1) // peak
            if px is not None:
                fb.line(px, py, x, y, color)
            px, py = x, y
