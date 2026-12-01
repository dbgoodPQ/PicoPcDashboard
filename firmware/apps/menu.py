# Root menu: apps arranged around the ring, rotate to pick, click to open.

from core.app import App
from core.events import ROTATE, CLICK, LONG
from core import ui

RING_R = 82


class MenuApp(App):
    name = "Menu"

    def __init__(self, ctx, items, root=True):
        super().__init__(ctx)
        self.items = items
        self.sel = 0
        self.root = root

    def on_event(self, evt, val):
        if evt == ROTATE:
            self.sel = (self.sel + val) % len(self.items)
        elif evt == CLICK:
            item = self.items[self.sel]
            if item.available():
                self.ctx.apps.push(item)
        elif evt == LONG and not self.root:
            self.ctx.apps.pop()  # sub menu: back; the root menu ignores it

    def draw(self, fb):
        n = len(self.items)
        step = 360 / n
        for i, item in enumerate(self.items):
            x, y = ui.polar(ui.CX, ui.CY, RING_R, -90 + i * step)
            ok = item.available()
            if i == self.sel:
                if ok:
                    fb.ellipse(x, y, 24, 24, item.color, True)
                    if item.icon:
                        item.icon(fb, x, y, ui.BLACK, item.color)
                else:
                    fb.ellipse(x, y, 24, 24, ui.DARK, True)
                    fb.ellipse(x, y, 24, 24, ui.GREY)
                    if item.icon:
                        item.icon(fb, x, y, ui.GREY, ui.DARK)
            else:
                fb.ellipse(x, y, 18, 18, ui.DARK, True)
                if item.icon:
                    item.icon(fb, x, y, item.color if ok else ui.GREY, ui.DARK)

        cur = self.items[self.sel]
        ok = cur.available()

        # highlight arc on the outer edge pointing at the selection
        a = -90 + self.sel * step
        ui.arc(fb, ui.CX, ui.CY, 119, 4, a - 18, a + 18, cur.color if ok else ui.GREY)

        name = cur.name
        ui.text(fb, name, ui.CX, ui.CY - 4, ui.WHITE if ok else ui.GREY,
                2 if len(name) <= 7 else 1)
        ui.text(fb, "click to open" if ok else "no PC", ui.CX, ui.CY + 18, ui.GREY)
