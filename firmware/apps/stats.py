# PC stats from the host agent (phase 1 + phase 4).
# Rotate = change page, long press = back.
# A page only appears when the agent sends its data (e.g. no Battery page
# on a desktop). Disk / network history is recorded in the background so
# the graphs are already filled when you open them.

from core.app import App
from core.events import ROTATE
from core import ui, icons

HIST_LEN = 60          # samples (= seconds at the agent's default rate)
GRAPH_X, GRAPH_Y = 50, 130
GRAPH_W, GRAPH_H = 140, 52

# page id -> link key that must be present for the page to be shown
PAGE_NEEDS = (
    ("ovr", None),
    ("cpu", None),
    ("ram", None),
    ("gpu", "gpu"),
    ("disk", "disk_r"),
    ("net", "net_rx"),
    ("bat", "bat"),
)

DISK_R, DISK_W = ui.GREEN, ui.ORANGE
NET_RX, NET_TX = ui.CYAN, ui.YELLOW


def fmt_rate(kbs):
    if kbs < 1000:
        return "%d KB/s" % kbs
    mbs = kbs / 1024
    if mbs < 10:
        return "%.1f MB/s" % mbs
    return "%d MB/s" % round(mbs)


class StatsApp(App):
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
        self._last_rx = 0
        self.hist = {k: [0] * HIST_LEN for k in ("disk_r", "disk_w", "net_rx", "net_tx")}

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

    def frame_key(self):
        link = self.ctx.link
        p = self.ctx.pomodoro
        pomo = (p.remaining_ms() + 999) // 1000 if p is not None and p.active() else -1
        # values in half-percent steps: the easing animation stops redrawing
        # once the displayed numbers settle
        return (self.page_id, len(link.data), link.rx_count, pomo,
                int(self.cpu * 2), int(self.ram * 2), int(self.gpu * 2),
                int(self.bat * 2))

    def draw(self, fb):
        pages = self._pages()
        if self.page_id not in pages:
            self.page_id = pages[0]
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
        ui.page_dots(fb, len(pages), pages.index(p))
        self._draw_pomodoro(fb)

    def _draw_pomodoro(self, fb):
        p = self.ctx.pomodoro
        if p is None or not p.active():
            return
        secs = (p.remaining_ms() + 999) // 1000
        ui.text(fb, "%s %02d:%02d" % (p.label(), secs // 60, secs % 60),
                ui.CX, 196, p.color())

    def _draw_overview(self, fb):
        ui.gauge(fb, 118, 12, self.cpu, ui.level_color(self.cpu, ui.CYAN))
        ui.gauge(fb, 102, 12, self.ram, ui.level_color(self.ram, ui.PURPLE))
        if "gpu" not in self.ctx.link.data:
            ui.text(fb, "CPU", ui.CX, ui.CY - 42, ui.CYAN)
            ui.text(fb, "%d%%" % round(self.cpu), ui.CX, ui.CY - 20, ui.WHITE, 3)
            ui.text(fb, "RAM", ui.CX, ui.CY + 12, ui.PURPLE)
            ui.text(fb, "%d%%" % round(self.ram), ui.CX, ui.CY + 34, ui.WHITE, 3)
            return
        ui.gauge(fb, 86, 12, self.gpu, ui.level_color(self.gpu, ui.GREEN))
        ui.text(fb, "CPU", ui.CX, ui.CY - 46, ui.CYAN)
        ui.text(fb, "%d%%" % round(self.cpu), ui.CX, ui.CY - 26, ui.WHITE, 3)
        ui.text(fb, "RAM", ui.CX, ui.CY + 2, ui.PURPLE)
        ui.text(fb, "%d%%" % round(self.ram), ui.CX, ui.CY + 22, ui.WHITE, 3)
        ui.text(fb, "GPU %d%%" % round(self.gpu), ui.CX, ui.CY + 50, ui.GREEN)

    def _draw_single(self, fb, label, value, color, sub, level=None):
        c = level if level is not None else ui.level_color(value, color)
        ui.gauge(fb, 118, 18, value, c)
        ui.text(fb, label, ui.CX, ui.CY - 44, color, 2)
        ui.text(fb, "%d%%" % round(value), ui.CX, ui.CY, ui.WHITE, 5)
        if sub:
            ui.text(fb, sub, ui.CX, ui.CY + 40, ui.GREY)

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
        ui.text(fb, title, ui.CX, ui.CY - 74, tcolor, 2)
        ui.text(fb, "%s %s" % (la, fmt_rate(int(link.get(ka, 0) or 0))),
                ui.CX, ui.CY - 40, ca, 2)
        ui.text(fb, "%s %s" % (lb, fmt_rate(int(link.get(kb, 0) or 0))),
                ui.CX, ui.CY - 14, cb, 2)

        a, b = self.hist[ka], self.hist[kb]
        peak = max(min_scale, max(a), max(b))
        fb.rect(GRAPH_X, GRAPH_Y, GRAPH_W, GRAPH_H, ui.DARK, True)
        self._plot(fb, b, peak, cb)
        self._plot(fb, a, peak, ca)
        ui.text(fb, "peak " + fmt_rate(peak), ui.CX, GRAPH_Y - 8, ui.GREY)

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
